# Phân biệt lỗi tiềm ẩn, vấn đề bảo trì và vấn đề bảo mật

Kết quả phân tích chất lượng mã thường chứa nhiều loại phát hiện. Có phát hiện cho thấy chương trình có thể chạy sai, có phát hiện chỉ ra cấu trúc khó bảo trì, và có phát hiện cảnh báo nguy cơ làm lộ dữ liệu hoặc cho phép hành vi trái phép. Nếu nhóm gom tất cả vào một danh sách “lỗi” rồi xử lý theo cùng một cách, những rủi ro quan trọng có thể bị xếp sau các vấn đề ít ảnh hưởng hơn.

Trong quy trình kiểm tra chất lượng mã liên tục, cần phân biệt ít nhất ba nhóm: lỗi tiềm ẩn (bug), vấn đề bảo trì (code smell) và vấn đề bảo mật (vulnerability). Mỗi nhóm có mục tiêu đánh giá, bằng chứng xác minh và cách khắc phục khác nhau. Đồng thời, loại phát hiện cần được tách khỏi mức độ nghiêm trọng (severity), mức ưu tiên xử lý (priority) và rủi ro thực tế trong bối cảnh sản phẩm. Một nhãn do công cụ tạo ra là tín hiệu để điều tra; nhóm cần đọc quy tắc, mã liên quan và điều kiện vận hành trước khi quyết định.

## Ba nhóm phát hiện chính

### Bug: dấu hiệu chương trình có thể hoạt động sai

Bug là vấn đề trong mã có thể khiến chương trình không thực hiện đúng hành vi mong đợi. Công cụ phân tích có thể nhận diện những mẫu thường dẫn đến lỗi, chẳng hạn dereference giá trị null, tài nguyên không được đóng, nhánh điều kiện không hợp lý, phép so sánh sai hoặc kết quả trả về không được sử dụng.

Không phải mọi bug đều tái hiện được trong mọi lần chạy. Một số chỉ xuất hiện khi đầu vào đặc biệt, trạng thái hệ thống cụ thể, tải cao hoặc một chuỗi sự kiện hiếm. Vì vậy, khi điều tra bug, nhóm cần xác định điều kiện kích hoạt, hành vi sai, phạm vi ảnh hưởng và cách kiểm thử hồi quy.

Ví dụ Java:

```java
String customerName = customer.getName();
return customerName.trim();
```

Nếu `customer` hoặc `getName()` có thể trả về `null`, lời gọi tiếp theo có thể gây `NullPointerException`. Phát hiện có thể đúng hoặc không tùy hợp đồng của `customer` và dữ liệu đầu vào. Người xử lý cần kiểm tra bất biến của đối tượng, đường đi dữ liệu và cách hệ thống xử lý trường hợp thiếu tên. Chỉ thêm kiểm tra null ở dòng bị cảnh báo mà không hiểu hợp đồng dữ liệu có thể che giấu lỗi ở tầng gọi hoặc tạo hành vi không nhất quán.

Bug thường được đánh giá theo khả năng làm sai hành vi, tần suất xảy ra, khả năng tái hiện và hậu quả với người dùng hoặc dữ liệu. Với bug quan trọng, nên bổ sung test hồi quy tái hiện điều kiện lỗi trước khi sửa và chứng minh hành vi đúng sau sửa.

### Code smell: dấu hiệu cấu trúc làm tăng chi phí bảo trì

Code smell là đặc điểm của mã có thể khiến việc hiểu, kiểm thử hoặc thay đổi trở nên khó khăn. Nó không nhất thiết là lỗi chức năng ngay lúc này. Các ví dụ thường gặp gồm phương thức quá dài, lớp có quá nhiều trách nhiệm, logic trùng lặp, phụ thuộc chặt, tham số quá nhiều hoặc cấu trúc điều kiện lồng sâu.

Ví dụ, hai module cùng chứa một đoạn tính phí giống nhau. Hôm nay cả hai có thể cho kết quả đúng, nhưng khi quy tắc tính phí thay đổi, lập trình viên phải sửa ở nhiều nơi. Nếu chỉ cập nhật một bản sao, hành vi giữa các luồng xử lý có thể lệch nhau. Duplication là tín hiệu để xem xét đưa logic vào thành phần dùng chung, nhưng việc tái cấu trúc phải cân nhắc ranh giới nghiệp vụ và tránh tạo abstraction khó hiểu.

