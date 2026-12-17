# Quản lý schema evolution và thay đổi partition

Một nguồn thêm cột, đổi kiểu hoặc đổi tên trường không chỉ tác động lúc nạp. Reader cũ, truy vấn BI, mô hình dbt và job Spark có thể hiểu dữ liệu khác nhau. Tương tự, đổi cách phân vùng từ tháng sang ngày có thể cải thiện truy vấn mới nhưng không tự làm tệp cũ được tổ chức lại.

Trong lakehouse, schema và partition là metadata được quản lý qua định dạng bảng, catalog và engine. Khả năng thay đổi phụ thuộc đúng phiên bản và giao diện đang dùng. Data Engineer cần nối việc thay đổi với hợp đồng dữ liệu, kiểm tra chất lượng, lineage, triển khai DataOps và kế hoạch phục hồi, cho cả luồng theo lô lẫn thời gian thực.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Phân biệt thay đổi cấu trúc với thay đổi nghĩa của dữ liệu.
- Đánh giá thêm, đổi tên, đổi kiểu và bỏ trường theo chiều tương thích.
- Giải thích vai trò của định danh trường và metadata trong những nền tảng có hỗ trợ.
- Phân biệt thay partition spec với viết lại dữ liệu lịch sử.
- Thiết kế kế hoạch mở rộng, chuyển đổi và kết thúc giao diện cũ.
- Kiểm chứng nhiều reader/writer, truy vấn lịch sử và độ đúng sau thay đổi.

## 2. Schema evolution không chỉ là làm cho lệnh ghi chạy được

**Schema evolution** là quản lý sự thay đổi schema qua thời gian để dữ liệu và các chương trình liên quan vẫn được đọc/ghi theo quy tắc đã xác định. Schema gồm tên, kiểu, cấu trúc và các điều kiện liên quan; hợp đồng còn cần grain, đơn vị, ý nghĩa và thời gian.

Một thay đổi kiểu có thể bị chặn rõ ràng. Một thay đổi đơn vị từ đồng sang nghìn đồng mà giữ nguyên kiểu số có thể nguy hiểm hơn vì mọi lệnh vẫn chạy.

| Loại thay đổi | Ví dụ | Câu hỏi cần làm rõ |
|---|---|---|
| Thêm trường | Thêm `sales_channel` | Dữ liệu cũ có giá trị gì? Reader cũ có bỏ qua được không? |
| Đổi tên | `amount` thành `gross_amount` | Có thật cùng nghĩa không? Engine nhận diện trường bằng gì? |
| Đổi kiểu | Số nguyên nhỏ sang kiểu lớn hơn | Reader/writer hỗ trợ không, có mất nghĩa không? |
| Đổi cấu trúc | Tách địa chỉ thành nhiều trường | Ánh xạ cũ/mới và null ra sao? |
| Bỏ trường | Ngừng cung cấp một thuộc tính | Ai còn dùng? Lịch sử và quyền/lưu giữ ra sao? |
| Đổi nghĩa | Giữ tên nhưng đổi đơn vị hoặc quy tắc | Có cần trường/phiên bản sản phẩm mới và tính lại không? |

Một tùy chọn tự hợp nhất schema không thay thế thỏa thuận về các câu hỏi này.

## 3. Tương thích phải xét cả chiều đọc và ghi

### 3.1. Những tổ hợp cần đánh giá

| Tình huống | Câu hỏi |
|---|---|
| Reader cũ đọc dữ liệu mới | Nó có hiểu trường, kiểu và cấu trúc mới không? |
| Reader mới đọc dữ liệu cũ | Thiếu trường có được biểu diễn đúng không? |
| Writer cũ ghi vào bảng đã đổi | Nó có còn tạo dữ liệu hợp lệ, có làm mất trường mới không? |
| Writer mới ghi dữ liệu trong lúc reader cũ hoạt động | Có phiên bản giao thức hoặc tính năng nào bị reader cũ không hỗ trợ? |
| Truy vấn snapshot cũ | Schema nào được dùng và engine diễn giải thế nào? |

Các thuật ngữ tương thích ngược/thuận cần được định nghĩa theo hướng này trong dự án để tránh hai nhóm hiểu khác nhau.

