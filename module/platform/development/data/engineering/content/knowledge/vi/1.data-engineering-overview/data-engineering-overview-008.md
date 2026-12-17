# Xây dựng lộ trình kỹ năng và môi trường thực hành

Học kỹ thuật dữ liệu dễ trở thành việc cài nhiều công cụ nhưng chưa tạo ra một đầu ra đáng tin cậy. Một cách học có thể kiểm chứng là bắt đầu từ một sản phẩm dữ liệu nhỏ: đọc được dữ liệu nguồn, biến đổi đúng, chạy lại không tạo trùng, phát hiện được lỗi và giải thích được nguồn gốc kết quả.

Từ nền tảng đó, người học mở rộng sang thiết kế kho dữ liệu và lakehouse, tiếp nhận theo lô hoặc liên tục, biến đổi với dbt và Spark, điều phối tác vụ, kiểm tra chất lượng và vận hành theo cách làm DataOps. Mỗi công cụ cần gắn với một vấn đề cụ thể và một bằng chứng hoàn thành.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Tự đánh giá kiến thức nền và xác định điểm bắt đầu phù hợp.
- Xây lộ trình học theo quan hệ phụ thuộc giữa các kỹ năng.
- Thiết kế môi trường thực hành có thể tái tạo, tách biệt dữ liệu nguồn với đầu ra và quản lý được cấu hình.
- Hoàn thành một dự án nhỏ có tiêu chí kiểm tra rõ ràng trước khi mở rộng sang xử lý phân tán hoặc thời gian thực.
- Dùng kết quả thực hành để chứng minh khả năng thiết kế, kiểm tra, vận hành và giải thích một pipeline dữ liệu.

## 2. Bắt đầu bằng đầu ra, sau đó mới chọn công cụ

Giả sử mục tiêu là tạo báo cáo dòng tiền thuần theo ngày từ thanh toán và hoàn tiền. Để báo cáo đáng tin cậy, cần trả lời được:

1. Mỗi dòng nguồn đại diện cho thanh toán, phiên bản trạng thái hay lần gửi lại?
2. Khi thanh toán đổi từ chờ xử lý sang thành công, bảng đích phải thay đổi thế nào?
3. Một thông điệp gửi hai lần có làm doanh thu tăng gấp đôi không?
4. Dữ liệu đến muộn có cập nhật đúng ngày nghiệp vụ không?
5. Khi chạy lỗi giữa chừng, có thể chạy lại an toàn không?
6. Có thể lần từ một con số trên báo cáo về bản ghi và phiên bản code tạo ra nó không?

Những câu hỏi này tương ứng với kỹ năng dữ liệu, lập trình, mô hình hóa, kiểm tra chất lượng và vận hành. Chúng vẫn tồn tại dù dùng một cơ sở dữ liệu trên máy cá nhân hay một nền tảng phân tán lớn.

Không cần xây toàn bộ hạ tầng sản xuất trong bài thực hành đầu tiên. Cần một phạm vi đủ nhỏ để có thể kiểm tra bằng tay, rồi mở rộng từng yếu tố khi hiểu rõ đánh đổi.

## 3. Tự đánh giá điểm xuất phát

Với mỗi dòng dưới đây, hãy tự chọn một trong ba mức: **chưa làm được**, **làm được khi có hướng dẫn**, **tự làm và giải thích được**.

| Nhóm nền tảng | Việc cần tự thực hiện | Bằng chứng đơn giản |
|---|---|---|
| Tệp và dòng lệnh | Tạo thư mục, tìm tệp, chạy chương trình, hiểu đường dẫn tương đối | Chạy được dự án từ thư mục gốc theo hướng dẫn |
| SQL | Lọc, nhóm, nối bảng, xử lý `NULL`, dùng hàm cửa sổ cơ bản | Viết truy vấn có kết quả được kiểm tra bằng dữ liệu nhỏ |
| Python | Đọc dữ liệu, viết hàm, xử lý ngoại lệ, ghi nhật ký | Một chương trình nhận đầu vào và trả mã thoát rõ ràng |
| Cơ sở dữ liệu | Hiểu khóa, ràng buộc, giao dịch và sự khác nhau giữa cập nhật với append | Giải thích được vì sao lần chạy lại tạo trùng hoặc không |
| Git | Tạo commit, xem diff, dùng nhánh và xử lý thay đổi có chủ đích | Lịch sử thay đổi dễ hiểu, không chứa dữ liệu bí mật |
| Mô hình dữ liệu | Phát biểu grain, khóa và ý nghĩa thời gian | Tài liệu bảng đủ để người khác truy vấn đúng |
| Vận hành | Đọc lỗi, tìm bước thất bại, chạy lại đúng phạm vi | Nhật ký một sự cố và cách phục hồi có kiểm chứng |

Nếu SQL và lập trình còn yếu, hãy đầu tư vào chúng trước khi học cách vận hành nhiều dịch vụ. Nếu đã làm phát triển phần mềm, có thể đi nhanh qua Git và cấu trúc chương trình, nhưng vẫn cần học grain, thời gian sự kiện, chất lượng và lịch sử dữ liệu.

