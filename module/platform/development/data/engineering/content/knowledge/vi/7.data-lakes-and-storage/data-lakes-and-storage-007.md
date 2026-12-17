# Xử lý nhiều tệp nhỏ, compaction và dữ liệu bị phân mảnh

Một bảng lake có thể không quá lớn về dung lượng nhưng vẫn lập kế hoạch chậm vì chứa hàng trăm nghìn tệp nhỏ. Một lần cập nhật khác có thể khiến truy vấn phải kết hợp nhiều tệp dữ liệu và thông tin xóa. Thêm worker chưa chắc giải quyết được nếu phần lớn thời gian nằm ở metadata, mở tệp hoặc xử lý nhiều đơn vị quá nhỏ.

Trong Data Engineering, compaction và bảo trì bố cục dữ liệu giúp giảm công việc đọc, nhưng cũng tạo thêm công việc ghi và trách nhiệm công bố. Chúng cần được thiết kế cùng luồng nạp theo lô hoặc thời gian thực, kho dữ liệu hoặc lakehouse, engine như Spark, các mô hình dùng dbt, kiểm tra chất lượng, lineage và DataOps. Không nên xem gộp tệp là một thao tác dọn thư mục đơn giản.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Giải thích nguyên nhân tạo nhiều tệp nhỏ và các dạng phân mảnh.
- Đọc các số đo để biết tệp nhỏ có thực sự là vấn đề của workload không.
- Phân biệt compaction, sắp xếp lại dữ liệu, chống trùng và dọn tệp cũ.
- Chọn phạm vi, thời điểm và mục tiêu compaction có cơ sở.
- Thiết kế việc ghi lại và commit an toàn khi có nhiều bên ghi.
- Ước tính số tệp, byte đọc/ghi và dung lượng tạm theo giả định rõ ràng.

## 2. Tệp nhỏ có chi phí gì?

### 2.1. Chi phí không chỉ tỷ lệ với byte

Một lần truy vấn có thể cần:

- Tra metadata để xác định những tệp thuộc phiên bản bảng.
- Liệt kê hoặc đọc metadata theo cơ chế của hệ thống.
- Lập kế hoạch tác vụ và mở các tệp liên quan.
- Đọc footer, thống kê hoặc phần cấu trúc.
- Điều phối tác vụ, lấy dữ liệu và ghép kết quả.

Một triệu tệp chứa tổng 1 TB không tạo cùng công việc với vài nghìn tệp có cùng tổng byte. Nhưng cũng không được giả định mỗi tệp chắc chắn tạo đúng một request hoặc một task: cache, gộp tác vụ và cơ chế engine có thể làm khác.

Cần đo các thao tác thực tế, thời gian lập kế hoạch, số tệp đã chọn và mức sử dụng tài nguyên.

### 2.2. Tệp lớn cũng có giới hạn

Gộp tất cả dữ liệu thành một tệp có thể giảm số lần mở, nhưng có thể hạn chế song song, tăng chi phí cập nhật và làm đọc nhiều hơn cho truy vấn chọn lọc, tùy định dạng và reader.

Mục tiêu không phải “ít tệp nhất”. Cần số lượng và kích thước phù hợp với phạm vi truy vấn, dạng dữ liệu, khả năng đọc song song và tần suất thay đổi.

## 3. Nguồn gốc của tệp nhỏ

| Nguyên nhân | Cơ chế tạo tệp |
|---|---|
| Vi lô chạy rất thường xuyên | Mỗi lần commit tạo thêm một tập tệp dù dữ liệu mới ít |
| Nhiều writer | Mỗi writer có thể ghi một hoặc nhiều tệp trong phạm vi nó xử lý |
| Nhiều phân vùng được chạm | Một vi lô nhỏ bị chia tiếp thành nhiều phần rất nhỏ |
| Phân vùng quá chi tiết | Nhiều tổ hợp khóa có ít dữ liệu |
| Dữ liệu trễ | Nhiều lần ghi bổ sung vào những phân vùng cũ |
| Cập nhật hoặc xóa | Tạo tệp thay thế, phần thay đổi hoặc thông tin xóa theo cơ chế bảng |
| Thử lại không đúng | Có thể để tệp không tham chiếu hoặc thậm chí ghi trùng nghiệp vụ |
| Thiếu bảo trì | Tệp và metadata tích lũy sau nhiều lần nạp |

