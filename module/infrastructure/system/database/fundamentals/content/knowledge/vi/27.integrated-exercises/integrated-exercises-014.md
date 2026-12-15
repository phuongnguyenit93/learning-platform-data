# Tự đánh giá kiến thức nền và xác định hướng học chuyên sâu tiếp theo

> **Chương:** Thực hành tổng hợp  
> **Mô-đun:** DATABASE_FUNDAMENTALS

Hoàn thành một mô-đun cơ sở dữ liệu không có nghĩa là mọi chủ đề đã thành thạo như nhau. Bạn có thể viết truy vấn JOIN khá tốt nhưng chưa hiểu transaction isolation; biết tạo index nhưng chưa đọc được execution plan; thiết kế được bảng nhưng chưa biết kiểm thử backup bằng restore. Bước tiếp theo nên dựa trên những gì bạn có thể giải thích, thực hiện và kiểm chứng, thay vì chỉ dựa vào cảm giác đã học qua.

Bài học này giúp bạn tự đánh giá nền tảng về hệ quản trị cơ sở dữ liệu, mô hình dữ liệu, thiết kế quan hệ, kiểu dữ liệu, SQL, ràng buộc toàn vẹn, transaction, truy cập đồng thời, chỉ mục, bảo mật, kết nối, vòng đời dữ liệu và lựa chọn giải pháp. Bạn sẽ lập bản đồ năng lực, làm một bài chẩn đoán tích hợp, xác định khoảng trống quan trọng và chọn một hướng học chuyên sâu phù hợp với mục tiêu tiếp theo.

**Tự đánh giá tốt phải dựa trên bằng chứng.** Có thể nhắc lại định nghĩa chưa đồng nghĩa với khả năng xử lý tình huống thực tế. Với mỗi chủ đề, hãy ghi một ví dụ, truy vấn, sơ đồ, bài kiểm thử hoặc quyết định kỹ thuật mà bạn tự thực hiện được. Nếu chưa có bằng chứng, hãy xem đó là một mục tiêu học tập cụ thể.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Đánh giá mức độ hiểu và khả năng thực hành các năng lực cốt lõi của Database Fundamentals.
2. Phân biệt kiến thức nhận biết, khả năng thực hiện có hướng dẫn và năng lực làm việc độc lập.
3. Thu thập bằng chứng để xác nhận điểm mạnh và điểm còn thiếu.
4. Giải một bài tập tích hợp có thiết kế dữ liệu, SQL, transaction, concurrency và vận hành.
5. Xếp hạng khoảng trống theo mức ảnh hưởng, tần suất sử dụng và mục tiêu nghề nghiệp.
6. Chọn hướng học chuyên sâu như thiết kế dữ liệu, SQL/performance, transaction, vận hành, NoSQL hoặc analytics.
7. Lập kế hoạch học tiếp có đầu ra, thời hạn và tiêu chí hoàn thành rõ ràng.
8. Tạo một hồ sơ năng lực có thể dùng để theo dõi tiến bộ và trình bày dự án.

## 1. Tự đánh giá để làm gì?

### 1.1. Phân biệt đã học với đã làm được

Một chủ đề có thể được hiểu ở nhiều mức:

- Bạn nhận ra thuật ngữ khi đọc tài liệu.
- Bạn có thể giải thích khái niệm bằng lời của mình.
- Bạn làm được bài tập theo ví dụ hoặc hướng dẫn.
- Bạn tự giải quyết một tình huống mới và kiểm tra kết quả.
- Bạn có thể phân tích trade-off, tìm nguyên nhân lỗi và giải thích quyết định.

Ví dụ, biết rằng index giúp tăng tốc truy vấn mới là mức nhận biết. Tự chọn cột và thứ tự cột trong index dựa trên workload, dùng EXPLAIN để so sánh, rồi đo tác động tới thao tác ghi là bằng chứng thực hành mạnh hơn.

### 1.2. Tự đánh giá không phải kỳ thi ghi nhớ

Mục đích là tìm câu trả lời cho ba câu hỏi:

1. Tôi có thể tự làm những việc nào mà không cần hướng dẫn từng bước?
2. Những lỗ hổng nào có thể gây lỗi dữ liệu, rủi ro bảo mật hoặc sự cố vận hành?
3. Tôi cần học sâu chủ đề nào để tiến tới mục tiêu tiếp theo?

Không cần đạt điểm tối đa ở mọi chủ đề. Người phát triển ứng dụng, quản trị cơ sở dữ liệu, kỹ sư dữ liệu và kiến trúc sư giải pháp có trọng tâm năng lực khác nhau. Nền tảng chung cần đủ chắc; phần chuyên sâu nên theo công việc bạn muốn đảm nhận.

### 1.3. Dùng bằng chứng thay cho cảm giác

Một bằng chứng có thể là:

- Sơ đồ ERD và giải thích cardinality.
- DDL có khóa, kiểu dữ liệu và constraint phù hợp.
- Bộ truy vấn có kết quả được kiểm tra.
- Transaction xử lý thành công và rollback đúng khi lỗi.
- Kiểm thử hai request cạnh tranh trên cùng dữ liệu.
- Execution plan trước và sau khi thêm index.
- Backup được restore sang môi trường độc lập.
- Ma trận quyền và kết quả kiểm thử truy cập.
- Tài liệu lựa chọn DBMS có tiêu chí và trade-off.
- Báo cáo migration có đối soát số hàng và dữ liệu.

Chỉ ghi một kỹ năng là “đã biết” khi bạn có thể chỉ ra bằng chứng hoặc giải thích giới hạn của nó.

## 2. Thang mức độ năng lực

Dùng cùng một thang cho tất cả chủ đề để kết quả dễ so sánh.