### 3.2. Không chỉ engine chính

Cần xem connector, adapter, công cụ xuất dữ liệu, consumer streaming, môi trường nạp bù và những job ít chạy. Một query Spark thành công không chứng minh engine BI hoặc đường xuất tệp vẫn hiểu đúng kiểu timestamp và decimal.

Có thể cần thời gian chạy song song hai giao diện. Nếu không thể bảo đảm mọi consumer đổi cùng lúc, tránh một lần đổi phá vỡ tất cả rồi chờ sửa sau.

## 4. Thêm trường: xử lý dữ liệu cũ và giá trị mặc định

Giả sử thêm `sales_channel` vào bảng đơn.

Các lựa chọn cho dữ liệu cũ có thể là:

- Null với nghĩa chưa biết theo hợp đồng.
- Giá trị “không xác định” được quản lý trong mô hình.
- Backfill từ một nguồn có bằng chứng đủ.
- Giá trị mặc định nếu thật sự có nghĩa nghiệp vụ với toàn phạm vi đó.

Không tự đặt mọi đơn cũ là `web` chỉ vì nguồn mới hiện tại là web. Một giá trị không null nhưng sai nghĩa có thể khó phát hiện hơn một giá trị thiếu được theo dõi.

Default khi ghi bản ghi mới và cách reader biểu diễn trường vắng ở tệp cũ không nhất thiết là cùng cơ chế. Một số hệ thống có khả năng mặc định riêng; phải kiểm tra đúng engine và phiên bản. Không suy thêm một default hôm nay sẽ sửa vật lý mọi tệp lịch sử.

Nếu trường mới bắt buộc, có thể cần mở rộng schema cho phép chuyển tiếp, backfill, xác minh rồi mới tăng ràng buộc. Tăng `NOT NULL` ngay khi dữ liệu cũ còn thiếu có thể làm ghi/đọc không đáp ứng điều kiện mong muốn.

## 5. Đổi tên, định danh trường và kiểu dữ liệu

### 5.1. Đổi tên không phải luôn là xóa cột cũ rồi thêm cột mới

Một số định dạng hoặc cơ chế ánh xạ nhận diện trường bằng định danh ổn định, giúp phân biệt tên hiển thị với cột logic. Khi tất cả thành phần hỗ trợ, đổi tên có thể giữ liên hệ với dữ liệu đã ghi.

Những hệ thống khác có cách ánh xạ khác, hoặc cần bật tính năng/giao thức cụ thể. Không sửa tên trong catalog hoặc đổi tên trường vật lý bằng tay rồi giả định mọi reader vẫn hiểu cùng cột.

Nếu dùng cách thêm trường mới và chuyển dữ liệu, cần xác định quy tắc null, thời gian duy trì cả hai và cách chống chúng lệch nhau. Đừng để hai cột cùng nghĩa nhưng writer chỉ cập nhật một cột vô thời hạn.

### 5.2. Mở rộng kiểu cần được xác nhận

Chuyển kiểu số để chứa miền lớn hơn có thể được hỗ trợ trong một số cặp kiểu/nền tảng. Tuy nhiên, không phải mọi sự “rộng hơn” theo cảm giác đều tương thích.

| Chuyển đổi | Rủi ro cần kiểm tra |
|---|---|
| Số nguyên sang số nguyên rộng hơn | Reader cũ, connector và giới hạn kiểu downstream |
| Decimal đổi precision/scale | Làm tròn, tràn, đơn vị và cách ghi/đọc |
| Chuỗi sang số | Mã có số 0 đầu, ký tự không hợp lệ, giá trị lớn |
| Số sang chuỗi | So sánh, sort, join và ngữ nghĩa phép toán đổi |
| Timestamp đổi cách biểu diễn | Instant/giờ địa phương, múi giờ và độ chính xác |
| Struct/mảng đổi trường con | Quy tắc ánh xạ và reader lồng có hỗ trợ không? |

Thay đổi timestamp từ mili giây sang micro giây không chỉ là có thêm chữ số nếu pipeline hiểu sai đơn vị. Thay tiền thập phân bằng số thực cũng có thể tạo sai khác làm tròn không được chấp nhận.