Code smell thường được xử lý bằng refactor từng bước, bổ sung test bảo vệ hành vi và cải thiện thiết kế. Mức độ ưu tiên phụ thuộc vào tần suất thay đổi, số nơi bị ảnh hưởng, khả năng gây lỗi về sau và chi phí bảo trì. Một smell nhỏ trong mã ổn định có thể được lên kế hoạch sau; một cấu trúc phức tạp trong luồng thanh toán thường đáng xem xét sớm hơn.

### Vulnerability: điểm yếu có thể bị khai thác

Vulnerability là điểm yếu trong mã hoặc cách tích hợp có thể bị lợi dụng để vượt qua kiểm soát, truy cập dữ liệu trái phép, thay đổi dữ liệu hoặc làm gián đoạn dịch vụ. Công cụ có thể phát hiện các mẫu như truy vấn SQL ghép chuỗi với dữ liệu không tin cậy, kiểm tra quyền không đầy đủ, xử lý dữ liệu nhạy cảm không an toàn, hoặc sử dụng API mật mã không phù hợp.

Ví dụ, nếu ứng dụng tạo truy vấn SQL bằng cách nối trực tiếp dữ liệu người dùng vào chuỗi truy vấn, dữ liệu đó có thể làm thay đổi cấu trúc truy vấn. Hướng xử lý phổ biến là dùng prepared statement với tham số ràng buộc, đồng thời xác minh quyền truy cập và quy tắc nghiệp vụ ở tầng phù hợp.

```java
String sql = "SELECT id, name FROM customer WHERE email = ?";
PreparedStatement statement = connection.prepareStatement(sql);
statement.setString(1, email);
ResultSet result = statement.executeQuery();
```

Đoạn mã minh họa cách truyền giá trị qua tham số. Nó không tự chứng minh toàn bộ luồng truy cập đã an toàn: nhóm vẫn cần kiểm tra xác thực, phân quyền, xử lý lỗi, dữ liệu trả về và cấu hình kết nối.

Vulnerability cần được đánh giá theo khả năng khai thác, ranh giới tin cậy, quyền cần có, mức phơi nhiễm, dữ liệu hoặc chức năng bị ảnh hưởng và biện pháp phòng vệ hiện có. Với phát hiện bảo mật, nhóm nên phối hợp với người phụ trách bảo mật khi tác động lớn hoặc điều kiện khai thác chưa rõ.

## Security hotspot khác với vulnerability như thế nào?

Một số công cụ phân tích phân biệt vulnerability với security hotspot. Vulnerability là phát hiện cho thấy một điểm yếu bảo mật đã được xác định theo rule và bằng chứng mà công cụ sử dụng. Security hotspot là vị trí mã liên quan đến một quyết định nhạy cảm về bảo mật, cần người có chuyên môn xem xét ngữ cảnh để xác định có thực sự tồn tại rủi ro hay không.

Ví dụ, một đoạn mã gọi API xử lý đường dẫn file có thể cần được review để xác minh đường dẫn đầu vào có thể bị kiểm soát từ bên ngoài hay không, có giới hạn thư mục hợp lệ hay không và có bước chuẩn hóa phù hợp hay không. Việc gọi API đó tự nó chưa đủ để kết luận có lỗ hổng. Người review phải kiểm tra nguồn dữ liệu, cách kiểm soát và đích sử dụng.

| Loại phát hiện | Ý nghĩa | Cách xử lý phù hợp |
|---|---|---|
| Vulnerability | Có dấu hiệu điểm yếu bảo mật cụ thể | Điều tra mức độ khai thác, xác minh đường dữ liệu và sửa theo rủi ro |
| Security hotspot | Có vị trí cần quyết định bảo mật dựa trên ngữ cảnh | Review thủ công, ghi bằng chứng và kết luận an toàn hoặc cần sửa |
| Bug | Có thể gây sai hành vi hoặc lỗi khi chạy | Tái hiện, xác định nguyên nhân và bổ sung test hồi quy |
| Code smell | Cấu trúc có thể làm giảm khả năng bảo trì | Đánh giá tác động, refactor và bảo vệ hành vi bằng test |