| Mức | Tên | Mô tả | Bằng chứng điển hình |
|---:|---|---|---|
| **0** | Chưa nắm | Chưa giải thích được hoặc thường nhầm khái niệm | Chưa có bằng chứng |
| **1** | Nhận biết | Giải thích được ý chính, làm theo ví dụ có hướng dẫn | Ghi chú, bài tập có lời giải mẫu |
| **2** | Thực hiện độc lập | Tự hoàn thành tác vụ phổ biến, kiểm tra kết quả và xử lý lỗi thường gặp | Script, truy vấn, sơ đồ hoặc test tự viết |
| **3** | Phân tích và tối ưu | Xử lý tình huống mới, giải thích trade-off, chẩn đoán và đề xuất cải tiến | Dự án có kiểm thử, số đo, quyết định được ghi lại |

### 2.1. Cách chấm điểm

Với mỗi năng lực:

1. Đọc mô tả kết quả mong đợi.
2. Tự làm một nhiệm vụ nhỏ mà không xem lời giải.
3. Ghi kết quả và bằng chứng.
4. Chọn mức cao nhất mà bạn có thể chứng minh.
5. Ghi mức tự tin riêng nếu bạn chưa chắc kết quả có thể lặp lại.

Nếu làm được một lần nhờ may mắn nhưng chưa giải thích được vì sao đúng, hãy ghi mức 1 hoặc 2 và đánh dấu cần xác minh. Nếu phải tra tài liệu tham khảo, điều đó không tự động làm giảm mức năng lực; kỹ sư thường xuyên tra tài liệu. Điều quan trọng là bạn biết mình cần tra gì, đánh giá được câu trả lời và kiểm chứng kết quả.

### 2.2. Phân biệt mức năng lực với mức tự tin

Mức năng lực dựa trên việc thực hiện. Mức tự tin phản ánh cảm nhận của bạn. Hai giá trị này có thể khác nhau:

- Năng lực 2, tự tin thấp: làm được nhưng chưa lặp lại đủ nhiều.
- Năng lực 1, tự tin cao: có thể đang đánh giá quá cao kiến thức ghi nhớ.
- Năng lực 3, tự tin vừa: xử lý được nhưng biết rõ giới hạn và rủi ro.

Khi năng lực và tự tin lệch nhau, hãy thiết kế thêm một bài kiểm tra độc lập.

## 3. Bản đồ năng lực Database Fundamentals

Bảng sau là danh sách năng lực nền tảng. Hãy chấm mức 0–3 và ghi bằng chứng cụ thể ở cột cuối. Không cần chấm tất cả trong một lần; bạn có thể chia thành nhiều buổi.

| Nhóm | Bạn cần chứng minh điều gì? | Bằng chứng nên có |
|---|---|---|
| **A. DBMS và kiến trúc** | Phân biệt database, DBMS, instance, schema, client/server; giải thích vai trò storage, query processor và transaction manager ở mức cơ bản | Sơ đồ kiến trúc và giải thích luồng một truy vấn |
| **B. Mô hình dữ liệu** | Phân biệt quan hệ, document, key-value, graph; chọn mô hình theo access pattern | Bảng so sánh và quyết định có lý do |
| **C. Thiết kế quan hệ** | Xác định entity, attribute, relationship, cardinality, PK, FK và candidate key | ERD và DDL |
| **D. Chuẩn hóa** | Nhận diện lặp dữ liệu, phụ thuộc hàm và anomaly; giải thích khi nào cần denormalization | Phân rã bảng và ví dụ anomaly |
| **E. Kiểu dữ liệu và NULL** | Chọn kiểu phù hợp, hiểu precision, timezone, NULL và ba giá trị logic | DDL và truy vấn xử lý NULL |
| **F. Ràng buộc toàn vẹn** | Dùng NOT NULL, CHECK, UNIQUE, PK, FK; phân biệt điều kiện một hàng với quy tắc nhiều hàng | Schema và test dữ liệu sai |
| **G. SQL cơ bản** | Viết SELECT, JOIN, GROUP BY, HAVING, subquery, INSERT, UPDATE và DELETE có phạm vi rõ | Bộ truy vấn có kết quả mong đợi |
| **H. SQL nâng cao** | Dùng CTE, window function, biểu thức và truy vấn phân tích phù hợp | Báo cáo hoặc truy vấn có test |
| **I. Transaction** | Giải thích ACID, commit, rollback và ranh giới transaction | Kịch bản nhiều bước và test rollback |
| **J. Truy cập đồng thời** | Nhận diện lost update, dirty/non-repeatable read, deadlock; chọn isolation/locking phù hợp | Test concurrency có kết quả tái lập |
| **K. Index và hiệu năng** | Chọn index theo filter/join/order, đọc EXPLAIN và cân nhắc chi phí ghi | So sánh query plan và số đo |
| **L. Bảo mật và kết nối** | Dùng role, least privilege, secret riêng, connection pool và xác nhận môi trường | Ma trận quyền, cấu hình và test truy cập |
| **M. Backup và vòng đời dữ liệu** | Phân biệt backup/replication, retention, archive và restore; hiểu RPO/RTO | Bằng chứng restore và runbook |
| **N. Vận hành và tích hợp** | Theo dõi log/metric, xử lý lỗi kết nối, migration và luồng ứng dụng | Runbook, log đã loại bỏ dữ liệu nhạy cảm |
| **O. Lựa chọn và di chuyển** | So sánh giải pháp theo workload, chi phí, portability và lock-in | Ma trận lựa chọn và kế hoạch chuyển đổi |
| **P. Kho dữ liệu và phân tích** | Phân biệt OLTP/OLAP, fact/dimension, ETL/ELT và cách tổ chức dữ liệu phân tích | Mô hình sao hoặc pipeline nhỏ |

### 3.1. Mẫu ghi kết quả cá nhân

Có thể sao chép bảng này vào ghi chú học tập:

| Nhóm | Mức 0–3 | Bằng chứng hiện có | Việc cần làm tiếp |
|---|---:|---|---|
| DBMS và kiến trúc |  |  |  |
| Mô hình dữ liệu |  |  |  |
| Thiết kế quan hệ và chuẩn hóa |  |  |  |
| Kiểu dữ liệu và toàn vẹn |  |  |  |
| SQL |  |  |  |
| Transaction và concurrency |  |  |  |
| Index và hiệu năng |  |  |  |
| Bảo mật và kết nối |  |  |  |
| Backup và vận hành |  |  |  |
| Lựa chọn, migration và analytics |  |  |  |