### 5.3. Bỏ trường và tái sử dụng tên

Bỏ trường khỏi giao diện hiện tại không tự xóa byte khỏi mọi phiên bản lịch sử, bản sao hoặc cache. Phải có kế hoạch vòng đời riêng nếu mục tiêu liên quan xóa nội dung.

Tái sử dụng tên cũ cho một khái niệm khác có thể khiến job cũ chạy nhưng trả nghĩa mới. Hãy dùng tên hoặc phiên bản rõ, xem các định danh trường của nền tảng và công bố thay đổi cho các phụ thuộc trong phạm vi trách nhiệm.

## 6. Ví dụ quản lý các phiên bản schema

### 6.1. Schema ban đầu

Giả sử bảng đơn có:

```text
source_system: chuỗi
order_id: chuỗi
order_created_at: instant theo quy ước được công bố
amount: decimal(12, 2), cùng đơn vị và thành phần theo hợp đồng
```

Một dòng là một đơn trong một nguồn, ở phiên bản được công bố. `amount` không được coi là một chỉ số bất kỳ khác chỉ vì cùng kiểu số.

### 6.2. Các yêu cầu thay đổi

| Yêu cầu | Phân tích |
|---|---|
| Thêm `sales_channel` | Cần chính sách dữ liệu cũ, miền giá trị và writer cũ |
| Đổi `amount` thành `gross_amount` nhưng nghĩa giữ nguyên | Cần cách đổi tên/ánh xạ được mọi thành phần hỗ trợ hoặc kế hoạch chuyển tiếp |
| Giữ tên `gross_amount` nhưng chuyển từ đơn vị gốc sang nghìn đơn vị | Là thay đổi nghĩa, không chỉ schema; cần giao diện và quy đổi rõ |
| Đổi mã đơn từ chuỗi sang số | Có thể làm mất số 0 đầu hoặc namespace; cần xem có thật là đại lượng số không |

Trong bài không chỉ định một lệnh DDL chung cho mọi lakehouse, vì khả năng và cú pháp phụ thuộc định dạng bảng, catalog và engine. Thiết kế được chấp nhận phải mô tả cả hành vi đọc dữ liệu cũ lẫn cách các writer hoạt động sau đổi.

### 6.3. Quy trình mở rộng–chuyển đổi–thu gọn

```text
1. Mở rộng giao diện tương thích khi có thể.
2. Triển khai writer/biến đổi mới và kiểm tra.
3. Backfill nếu có nguồn và nhu cầu.
4. Chuyển consumer sang giao diện mới.
5. Đối chiếu, theo dõi và xác nhận không còn phụ thuộc bắt buộc.
6. Ngừng giao diện cũ theo kế hoạch.
```

Không phải thay đổi nào cũng cần giữ hai cột vật lý. Có thể dùng view, phiên bản mô hình hoặc cơ chế rename đúng của nền tảng. Mục tiêu là có đường chuyển có kiểm chứng, không tạo lặp kéo dài không có người sở hữu.

## 7. Partition và partition evolution

### 7.1. Partition là cách tổ chức dữ liệu, không phải grain

Một bảng một dòng/đơn có thể được phân vùng theo ngày tạo. Đổi phân vùng theo tháng sang ngày không tự đổi một dòng đại diện cho gì.

Ngược lại, chuyển từ thời gian UTC sang ngày nghiệp vụ địa phương có thể liên quan tới định nghĩa một cột hoặc bộ lọc. Cần tách thay đổi bố cục khỏi thay đổi nghĩa thời gian mà người dùng dựa vào.

### 7.2. Partition spec

Một spec mô tả cách đưa dữ liệu vào những đơn vị tổ chức, chẳng hạn theo một cột ngày hoặc phép biến đổi được định dạng/engine hỗ trợ. Một số hệ thống quản lý những phép biến đổi này trong metadata để người dùng lọc trên cột logic; một số cách tổ chức dựa vào cột và đường dẫn rõ.

Các phép tháng, ngày, bucket hoặc cắt tiền tố không có hỗ trợ đồng nhất ở mọi nền tảng. Phải xác minh khả năng ghi, đọc và pruning của các engine liên quan.