Không dùng một bài kiểm tra trắc nghiệm làm bằng chứng duy nhất. Một truy vấn chạy đúng trên dữ liệu mẫu nhưng sai khi có bản ghi trùng là dấu hiệu cần đào sâu, không phải lý do bỏ qua phần nền tảng.

## 4. Lộ trình kỹ năng theo sáu chặng

Lộ trình dưới đây tổ chức theo kết quả, không ấn định rằng mọi người phải học trong cùng số tuần. Chỉ chuyển chặng khi đã đạt các điều kiện quan trọng của chặng hiện tại.

| Chặng | Trọng tâm | Đầu ra thực hành | Điều kiện chuyển chặng |
|---|---|---|---|
| 1. Nền tảng dữ liệu và lập trình | SQL, Python, Git, khóa và kiểu dữ liệu | Đọc bộ dữ liệu nhỏ, tạo bảng, tính đúng chỉ tiêu | Giải thích và kiểm tra được từng dòng kết quả |
| 2. Pipeline theo lô | Extract, load, biến đổi, tham số phạm vi, xử lý lặp an toàn | Một lệnh chạy pipeline từ đầu đến cuối | Chạy lại không nhân đôi; lỗi có tín hiệu rõ ràng |
| 3. Mô hình phân tích và dbt | Grain, mô hình nhiều lớp, phụ thuộc, kiểm tra và tài liệu | Bảng chuẩn hóa và bảng phục vụ có hợp đồng | Không sai do phép nối; định nghĩa chỉ tiêu nhất quán |
| 4. Điều phối và DataOps | Lịch, phụ thuộc, retry, backfill, kiểm tra trong quy trình thay đổi | Pipeline có kế hoạch chạy, nhật ký và cách phục hồi | Diễn tập được lỗi và khôi phục đúng phạm vi |
| 5. Xử lý lớn và lakehouse | Tệp dạng cột, phân vùng, Spark, giao dịch bảng khi cần | Cùng bài toán chạy trên tập lớn hơn, có đo lường | Chứng minh kết quả tương đương và hiểu chi phí xử lý |
| 6. Tiếp nhận liên tục | CDC hoặc sự kiện, thứ tự, trạng thái, dữ liệu muộn, checkpoint | Một đầu ra được cập nhật liên tục có kiểm soát | Phát lại, đến muộn và khởi động lại không làm sai kết quả |

Các chặng có thể giao nhau. Ví dụ, kiểm tra chất lượng và quản lý phiên bản bắt đầu từ chặng 1, sau đó trưởng thành dần. Không nên đợi đến khi triển khai điều phối mới ghi nhật ký hoặc đợi có lakehouse mới nghĩ đến quyền truy cập.

### 4.1. Chặng 1: SQL và Python phải cùng hiểu dữ liệu

Trong SQL, tập trung vào những lỗi ảnh hưởng trực tiếp đến tính đúng:

- `NULL` khác với 0, chuỗi rỗng và trạng thái chưa được biết.
- Nối một-nhiều có thể làm nhân số dòng và sai tổng.
- Khóa nghiệp vụ khác với định danh lần tiếp nhận.
- Ngày nghiệp vụ phụ thuộc múi giờ và quy tắc của chỉ tiêu.
- Thứ tự dòng không được bảo đảm nếu không có yêu cầu sắp xếp.

Trong Python, tập trung vào cấu trúc chương trình có thể vận hành: hàm nhỏ có trách nhiệm rõ, đầu vào được kiểm tra, ngoại lệ không bị nuốt, tài nguyên được đóng và nhật ký có thông tin để tìm lỗi.

Bài tập tốt ở chặng này là dùng cùng dữ liệu nhỏ để tính kết quả bằng tay, bằng SQL và bằng một chương trình. Khi có sai khác, tìm nguyên nhân thay vì chỉ chọn kết quả của một công cụ làm chuẩn.

### 4.2. Chặng 2: từ chương trình đơn lẻ thành pipeline

Một pipeline cần biết lần chạy đang xử lý gì. Nên có tham số như đường dẫn nguồn, định danh lô, kỳ dữ liệu hoặc mốc tiếp nhận. Đầu ra cần được ghi theo cách phù hợp: append, upsert hay thay thế một phạm vi đã xác định.

Hãy thêm các tình huống kiểm tra sau:

- Chạy hai lần cùng đầu vào.
- Thêm một tệp mới chứa một bản ghi đã có.
- Dừng sau bước tiếp nhận rồi chạy lại.
- Nhập dữ liệu có kiểu sai hoặc thiếu khóa bắt buộc.
- Nạp một thay đổi muộn cho ngày đã từng báo cáo.

Mục tiêu không phải là “không bao giờ báo lỗi”. Mục tiêu là lỗi được phát hiện đúng, không công bố dữ liệu sai và có đường phục hồi rõ ràng.

### 4.3. Chặng 3: mô hình hóa trước khi viết nhiều mô hình dbt

Tách rõ các lớp theo trách nhiệm, chẳng hạn:

- Lớp nguồn tiếp nhận: giữ dữ kiện đã nhận và metadata cần thiết.
- Lớp chuẩn hóa: xử lý kiểu, khóa, trạng thái, phiên bản và quy tắc cơ bản.
- Lớp phục vụ: áp dụng định nghĩa nghiệp vụ, bảng sự kiện, bảng chiều và bảng tổng hợp.

dbt có thể hỗ trợ tổ chức các mô hình biến đổi, quan hệ phụ thuộc, kiểm tra và tài liệu trên nền tảng được hỗ trợ. Trước khi cài adapter, cần xác nhận nó phù hợp với engine và phiên bản định dùng. Không mặc định mọi engine SQL đều được cùng một cấu hình dbt hỗ trợ.

Một mô hình dbt chạy thành công chưa chứng minh chỉ tiêu đúng. Cần kiểm tra grain, khóa, quan hệ và những đối soát nghiệp vụ quan trọng.

### 4.4. Chặng 4: vận hành và DataOps

Bắt đầu bằng việc mô tả đồ thị phụ thuộc của pipeline. Sau đó mới đưa các bước vào một bộ điều phối khi bài toán cần lịch, quản lý trạng thái hoặc nhiều phụ thuộc.

Các kỹ năng cần luyện gồm:

- Phân biệt lỗi tạm thời có thể retry với lỗi dữ liệu cần xử lý.
- Biết tác vụ nào có thể chạy lại an toàn.
- Backfill một phạm vi quá khứ mà không ghi đè nhầm dữ liệu khác.
- Giữ đầu ra đã công bố trước đó nếu lần chạy mới chưa qua kiểm tra.
- Quản lý cấu hình theo môi trường và bảo vệ thông tin truy cập.
- Đưa kiểm tra cần thiết vào quy trình thay đổi code.

Một bài diễn tập hữu ích là cố ý gây lỗi giữa pipeline, đọc nhật ký, xác định phần đã ghi và phục hồi mà không xóa toàn bộ dữ liệu để “làm lại từ đầu”.

### 4.5. Chặng 5: Spark và lakehouse sau khi đã có chuẩn đối chiếu

Khi mở rộng, dùng phiên bản SQL chạy đúng trên dữ liệu nhỏ làm đối chiếu ngữ nghĩa. Học cách Spark phân chia công việc, shuffle, join, phân vùng và xử lý dữ liệu lệch. Quan sát kế hoạch thực thi và đo tài nguyên trước khi điều chỉnh.

Cần phân biệt:

- Tệp dữ liệu dạng cột với một bảng có cơ chế quản lý trạng thái và giao dịch.
- Phân vùng lưu trữ với số tác vụ xử lý.
- Dữ liệu lớn hơn bộ nhớ một tiến trình với dữ liệu thực sự cần hệ thống phân tán.
- Đọc được tệp với kiểm soát được việc ghi đồng thời và công bố ảnh dữ liệu nhất quán.

Một thử nghiệm Spark trên máy cá nhân giúp học mô hình lập trình, nhưng chưa chứng minh hệ thống chịu lỗi hoặc mở rộng tốt trên cụm. Báo cáo thực hành phải ghi rõ môi trường đã dùng.

### 4.6. Chặng 6: xử lý liên tục và dữ liệu muộn

Trước khi thêm nhiều dịch vụ, hãy mô phỏng một nguồn sự kiện bằng các lô tệp nhỏ có thời điểm sự kiện và thời điểm tiếp nhận khác nhau. Điều này giúp hiểu khóa, thứ tự và trạng thái với chi phí thấp.

Khi chuyển sang công cụ xử lý liên tục, tập trung vào:

- Phát lại sự kiện và xử lý bản sao.
- Phân biệt `event_time` với thời gian nhận hoặc xử lý.
- Cửa sổ, trạng thái và chính sách đối với sự kiện đến muộn.
- Checkpoint và khả năng khởi động lại.
- Cách ghi đầu ra để tránh hiệu ứng lặp hoặc trạng thái quay về phiên bản cũ.
- Đối soát đầu ra với nguồn và với một cách tính theo lô độc lập.

Không suy ra bảo đảm đầu cuối chỉ từ một tính năng của công cụ. Một checkpoint tốt vẫn chưa bảo đảm đầu ra đúng nếu cơ chế ghi đích nhân đôi dữ liệu khi retry.

## 5. Thiết kế môi trường thực hành theo ba mức

### 5.1. Mức tối thiểu: một máy, một engine SQL, một chương trình

Đây là điểm khởi đầu phù hợp để học ngữ nghĩa và vận hành cơ bản. Môi trường cần có:

- Một thư mục dự án được quản lý bằng Git.
- Một engine SQL cục bộ hoặc một cơ sở dữ liệu dành riêng cho thực hành.
- Python trong môi trường phụ thuộc riêng nếu pipeline dùng Python.
- Dữ liệu tổng hợp nhỏ, có trường hợp trùng, muộn và không hợp lệ.
- Các tệp SQL, chương trình, cấu hình mẫu và hướng dẫn chạy.

Chọn một engine rồi học đủ sâu để hiểu kiểu dữ liệu, giao dịch và cách nạp dữ liệu của nó. Không cần cài nhiều engine để chứng minh đã học SQL. Nếu dự định dùng dbt ngay sau đó, kiểm tra sự tương thích của engine và adapter trước khi chốt môi trường.