Một bảng phân vùng theo ngày, khách hàng và nguồn có thể có rất nhiều nhóm nhỏ nếu cardinality lớn. Thay số worker đơn thuần không sửa quyết định phân vùng đó.

Không mặc định số task ghi bằng số tệp cuối. Một task có thể chạm nhiều phân vùng hoặc ghi nhiều tệp; engine và writer có thể chia/gộp theo cách riêng. Cần xem thống kê đầu ra thực.

## 4. Phân mảnh có nhiều nghĩa

### 4.1. Phân mảnh thành nhiều tệp

Dữ liệu của một phạm vi nằm trong nhiều tệp nhỏ. Chi phí cố định của metadata, mở tệp và tác vụ có thể chiếm phần đáng kể.

### 4.2. Bố cục không thuận lợi cho bộ lọc

Các giá trị thời gian hoặc khóa truy vấn bị trải trong nhiều tệp/nhóm dữ liệu. Bộ lọc chọn ít dòng nhưng phải đọc nhiều khối vì thống kê không loại được phạm vi.

Gộp tệp không kèm bố trí lại có thể giảm số tệp nhưng chưa cải thiện khả năng bỏ qua dữ liệu. Sắp xếp hoặc clustering có thể giúp một số bộ lọc nhưng tạo thêm công việc và có đánh đổi theo chiều truy vấn khác.

### 4.3. Phân mảnh do cập nhật và xóa

Một số cơ chế ghi lại dữ liệu cũ khi thay đổi; cơ chế khác giữ dữ liệu gốc và những phần thay đổi/thông tin xóa để kết hợp khi đọc. Tải cập nhật có thể tạo write amplification hoặc read amplification theo thiết kế.

- **Write amplification:** lượng ghi thực tế lớn hơn lượng thay đổi logic.
- **Read amplification:** lượng đọc hoặc kết hợp thực tế lớn hơn phần kết quả cần sử dụng.

Cơ chế cụ thể phụ thuộc định dạng bảng và engine. Không suy mọi lakehouse đều dùng cùng kiểu copy-on-write, merge-on-read hoặc cùng dạng delete file.

### 4.4. Metadata cũng có thể tích lũy

Snapshot, manifest, log hoặc thống kê có thể cần bảo trì riêng. Gộp tệp dữ liệu không tự làm mọi metadata nhỏ lại hoặc giảm toàn bộ thời gian lập kế hoạch.

Cần biết loại thao tác bảo trì nào của nền tảng giải quyết vấn đề nào, phạm vi commit và tương tác với lịch sử bảng.

## 5. Compaction làm gì?

### 5.1. Định nghĩa trong bài

Compaction là tổ chức lại các đơn vị lưu trữ của một phạm vi để giảm sự phân tán hoặc kết hợp những phần cần thiết theo semantics bảng. Trong trường hợp đơn giản, nó đọc nhiều tệp nhỏ và ghi ít tệp lớn hơn, rồi công bố một phiên bản bảng tham chiếu tệp mới.

```mermaid
flowchart LR
    A[Nhiều tệp nhỏ thuộc snapshot đã chọn] --> B[Đọc và tổ chức lại]
    B --> C[Tệp thay thế]
    C --> D[Kiểm tra]
    D --> E[Commit phiên bản bảng]
    E --> F[Người đọc dùng tập tệp mới]
    A -. còn được lịch sử tham chiếu .-> G[Giữ theo chính sách]
```

Một số thao tác còn áp dụng các thay đổi hoặc thông tin xóa để giảm chi phí kết hợp lúc đọc. Phải dùng giao diện bảo trì của bảng để giữ đúng kết quả logic.

### 5.2. Những điều không tự là compaction