### 7.3. Thay spec không tự viết lại tệp cũ

Ở những nền tảng hỗ trợ partition evolution, tệp cũ có thể giữ spec cũ còn dữ liệu mới dùng spec mới. Metadata ghi đủ thông tin để engine đọc cùng một bảng logic và áp bộ lọc phù hợp từng tập tệp.

```mermaid
flowchart LR
    A[Bảng logic] --> B[Tệp cũ theo spec tháng]
    A --> C[Tệp mới theo spec ngày]
    D[Bộ lọc thời gian] --> E[Engine diễn giải metadata từng spec]
    E --> B
    E --> C
```

Khả năng coexist này là điều phải được hỗ trợ và kiểm chứng, không phải mặc định của mọi thư mục tệp hoặc định dạng bảng.

Muốn dữ liệu cũ hưởng bố cục mới, thường cần một thao tác viết lại được quản lý. Chi phí và rủi ro của nó khác một thay đổi metadata cho các lần ghi sau.

## 8. Đọc dữ liệu có nhiều spec

### 8.1. Pruning theo từng spec

Một bộ lọc ngày có thể loại theo tháng trên tệp cũ và theo ngày trên tệp mới, tùy metadata và engine. Tệp cũ có thể vẫn đọc nhiều hơn vì đơn vị tổ chức thô.

Không được suy rằng sau khi bật spec ngày, truy vấn mọi ngày lịch sử chỉ đọc đúng một phân vùng ngày. Cần xem tệp nào được ghi theo spec nào và những lớp thống kê bổ sung có bỏ qua dữ liệu được không.

### 8.2. Tên thư mục không phải nguồn thẩm quyền duy nhất

Trong bảng có quản lý, metadata và giao thức định dạng xác định tập tệp cùng spec. Tự đổi đường dẫn từ `month=...` sang `day=...` hoặc chuyển tệp giữa thư mục có thể làm metadata sai và phá snapshot.

Dùng thao tác được hỗ trợ của nền tảng. Nếu đang dùng một lake chỉ dựa trên thư mục, phải thiết kế quá trình chuyển riêng; không tự gọi nó là partition evolution có giao dịch.

### 8.3. Thời gian và null

Cần rõ phép phân vùng dùng UTC, giờ địa phương hay một cột ngày nghiệp vụ đã chuẩn hóa. Một ngày địa phương có thể chạm hai ngày UTC; bộ lọc dữ liệu vẫn cần đúng ranh giới.

Các bản ghi có khóa phân vùng null hoặc không parse được cần chính sách và theo dõi. Không đặt chúng vào một ngày mặc định có vẻ hợp lệ để tránh lỗi.

## 9. Chọn spec theo workload và vòng đời

| Đặc điểm | Điều cần cân nhắc |
|---|---|
| Truy vấn thường lọc khoảng ngắn | Đơn vị tổ chức nhỏ hơn có thể giảm phạm vi, nhưng thêm metadata/tệp |
| Dữ liệu ít mỗi ngày | Phân vùng ngày có thể tạo nhiều phần rất nhỏ |
| Một số khóa rất lệch | Phân vùng/bucket không tự chia đều mọi trường hợp |
| Nhiều cập nhật đơn cũ | Cần biết các phạm vi đích phải tìm và chi phí ghi lại |
| Nhiều writer/vi lô | Spec có thể làm số tệp tăng theo số phần được chạm |
| Truy vấn nhiều chiều | Một bố cục không tối ưu mọi bộ lọc; cần đo ưu tiên |
| Dữ liệu nguội ít đọc | Chi phí viết lại có thể lớn hơn lợi ích đọc |

Không phân vùng trực tiếp theo một mã có cardinality cực cao chỉ vì nó thường dùng trong join mà chưa ước lượng số phần và tệp. Không chọn ngày thay tháng chỉ vì “chi tiết hơn luôn tốt”.

Một thay đổi spec cần có lý do từ số đo: số tệp/byte được chọn, thời gian truy vấn, số phần nhỏ, chi phí ghi và mức phục vụ.

## 10. Viết lại lịch sử sang spec mới

### 10.1. Một quy trình có kiểm soát

