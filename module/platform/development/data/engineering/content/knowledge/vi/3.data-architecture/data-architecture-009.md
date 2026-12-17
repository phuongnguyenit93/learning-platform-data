# Lựa chọn công cụ theo năng lực cần có thay vì chỉ theo sản phẩm

Một đề xuất kiến trúc thường bắt đầu bằng những cái tên: dùng Spark để xử lý, dbt để biến đổi, một kho dữ liệu để báo cáo và một bộ điều phối để chạy theo lịch. Danh sách đó chưa trả lời được các câu hỏi quan trọng: nguồn thay đổi được tiếp nhận thế nào, dữ liệu trùng có làm sai kết quả không, ai được đọc vùng gốc, backfill có ảnh hưởng báo cáo không và khi lỗi ai sẽ phục hồi.

Chọn công cụ theo năng lực bắt đầu từ những việc nền tảng phải làm được, mức phục vụ phải đạt và bằng chứng cần có. Sản phẩm được xem là một cách hiện thực những năng lực đó. Một sản phẩm có thể đáp ứng nhiều năng lực; một năng lực có thể cần nhiều thành phần phối hợp. Kiến trúc tốt là sự phối hợp đáp ứng yêu cầu với chi phí và độ phức tạp có thể duy trì.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Chuyển một yêu cầu người dùng thành danh mục năng lực dữ liệu có thể kiểm chứng.
- Phân biệt chức năng công cụ, bảo đảm đầu cuối và trách nhiệm vận hành.
- Xác định điều kiện bắt buộc trước khi so sánh các phương án bằng điểm số.
- Xây ma trận năng lực, bằng chứng và khoảng trống cho warehouse hoặc lakehouse.
- Thiết kế thử nghiệm đại diện cho biến đổi dbt, Spark, điều phối, chất lượng và quyền truy cập.
- Ghi quyết định công cụ cùng đánh đổi, chủ sở hữu, giới hạn và điều kiện xem lại.

## 2. Phân biệt nhu cầu, năng lực và sản phẩm

### 2.1. Nhu cầu là kết quả người dùng cần

Ví dụ:

> Nhóm vận hành cần báo cáo giao hàng ngày trước trước 07:30, có đủ các nguồn bắt buộc, tính đúng tỷ lệ giao thành công và có thể truy về dữ liệu nguồn khi có chênh lệch.

Đây là một kết quả đầu cuối. Nó chưa yêu cầu một ngôn ngữ, engine hay dịch vụ cụ thể.

### 2.2. Năng lực là khả năng cần có để tạo kết quả đó

Nhu cầu trên có thể cần:

- Tiếp nhận dữ liệu theo phạm vi và phát hiện nguồn chưa hoàn tất.
- Áp dụng cập nhật, loại gửi lại và xử lý dữ liệu đến muộn.
- Mô hình hóa trạng thái giao hàng và định nghĩa chỉ tiêu.
- Quản lý phụ thuộc theo ngày nghiệp vụ.
- Kiểm tra, đối soát và công bố phiên bản đủ điều kiện.
- Theo dõi nguồn gốc, cảnh báo và chạy lại đúng phạm vi.
- Phân quyền để người dùng chỉ đọc những trường và khu vực được phép.

Các năng lực này có thể triển khai bằng nhiều tổ hợp công cụ khác nhau.

### 2.3. Sản phẩm và công cụ là cơ chế hiện thực

Một engine SQL có thể vừa lưu bảng, biến đổi dữ liệu vừa phục vụ báo cáo. dbt có thể tổ chức các mô hình biến đổi và phụ thuộc trên nền tảng được hỗ trợ. Spark có thể thực thi xử lý phân tán theo lô hoặc liên tục. Bộ điều phối có thể quản lý lịch, phụ thuộc và trạng thái tác vụ.

Những mô tả này cần được đặt trong cấu hình thực tế. “Có retry” không có nghĩa mọi phép ghi khi retry đều an toàn. “Có lineage” không có nghĩa lần được từ một chỉ tiêu nghiệp vụ tới đúng phiên bản dữ liệu và code. “Có phân quyền” không có nghĩa đã kiểm soát mọi đường đọc tệp hoặc xuất dữ liệu.

## 3. Xây bản đồ năng lực trước sơ đồ sản phẩm

Một bản đồ ban đầu có thể gồm các nhóm dưới đây:

| Nhóm năng lực | Câu hỏi phải trả lời | Ví dụ đầu ra hoặc bằng chứng |
|---|---|---|
| Tiếp nhận | Lấy snapshot, thay đổi, tệp và sự kiện thế nào? | Vị trí nguồn, manifest, checkpoint, cơ chế phát lại |
| Lưu trữ và quản lý bảng | Dữ liệu bền vững, lịch sử và commit được quản lý thế nào? | Schema, phiên bản bảng, chính sách lưu, thử khôi phục |
| Biến đổi | Chuẩn hóa, join, aggregate và xử lý trạng thái ở đâu? | Code có phiên bản, kết quả đúng, kế hoạch thực thi |
| Mô hình và ngữ nghĩa | Mỗi dòng và chỉ tiêu có nghĩa gì? | Grain, khóa, định nghĩa, đơn vị, quy tắc thời gian |
| Điều phối | Khi nào được chạy, retry hoặc công bố? | Phụ thuộc theo phạm vi dữ liệu, lịch, backfill, trạng thái |
| Chất lượng | Làm sao nhận biết thiếu, trùng, sai và muộn? | Phép kiểm tra, đối soát, cách ly, điều kiện chặn công bố |
| Phục vụ | Người dùng truy cập đầu ra bằng cách nào? | Bảng/API/báo cáo, độ trễ, mức đồng thời và quyền |
| Quản trị và truy vết | Ai sở hữu, dữ liệu từ đâu và thay đổi ảnh hưởng gì? | Catalog, lineage, hợp đồng và lịch sử thay đổi |
| Bảo vệ dữ liệu | Ai được đọc, ghi, xuất, xóa và cấp quyền? | Danh tính, chính sách hiệu lực, kiểm thử quyền |
| Quan sát và phục hồi | Ai biết khi có lỗi và khôi phục ra sao? | SLI, cảnh báo, nhật ký, runbook, diễn tập phục hồi |
| Phát triển và triển khai | Làm sao thay đổi có kiểm soát? | Git, môi trường, kiểm tra, cấu hình, triển khai và rollback phù hợp |

Bản đồ không yêu cầu mua hoặc triển khai một sản phẩm riêng cho mỗi hàng. Nó giúp phát hiện năng lực còn trống và những phần bị chồng lấn.

### 3.1. Một năng lực cần có chủ sở hữu

Một nhóm có thể nói chất lượng dữ liệu thuộc “công cụ kiểm tra”. Công cụ thực thi kiểm tra, nhưng cần người quyết định quy tắc, ngưỡng, phản ứng và cách sửa dữ liệu.

Với mỗi năng lực, nên xác định:

```text
Ai quyết định hợp đồng?
Thành phần nào thực thi?
Ai vận hành và xử lý lỗi?
Bằng chứng nào cho biết năng lực đang đáp ứng yêu cầu?
```

Nếu một ô chỉ có tên sản phẩm mà chưa có câu trả lời cho các câu hỏi này, thiết kế vẫn còn khoảng trống.

### 3.2. Đường đi đầu cuối quan trọng hơn từng ô riêng lẻ

Xét chuỗi:

```text
Nguồn → bộ tiếp nhận → lớp thô → biến đổi → kiểm tra → công bố → dashboard
```

Mỗi thành phần có thể hoạt động đúng theo hợp đồng riêng nhưng chuỗi vẫn không đáp ứng người dùng. Ví dụ, bộ tiếp nhận đã ghi đầy đủ, biến đổi chạy xong, nhưng dashboard chỉ làm mới sau giờ họp.

Do đó, phải có phép đo ở mức sản phẩm dữ liệu. Không cộng các lời hứa của từng sản phẩm rồi coi đó là bảo đảm đầu cuối.

## 4. Chuyển năng lực thành yêu cầu đo được

### 4.1. Tránh yêu cầu chỉ dùng tính từ

| Mô tả chưa đủ | Cách làm rõ |
|---|---|
| Xử lý nhanh | Tải nào, quy mô nào, đo từ đâu đến đâu, p95/p99 và tỷ lệ lỗi ra sao? |
| Có thể mở rộng | Mở rộng số dòng, byte, đồng thời hay số nguồn; giới hạn chi phí và thời gian thế nào? |
| Dữ liệu thời gian thực | Độ trễ đầu cuối cần là bao nhiêu, trên tỷ lệ sự kiện nào, tính cả phần mất thế nào? |
| Chất lượng tốt | Khóa, độ bao phủ, độ mới, giá trị và đối soát nào phải đạt? |
| Bảo mật cao | Danh tính, tài nguyên, thao tác, hàng/cột và đường xuất nào cần kiểm soát? |
| Dễ vận hành | Ai vận hành, cần trực giờ nào, phục hồi những lỗi nào và mất bao lâu? |

Một yêu cầu có thể dùng cấu trúc:

```text
Mã yêu cầu:
Đầu ra và phạm vi:
Tình huống/tải:
Điều kiện cần đạt:
Cách đo và nguồn bằng chứng:
Mức bắt buộc hoặc ưu tiên:
Chủ sở hữu:
Điểm chưa biết:
```

### 4.2. Tách chức năng và mức phục vụ

“Có thể đọc CDC” là một chức năng. “Áp dụng các thay đổi trong 10 phút, không bỏ sót xóa và không quay về phiên bản cũ khi phát lại” là các điều kiện sử dụng chức năng đó.

“Có thể chạy Spark” là một khả năng triển khai. Nó không tự cho biết công việc có hoàn thành trong hạn, đầu ra có đúng hay đội ngũ có vận hành được không.

Mức phục vụ gồm độ trễ, throughput, mức đồng thời, khả năng phục hồi, giới hạn tài nguyên, tính đúng, quyền và sự thuận tiện trong vận hành. Các điều kiện này thường quyết định phương án phù hợp hơn việc kiểm tra có hay không một nút chức năng.

## 5. Phân biệt năng lực công cụ với bảo đảm của cả pipeline

### 5.1. Retry cần kết hợp với cách ghi an toàn