| Thao tác | Mục tiêu | Khác biệt cần nhớ |
|---|---|---|
| Gộp tệp | Giảm số đơn vị lưu trữ | Không tự loại bản sao nghiệp vụ |
| Chống trùng | Loại các bản ghi trùng theo khóa/ngữ nghĩa | Có thể thay đổi số dòng logic |
| Sắp xếp/clustering | Cải thiện locality hoặc bỏ qua dữ liệu cho truy vấn | Có thể tốn shuffle và ghi lại dù số tệp ít thay đổi |
| Xóa dữ liệu hết hạn | Thực thi vòng đời logic | Thay phạm vi dữ liệu người dùng được đọc |
| Dọn tệp không còn tham chiếu | Thu hồi lưu trữ theo chính sách | Chỉ an toàn khi không còn phiên bản/tác vụ cần tệp |

Compaction thuần về vật lý phải giữ kết quả logic của snapshot theo hợp đồng. Nếu cùng thao tác còn sửa dữ liệu hoặc chống trùng, hãy mô tả và kiểm chứng riêng phần thay đổi nghĩa.

### 5.3. Số dòng vật lý không luôn bằng số dòng người đọc thấy

Với một bảng có thông tin xóa hoặc các phần cập nhật, tổng số dòng trong tệp vật lý có thể khác kết quả đọc qua engine của bảng. Sau compaction áp dụng những thông tin này, số dòng vật lý có thể đổi mà kết quả logic vẫn giữ nguyên.

Vì vậy cần so dữ liệu qua giao diện bảng và semantics đúng, không chỉ cộng số dòng của mọi tệp trong thư mục. Đọc cả tệp cũ và mới ngoài snapshot còn có thể tạo bản sao không tồn tại trong bảng được công bố.

## 6. Đo trước khi chọn phạm vi bảo trì

### 6.1. Các số đo hữu ích

| Số đo | Câu hỏi hỗ trợ |
|---|---|
| Số tệp và phân bố kích thước theo phạm vi | Tệp nhỏ tập trung ở đâu, có chỉ nhìn trung bình không? |
| Số tệp chọn cho mỗi truy vấn | Workload thực sự chạm bao nhiêu đơn vị? |
| Thời gian lập kế hoạch | Metadata và chọn tệp có chiếm phần lớn không? |
| Byte đọc và số dòng trả | Có read amplification do bố cục không? |
| Số task và thời gian task | Có quá nhiều task ngắn so với chi phí điều phối? |
| Số phần thay đổi/xóa hoặc metric tương đương | Có phải kết hợp nhiều phần khi đọc không? |
| Chi phí compaction | Byte đọc/ghi, shuffle, CPU, thời gian và tranh chấp |
| Độ mới và mức phục vụ | Bảo trì có ảnh hưởng nạp và truy vấn không? |

Một ngưỡng như “tệp dưới X MB là nhỏ” chỉ có nghĩa trong môi trường cụ thể. Tệp 20 MB có thể gây vấn đề với hàng triệu tệp, nhưng một bảng rất nhỏ có vài tệp như vậy chưa chắc đáng bảo trì.

### 6.2. Xem theo phân vùng và nhóm dữ liệu

Trung bình kích thước toàn bảng có thể che một nhóm có rất nhiều tệp nhỏ. Cần xem phân bố, phạm vi nóng, dữ liệu trễ và các nhóm skew.

Không nhất thiết gộp toàn bảng. Chọn những phạm vi thực sự có lợi và hạn chế đọc lại dữ liệu đã được tổ chức tốt. Phạm vi ít truy vấn có thể có ưu tiên khác phạm vi phục vụ BI thường xuyên.

## 7. Chọn tần suất và mục tiêu

### 7.1. Dựa trên tải, không chỉ trên lịch

Có thể kích hoạt theo lịch, số tệp tăng, tỷ lệ tệp nhỏ, chi phí lập kế hoạch hoặc độ tích lũy cập nhật. Chính sách kết hợp có thể tránh chạy quá thường xuyên khi dữ liệu ít.