1. Chọn snapshot đầu vào và phạm vi cần chuyển.
2. Xác nhận reader/writer hỗ trợ spec và schema liên quan.
3. Ghi đầu ra ứng viên qua giao thức bảng, giữ giá trị logic.
4. Kiểm tra khóa, số dòng, kiểu, thời gian và các chỉ số quan trọng.
5. Commit theo cơ chế hỗ trợ, xử lý xung đột nếu có writer khác.
6. Đo truy vấn đại diện trên bố cục mới.
7. Giữ/dọn phiên bản cũ theo retention và tham chiếu thực tế.

Không ghi lại toàn bộ lịch sử nếu chỉ một phạm vi nóng có lợi và phần còn lại chưa cần. Cần cân đối lợi ích, tài nguyên và mức ảnh hưởng tới dịch vụ đang chạy.

### 10.2. Bảo toàn ngữ nghĩa

Viết lại theo ngày phải không đổi ngày nghiệp vụ, grain hoặc giá trị tiền ngoài chủ đích. Nếu đồng thời sửa schema/logic, cần ghi rõ những phần nào thay đổi nghĩa và đối chiếu riêng.

Chuyển bố cục thuần vật lý không được tự loại bản sao nghiệp vụ hoặc bỏ null. Những thay đổi dữ liệu đó cần quy tắc và bằng chứng riêng.

### 10.3. Đồng thời và lịch sử

Một writer có thể tạo thêm dữ liệu trong phạm vi đang viết lại. Cần dùng cơ chế kiểm soát commit/xung đột, không thay cả thư mục từ snapshot cũ rồi bỏ mất thay đổi mới.

Tệp cũ có thể còn được snapshot hoặc consumer sử dụng. Dọn sớm làm mất time travel hoặc phục hồi. Đổi spec không đồng nghĩa được phép xóa lịch sử ngay lập tức.

## 11. Ví dụ định lượng partition evolution

### 11.1. Dữ kiện học tập

Một hệ thống giả định hỗ trợ đồng thời các spec trong cùng bảng:

- P0 phân vùng theo **tháng UTC** của `event_at`.
- P1 phân vùng theo **ngày UTC** của cùng cột.
- Tháng 05/2026 có 60 GB dữ liệu theo P0.
- Tháng 06/2026 có 60 GB dữ liệu theo P0.
- Tháng 07/2026 được ghi bằng P1, mỗi ngày đúng 2 GB, đủ 31 ngày: 62 GB.
- Giả sử truy vấn chỉ bỏ được theo partition spec, chưa có bỏ qua tệp/nhóm hoặc cache bổ sung.
- Mọi số GB đo cùng ranh giới payload. Khi viết lại, schema, codec và tổng byte logic theo mô hình giữ nguyên.

Đây là mô hình số học, không phải mức đọc được bảo đảm của một sản phẩm cụ thể.

### 11.2. Trước viết lại

Truy vấn một ngày 15/06 chạm partition tháng 06, nên mô hình đọc 60 GB. Truy vấn ngày 15/07 chạm đúng partition ngày, đọc 2 GB.

P1 đã được áp dụng cho tháng 07 không tự làm tháng 06 có 30 partition ngày. Dữ liệu cũ vẫn mang P0.

### 11.3. Sau viết lại riêng tháng 06

Giả sử chia tháng 06 thành 30 ngày đều 2 GB, query 15/06 còn đọc 2 GB:

```text
Giảm byte mô hình = 60 - 2 = 58 GB
Tỷ lệ giảm = 58 / 60 × 100% ≈ 96,67%
```

Viết lại cần đọc 60 GB và ghi 60 GB, tức 120 GB công việc payload theo mô hình. Nếu giữ cả tệp tháng 06 cũ và mới, riêng phần đó tạm có 120 GB payload.

Toàn bảng ban đầu là `60 + 60 + 62 = 182 GB`. Khi thêm bản tháng 06 mới mà bản cũ còn giữ, payload cùng tồn tại là `182 + 60 = 242 GB`, chưa gồm metadata, bản sao và dữ liệu tạm khác.

### 11.4. Giới hạn kết luận