Một bộ điều phối có thể thử lại tác vụ sau lỗi. Nếu tác vụ đã append một nửa dữ liệu rồi bị dừng, retry toàn bộ có thể nhân đôi phần đã ghi.

Để có tính lặp an toàn trong phạm vi cần thiết, có thể cần khóa ổn định, vùng staging, merge theo phiên bản, thay thế phạm vi hoặc giao dịch phù hợp. Bộ điều phối và engine ghi phải phối hợp với checkpoint và logic dữ liệu.

Vì vậy, mục “retry” trong ma trận sản phẩm nên được nối với một ca thử: dừng sau khi ghi một phần rồi chạy lại, so sánh tập khóa và giá trị đầu ra.

### 5.2. Xử lý luồng không tự tạo độ tươi

Một engine chạy liên tục vẫn có thể bị backlog, chờ nguồn, thiếu tài nguyên hoặc chỉ xuất bản theo chu kỳ dài. Độ tươi phải đo ở đầu ra người dùng đọc và xét cả dữ liệu không đến.

Ngược lại, một pipeline theo lô ngắn có thể đáp ứng tốt một giới hạn độ trễ đủ rộng. Không chọn kiểu xử lý chỉ vì từ “thời gian thực” xuất hiện trong đề xuất.

### 5.3. Lineage kỹ thuật không tự giải thích ngữ nghĩa

Một công cụ có thể vẽ bảng A phụ thuộc bảng B. Người điều tra còn có thể cần biết mã nguồn, phạm vi dữ liệu, phiên bản chỉ tiêu, kỳ bị ảnh hưởng và ai chịu trách nhiệm.

Cần xác định mức truy vết thật sự cần: theo bảng, cột, lần chạy, sự kiện hay sản phẩm dữ liệu. Không yêu cầu độ chi tiết cao nhất ở mọi nơi nếu chi phí vượt lợi ích, nhưng cũng không coi một đồ thị tên bảng là đủ cho mọi tình huống kiểm toán.

### 5.4. Mã hóa không thay thế phân quyền

Mã hóa khi lưu và khi truyền bảo vệ những ranh giới nhất định theo cơ chế khóa tương ứng. Một tài khoản được quyền đọc quá rộng vẫn có thể truy vấn dữ liệu qua đường hợp lệ.

Năng lực bảo vệ dữ liệu phải xét danh tính, quyền hiệu lực, giới hạn hàng/cột, quyền xuất, bí mật, bản sao và nhật ký. Đánh dấu “có mã hóa” chưa hoàn tất khảo sát quyền riêng tư và truy cập.

## 6. Xác định điều kiện bắt buộc trước khi cho điểm

Các điều kiện bắt buộc có thể liên quan:

- Nguồn và dữ liệu tối thiểu tồn tại, được phép sử dụng cho mục đích đề xuất.
- Hỗ trợ kiểu dữ liệu, cơ chế cập nhật hoặc giao thức bảng cần thiết.
- Có thể thực thi giới hạn truy cập và vị trí dữ liệu đã xác định.
- Phục hồi đáp ứng mục tiêu cần thiết và có bằng chứng kiểm tra phù hợp.
- Có người và năng lực vận hành trong phạm vi hỗ trợ đã cam kết.
- Chi phí và giới hạn triển khai nằm trong phạm vi được chấp nhận.

Nếu một phương án không đáp ứng một điều kiện bắt buộc, không dùng các ưu điểm khác để bù điểm. Có thể loại khỏi phạm vi hiện tại, yêu cầu điều chỉnh hoặc đưa vào thử nghiệm để giải quyết điểm chưa biết.

### 6.1. Phân biệt không đạt với chưa kiểm chứng

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| Đạt | Có bằng chứng đáp ứng trong phạm vi đã nêu | Dùng bằng chứng đó, ghi giới hạn và phiên bản |
| Không đạt | Đã xác định không đáp ứng một điều kiện | Đổi phạm vi/thiết kế hoặc loại phương án ở điều kiện đó |
| Chưa kiểm chứng | Có khả năng nhưng chưa đủ bằng chứng | Thử nghiệm hoặc khảo sát có câu hỏi cụ thể |
| Không áp dụng | Điều kiện không thuộc phạm vi phương án | Ghi lý do; không dùng để che chức năng còn thiếu |

Một lời giới thiệu sản phẩm có thể giúp nhận diện ứng viên, nhưng khác với thử nghiệm trên cấu hình, dữ liệu và cách tích hợp thực tế. Một lỗi thử nghiệm cũng cần được phân tích: lỗi cấu hình có thể sửa được khác với giới hạn bản chất của phương án.

## 7. Xây ma trận năng lực và khoảng trống

Ma trận nên ghi được thành phần thực thi, mức đáp ứng và phần còn cần làm. Ví dụ khái niệm:

| Năng lực | Phương án dùng hệ thống SQL hiện có | Phương án lakehouse với compute riêng | Điều phải kiểm chứng |
|---|---|---|---|
| Nạp dữ liệu nguồn | Bộ tiếp nhận và vùng staging | Bộ tiếp nhận và vùng thô | Snapshot, tăng dần, xóa, checkpoint |
| Biến đổi chuẩn hóa | SQL, có thể tổ chức bằng dbt nếu tương thích | SQL/Spark trên engine hỗ trợ | Ngữ nghĩa, hiệu năng, cách ghi và chạy lại |
| Báo cáo tương tác | Engine và tài nguyên hiện có | Engine truy vấn trên bảng lakehouse | Tải đại diện, đồng thời, cache và độ trễ |
| Giao dịch bảng | Theo khả năng của hệ thống SQL | Theo giao thức bảng, catalog và engine | Commit, xung đột, đọc nhất quán, tương thích |
| Chất lượng | Kiểm tra SQL và điều kiện công bố | Kiểm tra trên các lớp và điều kiện công bố | Quy tắc nghiệp vụ, đối soát và cách ly |
| Điều phối | Lịch/phụ thuộc bên trong hoặc bên ngoài | Thường cần phối hợp nhiều thành phần | Phạm vi ngày, retry, backfill, bàn giao |
| Quản trị truy cập | Chính sách của hệ thống và lớp phục vụ | Chính sách catalog, engine và storage | Có đường truy cập nào bỏ qua chính sách không? |
| Vận hành | Dùng kinh nghiệm hiện có, bổ sung quan sát | Thêm phối hợp lưu trữ, metadata và engine | Trách nhiệm, phục hồi, chi phí và giới hạn hỗ trợ |

Bảng không kết luận một phương án luôn tốt hơn. Nó giúp đặt câu hỏi đúng và tránh so một hệ thống hoàn chỉnh với riêng một engine xử lý.

### 7.1. Không so các thành phần ở cấp độ khác nhau

dbt và Spark không phải hai phương án thay thế tương đương cho mọi năng lực. dbt tổ chức biến đổi trên engine được hỗ trợ; Spark là một engine xử lý. Trong một thiết kế, chúng có thể phối hợp nếu hệ sinh thái và cấu hình đáp ứng.

Tương tự, object storage và warehouse không phải cùng một loại thành phần. Object storage giữ đối tượng; một warehouse thường bao gồm thêm khả năng bảng, truy vấn, quyền và quản lý. Nếu chọn lớp lưu trữ riêng, phải tính các năng lực bổ sung cần thiết.

Để so sánh công bằng, hãy so **tổ hợp đáp ứng cùng tập yêu cầu**, bao gồm công việc tích hợp và vận hành.

### 7.2. Nhận diện chồng lấn có chủ đích và chồng lấn gây rối

Một engine có lịch chạy, dbt có phụ thuộc mô hình, bộ điều phối cũng có đồ thị phụ thuộc. Không nhất thiết phải xóa mọi chồng lấn, nhưng cần chốt ai có thẩm quyền ở từng cấp.

Ví dụ, dbt quản lý phụ thuộc bên trong nhóm mô hình, còn bộ điều phối quản lý nguồn đầu vào, chạy nhóm mô hình, đối soát và công bố. Nếu cả hai đều tự retry và tự lên lịch cùng một phạm vi mà không phối hợp, có thể xuất hiện chạy chồng hoặc trạng thái khó giải thích.

## 8. Tình huống: lựa chọn tổ hợp công cụ cho báo cáo giao hàng

Tất cả số liệu và điều kiện trong phần này là giả định học tập. Chúng không phải chuẩn chung hay kết quả benchmark của sản phẩm cụ thể.

### 8.1. Yêu cầu đầu ra

Một doanh nghiệp cần báo cáo giao hàng ngày trước:

- Nguồn A là cơ sở dữ liệu đơn hàng, có đường trích xuất tăng dần được hỗ trợ.
- Nguồn B là bộ tệp của đối tác, có manifest công bố trước 06:30.
- Tổng đầu vào đã đo khoảng 40 GB/ngày; giữ lịch sử cần thiết trong hai năm theo phạm vi đã xác định.
- Báo cáo phải có phiên bản đã kiểm tra trước 07:30, múi giờ Asia/Ho_Chi_Minh.
- Đầu ra cần đủ tập khóa từ manifest và nguồn đối soát; không được nhân bản đơn khi nối nhiều lần cập nhật giao hàng.
- Khoảng 20 người có thể dùng báo cáo đồng thời trong giờ làm việc. Mục tiêu p95 cho bộ truy vấn đại diện là không quá 6 giây, với tỷ lệ lỗi được đo riêng.
- Người dùng chỉ đọc khu vực được giao; dữ liệu liên hệ không xuất hiện trong bảng báo cáo.
- Có thể backfill 30 ngày mà không công bố dữ liệu đang ghi dở và không làm vi phạm mức phục vụ báo cáo đã thống nhất.
- Đội ngũ có ba kỹ sư, đã vận hành hệ thống SQL hiện tại, chưa có người trực riêng cho một cụm xử lý mới.

Dữ liệu đầu vào 40 GB/ngày chưa đủ kết luận cần Spark hay một hệ thống phân tán. Còn phải biết hình dạng truy vấn, mức nén, số lần quét, phép nối, tài nguyên và thời hạn thực tế.

### 8.2. Các phương án ban đầu

**Phương án A:** mở rộng hệ thống SQL đang có, bổ sung tiếp nhận theo phạm vi, mô hình biến đổi có phiên bản, kiểm tra, điều phối và tài nguyên phục vụ phù hợp.

**Phương án B:** dùng lớp lưu trữ dùng chung cho raw và các bảng lakehouse, bổ sung engine xử lý như Spark khi phù hợp, engine phục vụ truy vấn, catalog và điều phối.