Phải cân đối lợi ích đọc với công việc ghi lại. Gộp lại cùng một phạm vi mỗi vài phút có thể tạo write amplification lớn mà không mang thêm lợi ích tương xứng.

### 7.2. Phạm vi nóng và nguội

Phạm vi vừa nhận dữ liệu có thể tiếp tục thay đổi. Chờ tích lũy thêm có thể tạo tệp hợp lý hơn và giảm số lần ghi lại, nhưng người dùng vẫn đọc nhiều tệp nhỏ trong thời gian chờ.

Compaction nền sau khi dữ liệu đã công bố không nhất thiết làm chậm độ mới: người đọc vẫn có thể thấy dữ liệu mới từ các tệp nhỏ trong snapshot. Nếu thiết kế chờ gộp xong mới công bố, đó là một đánh đổi khác cần nêu rõ.

Dữ liệu cũ không mặc định bất biến. Chỉnh sửa hồi tố hoặc dữ liệu đến trễ có thể làm một phạm vi nguội cần bảo trì lại.

### 7.3. Kích thước mục tiêu không phải cam kết mỗi tệp đúng bằng nhau

Phân bố dữ liệu, ranh giới phân vùng, skew và cách writer hoạt động có thể làm kích thước đầu ra khác mục tiêu. Không tạo thêm thao tác nặng chỉ để mọi tệp bằng đúng một số byte.

Tệp mục tiêu cần phù hợp định dạng, số task đọc, truy vấn và cập nhật. Nếu gom qua ranh giới phân vùng làm thay đổi quy tắc bảng, phải dùng cơ chế được hỗ trợ; không tự chuyển tệp giữa các thư mục dựa vào tên.

## 8. Công bố compaction an toàn

### 8.1. Quy trình khái quát

```text
1. Chọn snapshot/phiên bản đầu vào và phạm vi tệp ứng viên.
2. Ghi tệp thay thế bằng định danh không va chạm.
3. Giữ nguyên schema, giá trị và semantics bảng theo mục tiêu.
4. Kiểm tra đầu ra trên phạm vi đã chọn.
5. Commit việc thay tập tệp qua giao thức bảng được hỗ trợ.
6. Nếu có xung đột, xác định cần thử lại hoặc lập kế hoạch lại.
7. Theo dõi người đọc và kết quả phục vụ sau commit.
8. Dọn dữ liệu không còn được tham chiếu theo chính sách riêng.
```

Cần có cách liên hệ tệp mới với thao tác và snapshot nguồn. Nếu lỗi trước commit, các tệp mới có thể chưa thuộc bảng; phải có quy trình xử lý phần bỏ lại phù hợp, không coi mọi tệp trong vị trí đó đều là dữ liệu chính thức.

### 8.2. Vì sao không xóa tệp cũ trước?

Người đọc hoặc snapshot đang phục vụ có thể còn cần chúng. Xóa trực tiếp rồi ghi tệp mới có thể khiến bảng thiếu dữ liệu trong khoảng chuyển đổi hoặc mất khả năng phục hồi khi lỗi.

Một giao thức commit có thể giúp người đọc chuyển giữa những tập tệp nhất quán trong phạm vi bảo đảm. Cần kiểm tra engine đọc, engine ghi và catalog cùng hỗ trợ đúng giao thức.

### 8.3. Đồng thời với nạp và cập nhật

Nếu writer khác thêm hoặc sửa dữ liệu trong lúc compaction, kế hoạch thay thế dựa trên snapshot cũ có thể bị xung đột. Cần cơ chế kiểm tra và commit của nền tảng, không ghi đè cả thư mục hiện tại bằng kết quả đã đọc từ trước.

Chạy lại phải dựa trên trạng thái và phạm vi phù hợp. Một lần thử lại tự động không được nhân thêm dữ liệu hoặc xóa những thay đổi vừa được writer khác công bố.

### 8.4. Đọc dài hạn và streaming

Một truy vấn dài có thể giữ tham chiếu snapshot cũ. Một consumer streaming có thể cần lịch sử hoặc tệp theo cơ chế tiến độ của nó. Thời hạn dọn phải xem các nhu cầu thực tế đó.