Tên gọi và cách phân loại phụ thuộc công cụ. Có công cụ không dùng khái niệm hotspot hoặc gộp các nhóm theo taxonomy riêng. Khi làm việc với một nền tảng cụ thể, cần đọc định nghĩa trạng thái và workflow của phiên bản đang dùng.

## Loại phát hiện không đồng nghĩa với mức độ nghiêm trọng

Loại phát hiện trả lời câu hỏi “đây là dạng vấn đề gì?”. Severity trả lời “nếu vấn đề đúng, mức độ nghiêm trọng theo thang đánh giá là bao nhiêu?”. Priority trả lời “nhóm nên xử lý việc này khi nào so với các công việc khác?”. Risk xem xét xác suất và tác động trong bối cảnh thực tế.

Các khái niệm có liên quan nhưng không thể thay thế cho nhau:

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Type / category | Vấn đề thuộc nhóm nào? | Bug, code smell, vulnerability, hotspot |
| Severity | Hậu quả tiềm tàng nghiêm trọng đến mức nào theo thang của công cụ? | Blocker, critical, major, minor hoặc thang khác |
| Priority | Cần đưa vào kế hoạch xử lý khi nào? | Xử lý ngay, trong sprint hiện tại, đưa vào backlog |
| Risk | Xác suất và tác động trong bối cảnh sản phẩm ra sao? | Điểm yếu có thể truy cập từ Internet và ảnh hưởng dữ liệu nhạy cảm có rủi ro cao |

Một code smell có thể được gán severity cao theo quy tắc của công cụ vì nó ảnh hưởng nhiều nơi, nhưng nhóm vẫn cần đánh giá tính cấp bách. Một vulnerability có severity kỹ thuật cao nhưng nằm trong thành phần không được triển khai hoặc không thể tiếp cận có thể có bối cảnh rủi ro khác; điều này không có nghĩa được bỏ qua mà cần xác minh và ghi lại căn cứ. Ngược lại, một bug có nhãn severity trung bình nhưng ảnh hưởng đến giao dịch quan trọng có thể cần ưu tiên cao.

Không nên tự đổi severity do công cụ gán chỉ để phản ánh lịch xử lý của nhóm. Hãy giữ nguyên phân loại kỹ thuật và ghi priority hoặc quyết định xử lý ở trường phù hợp. Điều này giúp báo cáo vẫn phản ánh được kết quả phân tích trong khi backlog phản ánh quyết định vận hành.

## Đọc một phát hiện theo ngữ cảnh

Một phát hiện nên được đánh giá dựa trên nhiều yếu tố thay vì chỉ dựa vào tên rule hoặc màu cảnh báo. Người xử lý cần thu thập các bằng chứng sau:

1. **Rule và mô tả:** công cụ kiểm tra mẫu nào, vì sao mẫu đó có thể gây vấn đề và điều kiện phát hiện là gì?
2. **Vị trí và luồng dữ liệu:** dữ liệu bắt đầu từ đâu, đi qua những hàm nào và được sử dụng ở điểm nào?
3. **Điều kiện kích hoạt:** cần đầu vào, quyền, trạng thái hoặc môi trường nào để vấn đề xảy ra?
4. **Tác động:** có thể làm sai nghiệp vụ, mất dữ liệu, lộ thông tin, giảm tính sẵn sàng hay tăng chi phí bảo trì?
5. **Phạm vi:** chỉ một hàm, một module hay nhiều dịch vụ và người dùng bị ảnh hưởng?
6. **Khả năng tái hiện hoặc khai thác:** có test, log, mô hình dữ liệu hoặc bằng chứng review nào xác nhận?
7. **Biện pháp hiện có:** validation, authorization, transaction, exception handling hoặc kiểm soát khác có làm thay đổi kết luận không?
8. **Cách xử lý:** sửa ngay, tạo test, refactor, review hotspot, ghi nhận false positive hay chấp nhận rủi ro có kiểm soát?

Đối với vấn đề bảo mật, cần đặc biệt chú ý nguồn dữ liệu không tin cậy, ranh giới tin cậy và điểm thực thi nhạy cảm. Đối với bug, cần tìm điều kiện khiến hành vi sai. Đối với code smell, cần xác định chi phí bảo trì cụ thể mà cấu trúc đó gây ra.

## Ví dụ phân loại trong cùng một pull request