Không gộp các nhóm thành một điểm duy nhất quá sớm. Một điểm trung bình cao có thể che đi một lỗ hổng nghiêm trọng, chẳng hạn viết SQL tốt nhưng chưa biết bảo vệ dữ liệu hoặc khôi phục backup.

## 4. Bài chẩn đoán tích hợp

Hãy làm bài này trên một database học tập riêng với dữ liệu tổng hợp. Mục tiêu là quan sát cách bạn xử lý một yêu cầu từ đầu tới cuối.

### 4.1. Tình huống

Một nền tảng học tập cho phép học viên đăng ký khóa học. Mỗi khóa có sức chứa tối đa. Học viên có thể xem danh sách khóa, đăng ký, hủy đăng ký và xem lịch sử. Nhiều học viên có thể đăng ký cùng lúc; hệ thống không được vượt sức chứa.

Giả định:

- Mỗi học viên chỉ có một đăng ký đang hiệu lực cho một khóa.
- Một khóa có capacity là số nguyên dương.
- Hủy đăng ký giải phóng một chỗ đúng một lần.
- Một request có thể được gửi lại sau timeout.
- Bài tập chưa xử lý thanh toán, waitlist hoặc nhiều cơ sở đào tạo.

### 4.2. Nhiệm vụ A — Phân tích yêu cầu

Viết tối thiểu năm yêu cầu chức năng và bốn yêu cầu phi chức năng. Xác định tác nhân và use case.

Ví dụ yêu cầu chức năng:

- Học viên đăng ký khóa còn chỗ.
- Học viên xem đăng ký của chính mình.
- Học viên hủy đăng ký đang hiệu lực.
- Hệ thống từ chối đăng ký trùng.
- Hệ thống không vượt capacity.

Ví dụ yêu cầu phi chức năng:

- Đăng ký phải an toàn khi nhiều request đến đồng thời.
- Truy vấn danh sách khóa có thời gian phản hồi phù hợp.
- Chỉ người có quyền mới được sửa sức chứa.
- Có thể khôi phục dữ liệu sau lỗi.

### 4.3. Nhiệm vụ B — Viết bất biến

Viết điều kiện cụ thể, ví dụ:

- Mỗi enrollment tham chiếu một student và một course tồn tại.
- Một student không có hai enrollment đang hiệu lực cho cùng course.
- Số enrollment đang hiệu lực không vượt capacity.
- Hủy lặp không giải phóng chỗ nhiều lần.
- Request retry không tạo enrollment trùng.

Phân loại mỗi bất biến: constraint, transaction, conditional update, application rule hay reconciliation.

### 4.4. Nhiệm vụ C — Thiết kế schema

Tạo ít nhất ba bảng:

- students: khóa chính và email duy nhất.
- courses: khóa chính, tên khóa và capacity.
- enrollments: khóa chính, khóa ngoại, trạng thái, thời điểm đăng ký và idempotency key.

Quyết định cách biểu diễn đăng ký đang hiệu lực. Có thể dùng UNIQUE có điều kiện nếu DBMS hỗ trợ partial index, hoặc thiết kế bảng/khóa phù hợp với DBMS đang học.

### 4.5. Nhiệm vụ D — Viết SQL

Tự viết truy vấn để:

1. Liệt kê khóa đang mở đăng ký.
2. Đếm số enrollment đang hiệu lực theo khóa.
3. Hiển thị khóa và học viên đã đăng ký.
4. Tìm khóa đã đạt capacity.
5. Tra cứu lịch sử đăng ký của một học viên.

Mỗi truy vấn cần ghi kết quả mong đợi trên bộ dữ liệu thử.

### 4.6. Nhiệm vụ E — Transaction và concurrency

Thiết kế thao tác đăng ký sao cho kiểm tra sức chứa và tạo enrollment là một đơn vị nguyên tử. Không dựa vào một SELECT đếm chỗ rồi INSERT riêng rẽ mà không có khóa hoặc cơ chế đồng bộ.

Một cách triển khai là khóa hàng khóa học trong transaction, đếm enrollment đang hiệu lực, rồi tạo enrollment nếu còn chỗ. Một cách khác là duy trì bộ đếm chỗ đã dùng và tăng bằng UPDATE có điều kiện trong transaction. Nếu dùng bộ đếm, cần bảo đảm nó được cập nhật đúng khi đăng ký, hủy và sửa dữ liệu.

Hãy thử hai request cùng đăng ký chỗ cuối cùng. Kết quả đúng là chỉ một request thành công.

### 4.7. Nhiệm vụ F — Index và hiệu năng

Chọn index cho ít nhất hai truy vấn thường dùng. Giải thích:

- Cột lọc và thứ tự cột.
- Index có hỗ trợ JOIN hoặc ORDER BY không.
- Chi phí tăng thêm khi INSERT/UPDATE/DELETE.
- Kết quả EXPLAIN trước và sau khi tạo index.

Không kết luận index hữu ích chỉ vì truy vấn có chạy nhanh hơn một lần trên dữ liệu rất nhỏ.

### 4.8. Nhiệm vụ G — Bảo mật và vận hành

- Tạo role chỉ có quyền cần thiết cho ứng dụng đăng ký.
- Tách quyền quản trị schema khỏi quyền runtime.
- Dùng connection string riêng cho sandbox.
- Tạo backup.
- Restore sang database khác.
- Kiểm tra số hàng và khóa ngoại sau restore.

### 4.9. Nhiệm vụ H — Tổng kết quyết định

Viết một trang ngắn giải thích:

- Bất biến quan trọng nhất là gì?
- Cơ chế nào bảo vệ bất biến đó?
- Rủi ro concurrency lớn nhất là gì?
- Truy vấn nào cần index và vì sao?
- Bằng chứng nào chứng minh backup dùng được?
- Phần nào bạn chưa tự làm được?