Không có một thời hạn retention chung an toàn cho mọi bảng. Nếu dọn sớm hơn khả năng consumer bắt kịp hoặc phục hồi, dữ liệu cần đọc có thể không còn. Cần xác minh semantics cụ thể của reader thay vì suy từ việc batch đọc hiện tại vẫn chạy.

## 9. Dọn tệp cũ là quyết định riêng

Sau compaction, tệp cũ có thể vẫn được snapshot lịch sử tham chiếu. Bảng hiện tại đọc ít tệp hơn nhưng tổng dung lượng lưu trữ chưa giảm ngay, thậm chí tạm tăng.

Cần phân biệt:

- Tệp còn thuộc snapshot hiện tại.
- Tệp chỉ còn được lịch sử hoặc tác vụ đọc tham chiếu.
- Tệp mới ghi nhưng không được commit.
- Tệp thực sự không còn được tham chiếu trong phạm vi kiểm tra đáng tin.

Dọn orphan hoặc hết hạn snapshot cần dùng cơ chế đúng của nền tảng, cùng ranh giới vị trí và retention phù hợp. Không tự đánh giá tệp “cũ” chỉ từ thời gian sửa rồi xóa; tệp cũ vẫn có thể chứa dữ liệu hợp lệ đang được bảng tham chiếu.

Lịch sử bảng cũng không thay thế mọi kế hoạch sao lưu. Khi hết hạn lịch sử, cần biết những khả năng tái hiện hoặc phục hồi nào mất theo chính sách.

## 10. Ví dụ định lượng số tệp và công việc bảo trì

### 10.1. Dữ kiện mô hình

Một pipeline vi lô giả định có:

- **6 vi lô/giờ**, chạy đủ **24 giờ/ngày**.
- Mỗi vi lô chạm đúng **20 phân vùng**.
- Trong mỗi phân vùng của mỗi vi lô có **4 writer**; mỗi writer tạo đúng **1 tệp 2 MB**.
- Dữ liệu phân bố đều theo giả định này.
- Compaction theo từng phân vùng, mục tiêu tính toán **256 MB/tệp**.
- Cùng định dạng, encoding và mức nén; tổng byte payload trước/sau giữ nguyên để đơn giản hóa.
- Dùng MB/GB thập phân; bỏ qua metadata, snapshot khác và dữ liệu tạm của engine khi tính payload.

256 MB chỉ là số của bài tập, không phải khuyến nghị áp dụng chung.

### 10.2. Số tệp và dung lượng một ngày

```text
Vi lô/ngày = 6 × 24 = 144
Tệp/ngày = 144 × 20 × 4 = 11.520
Dung lượng = 11.520 × 2 MB = 23.040 MB = 23,04 GB

Mỗi phân vùng:
144 × 4 × 2 MB = 1.152 MB
```

Nếu gộp toàn bộ dữ liệu một ngày theo từng phân vùng, mô hình chia 1.152 MB thành 4 tệp 256 MB và 1 tệp 128 MB, tức 5 tệp/phân vùng:

```text
Tệp mới = 20 × 5 = 100
Giảm số tệp hiện tại = 11.520 - 100 = 11.420
Tỷ lệ giảm ≈ 99,13%
```

Đây là số học lý tưởng; writer thật có thể tạo kích thước và số tệp khác.

### 10.3. Compaction cũng đọc và ghi dữ liệu

Nếu cần đọc đủ 23,04 GB và ghi lại đủ 23,04 GB:

```text
Tổng byte payload đọc + ghi = 46,08 GB
```

Nếu tệp cũ vẫn còn được giữ khi tệp mới đã ghi đủ:

```text
Payload cũ + mới cùng tồn tại = 46,08 GB
```

Hai con số bằng nhau trong mô hình nhưng đo hai việc khác nhau: một là lưu lượng công việc, một là payload cùng tồn tại. Chúng chưa gồm shuffle, log, metadata, bản sao lưu hoặc những phiên bản khác.