Giả sử một PR bổ sung endpoint tra cứu đơn hàng. Phân tích tự động tạo ba phát hiện:

- Một nhánh xử lý gọi `trim()` trên giá trị có thể null.
- Một đoạn kiểm tra quyền truy cập được sao chép ở nhiều endpoint.
- Một truy vấn được xây dựng bằng cách nối chuỗi đầu vào vào SQL.

Ba phát hiện này không nên được xử lý theo cùng một cách:

| Phát hiện | Phân loại ban đầu | Điều cần xác minh | Hướng xử lý |
|---|---|---|---|
| Gọi `trim()` trên giá trị có thể null | Bug | Hợp đồng dữ liệu, nguồn giá trị null và hành vi mong đợi | Xử lý null nhất quán và thêm test cho đầu vào thiếu |
| Logic kiểm tra quyền bị lặp | Code smell | Các endpoint có cùng chính sách hay khác nhau về vai trò và phạm vi tài nguyên? | Tái cấu trúc nếu có quy tắc chung, giữ test phân quyền cho từng trường hợp |
| Ghép dữ liệu đầu vào vào SQL | Vulnerability tiềm ẩn | Dữ liệu có không tin cậy không, truy vấn được tạo ở đâu và có tham số hóa không? | Dùng truy vấn tham số hóa, xác minh quyền và test bảo mật phù hợp |

Nếu công cụ tạo thêm một security hotspot ở đoạn kiểm tra đường dẫn file, người review phải xác định đầu vào có thể bị điều khiển từ bên ngoài và đường dẫn có bị giới hạn trong vùng cho phép hay không. Chỉ sau khi review mới có thể kết luận hotspot an toàn hoặc cần sửa.

Trong ví dụ này, lỗi xử lý null có thể gây lỗi chức năng, duplication làm tăng nguy cơ sai lệch chính sách giữa endpoint, còn truy vấn SQL có thể tạo rủi ro bảo mật. Nhóm nên ưu tiên theo tác động và khả năng phơi nhiễm, đồng thời không bỏ qua các test cần thiết cho từng nhóm.

## Quy trình triage và phân công xử lý

Triage là quá trình xem xét phát hiện để xác nhận, phân loại, ưu tiên và giao người xử lý. Một quy trình nhất quán giúp tránh việc cảnh báo bị đóng tùy tiện hoặc nằm trong backlog mà không có quyết định.

### Bước 1: Xác nhận phát hiện có đủ ngữ cảnh

Kiểm tra commit, nhánh, file, dòng mã, rule, profile và phiên bản analyzer. Đảm bảo kết quả thuộc đúng thay đổi. Nếu pipeline thiếu bytecode, dependency hoặc phạm vi, cần khắc phục dữ liệu đầu vào trước khi kết luận phát hiện không đúng.

### Bước 2: Phân loại theo bản chất vấn đề

Xác định phát hiện là bug, code smell, vulnerability, hotspot hay một nhóm riêng do công cụ định nghĩa. Không suy luận loại chỉ từ màu hoặc severity. Đọc mô tả rule và kiểm tra đoạn mã trong ngữ cảnh.

### Bước 3: Đánh giá tác động và mức ưu tiên

Xem khả năng xảy ra, phạm vi người dùng, dữ liệu bị ảnh hưởng, mức phơi nhiễm, khả năng khai thác, độ khó sửa và nguy cơ tạo hồi quy. Với security hotspot, ghi kết quả review theo workflow. Với code smell, đánh giá chi phí bảo trì và thời điểm phù hợp để refactor.

### Bước 4: Giao người chịu trách nhiệm

Bug nên được giao cho người hiểu luồng chức năng; vulnerability nên có người phụ trách bảo mật hoặc người có chuyên môn phù hợp tham gia; code smell có thể giao cho chủ sở hữu module. Một phát hiện liên quan nhiều thành phần cần có người điều phối và liên kết các ticket.

### Bước 5: Sửa, kiểm thử và xác nhận

Liên kết cảnh báo với PR hoặc ticket, ghi rõ nguyên nhân và thay đổi. Chạy lại phân tích trên commit mới, chạy test hồi quy hoặc test bảo mật phù hợp, review tác động và chỉ đóng khi có bằng chứng. Nếu cảnh báo vẫn tồn tại hoặc pipeline thiếu dữ liệu, giữ trạng thái chờ xử lý/xác minh.