## 5. Cách đánh giá bài chẩn đoán

Dùng thang 0–3 ở phần 2 cho từng hạng mục.

| Hạng mục | 0 — Chưa nắm | 1 — Có hướng dẫn | 2 — Tự làm | 3 — Phân tích được |
|---|---|---|---|---|
| Phân tích yêu cầu | Không xác định được tác nhân/quy tắc | Liệt kê theo mẫu | Tự viết yêu cầu và giả định | Phát hiện yêu cầu mâu thuẫn và đặt câu hỏi |
| Mô hình dữ liệu | Không xác định được entity/relationship | Vẽ theo ví dụ | Tự thiết kế ERD và khóa | Giải thích cardinality và trade-off |
| Toàn vẹn | Bỏ qua khóa/ràng buộc | Thêm constraint theo hướng dẫn | Chọn constraint phù hợp | Xác định giới hạn và bổ sung transaction/đối soát |
| SQL | Không hoàn thành truy vấn cơ bản | Sửa từ ví dụ | Tự viết và xác minh kết quả | Chọn truy vấn rõ, xử lý edge case |
| Transaction | Không xác định được ranh giới | Làm theo mẫu BEGIN/COMMIT | Bảo đảm nhiều bước cùng thành công/thất bại | Phân tích lỗi, retry và tác động ngoài DB |
| Concurrency | Không nhận diện race condition | Hiểu sau khi được minh họa | Viết thao tác nguyên tử hoặc khóa phù hợp | Kiểm thử tranh chấp, deadlock và isolation |
| Index | Tạo index tùy ý | Làm theo gợi ý | Chọn index từ workload và đọc EXPLAIN | Đo trade-off đọc/ghi và tối ưu có căn cứ |
| Bảo mật/vận hành | Dùng tài khoản/quyền không phù hợp | Thiết lập theo hướng dẫn | Tách role và restore backup | Viết runbook, kiểm tra quyền và khôi phục |
| Giải thích quyết định | Không nêu được lý do | Nêu lại tài liệu | Giải thích lựa chọn và bằng chứng | So sánh phương án và giới hạn |

### 5.1. Điều kiện hoàn thành tối thiểu

Đây là ngưỡng học tập gợi ý, không phải chứng chỉ nghề nghiệp:

- Có thể giải thích mô hình và các bất biến chính.
- Tạo được schema với PK, FK, UNIQUE, CHECK phù hợp.
- Viết được truy vấn SELECT/JOIN/GROUP BY cần thiết.
- Thực hiện đăng ký trong transaction hoặc cơ chế đồng bộ đúng.
- Chứng minh không vượt capacity bằng kiểm thử cạnh tranh.
- Tạo và restore backup sang môi trường riêng.
- Giải thích quyền của tài khoản runtime.

Nếu một trong các điều kiện bảo vệ dữ liệu, transaction, concurrency hoặc restore còn ở mức 0–1, hãy ưu tiên củng cố trước khi nhận trách nhiệm vận hành hệ thống có dữ liệu quan trọng.

## 6. Phân tích khoảng trống năng lực

### 6.1. Không phải khoảng trống nào cũng có mức ưu tiên giống nhau

Đánh giá từng khoảng trống theo bốn yếu tố:

1. **Mức ảnh hưởng:** nếu thiếu kỹ năng này, dữ liệu hoặc dịch vụ có thể bị tác động đến đâu?
2. **Tần suất sử dụng:** kỹ năng có xuất hiện thường xuyên trong công việc hoặc dự án không?
3. **Mức phụ thuộc:** chủ đề này có phải điều kiện tiên quyết của chủ đề khác không?
4. **Mục tiêu:** kỹ năng có liên quan trực tiếp tới hướng học tiếp theo không?

Ví dụ, chưa biết một cú pháp window function ít dùng có thể chưa phải ưu tiên. Chưa hiểu transaction khi làm hệ thống ghi dữ liệu đồng thời là khoảng trống có tác động lớn hơn.

### 6.2. Ma trận ưu tiên

| Tác động nếu thiếu | Liên quan mục tiêu | Ưu tiên |
|---|---|---|
| Cao | Cao | Học ngay |
| Cao | Thấp | Học nền tảng đủ an toàn, sau đó đánh giá lại |
| Thấp | Cao | Đưa vào lộ trình chuyên sâu |
| Thấp | Thấp | Để sau hoặc học khi có nhu cầu |

### 6.3. Nhận diện lỗ hổng nền tảng

Các lỗ hổng nên được xử lý sớm:

- Không phân biệt PK và FK hoặc không hiểu cardinality.
- Không biết vì sao cần NOT NULL, UNIQUE và CHECK.
- Dùng UPDATE/DELETE mà không xác định phạm vi.
- Không hiểu transaction và rollback.
- Dùng SELECT rồi UPDATE tách rời để giữ tài nguyên có cạnh tranh.
- Không hiểu NULL và điều kiện so sánh.
- Không có backup hoặc chưa từng restore thử.
- Dùng chung tài khoản quyền cao cho ứng dụng.
- Không xác định được database đích trước thao tác có tác động.

Đây là những vấn đề ảnh hưởng trực tiếp đến tính đúng đắn, an toàn và khả năng phục hồi.

### 6.4. Phân biệt chưa biết với chưa có môi trường thực hành

Có thể bạn hiểu khái niệm nhưng chưa được cấp quyền hoặc chưa có DBMS để thử. Hãy ghi rõ:

- **Knowledge gap:** chưa hiểu hoặc chưa giải thích được.
- **Practice gap:** hiểu nhưng chưa có môi trường/bằng chứng thực hành.
- **Experience gap:** đã thực hành nhưng chưa gặp đủ tình huống thực tế.
- **Tooling gap:** chưa biết dùng công cụ phù hợp.

Cách khắc phục khác nhau. Practice gap cần sandbox và bài tập; experience gap cần dự án có tình huống biên; tooling gap cần học công cụ và đọc tài liệu; knowledge gap cần quay lại khái niệm nền.