### 10.4. Gộp theo giờ và theo ngày có đánh đổi khác nhau

Mỗi phân vùng trong một giờ chỉ có:

```text
6 × 4 × 2 MB = 48 MB
```

Nếu mỗi giờ gộp riêng phần giờ đó thành một tệp/phân vùng, một ngày có `24 × 20 = 480` tệp 48 MB trong mô hình. Nó giảm số tệp sớm hơn nhưng chưa đạt kích thước 256 MB.

Nếu mỗi giờ lại ghi lại toàn bộ dữ liệu tích lũy trong ngày, lượng ghi sẽ lớn hơn nhiều so với chỉ gộp từng phần một lần. Hai chính sách khác nhau; không dùng cùng một ước tính chi phí cho chúng.

Chờ tới cuối ngày để compaction không nhất thiết làm dữ liệu chỉ sẵn sàng cuối ngày. Nếu mỗi vi lô đã công bố, dữ liệu vẫn có thể được đọc trước compaction, với đặc tính hiệu năng của nhiều tệp nhỏ.

## 11. Vai trò của công cụ và DataOps

### 11.1. Engine xử lý

Spark có thể tham gia đọc, sắp xếp và ghi lại dữ liệu. Cần dùng giao diện bảng được hỗ trợ nếu đích có quản lý snapshot, thay đổi và delete semantics. Một thao tác giảm số partition tính toán không tự là bảo trì bảng đầy đủ hoặc cho đúng số tệp cuối.

Không chọn `coalesce(1)` như cách chữa chung: nó có thể gom công việc vào quá ít tác vụ và tạo điểm nghẽn. Cách phân phối lại cần dựa trên phạm vi, kích thước, skew và writer thực tế.

### 11.2. Mô hình SQL và dbt

Các mô hình dbt có thể chịu ảnh hưởng từ bố cục tệp và cách materialize của nền tảng. Có thể điều phối bảo trì như công việc riêng khi adapter/engine hỗ trợ, nhưng cần biết phạm vi thao tác và điều kiện chạy.

Không để mỗi mô hình downstream tự compaction cùng một bảng đầu vào theo những lịch khác nhau. Cần một nơi sở hữu chính sách bảo trì để tránh cạnh tranh và ghi lại dư thừa.

### 11.3. Điều phối, quan sát và lineage

Bộ điều phối có thể chọn phạm vi cần bảo trì, giới hạn đồng thời, kiểm tra xung đột và làm rõ trạng thái hoàn tất. Metric nên nối được với snapshot đầu vào/đầu ra, byte và kết quả truy vấn đại diện.

Compaction vật lý không nên làm lineage nghiệp vụ mất dấu. Giữ quan hệ phiên bản và phạm vi đủ để giải thích thao tác nào thay tệp, trong khi nội dung logic vẫn tương đương.

### 11.4. Kiểm chứng trước và sau

Kiểm tra schema, khóa, số dòng logic và các giá trị quan trọng trong cùng snapshot/phạm vi. So cả truy vấn có lọc và tải đại diện để biết số tệp ít hơn có thực sự cải thiện mức phục vụ.

Không chỉ kiểm tra tổng dòng: mất một nhóm và nhân nhóm khác có thể giữ tổng đếm. Cần bằng chứng phù hợp dữ liệu, như tập khóa, tổng theo nhóm hoặc so giá trị được chọn có chủ đích.

## 12. Bài tập thực hành

### 12.1. Đề bài

Dùng đúng mô hình ở phần 10. Xét các câu hỏi độc lập:

1. Tính số tệp/ngày, dung lượng/ngày và dung lượng/phân vùng.
2. Với mục tiêu 256 MB theo từng phân vùng, số tệp mới lý tưởng là bao nhiêu? Vì sao không chỉ lấy tổng 23.040/256 rồi làm tròn một lần cho cả bảng?
3. Ước lượng byte đọc/ghi và payload cùng tồn tại nếu giữ cả cũ lẫn mới.
4. Nếu chỉ gộp riêng phần dữ liệu của từng giờ một lần, số tệp và kích thước mô hình là bao nhiêu?
5. Một kỹ sư muốn xóa tệp cũ ngay khi tệp mới ghi xong, trước commit. Phân tích rủi ro.
6. Compaction có được phép tự loại những đơn trùng khóa hay không nếu mục tiêu chỉ là thay bố cục vật lý?
7. Nêu ba số đo hiệu năng và ba kiểm tra tính đúng cần theo dõi.