```mermaid
flowchart TD
    A[Nhận phát hiện từ phân tích] --> B[Kiểm tra commit, rule và phạm vi]
    B --> C{Đủ dữ liệu để đánh giá?}
    C -->|Không| D[Khắc phục build hoặc cấu hình phân tích]
    D --> B
    C -->|Có| E[Phân loại bug, smell, vulnerability hoặc hotspot]
    E --> F[Đánh giá tác động và ưu tiên]
    F --> G[Giao chủ sở hữu]
    G --> H[Sửa hoặc review theo loại vấn đề]
    H --> I[Chạy lại phân tích và test]
    I --> J{Có bằng chứng xử lý?}
    J -->|Không| H
    J -->|Có| K[Cập nhật trạng thái và theo dõi]
```

## False positive, ngoại lệ và chấp nhận rủi ro

Không phải mọi phát hiện đều đúng trong ngữ cảnh cụ thể. Công cụ phân tích dựa trên rule và mô hình, nên có thể thiếu thông tin về hợp đồng dữ liệu, framework, cấu hình hoặc biện pháp bảo vệ bên ngoài đoạn mã.

### False positive

False positive là cảnh báo không phản ánh vấn đề thực tế trong ngữ cảnh đã kiểm tra. Người xử lý cần cung cấp bằng chứng như validation đã được thực hiện ở tầng trước, API bảo đảm không trả null, hoặc dữ liệu đã được kiểm soát theo hợp đồng cụ thể. Nếu công cụ hỗ trợ, đánh dấu issue cụ thể theo cơ chế false positive và ghi lý do. Không tắt cả rule chỉ vì một trường hợp.

### Won't fix hoặc chấp nhận rủi ro

Có trường hợp cảnh báo là đúng nhưng nhóm quyết định chưa sửa do chi phí, ràng buộc tương thích hoặc mức rủi ro được chấp nhận. Đây không phải false positive. Quyết định cần có người phê duyệt, lý do, tác động, biện pháp giảm thiểu và thời điểm xem xét lại. Với vulnerability, việc chấp nhận rủi ro cần được cân nhắc theo quy trình bảo mật của tổ chức.

### Security hotspot đã review

Hotspot cần kết quả review rõ ràng. Nếu xác minh cách sử dụng an toàn trong ngữ cảnh, ghi lại lý do và bằng chứng. Nếu phát hiện thiếu kiểm soát, chuyển thành công việc sửa theo quy trình của nhóm. Không đánh dấu hotspot là an toàn chỉ vì chưa có sự cố được báo cáo.

| Quyết định | Điều nó có nghĩa | Bằng chứng cần giữ |
|---|---|---|
| Đã sửa | Nguyên nhân đã được khắc phục | Commit/PR, kết quả phân tích lại và test phù hợp |
| False positive | Cảnh báo không đúng trong ngữ cảnh đã xác minh | Lý do kỹ thuật, hợp đồng hoặc kiểm soát liên quan |
| Won't fix / chấp nhận rủi ro | Vấn đề có thật nhưng được quyết định chưa sửa | Người phê duyệt, lý do, phạm vi và biện pháp giảm thiểu |
| Hotspot reviewed as safe | Đã review và xác định cách dùng an toàn | Kết quả review, ngữ cảnh và biện pháp bảo vệ |
| Hotspot cần sửa | Review phát hiện rủi ro cần khắc phục | Mô tả thiếu sót và công việc sửa |

## Liên hệ với rule, quality profile và quality gate

Rule mô tả mẫu mã cần phát hiện. Quality profile tập hợp và cấu hình rule cho ngôn ngữ hoặc phạm vi phân tích. Khi rule chạy, công cụ tạo các phát hiện với loại, mức độ và thông tin liên quan. Quality gate dùng một số metric hoặc điều kiện trên phát hiện để đánh giá kết quả.

Nhóm nên bảo đảm:

- Rule được chọn phù hợp ngôn ngữ, framework và rủi ro của sản phẩm.
- Quality profile được quản lý nhất quán giữa môi trường phát triển và CI.
- Bug, code smell, vulnerability và hotspot được hiển thị với workflow phù hợp.
- Gate ưu tiên chặn vấn đề mới có tác động cao, thay vì chỉ đếm tổng số issue.
- Ngoại lệ có lý do và được rà soát; không nới gate hoặc tắt rule để che vấn đề.
- Kết quả phân tích được liên kết với commit/PR và có người tiếp nhận.