### 5.2. Mức mở rộng: thêm dịch vụ khi có mục tiêu cụ thể

Có thể dùng container để đóng gói cơ sở dữ liệu hoặc dịch vụ thực hành, nhưng container không phải điều kiện bắt buộc để bắt đầu. Nó cũng cần tài nguyên và cấu hình phù hợp với hệ điều hành.

Mỗi thành phần mới cần có lý do:

| Thành phần | Chỉ thêm khi cần học hoặc giải quyết |
|---|---|
| Bộ điều phối | Lịch, phụ thuộc, trạng thái tác vụ, retry hoặc backfill |
| Spark | Mô hình xử lý phân tán, dữ liệu lớn hoặc phép biến đổi phù hợp |
| Kho object storage thực hành | Tổ chức dữ liệu theo tệp, lớp lưu trữ và cách truy cập |
| Hệ thống sự kiện | Tiếp nhận liên tục, phát lại, phân vùng và quản lý độ trễ |
| Nền tảng dùng chung hoặc đám mây | Quyền truy cập, cô lập tài nguyên, triển khai và vận hành nhiều người dùng |

Đối với môi trường có phát sinh phí, phải có giới hạn tài nguyên, lịch tắt khi không dùng và cách kiểm tra chi phí. Không cần đưa dữ liệu thật vào đó để học các kỹ năng nền tảng của bài này.

### 5.3. Mức mô phỏng gần vận hành

Khi đã có pipeline đúng, có thể tách môi trường phát triển và thử nghiệm, tự động hóa kiểm tra thay đổi, mô phỏng triển khai và diễn tập sự cố. Mục tiêu là hiểu sự khác biệt giữa “chạy được trên máy mình” với “người khác có thể chạy và phục hồi được”.

Môi trường này vẫn có thể dùng dữ liệu tổng hợp. Việc có nhiều dịch vụ hoặc nhiều máy chưa làm dự án trở thành sản phẩm vận hành tốt nếu thiếu tài liệu, kiểm tra và trách nhiệm xử lý lỗi.

## 6. Tổ chức dự án để có thể tái tạo

Một cấu trúc tham khảo:

```text
data-engineering-lab/
├── README.md
├── .gitignore
├── config/
│   └── example.env
├── data/
│   ├── sample/
│   ├── landing/
│   └── rejected/
├── src/
│   ├── ingest.py
│   └── run_pipeline.py
├── sql/
│   ├── 01_create_tables.sql
│   ├── 02_clean_payments.sql
│   └── 03_cash_flow.sql
├── checks/
│   └── reconciliation.sql
├── docs/
│   ├── data_contract.md
│   ├── architecture.md
│   └── runbook.md
└── logs/
```

Đây là tên gợi ý cho dự án của người học, không phải yêu cầu tạo mọi tệp ngay lập tức. Khi chuyển sang dbt, có thể đưa phần biến đổi vào cấu trúc dự án dbt phù hợp thay vì giữ hai bản logic cạnh tranh nhau.

### 6.1. Phân biệt dữ liệu mẫu với dữ liệu phát sinh

`data/sample/` có thể chứa bộ dữ liệu tổng hợp nhỏ để mọi người kiểm tra cùng một kết quả. `landing/`, `rejected/` và `logs/` chứa đầu ra phát sinh khi chạy, thường không đưa toàn bộ vào Git.

Danh sách bỏ qua có thể bao gồm môi trường Python, dữ liệu sinh ra, thông tin cấu hình cục bộ và nhật ký. Không dùng `.gitignore` như cơ chế bảo mật duy nhất: một tệp đã được commit trước đó vẫn có thể còn trong lịch sử.

### 6.2. Ghi rõ phiên bản và phụ thuộc

Tài liệu môi trường cần nêu:

- Hệ điều hành và phiên bản runtime đã kiểm tra.
- Engine SQL và các thành phần mở rộng được dùng.
- Phiên bản dbt, adapter, Spark hoặc công cụ điều phối khi chúng xuất hiện.
- Cách cài lại phụ thuộc từ một mô tả phiên bản có kiểm soát.
- Cách tạo cấu hình cục bộ từ cấu hình mẫu.

Không chỉ ghi “dùng phiên bản mới nhất”. Phiên bản mới có thể thay đổi hành vi hoặc không tương thích với các phần còn lại. Với container, cũng cần cố định phiên bản phù hợp và ghi nhận cấu hình đã kiểm tra.

### 6.3. Môi trường Python tách biệt