**Phương án C:** dùng một nền tảng tích hợp được quản lý, với các khả năng tiếp nhận, lưu bảng, biến đổi và phục vụ có sẵn trong phạm vi cần kiểm chứng.

Các phương án chưa phải quyết định mua hoặc triển khai. Mỗi phương án cần mô tả cấu hình, thành phần và trách nhiệm cụ thể mới có thể so sánh.

### 8.3. Kiểm tra điều kiện bắt buộc

| Yêu cầu | A | B | C |
|---|---|---|---|
| Dùng được dữ liệu nguồn trong phạm vi được phép | Cần xác nhận từng đường tiếp nhận | Cần xác nhận từng đường tiếp nhận | Cần xác nhận connector, vị trí và phạm vi |
| Giới hạn theo khu vực và loại trường liên hệ | Cần kiểm tra quyền hiệu lực | Cần kiểm tra catalog/engine/storage | Cần kiểm tra quyền và khả năng xuất |
| Công bố một phiên bản đã kiểm tra | Cần thiết kế và thử | Cần thiết kế và thử | Cần xác nhận cơ chế và thử |
| Có khả năng vận hành với đội ngũ hiện tại | Có nền tảng kinh nghiệm, cần tính phần bổ sung | Có khoảng trống kỹ năng cần kế hoạch | Giảm một số công việc hạ tầng, vẫn cần người vận hành dữ liệu |

Không gắn trạng thái “đạt” chỉ từ mô tả khái quát. Một nền tảng tích hợp có thể giảm một số nhiệm vụ nhưng không tự định nghĩa grain, đối soát khóa hay quyết định dữ liệu nào được công bố.

### 8.4. Bằng chứng ban đầu và hành động tiếp theo

Giả sử A đã chạy thử trên bảy ngày dữ liệu nhưng chỉ có năm truy vấn đồng thời. B chỉ được thử đọc một tập tệp, chưa có cập nhật và backfill. C mới có tài liệu chức năng và một buổi trình diễn.

Kết luận phù hợp là:

- A có bằng chứng nhiều hơn cho một phần đường xử lý, nhưng chưa chứng minh tải 20 người, lịch sử hai năm hoặc chạy đồng thời backfill.
- B đã chứng minh một khả năng đọc trong cấu hình nhỏ, chưa chứng minh toàn bộ sản phẩm dữ liệu.
- C có đủ thông tin để lập câu hỏi và cấu hình thử, chưa có bằng chứng nghiệm thu trong phạm vi doanh nghiệp.

Có thể chọn A làm phương án ưu tiên kiểm chứng tiếp vì tận dụng năng lực hiện có và có thử nghiệm gần yêu cầu hơn. Chưa nên tuyên bố A thắng về hiệu năng hoặc chi phí khi chưa đo đủ; cũng chưa cần triển khai toàn bộ B chỉ để hoàn thành một danh sách công nghệ.

## 9. Thiết kế thử nghiệm để giải quyết điểm chưa biết

### 9.1. Đặt giả thuyết và tiêu chí trước khi chạy

Ví dụ:

> Với cấu hình A đã ghi rõ, báo cáo đạt p95 không quá 6 giây trên bộ truy vấn đại diện ở mức đồng thời đã định, trong khi backfill 30 ngày chạy với giới hạn tài nguyên được cấu hình.

Cần mô tả tải thử: loại truy vấn, phân bố tham số, tốc độ gửi yêu cầu, thời gian thử, dữ liệu, phiên bản, cache và cách tính lỗi/timeout. “20 người dùng” không tự đồng nghĩa với 20 truy vấn chạy liên tục; phải chọn mô hình tải đại diện cho cách sử dụng cần hỗ trợ.

Nếu phép thử không đạt, phân tích nút thắt trước khi kết luận cần đổi toàn bộ nền tảng. Có thể vấn đề nằm ở grain sai, join nhân dòng, thiếu thống kê, tổ chức tệp hoặc giới hạn tài nguyên.

### 9.2. Bộ dữ liệu thử phải chứa trường hợp khó

| Nhóm ca | Điều cần chứng minh |
|---|---|
| Gửi lại và phiên bản cũ đến sau | Không nhân đơn, không quay trạng thái về quá khứ |
| Dữ liệu đối tác thiếu tệp | Phát hiện thiếu theo manifest, không công bố nhầm là đủ |
| Nhiều cập nhật giao hàng cho một đơn | Tỷ lệ giao thành công dùng đúng grain và trạng thái |
| Thay đổi schema | Phát hiện trường hoặc kiểu không tương thích và có phản ứng |
| Dừng giữa ghi và checkpoint | Khởi động lại không mất hoặc nhân dữ liệu theo hợp đồng |
| Backfill 30 ngày | Cập nhật đúng phạm vi, kiểm tra và công bố an toàn |
| Đổi quyền hoặc khu vực | Danh tính kiểm thử mất quyền cũ và không đọc đường khác ngoài phạm vi |
| Dữ liệu lớn hoặc lệch khóa | Hiệu năng và tài nguyên được đo trên hình dạng đại diện |