Một gate có thể yêu cầu không có vulnerability mới ở mức nghiêm trọng cao, không có bug blocker mới và coverage mã mới đạt ngưỡng. Code smell có thể được theo dõi bằng điều kiện riêng hoặc quản lý qua backlog tùy chính sách. Các điều kiện cụ thể phải dựa trên khả năng của công cụ và mức rủi ro của dự án.

Không nên dùng một ngưỡng tổng số phát hiện duy nhất cho mọi nhóm. Một vulnerability có thể cần xử lý ngay dù tổng số issue thấp; nhiều code smell nhỏ có thể được xử lý theo kế hoạch mà không cần chặn mọi PR. Gate nên phản ánh chính sách rủi ro, còn backlog hỗ trợ lập kế hoạch cải tiến.

## Những sai lầm thường gặp khi phân loại

- **Gọi mọi phát hiện là bug:** làm mất khác biệt giữa lỗi chức năng, nợ bảo trì và rủi ro bảo mật.
- **Coi code smell là lỗi đang xảy ra:** dẫn đến ưu tiên sai hoặc refactor vội mà không có test bảo vệ.
- **Coi mọi security hotspot là vulnerability đã xác nhận:** tạo cảnh báo quá mức và làm giảm chất lượng triage.
- **Coi hotspot đã review là an toàn vĩnh viễn:** thay đổi dữ liệu, framework hoặc đường gọi có thể làm kết luận cũ không còn đúng.
- **Dùng severity thay cho priority:** nhãn kỹ thuật không phản ánh đầy đủ lịch phát hành, tác động nghiệp vụ và nguồn lực.
- **Đóng cảnh báo khi commit đã được đẩy:** bản sửa cần được phân tích và kiểm thử lại trên đúng commit.
- **Đánh dấu false positive để làm gate đạt:** làm sai lệch dữ liệu và che rủi ro thực.
- **Tắt rule trên toàn dự án:** một trường hợp đặc biệt không chứng minh rule vô ích ở mọi nơi.
- **Chỉ xem rating hoặc màu trạng thái:** bỏ qua mô tả, vị trí và bằng chứng cụ thể của issue.
- **Không liên kết cảnh báo với PR/ticket:** mất khả năng truy vết và khó nhận diện vấn đề tái xuất hiện.

## Checklist phân loại một phát hiện

- [ ] Kết quả thuộc đúng commit, nhánh và phạm vi phân tích.
- [ ] Đã đọc rule, mô tả và điều kiện phát hiện.
- [ ] Đã xác định loại: bug, code smell, vulnerability, hotspot hoặc nhóm phù hợp khác.
- [ ] Đã xem source, luồng dữ liệu, điều kiện kích hoạt và biện pháp bảo vệ hiện có.
- [ ] Đã tách severity khỏi priority và rủi ro thực tế.
- [ ] Đã xác định tác động đến chức năng, người dùng, dữ liệu hoặc khả năng bảo trì.
- [ ] Có người sở hữu và hành động tiếp theo rõ ràng.
- [ ] False positive, won't fix và hotspot review được ghi nhận bằng bằng chứng.
- [ ] Bản sửa được kiểm tra lại bằng phân tích, test và review phù hợp.
- [ ] Trạng thái cảnh báo được cập nhật và có thể truy vết qua commit/PR.

## Kết luận

Bug là dấu hiệu chương trình có thể hoạt động sai; code smell là cấu trúc làm tăng chi phí hiểu và bảo trì; vulnerability là điểm yếu có thể bị khai thác; security hotspot là vị trí cần review ngữ cảnh để xác định mức độ an toàn. Severity mô tả mức nghiêm trọng theo thang kỹ thuật, priority phản ánh thứ tự xử lý, còn risk gắn với xác suất và tác động trong sản phẩm thực tế. Khi nhóm phân loại đúng, điều tra theo bằng chứng, giao đúng người và xác nhận lại sau sửa, rule, quality profile và quality gate mới hỗ trợ được quyết định chất lượng nhất quán trong commit, PR và CI.