## 7. Chọn hướng học chuyên sâu tiếp theo

Các hướng sau có thể kết hợp, nhưng nên chọn một hướng chính cho giai đoạn tiếp theo để có đầu ra rõ ràng.

### 7.1. Thiết kế dữ liệu và kiến trúc quan hệ

Phù hợp khi bạn thích phân tích nghiệp vụ, thiết kế schema, chuẩn hóa và bảo vệ tính toàn vẹn.

Nội dung nên học sâu:

- Phụ thuộc hàm và chuẩn hóa nâng cao.
- Thiết kế mô hình dữ liệu cho domain phức tạp.
- Temporal data, audit và lịch sử thay đổi.
- Constraint nâng cao và chiến lược migration schema.
- Denormalization có kiểm soát.
- Data modeling cho hệ thống nhiều domain.

Dự án đầu ra: thiết kế schema cho một hệ thống quản lý học tập hoặc thương mại, có ERD, data dictionary, migration, constraint và tài liệu quyết định.

### 7.2. SQL nâng cao và tối ưu truy vấn

Phù hợp khi bạn thường xuyên viết truy vấn, làm báo cáo hoặc cần cải thiện độ trễ ứng dụng.

Nội dung nên học sâu:

- CTE, recursive query và window function.
- Join strategy và query planning.
- B-tree, hash, GIN/GiST hoặc index theo DBMS.
- Statistics, cardinality estimation và query plan.
- Partitioning và materialized view.
- Benchmark có dữ liệu đại diện và đo p95/p99.

Dự án đầu ra: một bộ truy vấn báo cáo có dữ liệu tổng hợp, index design, execution plan trước/sau và giải thích chi phí đọc/ghi.

### 7.3. Transaction, concurrency và hệ thống phân tán

Phù hợp khi bạn xây dựng ứng dụng nhiều người dùng, xử lý đơn hàng, đặt chỗ, thanh toán hoặc luồng dữ liệu đồng thời.

Nội dung nên học sâu:

- Isolation level và anomaly.
- Row/table lock, deadlock và retry.
- Optimistic/pessimistic concurrency.
- Idempotency, outbox và inbox.
- Replication, consistency và failover.
- CDC, event ordering và xử lý sự kiện lặp.

Dự án đầu ra: dịch vụ đặt chỗ hoặc giữ hàng có kiểm thử race condition, retry, duplicate event và quy trình phục hồi.

### 7.4. Quản trị cơ sở dữ liệu và nền tảng vận hành

Phù hợp khi bạn muốn chịu trách nhiệm về độ tin cậy, bảo mật, backup, hiệu năng và khả năng phục hồi.

Nội dung nên học sâu:

- Cài đặt, cấu hình và nâng cấp DBMS.
- Role, authentication, authorization và audit.
- Backup, point-in-time recovery và restore rehearsal.
- Replication, high availability và failover.
- Connection pooling, capacity và resource management.
- Monitoring, alert, incident response và automation.

Dự án đầu ra: môi trường DBMS có phân quyền, dashboard, backup/restore runbook, kiểm thử phục hồi và hướng dẫn vận hành.

### 7.5. NoSQL và kiến trúc đa mô hình

Phù hợp khi workload có cấu trúc document, key-value, graph hoặc yêu cầu phân tán đặc thù.

Nội dung nên học sâu:

- Document modeling và embedding/reference.
- Key design, partition key và access pattern.
- Graph traversal và quan hệ nhiều bước.
- Consistency, replication và conflict resolution.
- TTL, indexing và schema evolution.
- Polyglot persistence và chi phí vận hành nhiều datastore.

Dự án đầu ra: xây dựng một chức năng cụ thể bằng document hoặc key-value store, so sánh với mô hình quan hệ và giải thích vì sao lựa chọn đó phù hợp.

### 7.6. Data warehouse và kỹ thuật dữ liệu

Phù hợp khi bạn muốn xây dựng pipeline, mô hình phân tích và hệ thống báo cáo.

Nội dung nên học sâu:

- OLTP so với OLAP.
- Star schema, fact và dimension.
- Grain, surrogate key và slowly changing dimension.
- ETL/ELT, CDC và data quality.
- Partition, columnar format và Parquet.
- Lineage, orchestration và kiểm thử pipeline.

Dự án đầu ra: pipeline từ dữ liệu giao dịch tổng hợp tới mô hình sao và dashboard có kiểm tra chất lượng dữ liệu.

### 7.7. Lựa chọn giải pháp và kiến trúc dữ liệu

Phù hợp khi bạn cần so sánh DBMS, đưa ra quyết định công nghệ hoặc lập kế hoạch chuyển đổi.

Nội dung nên học sâu:

- Workload characterization.
- Tính nhất quán, độ sẵn sàng và khả năng mở rộng.
- Total cost of ownership.
- Vendor lock-in và data portability.
- Migration strategy, CDC và cutover.
- Security, compliance và data residency.

Dự án đầu ra: một architecture decision record so sánh ít nhất hai phương án, có workload, tiêu chí, trade-off, chi phí và kế hoạch thoát.

## 8. Chọn hướng theo vai trò và mục tiêu

| Mục tiêu gần nhất | Năng lực cần ưu tiên | Hướng học chính |
|---|---|---|
| Backend developer | SQL, schema, transaction, concurrency, connection pool | SQL nâng cao và transaction |
| Data analyst | SQL, aggregation, data quality, mô hình phân tích | SQL nâng cao và data warehouse |
| Data engineer | ETL/ELT, CDC, warehouse, partition, pipeline | Data warehouse và kỹ thuật dữ liệu |
| Database administrator | Security, backup/restore, HA, monitoring, tuning | Quản trị và vận hành |
| Platform engineer | Automation, reliability, connection, observability, recovery | Quản trị và nền tảng vận hành |
| Solution architect | Workload, data model, lựa chọn DBMS, portability | Lựa chọn giải pháp và kiến trúc |
| NoSQL/backend specialist | Access pattern, document/key-value/graph, consistency | NoSQL và đa mô hình |
| Application architect | Domain model, integrity, transaction boundary, integration | Thiết kế dữ liệu và hệ thống phân tán |