### 12.2. Phần tự đối chiếu

**Câu 1:** Có 144 vi lô/ngày, 11.520 tệp, 23,04 GB; mỗi phân vùng có 1.152 MB theo giả định phân bố đều.

**Câu 2:** Mỗi phân vùng cần `ceil(1.152/256) = 5` tệp, toàn bảng 100. Ranh giới phân vùng được giữ nên không thể lấy phần dư của phân vùng này ghép tùy ý với phân vùng khác. Phép chia tổng toàn bảng bỏ qua giới hạn đó. Nếu nền tảng có cách tổ chức khác, cần một mô hình và giả định khác.

**Câu 3:** Đọc 23,04 cộng ghi 23,04 bằng 46,08 GB công việc payload. Cũ và mới đồng thời giữ 46,08 GB payload. Tổng yêu cầu tài nguyên thực có thể cao hơn do những khoản đã loại khỏi mô hình.

**Câu 4:** Mỗi giờ có 48 MB/phân vùng. Gộp riêng một lần thành 1 tệp cho phần đó tạo 20 tệp/giờ, 480 tệp/ngày. Không được gọi chúng đều là tệp 256 MB vì dữ liệu của một phạm vi giờ không đủ.

**Câu 5:** Snapshot hiện tại hoặc người đọc còn có thể cần tệp cũ. Nếu lỗi hoặc commit không thành công, việc xóa trước có thể làm bảng thiếu dữ liệu và mất cơ sở phục hồi. Phải commit qua cơ chế hỗ trợ rồi dọn theo kiểm tra tham chiếu và retention phù hợp, không theo cảm giác tệp đã cũ.

**Câu 6:** Không tự làm thay đổi đó. Bản sao nghiệp vụ là vấn đề chất lượng hoặc semantics riêng. Nếu thao tác bảo trì áp dụng thông tin xóa đã được bảng xác định, nó cần giữ kết quả logic hiện có. Nếu muốn sửa dữ liệu trùng, phải có mục tiêu, quy tắc và kiểm chứng riêng; không giấu dưới nhãn compaction thuần vật lý.

**Câu 7:** Hiệu năng: số tệp chọn/thời gian lập kế hoạch, byte đọc và thời gian truy vấn, byte/CPU ghi lại hoặc xung đột commit. Tính đúng: schema và khóa, so kết quả logic trước/sau trong cùng phạm vi, đối soát số liệu theo nhóm, không mất dữ liệu ghi đồng thời và thử lại an toàn. Chọn những phép đo có ý nghĩa với workload thực.

## 13. Câu hỏi tự kiểm tra

- Vì sao một bảng dung lượng nhỏ vẫn có thể lập kế hoạch chậm?
- Số tệp giảm nhưng byte truy vấn không giảm có thể được giải thích bằng những nguyên nhân nào?
- Compaction nền có luôn làm tăng độ trễ dữ liệu không?
- Khi nào sắp xếp lại dữ liệu giải quyết một vấn đề khác với chỉ gộp tệp?
- Tại sao retention phải xét cả truy vấn dài và consumer streaming?
- Một lần bảo trì không thay đổi giá trị nghiệp vụ cần giữ những bằng chứng nào để kiểm chứng điều đó?

Xử lý tệp nhỏ có cơ sở cần tìm đúng nguồn overhead, chọn phạm vi có lợi và bảo toàn semantics bảng. Khi compaction, bố trí lại và dọn lịch sử được quản lý thành những trách nhiệm rõ, nhóm có thể cải thiện đọc dữ liệu mà vẫn giữ đồng thời, phục hồi và khả năng truy vết.