Dùng dữ liệu tổng hợp hoặc dữ liệu được phép cho mục đích thử. Các ca sửa/xóa hoặc kiểm thử quyền phải có phạm vi xác định để không ảnh hưởng dữ liệu phục vụ thật ngoài kế hoạch.

### 9.3. So tính đúng trước khi so tốc độ

Mọi phương án phải áp dụng cùng grain, quy tắc thời gian, trạng thái và đầu ra. Một phương án chạy nhanh vì đã bỏ qua đối soát hoặc chỉ tính trên một phần dữ liệu không tương đương với phương án đáp ứng đủ hợp đồng.

Nên có bộ dữ liệu nhỏ tính được bằng tay và một cách đối chiếu đáng tin cậy trên phạm vi lớn hơn. Đếm dòng, đối chiếu tập khóa, so giá trị và phân tích chênh lệch theo nguồn/kỳ giúp tìm lỗi tốt hơn một tổng duy nhất.

### 9.4. Ghi rõ giới hạn benchmark

Phân biệt:

- Khởi động lạnh với cache ấm.
- Thời gian chờ cấp phát với thời gian thực thi.
- Tải đơn lẻ với tải đồng thời.
- Đọc dữ liệu tĩnh với vừa đọc vừa cập nhật.
- Bảng hiện tại với lịch sử và snapshot được yêu cầu.
- Truy vấn thành công với toàn bộ yêu cầu gồm lỗi và timeout.

Không cộng cơ học p95 của từng bước để suy ra p95 chính xác của toàn chuỗi. Đo đầu cuối, đồng thời dùng số đo thành phần để chẩn đoán.

## 10. So sánh chi phí và độ phức tạp của cả tổ hợp

### 10.1. Chi phí không chỉ là hóa đơn engine

Cần tính những khoản áp dụng:

- Compute cho tiếp nhận, biến đổi, kiểm tra, phục vụ và backfill.
- Storage cho dữ liệu, lịch sử, bản sao, cache hoặc kết quả trung gian có tính phí.
- I/O, yêu cầu lưu trữ và truyền dữ liệu nếu mô hình phí có các khoản đó.
- License, dịch vụ nền và công cụ hỗ trợ.
- Công việc tích hợp, nâng cấp, trực, khôi phục và đào tạo.
- Chuyển đổi, chạy song song, đối soát và kết thúc hệ thống cũ.

Một số khoản có thể đã nằm trong đơn giá gộp. Cần đọc đúng cấu trúc tính phí để không cộng hai lần. Công sức đội ngũ nên ghi đơn vị như ngày công; không tự quy đổi thành chi phí tiền nếu chưa có căn cứ.

### 10.2. Ghi chi phí thường xuyên và một lần riêng

Một lựa chọn có thể nhanh triển khai nhưng tốn công bảo trì về sau. Một lựa chọn khác cần đầu tư ban đầu lớn nhưng giảm một số tác vụ vận hành. So sánh cần cùng khoảng thời gian và phạm vi phục vụ.

Không chỉ tính đường chạy thuận lợi. Backfill, thử nghiệm, giữ môi trường, dữ liệu lỗi và khôi phục cũng có thể tiêu thụ tài nguyên đáng kể.

### 10.3. Tính cả ranh giới vận hành mới

Mỗi thành phần bổ sung có thể tạo:

- Một danh tính và tập quyền cần quản lý.
- Một cấu hình, phiên bản và cơ chế nâng cấp.
- Một nơi phát sinh log hoặc bản sao dữ liệu.
- Một mối nối cần quan sát khi có lỗi.
- Một trách nhiệm hỗ trợ và kịch bản phục hồi.

Một thành phần mới vẫn có thể đáng thêm nếu giải quyết được yêu cầu quan trọng. Cần thể hiện rõ lợi ích đó thay vì coi tích hợp và vận hành là việc miễn phí.

## 11. Dùng điểm số khi các phương án đã đủ điều kiện

Sau khi xử lý điều kiện bắt buộc, có thể dùng thang điểm để tổ chức thảo luận. Ví dụ:

| Tiêu chí | Trọng số minh họa | Bằng chứng cần xem |
|---|---:|---|
| Mức đáp ứng đầu ra và hiệu năng | 30% | Thử nghiệm tính đúng, hạn công bố, tải đại diện |
| Khả năng vận hành và phục hồi | 25% | Diễn tập lỗi, trách nhiệm, runbook, kỹ năng |
| Chi phí toàn bộ phạm vi | 20% | Ước lượng có đơn vị và số đo tiêu thụ |
| Tích hợp và quản trị | 15% | Quyền, lineage, nguồn, khả năng triển khai |
| Khả năng thay đổi phù hợp | 10% | Phiên bản, giao diện, dữ liệu, phương án chuyển đổi |

Các trọng số chỉ minh họa. Mỗi mức điểm phải có mô tả, bằng chứng và mức tin cậy. Không dùng trọng số để làm phương án yêu thích thắng từ trước.

Điểm tổng hỗ trợ nhìn rõ đánh đổi. Nếu hai phương án rất gần nhau và các ước lượng còn bất định, một thử nghiệm ngắn hoặc sự đơn giản vận hành có thể đáng cân nhắc hơn chênh lệch vài phần trăm điểm.