Không suy thời gian hoặc tổng chi phí giảm đúng 96,67%. Đó chỉ là byte đọc mô hình cho truy vấn ngày đã chọn. Còn CPU, lập kế hoạch, commit, đồng thời, số tệp và các truy vấn khác.

Nếu tháng 06 rất ít được đọc, công việc viết lại có thể chưa đáng ưu tiên. Nếu có thống kê tốt giúp bỏ qua tệp ngay trên P0, lợi ích thực có thể khác mô hình. Cần đo workload cụ thể.

## 12. Phối hợp schema và partition trong triển khai

### 12.1. Tránh thay nhiều thứ mà mất khả năng giải thích

Đổi kiểu timestamp, đổi múi giờ, đổi spec và đổi codec cùng lúc có thể làm khó xác định nguyên nhân khác biệt. Có thể triển khai từng bước khi phù hợp, hoặc giữ kế hoạch đối chiếu đủ để tách các tác động.

Không nhất thiết mọi thay đổi phải là một đợt riêng. Mục tiêu là hiểu và kiểm chứng được điều đã đổi, với khả năng quay lại hoặc xử lý khi thất bại.

### 12.2. Writer cũ còn hoạt động

Một job ít chạy có thể vẫn ghi schema/spec cũ. Cần biết nền tảng có chấp nhận và diễn giải chúng theo giao thức không, hay phải chặn/ngừng writer trước đổi.

Nếu bật tính năng làm tăng yêu cầu giao thức, kiểm tra mọi reader và writer trước khi công bố. Đừng chỉ nâng engine chính rồi phát hiện một consumer quan trọng không đọc được snapshot mới.

### 12.3. Vai trò của dbt và Spark

Spark có thể thực hiện thay đổi hoặc viết lại qua connector/engine được hỗ trợ. Các mô hình dbt có thể phụ thuộc tên, kiểu, schema và cấu hình materialization. Phải đánh giá cả mã khai báo lẫn hành vi nền tảng.

Một cấu hình `SELECT *` có thể khiến trường mới lan ra đầu ra ngoài dự kiến. Một mô hình tăng dần có thể cần chuyển đổi khi kiểu hoặc partition thay; chạy lại cùng lệnh không tự bảo đảm lịch sử đã được cập nhật.

### 12.4. Metadata, lineage và DataOps

Ghi phiên bản schema/spec, snapshot đầu vào/đầu ra, mã logic, phạm vi và kết quả kiểm tra. Dùng lineage để tìm consumer chịu ảnh hưởng và người sở hữu liên quan.

Theo dõi lỗi parse/ghi, null mới, kiểu bị ép, số tệp, byte đọc, thời gian truy vấn và xung đột commit. Khi phát hiện, cần biết đang đọc phần dữ liệu theo spec/schema nào để điều tra đúng.

## 13. Tiêu chí nghiệm thu thay đổi

| Nhóm | Bằng chứng cần có |
|---|---|
| Tương thích | Những reader/writer bắt buộc chạy đúng các thao tác thực tế |
| Schema | Kiểu, null, giá trị mặc định và trường lồng được giữ nghĩa |
| Đổi tên | Không mất trường hoặc tạo hai trường không nhất quán ngoài kế hoạch |
| Partition | Tệp cũ/mới được đọc đúng, bộ lọc không bỏ sót hoặc nhân dữ liệu |
| Giá trị | So khóa, số dòng logic, tiền/thời gian và các nhóm quan trọng |
| Hiệu năng | Kế hoạch, byte/tệp đọc, thời gian và chi phí ở tải đại diện |
| Đồng thời | Không mất thay đổi khi writer hoặc bảo trì cùng chạy |
| Lịch sử | Snapshot cần giữ còn đọc được trong phạm vi được cam kết |
| Phục hồi | Cách xử lý lỗi giữa chừng, ngừng writer và phiên bản quay lại được thử phù hợp |

Khóa và số dòng không đủ cho mọi chuyển đổi kiểu. Một amount bị làm tròn hoặc một timestamp lệch múi giờ có thể giữ nguyên số dòng. Cần các giá trị và trường hợp biên có khả năng phân biệt lỗi.

## 14. Bài tập thực hành

### 14.1. Đề bài