Bảng chỉ là gợi ý. Một vai trò có thể cần nhiều hướng; hãy chọn hướng phù hợp với công việc dự kiến trong 3–6 tháng tới.

## 9. Xây dựng lộ trình học tiếp

### 9.1. Chọn một mục tiêu đầu ra

Mục tiêu tốt mô tả được sản phẩm hoặc năng lực có thể kiểm tra. Ví dụ:

- “Tự thiết kế schema và migration cho một ứng dụng đăng ký khóa học.”
- “Tối ưu ba truy vấn chậm và giải thích bằng execution plan.”
- “Xây dựng transaction giữ chỗ không vượt capacity khi có request đồng thời.”
- “Tạo backup và chứng minh có thể restore trong thời gian mục tiêu.”
- “So sánh PostgreSQL với một document database cho workload cụ thể.”

Tránh mục tiêu chung như “học database nâng cao” vì không có tiêu chí kết thúc.

### 9.2. Chia thành các chặng

Một lộ trình thực tế gồm:

1. **Củng cố nền:** xử lý các khoảng trống mức 0–1 có tác động cao.
2. **Học có trọng tâm:** chọn một chủ đề chính và một nguồn tài liệu.
3. **Thực hành nhỏ:** tạo bài tập có đầu vào, đầu ra và test.
4. **Dự án tích hợp:** áp dụng vào một bài toán gần với công việc.
5. **Đo và phản biện:** kiểm tra kết quả, ghi trade-off và giới hạn.
6. **Ôn tập:** làm lại một phần mà không nhìn lời giải.

### 9.3. Lịch mẫu bốn tuần

| Tuần | Trọng tâm | Đầu ra |
|---|---|---|
| 1 | Tự đánh giá, chọn hướng, củng cố một lỗ hổng nền | Bảng năng lực và mục tiêu cụ thể |
| 2 | Học sâu một chủ đề và làm bài tập nhỏ | Script, sơ đồ hoặc báo cáo thử nghiệm |
| 3 | Xây dựng dự án tích hợp | Phiên bản chạy được với dữ liệu tổng hợp |
| 4 | Kiểm thử, đo, viết tài liệu và tự đánh giá lại | Kết quả kiểm thử, README/runbook và bảng điểm mới |

Nếu mỗi tuần chỉ có vài giờ, kéo dài lịch thành sáu hoặc tám tuần. Giữ nguyên đầu ra và giảm số nhiệm vụ song song.

### 9.4. Phân bổ thời gian

Một cách phân bổ tham khảo:

- 20% đọc và ghi chú khái niệm.
- 50% thực hành trên sandbox.
- 20% kiểm thử, đo và sửa lỗi.
- 10% viết lại điều đã học và phản ánh kết quả.

Tỷ lệ có thể thay đổi theo chủ đề. Với vận hành backup, phần thực hành restore và kiểm thử phục hồi cần nhiều thời gian hơn đọc lý thuyết.

## 10. Hồ sơ bằng chứng học tập

Một hồ sơ tốt giúp bạn nhìn thấy tiến bộ và tránh phải học lại từ đầu.

### 10.1. Cấu trúc hồ sơ gợi ý

```text
database-learning-portfolio/
  README.md
  requirements/
    problem-statement.md
    assumptions.md
  design/
    erd.md
    data-dictionary.md
    decisions.md
  schema/
    migrations/
    seed/
  sql/
    queries/
    reports/
  tests/
    integrity/
    concurrency/
    recovery/
  operations/
    backup-restore-runbook.md
    access-matrix.md
  results/
    query-plans/
    test-results/
    reflections.md
```

Đây là cấu trúc minh họa. Bạn có thể điều chỉnh theo dự án, nhưng nên giữ được đường dẫn từ yêu cầu tới thiết kế, triển khai và kiểm thử.

### 10.2. Điều gì nên đưa vào?

- Mục tiêu và giả định của bài toán.
- ERD và giải thích các quan hệ.
- DDL, migration và fixture.
- Truy vấn tiêu biểu cùng kết quả mong đợi.
- Test constraint và transaction.
- Test concurrency hoặc lỗi nếu có.
- Execution plan và số đo nếu học hiệu năng.
- Backup/restore evidence nếu học vận hành.
- Quyết định kỹ thuật, phương án thay thế và trade-off.
- Những gì chưa hỗ trợ hoặc chưa kiểm thử.

### 10.3. Bảo vệ dữ liệu trong portfolio

Chỉ dùng dữ liệu tổng hợp. Không commit production dump, credential, private key, token, thông tin cá nhân hoặc ảnh chụp màn hình có dữ liệu thật. Log và kết quả test cần loại bỏ bí mật trước khi chia sẻ.

## 11. Tự kiểm tra sau khi hoàn thành lộ trình

Sau một chặng học, không chỉ đọc lại ghi chú. Hãy lặp lại một bài kiểm tra tương tự nhưng thay đổi dữ liệu hoặc yêu cầu.

Ví dụ:

- Đổi mô hình một kho thành nhiều kho.
- Thêm waitlist cho khóa học.
- Thêm hủy và đăng ký lại.
- Thay truy vấn theo khách bằng truy vấn theo trạng thái và thời gian.
- Tăng dữ liệu lên quy mô lớn hơn.
- Thêm request đồng thời và retry.
- Restore sang phiên bản DBMS khác trong môi trường được hỗ trợ.

Nếu bạn chỉ làm được khi giữ nguyên ví dụ, kiến thức có thể chưa chuyển thành năng lực áp dụng. Nếu tự điều chỉnh được mô hình, test và giải thích thay đổi, đó là bằng chứng tiến bộ.

## 12. Sai lầm thường gặp khi tự đánh giá và chọn hướng học