Đừng cho điểm 0 đối với một điều kiện bắt buộc chưa đạt rồi để các mục khác bù lại. Hãy giữ cột trạng thái điều kiện bắt buộc ngoài tổng điểm.

## 12. Ghi quyết định và điều kiện xem lại

Một bản ghi quyết định kiến trúc có thể gồm:

```text
Bối cảnh và đầu ra cần hỗ trợ
Các yêu cầu bắt buộc và mức phục vụ
Phương án đã xem xét cùng cấu hình/phạm vi
Bằng chứng, phiên bản và giới hạn thử nghiệm
Quyết định cùng lý do chính
Đánh đổi và công việc còn phải làm
Chủ sở hữu triển khai, dữ liệu và vận hành
Kế hoạch kiểm tra, chuyển đổi và phục hồi
Điều kiện cần xem lại quyết định
```

Điều kiện xem lại có thể là tải đồng thời vượt phạm vi đã thử, thời gian pipeline không còn đáp ứng hạn, nguồn mới có kiểu dữ liệu khác, hoặc công sức vận hành vượt mức chấp nhận. Không cần đổi công cụ sau mỗi thay đổi nhỏ; cần biết bằng chứng hiện tại còn bao phủ yêu cầu hay không.

### 12.1. Giảm phụ thuộc cần có mục tiêu thực tế

Có thể giảm rủi ro chuyển đổi bằng quản lý code, hợp đồng, dữ liệu và metadata rõ ràng, dùng giao diện phù hợp và duy trì cách xuất dữ liệu cần thiết.

Không có kiến trúc hoàn toàn không phụ thuộc. Dùng định dạng mở vẫn cần hiểu giao thức bảng, catalog, cách xử lý timestamp, tính năng engine và quyền. Viết mọi thứ thành một lớp trừu tượng tùy chỉnh cũng có thể tạo thêm chi phí và một loại phụ thuộc nội bộ mới.

Mục tiêu là biết phần nào khó chuyển, vì sao vẫn chấp nhận và sẽ làm gì nếu điều kiện thay đổi.

### 12.2. Đánh giá lại sau khi vận hành

Sau triển khai, so số đo thực với giả định: độ tươi, đầy đủ, hạn công bố, tỷ lệ lỗi, chi phí, thời gian phục hồi và mức sử dụng đầu ra. Nếu người dùng vẫn phải tự đối soát ngoài hệ thống, cần xem khoảng trống ngữ nghĩa hoặc chất lượng thay vì chỉ tối ưu tốc độ.

Quy trình DataOps giúp giữ mô hình, cấu hình, kiểm tra và tài liệu theo phiên bản. Quyết định công cụ là điểm bắt đầu của việc vận hành, không phải bằng chứng cuối cùng rằng sản phẩm dữ liệu đã tốt.

## 13. Những sai lầm thường gặp

### Chọn sản phẩm rồi viết yêu cầu để vừa sản phẩm

Dấu hiệu là mọi vấn đề đều được chuyển thành tính năng sản phẩm đang có, trong khi những yêu cầu khó bị bỏ qua. Giữ phiếu yêu cầu và tiêu chí nghiệm thu trước thử nghiệm giúp hạn chế thiên lệch này.

### Chọn theo số lượng tính năng

Một danh sách dài tính năng không có giá trị tương đương với một năng lực bắt buộc được thực thi đúng. Đánh giá theo tình huống, không theo số ô được đánh dấu.

### So mã nguồn mở với dịch vụ được quản lý mà bỏ công vận hành

Một phương án ít phí license vẫn cần tài nguyên, nâng cấp, bảo mật và người xử lý sự cố. Dịch vụ được quản lý có thể giảm một phần việc đó, nhưng không thay trách nhiệm về định nghĩa và chất lượng dữ liệu.

### Đưa cả hai công cụ vào chỉ để tránh quyết định

Dùng hai công cụ có thể hợp lý nếu chúng có vai trò khác nhau. Nếu cả hai cùng ghi cùng bảng, cùng lên lịch và cùng làm một việc mà không có ranh giới, thiết kế có thể tăng lỗi và chi phí.

### Kết luận từ demo đẹp

Demo thường cho thấy đường chạy thuận lợi. Cần thử dữ liệu trùng, muộn, xóa, schema thay đổi, tải đồng thời và khởi động lại theo đúng rủi ro của sản phẩm dữ liệu.

### Đòi kiến trúc cho mọi nhu cầu tương lai

Có thể giữ khả năng mở rộng và chuyển đổi, nhưng không nên triển khai trước mọi thành phần chưa có người dùng hoặc yêu cầu. Xây phạm vi tối thiểu đáp ứng hiện tại, ghi giới hạn và điều kiện mở rộng.

## 14. Bài tập tự kiểm tra

### Bài 1: Chuyển từ sản phẩm sang năng lực

Một đề xuất viết: “Dùng Spark, dbt, một catalog và một bộ điều phối để xây nền tảng dữ liệu”.

Hãy nêu ít nhất sáu năng lực cần làm rõ trước khi quyết định tổ hợp này. Với hai năng lực, viết một tiêu chí nghiệm thu có thể đo mà không phụ thuộc tên sản phẩm.

### Bài 2: Nhận diện bảo đảm bị thiếu