Dùng mô hình tháng 05–07 ở phần 11. Đồng thời, bảng muốn thêm `sales_channel` và đổi tên `amount` thành `gross_amount` với nghĩa giữ nguyên.

Trả lời:

1. Sau khi dữ liệu mới dùng P1, query ngày 15/06 và 15/07 đọc bao nhiêu GB theo giả định?
2. Nếu viết lại riêng tháng 06, byte đọc cho 15/06, công việc đọc+ghi và payload tạm toàn bảng là bao nhiêu?
3. Có cần viết lại tháng 05 chỉ vì P1 đã được chọn cho dữ liệu mới không?
4. Thêm `sales_channel` cho dữ liệu cũ nên được quyết định thế nào, thay vì gán mọi dòng một kênh ngẫu nhiên?
5. Đổi tên `amount` cần kiểm chứng những thành phần nào?
6. Nếu một writer cũ không hỗ trợ tính năng schema mới vẫn chạy hằng tuần, cần xử lý gì trước triển khai?
7. Nêu ba kiểm tra tính đúng và hai số đo hiệu năng.

### 14.2. Phần tự đối chiếu

**Câu 1:** 15/06 đọc 60 GB theo P0; 15/07 đọc 2 GB theo P1. Không giả định bố cục cũ tự đổi.

**Câu 2:** Sau chuyển, 15/06 đọc 2 GB; viết lại đọc+ghi 120 GB; nếu giữ cũ và mới, toàn bảng có 242 GB payload trong mô hình. Đây không phải tổng dung lượng hạ tầng đã gồm mọi overhead.

**Câu 3:** Không bắt buộc chỉ vì tên spec mới xuất hiện. Cần nhu cầu hiệu năng, khả năng đọc và chi phí có cơ sở. Có thể giữ nhiều spec nếu nền tảng và reader hỗ trợ đúng.

**Câu 4:** Xác định có nguồn để backfill không; nếu chưa biết thì dùng null/trạng thái phù hợp theo hợp đồng; nếu có default phải có nghĩa nghiệp vụ được chấp nhận. Đo và theo dõi phần thiếu, không tự tạo dữ kiện.

**Câu 5:** Định dạng bảng, cơ chế ánh xạ trường, catalog, mọi engine/connector đọc ghi, mô hình SQL, BI và nạp bù. Giữ nguyên nghĩa không tự giữ tương thích khi tên giao diện đổi.

**Câu 6:** Nâng/chuyển writer, cung cấp giao diện chuyển tiếp được hỗ trợ hoặc ngừng nó theo kế hoạch trước khi tính năng gây bất tương thích được công bố. Phải thử đường ghi và dữ liệu của writer, không chỉ kiểm tra phiên bản trên giấy.

**Câu 7:** Đối chiếu khóa/số dòng logic; tiền và kiểu thập phân; timestamp/ngày/múi giờ; null/default; đọc cùng kết quả qua nhiều spec. Hiệu năng có thể gồm byte/tệp đọc, thời gian lập kế hoạch và query, công việc ghi lại hoặc commit. Chọn theo workload thật và điều kiện thử có thể so sánh.

## 15. Câu hỏi tự kiểm tra

- Tại sao một thay đổi giữ tên và kiểu cột vẫn có thể phá hợp đồng dữ liệu?
- Định danh trường ổn định hỗ trợ đổi tên trong những điều kiện nào, và vì sao vẫn phải thử reader/writer?
- Default cho lần ghi mới khác cách đọc trường vắng ở tệp cũ thế nào?
- Khi nào đổi partition spec chỉ thay metadata cho các lần ghi sau, và khi nào cần viết lại lịch sử?
- Vì sao đổi tên thư mục không phải cách chuyển spec an toàn cho bảng có quản lý?
- Những biến nào cần giữ để biết cải thiện hiệu năng đến từ spec thay vì codec, cache hoặc dữ liệu khác?

Schema và partition cần được quản lý như các hợp đồng có phiên bản. Khi phân biệt cấu trúc, nghĩa, khả năng tương thích và bố cục vật lý, Data Engineer có thể phát triển lakehouse theo nhu cầu mới mà vẫn giữ dữ liệu cũ đọc được, đầu ra đúng và thay đổi có thể kiểm chứng.