Nếu dùng Python trên Windows PowerShell, có thể tạo môi trường riêng bằng các lệnh cơ bản sau, chạy tại thư mục dự án:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe --version
```

Các lệnh này giả định `python` đã trỏ đến trình thông dịch phù hợp. Nếu máy dùng cách gọi khác, cần xác nhận đường dẫn trình thông dịch trước. Gọi trực tiếp Python trong `.venv` giúp tránh phụ thuộc vào trạng thái kích hoạt của terminal.

Trên hệ thống có cấu trúc môi trường kiểu Unix, trình thông dịch trong môi trường thường nằm ở `.venv/bin/python`. Mục tiêu chung là dự án không vô tình dùng một bộ thư viện toàn cục khác với bộ đã ghi trong tài liệu.

Đừng cài mọi thư viện có thể sẽ học vào một môi trường từ ngày đầu. Thêm phụ thuộc khi có nhiệm vụ cụ thể và ghi lại phiên bản đã xác minh tương thích.

### 6.4. Cấu hình và thông tin truy cập

`config/example.env` chỉ nên có tên biến và giá trị minh họa không nhạy cảm, chẳng hạn tên cơ sở dữ liệu thực hành. Mật khẩu hoặc token thật nằm ở cấu hình cục bộ phù hợp hoặc cơ chế quản lý bí mật của môi trường.

Tài khoản chạy pipeline chỉ cần các quyền phục vụ bài thực hành. Nhật ký không nên in toàn bộ cấu hình có mật khẩu. Nếu thực hành trên hạ tầng dùng chung, xác định rõ phạm vi tài nguyên được phép tạo và cập nhật.

## 7. Dự án đầu tiên: pipeline dòng tiền có thể kiểm tra bằng tay

Bộ dữ liệu dưới đây là dữ liệu học tập tổng hợp. Số tiền dùng đơn vị VND nguyên theo quy ước của bài, không có chuyển đổi tiền tệ, thuế hoặc phí.

### 7.1. Hợp đồng nguồn và chỉ tiêu

Nguồn thanh toán chứa các phiên bản trạng thái:

- `payment_id` định danh một thanh toán.
- `source_version` tăng dần cho các thay đổi của cùng một thanh toán.
- Cùng cặp `(payment_id, source_version)` có thể được gửi lại với cùng nội dung.
- Hai dòng cùng cặp khóa nhưng khác nội dung là lỗi cần phát hiện, không tự chọn tùy ý.
- `event_time` là thời điểm phiên bản phát sinh; `received_at` là lúc hệ thống tiếp nhận.
- `paid_date` là ngày thanh toán theo múi giờ nghiệp vụ đã thống nhất, chỉ có giá trị khi thanh toán thành công.

Để đơn giản hóa, bài này không có trạng thái đảo ngược sau `SUCCEEDED`. Chỉ tiêu là tiền thu từ thanh toán thành công trừ khoản hoàn thành công, mỗi phần được ghi nhận theo ngày nghiệp vụ riêng.

### 7.2. Dữ liệu thanh toán

Các timestamp trong bảng dùng cùng một múi giờ giả định, nên không cần chuyển múi giờ trong bài thực hành này.

| payment_id | source_version | status | amount_vnd | event_time | received_at | paid_date |
|---|---:|---|---:|---|---|---|
| p1 | 1 | SUCCEEDED | 100000 | 01/05 09:00 | 01/05 09:01 | 01/05 |
| p2 | 1 | SUCCEEDED | 200000 | 01/05 10:00 | 02/05 08:00 | 01/05 |
| p2 | 1 | SUCCEEDED | 200000 | 01/05 10:00 | 02/05 08:01 | 01/05 |
| p3 | 1 | PENDING | 150000 | 02/05 08:30 | 02/05 08:31 | NULL |
| p3 | 2 | SUCCEEDED | 150000 | 02/05 08:35 | 02/05 08:36 | 02/05 |
| p4 | 1 | FAILED | 90000 | 02/05 09:00 | 02/05 09:01 | NULL |

Khi lưu thành CSV hoặc nạp SQL, hãy dùng năm giả định **2026**, ngày theo dạng `YYYY-MM-DD` và timestamp đầy đủ, chẳng hạn `2026-05-01 09:00:00`. Ký hiệu `NULL` trong bảng là giá trị thiếu, không phải chuỗi ký tự `"NULL"` cần giữ nguyên trong cột ngày.

Dòng thứ ba là một lần nhận lại cùng phiên bản của p2, không phải một khoản thu mới. Dòng p2 đến muộn một ngày so với ngày thanh toán. p3 có hai phiên bản trạng thái hợp lệ.

### 7.3. Dữ liệu hoàn tiền

| refund_id | payment_id | status | amount_vnd | refund_date | received_at |
|---|---|---|---:|---|---|
| r1 | p1 | SUCCEEDED | 20000 | 03/05 | 03/05 10:01 |

Giả sử `refund_id` duy nhất trong nguồn bài tập và không có cập nhật khoản hoàn. Ngày và timestamp cũng dùng năm 2026, cùng múi giờ với nguồn thanh toán.

### 7.4. Yêu cầu triển khai

Bước đầu, giữ đủ sáu lần tiếp nhận thanh toán cùng metadata trong lớp tiếp nhận. Có thể thêm `ingest_id` để định danh từng lần nhận; nó không thay thế khóa phiên bản nghiệp vụ.

Sau đó thực hiện:

1. Kiểm tra các trường bắt buộc, kiểu tiền và tập trạng thái hợp lệ.
2. Phát hiện trường hợp cùng khóa phiên bản có nội dung nghiệp vụ khác nhau.
3. Loại lần gửi lại của cùng phiên bản, nhưng vẫn giữ lịch sử tiếp nhận ở lớp nguồn nếu đó là hợp đồng đã chọn.
4. Xác định phiên bản mới nhất cho mỗi thanh toán theo `source_version`.
5. Chọn thanh toán thành công và khoản hoàn thành công.
6. Tạo sự kiện dòng tiền, thu là số dương, hoàn là số âm.
7. Tổng hợp theo ngày nghiệp vụ và kiểm tra trước khi công bố.

Không dùng `received_at` để phân ngày dòng tiền, vì p2 sẽ bị chuyển nhầm sang ngày 02/05. Không cộng tất cả phiên bản `SUCCEEDED` nếu hợp đồng có thể xuất hiện nhiều phiên bản thành công của cùng thanh toán.

### 7.5. Truy vấn minh họa sau khi xử lý bản sao

Giả sử `payment_versions` đã có đúng một dòng cho mỗi cặp `(payment_id, source_version)`, không còn xung đột nội dung. Truy vấn dùng cú pháp SQL phổ biến sau minh họa cách lấy trạng thái mới nhất:

```sql
WITH ranked AS (
    SELECT
        payment_id,
        source_version,
        status,
        amount_vnd,
        paid_date,
        ROW_NUMBER() OVER (
            PARTITION BY payment_id
            ORDER BY source_version DESC
        ) AS version_rank
    FROM payment_versions
)
SELECT
    payment_id,
    source_version,
    status,
    amount_vnd,
    paid_date