| Sai lầm | Hệ quả | Cách điều chỉnh |
|---|---|---|
| Chấm điểm theo cảm giác đã đọc | Điểm cao nhưng thiếu khả năng thực hành | Yêu cầu một bằng chứng cho từng điểm |
| Cố đạt mức 3 ở mọi chủ đề | Học dàn trải và khó hoàn thành | Giữ nền tảng đủ chắc, chọn một hướng chuyên sâu |
| Chỉ học cú pháp SQL | Thiếu thiết kế, transaction và vận hành | Dùng bài toán xuyên suốt từ yêu cầu tới backup |
| Bỏ qua constraint vì ứng dụng đã kiểm tra | Dữ liệu có thể sai khi có nhiều writer | Bảo vệ ở database khi phù hợp |
| Chỉ test với một request | Bỏ sót race condition | Kiểm thử cạnh tranh và retry |
| Tạo index mà không đo | Tăng chi phí ghi và dung lượng | Đo workload trước/sau |
| Chỉ tạo backup, chưa restore | Không biết bản backup có dùng được | Restore định kỳ vào môi trường riêng |
| Chọn hướng theo tên công nghệ đang phổ biến | Học không gắn với mục tiêu | Bắt đầu từ workload và vai trò |
| Đổi chủ đề liên tục | Không có dự án hoàn chỉnh | Chọn một đầu ra trong 3–6 tuần |
| Không ghi lại giới hạn | Người khác hiểu nhầm phạm vi đã kiểm chứng | Ghi rõ điều đã test và chưa test |

## 13. Bài tập tự kiểm tra kiến thức nền

Trả lời trước khi xem phần đáp án gợi ý. Với câu hỏi thực hành, hãy viết ví dụ hoặc vẽ sơ đồ thay vì chỉ trả lời định nghĩa.

**Câu 1.** Phân biệt DBMS, database, schema và database instance.

**Câu 2.** Nêu một trường hợp mô hình quan hệ phù hợp hơn document database và giải thích lý do.

**Câu 3.** Phân biệt primary key, candidate key và foreign key.

**Câu 4.** Nêu một update anomaly do thiết kế bảng lặp dữ liệu và cách chuẩn hóa giúp giảm anomaly đó.

**Câu 5.** Vì sao NULL không tương đương số 0 hoặc chuỗi rỗng?

**Câu 6.** Chọn kiểu dữ liệu cho tiền, thời điểm sự kiện và mã định danh; giải thích điều cần lưu ý.

**Câu 7.** Phân biệt CHECK, UNIQUE và FOREIGN KEY.

**Câu 8.** Viết truy vấn đếm số enrollment theo course và chỉ hiển thị khóa có ít nhất 20 học viên.

**Câu 9.** Vì sao không nên ghép chuỗi đầu vào người dùng trực tiếp vào câu SQL?

**Câu 10.** Giải thích bốn thuộc tính ACID bằng một ví dụ chuyển tiền hoặc đăng ký khóa học.

**Câu 11.** Một transaction đọc số lượng chỗ còn trống rồi INSERT đăng ký. Vì sao có thể xảy ra overbooking?

**Câu 12.** Phân biệt pessimistic locking và optimistic concurrency.

**Câu 13.** Index ghép trên (customer_id, created_at) thường hỗ trợ kiểu truy vấn nào?

**Câu 14.** Vì sao index có thể làm INSERT và UPDATE chậm hơn?

**Câu 15.** EXPLAIN cho biết điều gì và vì sao cần kiểm tra statistics?

**Câu 16.** Phân biệt backup và replication. Vì sao replication không thay thế backup?

**Câu 17.** RPO và RTO trả lời hai câu hỏi vận hành nào?

**Câu 18.** Vì sao tài khoản runtime nên có quyền tối thiểu và tách khỏi migration role?

**Câu 19.** Nêu hai rủi ro khi chuyển dữ liệu giữa hai DBMS khác nhau.

**Câu 20.** Chọn một hướng học chuyên sâu từ bài học. Hãy nêu mục tiêu đầu ra, ba năng lực cần học, một dự án và bằng chứng hoàn thành.

### Đáp án gợi ý

1. DBMS là phần mềm quản lý dữ liệu; database là tập dữ liệu có tổ chức; schema mô tả cấu trúc/đối tượng; instance là tiến trình hoặc môi trường DBMS đang chạy theo cách dùng của sản phẩm.
2. Ví dụ đăng ký khóa học có student, course, enrollment và ràng buộc duy nhất/khóa ngoại; mô hình quan hệ phù hợp khi cần JOIN và bảo đảm quan hệ toàn vẹn.
3. Primary key là candidate key được chọn làm định danh chính; candidate key là tập thuộc tính tối thiểu định danh duy nhất; foreign key tham chiếu khóa ở bảng khác.
4. Lặp địa chỉ nhà cung cấp ở nhiều dòng khiến sửa một dòng nhưng quên dòng khác; tách nhà cung cấp thành bảng riêng và tham chiếu bằng khóa.
5. NULL biểu thị thiếu/không xác định/không áp dụng; số 0 và chuỗi rỗng là giá trị cụ thể. So sánh NULL dùng IS NULL hoặc IS NOT NULL.
6. Tiền dùng DECIMAL/NUMERIC; thời điểm dùng timestamp phù hợp và quy ước timezone; mã định danh dùng kiểu integer/UUID tùy yêu cầu, không chọn kiểu chỉ theo độ dài hiển thị.
7. CHECK kiểm tra biểu thức trên hàng; UNIQUE ngăn giá trị/tổ hợp bị trùng theo semantics DBMS; FOREIGN KEY bảo đảm tham chiếu tới hàng hợp lệ.
8. Ví dụ: SELECT course_id, COUNT(*) FROM enrollments WHERE status = 'ACTIVE' GROUP BY course_id HAVING COUNT(*) >= 20;
9. Có nguy cơ SQL injection, lỗi escape và sai semantics; dùng parameterized query.
10. Atomicity: mọi bước cùng thành công/thất bại; Consistency: ràng buộc vẫn đúng; Isolation: giao dịch đồng thời không gây trạng thái sai; Durability: commit vẫn tồn tại sau sự cố theo cam kết DBMS.
11. Hai request có thể cùng đọc một chỗ cuối trước khi request nào ghi; cần khóa hoặc UPDATE có điều kiện/atomic counter trong transaction.
12. Pessimistic locking khóa tài nguyên trước khi sửa; optimistic concurrency kiểm tra version hoặc trạng thái khi cập nhật và xử lý conflict nếu dữ liệu đã đổi.
13. Lọc theo customer_id và sắp xếp/lọc theo created_at, tùy thứ tự cột và truy vấn cụ thể.
14. Mỗi thay đổi dữ liệu phải cập nhật các index liên quan; index tốn I/O, CPU và storage.
15. EXPLAIN cho biết kế hoạch truy vấn dự kiến; statistics giúp optimizer ước lượng số hàng và chi phí, statistics cũ có thể dẫn tới kế hoạch kém.
16. Backup là bản sao phục hồi tại một thời điểm/phạm vi; replication duy trì bản sao gần thời gian thực. Lỗi xóa hoặc ghi sai có thể được replicate sang bản sao.
17. RPO là mức dữ liệu có thể mất tối đa; RTO là thời gian mục tiêu để dịch vụ phục hồi.
18. Giảm hậu quả khi ứng dụng hoặc credential bị lỗi/lộ; migration cần quyền DDL cao hơn runtime.
19. Khác biệt data type/precision/timezone/collation/NULL semantics; khác biệt SQL, constraint, transaction và tính năng đặc thù.
20. Đáp án phụ thuộc hướng chọn. Cần có mục tiêu đo được, năng lực liên quan, dự án chạy được và bằng chứng kiểm thử/tài liệu.