Bộ điều phối có retry ba lần. Tác vụ nạp đã ghi một phần dữ liệu bằng append rồi báo lỗi. Người thiết kế kết luận pipeline có thể tự phục hồi an toàn vì đã bật retry.

Kết luận có đủ cơ sở không? Cần xem những thành phần, khóa và ranh giới nào? Hãy đề xuất một ca thử để kiểm chứng kết quả đầu cuối.

### Bài 3: So sánh công bằng

Phương án X gồm một warehouse có khả năng bảng, truy vấn và phân quyền. Phương án Y trong bảng so sánh chỉ ghi “object storage rẻ và Spark nhanh”.

Những năng lực hoặc chi phí nào còn thiếu ở Y trước khi so với X? Vì sao không thể kết luận từ hai mô tả đó rằng Y rẻ hơn hoặc tốt hơn?

### Bài 4: Đọc đúng bằng chứng

Một cấu hình đạt p95 bằng 4 giây khi có năm truy vấn đồng thời trên bảy ngày dữ liệu. Yêu cầu vận hành là 20 người dùng trong giờ làm việc, dữ liệu lịch sử hai năm và backfill có thể chạy cùng lúc.

Kết quả thử đã chứng minh điều gì? Những câu hỏi nào còn cần kiểm chứng? Có nên tuyên bố đã đạt yêu cầu chỉ vì 4 nhỏ hơn 6 giây không?

### Bài 5: Không bù điều kiện bắt buộc bằng điểm

Một phương án có điểm tổng cao nhất nhưng chưa thể thực thi giới hạn theo khu vực trên đường đọc tệp trực tiếp. Giới hạn đó là điều kiện bắt buộc của phạm vi sử dụng.

Nên ghi trạng thái và bước tiếp theo thế nào? Khi nào mới được đưa phương án vào tập đủ điều kiện để quyết định triển khai?

## 15. Gợi ý tự đối chiếu

**Bài 1:** Có thể làm rõ tiếp nhận, lưu trữ/giao dịch bảng, biến đổi, mô hình/ngữ nghĩa, điều phối, chất lượng, phục vụ, quyền, lineage và phục hồi. Tiêu chí nên gắn phạm vi và cách đo, chẳng hạn chạy lại cùng đầu vào không làm đổi tập khóa/giá trị đầu ra; hoặc báo cáo đủ tập khóa kỳ vọng, qua đối soát và truy cập được trước hạn đã thống nhất. Sau đó mới xác định thành phần nào hiện thực từng bảo đảm.

**Bài 2:** Chưa đủ. Retry có thể nhân đôi phần đã append. Cần xem khóa sự kiện/phiên bản, cách ghi đích, trạng thái đã commit, checkpoint và các lần chạy chồng. Ca thử là cố ý dừng sau một phần ghi, chạy lại từ trạng thái phục hồi, rồi so tập khóa, số lượng và giá trị với đầu ra chuẩn. Không chỉ kiểm tra trạng thái cuối cùng của job là thành công.

**Bài 3:** Cần làm rõ quản lý bảng/metadata, catalog, giao dịch và ghi đồng thời, engine phục vụ truy vấn, phân quyền qua mọi đường, điều phối, chất lượng, quan sát, phục hồi, lưu lịch sử và vận hành. Cần cùng dữ liệu, cùng hợp đồng đầu ra và cùng phạm vi tính chi phí. Giá một lớp lưu trữ hoặc tốc độ một tác vụ riêng không đại diện cho cả tổ hợp.

**Bài 4:** Đã có bằng chứng cho cấu hình, bộ truy vấn, dữ liệu và mức đồng thời đã thử. Chưa chứng minh lịch sử hai năm, hình dạng tải của 20 người, ảnh hưởng backfill, cache lạnh, tỷ lệ lỗi và các điều kiện công bố. Cần thiết kế tải đại diện, không tự coi 20 người đồng nghĩa 20 truy vấn liên tục. So 4 với 6 giây chỉ có ý nghĩa trong cùng phạm vi đo.

**Bài 5:** Ghi chưa đạt hoặc chưa giải quyết điều kiện bắt buộc, tùy bằng chứng đã có. Cần thay đổi quyền trực tiếp, ranh giới lưu trữ hoặc thiết kế đường truy cập, rồi kiểm thử bằng các danh tính tương ứng. Chỉ khi có bằng chứng thực thi giới hạn theo phạm vi yêu cầu, hoặc phạm vi được bên có trách nhiệm thay đổi rõ ràng, mới có thể coi phương án đủ điều kiện. Điểm tổng không tạo ra quyền bỏ qua ràng buộc.

## 16. Ghi nhớ

Lựa chọn công cụ theo năng lực bắt đầu từ đầu ra, hợp đồng dữ liệu và mức phục vụ. Tiếp theo là phân công trách nhiệm, xử lý điều kiện bắt buộc, kiểm chứng tổ hợp và ghi đánh đổi bằng bằng chứng.

Warehouse, lakehouse, dbt, Spark và các công cụ DataOps có giá trị khi chúng phối hợp để tạo đầu ra đúng, đủ mới, truy cập đúng quyền và phục hồi được. Một danh sách sản phẩm chỉ trở thành kiến trúc khi những ranh giới, trách nhiệm và bảo đảm đầu cuối đó đã được làm rõ.