FROM ranked
WHERE version_rank = 1;
```

Cần kiểm tra cú pháp và kiểu dữ liệu tương ứng với engine đang dùng. Điều kiện đầu vào “không còn xung đột cùng khóa phiên bản” là quan trọng: nếu nó không đúng, `ROW_NUMBER` không tự giải quyết được vấn đề dữ liệu.

## 8. Kết quả tự đối chiếu của dự án

Đừng đọc các con số dưới đây như dữ liệu để ghi cứng vào chương trình. Hãy dùng chúng để kiểm tra kết quả tính từ nguồn.

### 8.1. Số lượng và trạng thái

| Lớp hoặc tập dữ liệu | Số dòng kỳ vọng | Giải thích |
|---|---:|---|
| Lần tiếp nhận thanh toán | 6 | Có một lần gửi lại của p2 |
| Phiên bản thanh toán duy nhất | 5 | p1: 1; p2: 1; p3: 2; p4: 1 |
| Trạng thái mới nhất của thanh toán | 4 | Mỗi payment_id một dòng |
| Thanh toán thành công hiện tại | 3 | p1, p2, p3 |
| Khoản hoàn thành công | 1 | r1 |
| Sự kiện dòng tiền đã chuẩn hóa | 4 | Ba khoản thu và một khoản hoàn |

### 8.2. Số tiền

| Ngày nghiệp vụ | Thu, VND | Hoàn, VND | Dòng tiền thuần, VND |
|---|---:|---:|---:|
| 01/05/2026 | 300000 | 0 | 300000 |
| 02/05/2026 | 150000 | 0 | 150000 |
| 03/05/2026 | 0 | 20000 | -20000 |
| Tổng | 450000 | 20000 | 430000 |

Tổng này mô tả chỉ tiêu đã định nghĩa cho toàn bộ bộ dữ liệu sau khi tiếp nhận đủ. Trước khi p2 đến, đầu ra tạm thời của ngày 01/05 chưa thể có đủ 300000. Pipeline cần thể hiện việc dữ liệu đến muộn và cập nhật lại ngày đó, thay vì giả định lần chạy đầu là số liệu cuối cùng.

Bảng tổng hợp nên giữ riêng tiền thu và tiền hoàn hoặc có tài liệu rõ cách diễn giải số âm. Không gọi chỉ tiêu này là lợi nhuận vì chưa có chi phí và những thành phần liên quan.

## 9. Các thử nghiệm bắt buộc trước khi mở rộng

| Thử nghiệm | Cách gây tình huống | Kết quả mong đợi |
|---|---|---|
| Chạy lại | Chạy hai lần với cùng bộ nguồn | Bảng phục vụ và tổng tiền giữ nguyên |
| Đến muộn | Nạp p2 sau các thanh toán ngày 02/05 | Ngày 01/05 được bổ sung đúng, không chuyển ngày |
| Sai kiểu | Thay một giá trị tiền bằng chuỗi không hợp lệ trong bản dữ liệu thử riêng | Lỗi được phát hiện; không âm thầm đổi thành 0 |
| Xung đột phiên bản | Tạo thêm p2 phiên bản 1 với số tiền khác trong ca thử riêng | Kiểm tra thất bại hoặc cách ly có cảnh báo rõ |
| Dừng giữa chừng | Dừng sau tiếp nhận, trước công bố | Lần chạy lại phục hồi mà không nhân số liệu |
| Backfill | Xây lại riêng ngày 01/05 từ đầu vào phù hợp | Chỉ phạm vi yêu cầu được thay thế; tổng đúng |
| Thay đổi code | Cố ý sửa nhầm dấu của khoản hoàn trên nhánh thử | Kiểm tra nghiệp vụ phát hiện sai |

Các ca tạo dữ liệu lỗi là những thử nghiệm riêng; không cộng chúng vào bộ dữ liệu chuẩn rồi so với tổng 430000. Mỗi ca cần ghi đầu vào, kỳ vọng và cách đưa môi trường về trạng thái xác định.

Khi bắt đầu học dbt, chuyển các kiểm tra khóa, giá trị bắt buộc, quan hệ và đối soát phù hợp vào dự án biến đổi. Khi học điều phối, đưa các phép kiểm tra quan trọng thành điều kiện trước công bố. Khi học Spark, chạy lại logic trên bộ dữ liệu chuẩn trước khi tăng kích thước.

## 10. Cách mở rộng dự án mà vẫn học được điều mới

### 10.1. Từ bảng hiện tại sang dữ liệu lịch sử

Thêm một yêu cầu cần tái hiện báo cáo tại một thời điểm tiếp nhận trong quá khứ. Khi đó, không thể chỉ giữ trạng thái mới nhất nếu muốn biết lúc ấy hệ thống đã biết những gì.

Bài học cần rút ra là sự khác nhau giữa lịch sử nghiệp vụ, lịch sử tiếp nhận và lịch sử phiên bản mô hình. Chỉ thêm lịch sử khi đã xác định câu hỏi cần trả lời, tránh lưu nhiều bản sao mà không hiểu cách sử dụng.

### 10.2. Từ dữ liệu nhỏ sang dữ liệu lớn

Sinh dữ liệu tổng hợp có quy mô lớn hơn nhưng vẫn duy trì khóa và quy tắc nghiệp vụ rõ ràng. Nếu nhân bản bộ dữ liệu để tăng kích thước, phải tạo namespace hoặc khóa mới cho từng bản sao khi muốn mô phỏng các thực thể độc lập.

Sao chép nguyên khóa nhiều lần chỉ tạo thêm bản sao cùng sự kiện; một pipeline loại trùng đúng có thể cho kết quả tiền không đổi. Đây là một lỗi thường làm bài đo hiệu năng mất ý nghĩa.

Đo số dòng đọc/ghi, thời gian, bộ nhớ hoặc tài nguyên phù hợp, đồng thời kiểm tra tổng tiền theo quy tắc sinh dữ liệu. Một lần chạy nhanh hơn nhưng sai kết quả không phải cải thiện.

### 10.3. Từ theo lô sang cập nhật liên tục

Phát các dòng nguồn theo thứ tự tiếp nhận, cố ý gửi lại p2 và đưa một phiên bản cũ đến sau phiên bản mới. Theo dõi bảng trạng thái mới nhất và bảng tổng hợp.

Nếu dùng `source_version` để bảo vệ thứ tự, bản cũ đến sau không được ghi đè bản mới. Cần diễn tập khởi động lại từ checkpoint và kiểm tra hiệu ứng ở đích. Sau đó mới thử thêm cửa sổ thời gian, sự kiện đến muộn quá ngưỡng và chính sách sửa đầu ra.

### 10.4. Từ một người dùng sang người khác có thể chạy

Nhờ một người khác hoặc dùng một môi trường sạch để làm đúng hướng dẫn từ đầu. Mọi thao tác thủ công bị bỏ sót đều là thông tin cần đưa lại vào tài liệu hoặc chương trình thiết lập.

Nếu chưa có người khác hỗ trợ, có thể tạo thư mục làm việc mới, chỉ lấy những tệp đã quản lý phiên bản và thử chạy theo tài liệu. Đừng sao chép các tệp cấu hình chứa bí mật vào kho mã để việc tái tạo trở nên dễ hơn.

## 11. Kế hoạch học hằng tuần theo bằng chứng

Không cần quy định mọi người học cùng số giờ. Có thể dùng một chu kỳ lặp:

1. Chọn một vấn đề nhỏ, chẳng hạn xử lý bản sao cùng phiên bản.
2. Đọc hoặc học phần kiến thức tối thiểu để giải quyết nó.
3. Viết dữ liệu có trường hợp đúng và trường hợp sai.
4. Triển khai, chạy và giải thích kết quả.
5. Ghi một quyết định, một hạn chế và bước tiếp theo.

Một bản theo dõi tiến độ có thể gồm:

| Kỹ năng | Bằng chứng đã có | Điều còn thiếu | Việc tiếp theo |
|---|---|---|---|
| Loại trùng | p2 không bị cộng hai lần | Chưa kiểm tra cùng khóa khác nội dung | Thêm ca xung đột phiên bản |
| Backfill | Xây lại được toàn bộ | Chưa chạy theo phạm vi ngày | Thêm tham số và kiểm tra phạm vi ghi |
| Quan sát | Có thời gian và số dòng | Chưa biết dữ liệu trễ từ nguồn bao lâu | Ghi mốc tiếp nhận, công bố và phép đo độ mới |

Mỗi buổi thực hành nên kết thúc bằng một đầu ra kiểm tra được, dù nhỏ. Số lượng video đã xem hoặc số công cụ đã cài là tín hiệu hoạt động học, nhưng chưa đủ thể hiện năng lực làm việc với dữ liệu.

## 12. Hồ sơ dự án cần cho người đọc hiểu điều gì?

Một dự án thực hành có thể dùng để trình bày năng lực khi nó giúp người khác đánh giá được:

- Bài toán, phạm vi, giả định và chỉ tiêu đầu ra.
- Schema nguồn, khóa, grain, đơn vị và các mốc thời gian.
- Sơ đồ các bước và nơi lưu dữ liệu.
- Cách chạy, phiên bản môi trường và cấu hình mẫu.
- Những lỗi đã mô phỏng, phép kiểm tra và kết quả đối soát.
- Cách phục hồi, backfill và giới hạn còn tồn tại.
- Một vài quyết định có đánh đổi, chẳng hạn vì sao chưa cần Spark ở phiên bản đầu.

Không cần mô tả dự án nhỏ như một nền tảng sản xuất quy mô lớn. Một báo cáo rõ rằng “đã kiểm tra trên một máy với dữ liệu tổng hợp, chưa kiểm tra lỗi nhiều nút” giúp người đọc hiểu đúng mức độ bằng chứng.

## 13. Bài tập tự kiểm tra

### Bài 1: Chọn bước học tiếp theo

Bạn đã viết SQL tính được tổng 430000, nhưng chạy pipeline lần thứ hai thì tổng tăng. Bạn đang định cài bộ điều phối để chạy tự động mỗi giờ.

Hãy xác định kỹ năng cần xử lý trước, một thử nghiệm để tìm lỗi và lý do việc thêm lịch chạy chưa giải quyết vấn đề.

### Bài 2: Giải thích lựa chọn môi trường

Một máy cá nhân chỉ đủ tài nguyên cho một cơ sở dữ liệu và một chương trình nhỏ. Người học muốn thực hành grain, dữ liệu muộn, dbt, Spark và xử lý sự kiện.

Hãy đề xuất thứ tự thực hành để vẫn tiến bộ, nêu phần có thể mô phỏng bằng tệp và phần chỉ được kết luận sau khi có môi trường tương ứng.

### Bài 3: Đọc đúng bằng chứng tái tạo

Một dự án chạy tốt trên máy tác giả. README không ghi phiên bản, thư viện được cài toàn cục, mật khẩu nằm trong code và không có bộ dữ liệu mẫu.

Hãy nêu các thay đổi cần thực hiện để người khác có thể chạy an toàn và kiểm tra đúng kết quả, theo thứ tự ưu tiên hợp lý.

## 14. Gợi ý tự đối chiếu

**Bài 1:** Cần xử lý tính lặp an toàn và cách ghi đích. So sánh số dòng, khóa sự kiện và tổng tiền trước/sau lần chạy lại; xác định append có nạp lại cùng bản ghi hay không, và kiểm tra ranh giới checkpoint. Bộ điều phối chỉ giúp chạy theo lịch hoặc quản lý trạng thái tác vụ; nếu thao tác ghi chưa an toàn, tự động hóa sẽ lặp lại lỗi nhanh hơn.

**Bài 2:** Bắt đầu bằng SQL, mô hình hóa và pipeline theo lô trên dữ liệu nhỏ. Mô phỏng bản sao, thứ tự tiếp nhận và dữ liệu muộn qua các tệp có metadata; học cách đối soát và chạy lại trước. Thêm dbt khi engine và adapter phù hợp, sau đó điều phối theo nhu cầu. Có thể học khái niệm Spark hoặc luồng dữ liệu trước, nhưng bằng chứng về hành vi xử lý phân tán, checkpoint của công cụ cụ thể và vận hành nhiều dịch vụ chỉ có sau khi thực hành trong môi trường tương ứng.

**Bài 3:** Trước hết loại bỏ thông tin truy cập khỏi code và xử lý thông tin đã bị lộ theo hoàn cảnh thực tế. Tạo cấu hình mẫu không nhạy cảm, tài khoản thực hành phù hợp và dữ liệu tổng hợp có kết quả chuẩn. Ghi runtime, engine, phụ thuộc và cách cài lại trong môi trường riêng; bổ sung lệnh chạy, phép kiểm tra và quy trình khởi tạo. Cuối cùng thử từ môi trường sạch để xác nhận tài liệu đủ dùng, thay vì chỉ khẳng định đã chạy trên máy tác giả.

## 15. Ghi nhớ

Lộ trình kỹ thuật dữ liệu nên tiến từ tính đúng và khả năng giải thích đến tự động hóa, mở rộng và vận hành. SQL, Python, mô hình dữ liệu và Git tạo nền; dbt, Spark, bộ điều phối và công cụ DataOps giải quyết các yêu cầu cụ thể trên nền đó.

Một môi trường thực hành tốt không cần nhiều thành phần. Nó cần đầu vào xác định, phiên bản rõ, cấu hình an toàn, kết quả có thể đối chiếu, cách chạy lại và bằng chứng phục hồi. Khi dự án nhỏ đáp ứng được những điều này, việc mở rộng sang warehouse, lakehouse và xử lý liên tục sẽ có cơ sở để đánh giá đúng hơn.