## 14. Mẫu kế hoạch học tập cá nhân

Điền các mục sau sau khi hoàn tất bài tự đánh giá. Đây là mẫu để bạn lưu vào portfolio hoặc sổ tay học tập.

| Mục | Nội dung cần ghi |
|---|---|
| Mục tiêu trong 3–6 tháng | Vai trò hoặc kết quả muốn đạt |
| Hướng chuyên sâu chính | Một trong các hướng ở phần 7 hoặc hướng kết hợp có lý do |
| Ba khoảng trống ưu tiên | Nêu kỹ năng cụ thể, không ghi tên chương chung chung |
| Bằng chứng hiện có | Link tới sơ đồ, script, test, báo cáo hoặc runbook |
| Dự án thực hành | Bài toán, phạm vi và dữ liệu tổng hợp |
| Tiêu chí hoàn thành | Hành vi, test hoặc số đo có thể xác minh |
| Thời gian mỗi tuần | Số giờ thực tế có thể duy trì |
| Ngày tự đánh giá lại | Ngày cụ thể sau một chặng học |
| Rủi ro/giới hạn | Điều chưa kiểm thử hoặc cần người hướng dẫn |

### 14.1. Ví dụ kế hoạch cho hướng SQL và hiệu năng

- **Mục tiêu:** tự phân tích và tối ưu truy vấn báo cáo trên dữ liệu tổng hợp.
- **Khoảng trống:** window function, index ghép, đọc execution plan.
- **Dự án:** tạo database bán hàng giả với vài trăm nghìn dòng.
- **Đầu ra:** năm truy vấn báo cáo, execution plan trước/sau, số đo thời gian và ghi chú chi phí index.
- **Tiêu chí hoàn thành:** kết quả truy vấn đúng, có test dữ liệu biên và giải thích được vì sao kế hoạch thay đổi.

### 14.2. Ví dụ kế hoạch cho hướng vận hành

- **Mục tiêu:** vận hành một DBMS học tập có thể khôi phục.
- **Khoảng trống:** role, backup/restore, monitoring và connection pool.
- **Dự án:** triển khai database sandbox với tài khoản runtime riêng.
- **Đầu ra:** ma trận quyền, backup, restore rehearsal, dashboard và runbook.
- **Tiêu chí hoàn thành:** restore sang database mới, xác minh dữ liệu và hoàn thành trong thời gian mục tiêu tự đặt.

## 15. Checklist kết thúc bài học

- [ ] Tôi đã chấm mức 0–3 cho từng nhóm năng lực.
- [ ] Mỗi điểm số quan trọng có bằng chứng hoặc ghi rõ chưa có bằng chứng.
- [ ] Tôi phân biệt được knowledge gap, practice gap, experience gap và tooling gap.
- [ ] Tôi đã hoàn thành bài chẩn đoán hoặc ghi rõ nhiệm vụ chưa thực hiện.
- [ ] Tôi xác định các lỗ hổng nền tảng có ảnh hưởng cao.
- [ ] Tôi đã chọn một hướng học chuyên sâu chính.
- [ ] Tôi có mục tiêu đầu ra trong 3–6 tháng.
- [ ] Tôi đã chia mục tiêu thành các chặng có thể hoàn thành.
- [ ] Tôi có một dự án thực hành dùng dữ liệu tổng hợp.
- [ ] Tôi biết cần thu thập bằng chứng gì để tự đánh giá lại.
- [ ] Tôi không đưa dữ liệu thật, secrets hoặc credential vào portfolio.
- [ ] Tôi đã ghi rõ giới hạn và nội dung chưa kiểm thử.

## Ghi nhớ

- Tự đánh giá bằng những gì bạn giải thích, thực hiện và kiểm chứng được; không chỉ bằng số bài đã đọc.
- Dùng thang 0–3 nhất quán và lưu bằng chứng cho từng năng lực.
- Ưu tiên các lỗ hổng có thể ảnh hưởng tính toàn vẹn, transaction, concurrency, bảo mật và khả năng phục hồi.
- Chọn một hướng chuyên sâu dựa trên mục tiêu công việc và workload, không chạy theo tên công nghệ.
- Một dự án nhỏ có test, số đo và tài liệu thường cho bằng chứng tốt hơn nhiều bài tập rời rạc.
- Lặp lại việc tự đánh giá sau mỗi chặng để điều chỉnh lộ trình dựa trên tiến bộ thực tế.
