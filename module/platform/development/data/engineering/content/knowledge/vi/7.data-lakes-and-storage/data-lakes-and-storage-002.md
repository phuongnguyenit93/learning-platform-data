# Sử dụng object storage, distributed filesystem và kho cục bộ theo nhu cầu

Một hệ thống xử lý có thể đọc dữ liệu lâu dài từ object storage, dùng đĩa cục bộ cho shuffle và ghi checkpoint vào một nơi lưu trữ dùng chung. Một hệ thống khác lưu dữ liệu trong filesystem phân tán gần các worker để khai thác locality. Những lựa chọn này ảnh hưởng tới độ trễ, độ bền, cách ghi dữ liệu và khả năng phục hồi.

Trong Data Engineering, không nên chọn nơi lưu chỉ từ giá dung lượng hoặc tên gọi “data lake”. Cần hiểu giao diện và semantics mà pipeline thực sự sử dụng. Kho dữ liệu, lakehouse, các luồng theo lô hoặc thời gian thực, Spark, dbt, bộ điều phối và các công cụ DataOps đều phụ thuộc vào những điều kiện lưu trữ cụ thể. Lưu trữ giữ byte; tính đúng của bảng và sản phẩm dữ liệu cần thêm các cơ chế quản lý phù hợp.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Phân biệt object storage, filesystem phân tán và lưu trữ cục bộ.
- Chọn nơi giữ dữ liệu lâu dài, dữ liệu tạm, trạng thái và checkpoint theo nhu cầu.
- Nhận diện các giả định nguy hiểm về thư mục, rename, append và ghi đồng thời.
- Phân tích băng thông, số tệp, locality và tài nguyên tạm.
- Thiết kế công bố dữ liệu và phục hồi mà không phụ thuộc vào hành vi chưa được xác minh.
- Đánh giá một lựa chọn bằng semantics, mức phục vụ và chi phí toàn phần.

## 2. Ba cách tiếp cận lưu trữ

| Loại | Cách nhìn cơ bản | Giao diện thường gặp | Vai trò điển hình |
|---|---|---|---|
| Object storage | Tập đối tượng có key, nội dung và metadata | API đọc/ghi/xóa đối tượng, liệt kê và có thể đọc theo phạm vi byte | Dữ liệu lake, lịch sử, tệp chia sẻ và nhiều trường hợp lưu bền |
| Distributed filesystem | Namespace tệp/thư mục được quản lý trên nhiều nút | API filesystem cùng cơ chế metadata và phân tán dữ liệu | Lưu trữ dùng chung cho xử lý phân tán hoặc nhu cầu tệp phù hợp |
| Kho cục bộ | Dữ liệu trên thiết bị gắn với một máy hoặc môi trường thực thi cụ thể | Filesystem cục bộ, đọc/ghi tệp | Dữ liệu tạm, cache, shuffle, môi trường nhỏ hoặc lưu bền theo cấu hình |

Đây là các mô hình, không phải ba mức chất lượng. Mỗi loại có nhiều triển khai và cấu hình. Một dịch vụ được gắn như ổ đĩa không tự có semantics giống filesystem cục bộ; một filesystem phân tán không tự thực thi đầy đủ mọi yêu cầu POSIX.

Cần kiểm tra tài liệu và hành vi của hệ thống thực tế khi cam kết về nhất quán, rename, append, khóa, quyền hoặc phục hồi. Không suy bảo đảm chỉ từ tên giao diện.

## 3. Object storage: truy cập đối tượng qua key

### 3.1. Đối tượng và namespace

Một đối tượng thường được nhận diện bằng namespace chứa và key. Ví dụ đường dẫn giả lập:

```text
object://training-lake/raw/orders/ingest_date=2026-01-20/part-0001
```

Dấu `/` có thể là một phần của key và tạo cách nhóm theo prefix. Một số hệ thống có thêm khả năng namespace phân cấp; phải xem triển khai cụ thể. Không mặc định mọi “thư mục” đều là đối tượng thư mục có cùng hành vi như filesystem truyền thống.

Key cần được tổ chức để quản lý và truy cập, nhưng tên key không tự chứng minh schema, grain, quyền hoặc độ hoàn chỉnh của tập dữ liệu.

### 3.2. Đặc điểm phù hợp với data lake

Object storage thường được dùng cho dữ liệu chia sẻ lâu dài, nhiều dạng tệp và mô hình tách vòng đời lưu trữ khỏi cụm tính toán. Các engine có thể truy cập dữ liệu qua kết nối phù hợp mà không buộc dữ liệu chỉ sống trên worker đang chạy.

Tuy nhiên, một dịch vụ tính toán có thể có cách kết nối, cache hoặc truyền dữ liệu riêng. Cần đo băng thông và mức đồng thời thực tế. Không mặc định tách tính toán/lưu trữ là không có chi phí di chuyển.

### 3.3. Semantics cần kiểm tra

| Thao tác | Câu hỏi cần làm rõ |
|---|---|
| Tạo hoặc thay thế một đối tượng | Khi nào bên đọc thấy kết quả? Có điều kiện ghi theo phiên bản không? |
| Ghi nhiều phần | Khi nào toàn đối tượng được coi hoàn tất? Xử lý phần dở dang thế nào? |
| Liệt kê key | Kết quả phản ánh những thao tác nào, trong phạm vi và bảo đảm gì? |
| Xóa | Phiên bản, chính sách lưu giữ hoặc xóa mềm ảnh hưởng ra sao? |
| Rename hoặc di chuyển | Có thao tác metadata được hỗ trợ hay phải sao chép/xóa? Phạm vi nguyên tử là gì? |
| Ghi đồng thời | Có kiểm tra phiên bản, điều kiện hoặc cơ chế khóa nào được hỗ trợ? |
| Đọc phạm vi | Engine và định dạng tệp có tận dụng được không? |

Không nên gán nhãn mọi object storage là “eventual consistency”, cũng không suy rằng mọi thao tác của mọi hệ thống đều nhất quán mạnh. Bảo đảm có thể khác theo sản phẩm, thao tác và ranh giới. Thiết kế phải dựa trên bảo đảm đã được xác minh.

### 3.4. Một đối tượng hoàn tất không phải một bảng hoàn tất

Một bảng có thể gồm hàng nghìn tệp. Ngay cả khi từng đối tượng đọc/ghi đúng bảo đảm của dịch vụ, người đọc vẫn có thể nhìn thấy một tập tệp chưa được công bố hoàn chỉnh nếu chỉ liệt kê một prefix trong lúc ghi.

Cần cơ chế quản lý tập dữ liệu, chẳng hạn manifest, phiên bản đầu ra hoặc định dạng bảng có commit phù hợp. Object storage không tự cung cấp giao dịch cập nhật nhiều tệp thành một bảng chỉ vì các tệp có cùng prefix.

## 4. Filesystem phân tán: namespace và dữ liệu trên nhiều nút

### 4.1. Các thành phần thường có

Một filesystem phân tán thường cần cơ chế quản lý namespace/metadata và những nút giữ dữ liệu. Dữ liệu có thể được chia, nhân bản hoặc bảo vệ bằng cơ chế khác theo triển khai.

Những câu hỏi thiết kế quan trọng:

- Metadata được quản lý và dự phòng như thế nào?
- Khi một nút dữ liệu mất, hệ thống còn đọc/ghi được gì?
- Tái tạo bản sao hoặc phục hồi chiếm bao nhiêu tài nguyên?
- Client truy cập dữ liệu qua đường nào?
- Thêm nút có cần cân bằng lại và có ảnh hưởng tải đang chạy không?

Không chỉ nhìn tổng dung lượng: metadata, số tệp, băng thông và phân bố có thể trở thành giới hạn riêng.

### 4.2. Data locality

Khi xử lý chạy gần nơi giữ dữ liệu, có thể giảm dữ liệu qua mạng. Lợi ích phụ thuộc scheduler, bản sao, tải nút và loại công việc. Một phép join lớn vẫn có thể trao đổi dữ liệu giữa nhiều worker dù bước đọc ban đầu có locality tốt.

Gắn tính toán với cụm lưu trữ cũng ảnh hưởng vòng đời và mở rộng. Cần biết có thể tăng tính toán mà không tăng dung lượng hay không, và khi ngừng cụm thì dữ liệu được giữ ở đâu.

### 4.3. Filesystem không đồng nghĩa mọi semantics POSIX

Một hệ thống có đường dẫn và thư mục vẫn có thể hạn chế cập nhật ngẫu nhiên, append, khóa hoặc thao tác từ nhiều bên ghi. Các thao tác rename có thể có bảo đảm riêng theo ranh giới namespace hoặc hệ thống.

Nếu một công cụ ghi theo mẫu “tạo tệp tạm rồi rename”, phải kiểm tra đích hỗ trợ đúng semantics mà công cụ kỳ vọng. Không mặc định mã chạy đúng trên đĩa cục bộ sẽ giữ nguyên tính đúng khi đổi sang filesystem phân tán.

### 4.4. Trách nhiệm vận hành

Tùy dịch vụ và mô hình quản lý, nhóm có thể phải theo dõi nút, dung lượng, bản sao, metadata, cân bằng tải và nâng cấp. Một dịch vụ được quản lý có thể giảm một phần công việc này, nhưng nhóm vẫn phải vận hành dữ liệu, quyền và pipeline.

Dự phòng dữ liệu không tự là sao lưu mọi phiên bản. Một thao tác xóa sai hoặc ghi sai có thể được phản ánh lên các bản sao. Cần chính sách và kiểm chứng phục hồi phù hợp mục tiêu.

## 5. Kho cục bộ: nhanh và gần nhưng có phạm vi cụ thể

### 5.1. Những vai trò phù hợp

- Cache có thể tạo lại từ nguồn bền.
- Shuffle, sort và dữ liệu spill trong tác vụ phân tán.
- Tệp tạm phục vụ một bước tính toán.
- Môi trường phát triển hoặc xử lý nhỏ có chủ sở hữu rõ.
- Dữ liệu bền khi thiết bị và cơ chế sao lưu/phục hồi đáp ứng yêu cầu.

Không phải mọi lưu trữ cục bộ đều tạm thời. Một ổ đĩa có thể được giữ qua lần khởi động lại hoặc có cơ chế phục hồi. Ngược lại, một vùng làm việc gắn với container hoặc worker có thể mất khi tài nguyên được thay. Phải phân loại theo cấu hình thực tế.

### 5.2. Tốc độ không thay thế độ bền và khả năng chia sẻ

Một worker đọc tệp cục bộ nhanh nhưng worker khác không tự thấy tệp đó. Nếu pipeline chuyển bước sang máy khác, đường dẫn giống nhau có thể trỏ tới dữ liệu khác hoặc không tồn tại.

Không đặt bản duy nhất của dữ liệu bắt buộc phục hồi trên một vùng có thể mất cùng worker, trừ khi đã có cơ chế khôi phục đáp ứng mục tiêu. Cache hoặc dữ liệu tạm có thể chấp nhận mất nếu việc tạo lại nằm trong mức phục vụ đã thỏa thuận.

### 5.3. Dung lượng tạm phải tính theo phần chồng lấp

Một tác vụ có thể đồng thời giữ dữ liệu đọc, shuffle, spill, tệp xuất tạm và log. Tổng kích thước đầu vào không phải dung lượng đĩa tạm tối đa.

Nếu ổ cục bộ hết dung lượng, tác vụ có thể thất bại hoặc ảnh hưởng các tác vụ dùng chung. Cần theo dõi dung lượng đỉnh, thời gian giữ, dọn dẹp và giới hạn theo tác vụ. Dọn xong sau thành công không xử lý được dữ liệu tạm bị bỏ lại khi lỗi.

## 6. So sánh theo yêu cầu sử dụng

| Tiêu chí | Object storage | Filesystem phân tán | Kho cục bộ |
|---|---|---|---|
| Chia sẻ giữa worker | Qua API/kết nối được cấp quyền | Qua namespace và client phù hợp | Cần cơ chế chia sẻ hoặc di chuyển riêng |
| Vòng đời | Có thể độc lập với cụm tính toán | Phụ thuộc kiến trúc cụm/dịch vụ | Gắn với thiết bị hoặc môi trường thực thi theo cấu hình |
| Giao diện | Đối tượng và key | Tệp/thư mục | Tệp/thư mục trên một máy/phạm vi |
| Tối ưu thường cần | Số request, kích thước đối tượng, băng thông, commit | Metadata, phân bố, locality, số tệp | I/O, dung lượng tạm, tranh chấp và dọn dẹp |
| Ghi đồng thời | Cần semantics API và lớp quản lý phù hợp | Cần biết thao tác được hỗ trợ và cơ chế metadata | Cần biết khóa và đồng thời của filesystem/ứng dụng |
| Khi worker mất | Dữ liệu không nhất thiết mất cùng worker; còn phụ thuộc quyền và dịch vụ | Phụ thuộc bản sao và khả năng chịu lỗi của cụm | Có thể mất hoặc không truy cập được dữ liệu theo loại thiết bị |
| Bảo trì | Vòng đời đối tượng, quyền, phiên bản và dữ liệu dở dang | Nút, metadata, bản sao, cân bằng và quyền theo mô hình | Dọn tạm, theo dõi đầy đĩa, sao lưu/phục hồi nếu cần |
| Chi phí | Dung lượng, request, truyền, phục hồi lớp lưu và vận hành | Tài nguyên cụm/dịch vụ, dung lượng dự phòng và vận hành | Thiết bị/tài nguyên, sao chép, tái tạo và rủi ro gián đoạn |

Bảng mô tả các câu hỏi cần đánh giá, không xếp hạng tuyệt đối. Cấu hình, khối lượng, vùng triển khai, mạng và dịch vụ được quản lý có thể thay đổi kết quả.

## 7. Chọn nơi giữ từng loại dữ liệu

### 7.1. Dữ liệu nguồn và lịch sử

Cần độ bền, quyền, thời hạn lưu giữ và khả năng đọc lại. Object storage hoặc một filesystem phân tán có cơ chế bảo vệ phù hợp đều có thể là ứng viên. Quyết định còn phụ thuộc hệ sinh thái xử lý và yêu cầu di chuyển.

Nếu lớp lịch sử là cơ sở replay, phải biết có giữ đủ nội dung, metadata và phiên bản schema không. Giữ tệp nhưng thiếu thứ tự thay đổi có thể không đủ tái tạo trạng thái.

### 7.2. Dữ liệu bảng chuẩn hóa và phục vụ

Cần thêm schema, metadata, commit và giao diện truy vấn. Một lakehouse thường kết hợp lớp lưu trữ với định dạng bảng, catalog và engine. Một warehouse có thể đóng gói nhiều phần bên trong dịch vụ.

Không cho nhiều công cụ ghi tệp trực tiếp ngoài giao thức bảng nếu điều đó phá snapshot hoặc metadata. Cùng đọc được tệp không có nghĩa mọi engine hỗ trợ cùng thao tác cập nhật và xóa.

### 7.3. Checkpoint và trạng thái phục hồi

Nơi giữ checkpoint phải đáp ứng mô hình phục hồi của engine: khả năng truy cập khi worker thay, semantics ghi được hỗ trợ và thời hạn lưu phù hợp.

Đặt checkpoint chỉ trên đĩa tạm của worker có thể làm mất cơ sở tiếp tục sau khi worker mất. Nhưng ghi checkpoint vào một nơi bền cũng chưa đủ nếu nó không nhất quán với vị trí nguồn và đầu ra. Cần kiểm chứng toàn cơ chế.

### 7.4. Shuffle, spill và cache

Lưu cục bộ thường hữu ích để giảm chi phí truy cập cho dữ liệu tạm. Phải có đủ dung lượng, băng thông và cách tạo lại khi mất.

Một cache không nên được coi là nguồn tham chiếu chính nếu nó có thể bị thay hoặc xóa. Metric độ mới và khóa cache cần tránh phục vụ dữ liệu từ phiên bản cũ sau khi nguồn đã điều chỉnh.

## 8. Công bố tập dữ liệu mà không dựa vào rename chưa được bảo đảm

### 8.1. Mẫu ghi theo phiên bản

Một quy trình khái quát:

```text
1. Tạo định danh phiên bản đầu ra.
2. Ghi các tệp mới bằng tên không va chạm với phiên bản đang đọc.
3. Xác minh các tệp cần thiết đã hoàn tất.
4. Kiểm tra schema, số liệu và tính đầy đủ theo hợp đồng.
5. Công bố manifest/snapshot bằng cơ chế commit được hỗ trợ.
6. Người đọc chọn đúng phiên bản đã công bố.
7. Dọn dữ liệu không còn cần sau thời hạn và điều kiện an toàn.
```

Mẫu này vẫn cần một cơ chế công bố có semantics rõ. Không tự tạo một tệp “latest” rồi cho nhiều bên ghi không điều phối; có thể bị ghi đè hoặc công bố lùi phiên bản. Có thể cần kiểm tra phiên bản, catalog hoặc giao thức bảng được hỗ trợ.

### 8.2. Không coi nhiều thao tác đơn lẻ là một giao dịch

Sao chép một số tệp rồi xóa thư mục cũ không tự nguyên tử ở cấp tập dữ liệu. Dùng API filesystem trên một lớp mount object storage cũng không tự đổi bảo đảm bên dưới.

Nếu công cụ hỗ trợ một cơ chế commit cho loại lưu trữ đích, cần dùng đúng cấu hình và kiểm chứng tình huống lỗi. Khả năng tạo/đọc tệp thành công trên một lần chạy chưa chứng minh an toàn khi thử lại hoặc có nhiều bên ghi.

### 8.3. Metadata và lineage

Nên liên kết được phiên bản đầu ra với phạm vi nguồn, phiên bản logic, kiểm tra và thời điểm công bố. Không cần lưu toàn bộ nội dung nhạy cảm vào log để truy vết.

Khi dọn tệp hoặc phiên bản cũ, phải hiểu snapshot và tác vụ đọc nào còn tham chiếu. Thời hạn lịch sử bảng và chính sách lưu giữ cần thống nhất với nhu cầu tái hiện và quyền sử dụng dữ liệu.

## 9. Hiệu năng: byte, request, số tệp và mạng

### 9.1. Tệp nhỏ có chi phí riêng

Nhiều tệp nhỏ có thể làm tăng liệt kê, mở tệp, lập kế hoạch và metadata. Trên hệ phân tán, có thể tạo nhiều tác vụ quá nhỏ so với chi phí điều phối. Một tệp quá lớn lại có thể hạn chế song song hoặc làm đọc quá nhiều cho một truy vấn nhỏ, tùy định dạng và engine.

Không có kích thước tệp tối ưu chung. Cần xét kích thước dữ liệu, số cột, nén, bộ lọc, song song, tần suất cập nhật và cơ chế bảo trì.

### 9.2. Locality và truyền dữ liệu

Đọc gần tính toán có thể giảm truyền qua mạng, nhưng cache miss, shuffle và ghi đích vẫn tạo lưu lượng. Đọc object storage qua nhiều worker có thể tăng song song tới khi chạm giới hạn mạng, dịch vụ hoặc engine.

Thêm worker không vượt được một giới hạn tổng cố định của đường truyền. Cũng có thể tạo thêm request và cạnh tranh, khiến độ trễ tăng nếu không kiểm soát.

### 9.3. Đo đúng ranh giới

Byte nén trên lưu trữ, byte qua mạng, byte giải nén trong engine và byte trao đổi giữa worker có thể khác nhau. Một chỉ số “đã đọc 1 TB” cần nói rõ đang đo ở đâu.

So sánh phương án trên cùng dữ liệu, định dạng, bộ lọc, cache, mức đồng thời và cấu hình. Một lần đọc cache nóng không đại diện đầy đủ cho phục hồi sau khi toàn cụm được thay.

## 10. Độ tin cậy, quyền và chi phí toàn phần

### 10.1. Chọn theo tình huống lỗi

Cần kiểm tra khi mất worker, mất một nút lưu trữ, lỗi metadata, mất quyền, mạng gián đoạn hoặc hết dung lượng. Với mỗi kịch bản, xác định dữ liệu còn ở đâu, có đọc/ghi được không, mất bao lâu để phục hồi và có thể mất phạm vi nào.

Độ bền lưu trữ khác khả dụng tại một thời điểm. Dữ liệu có thể chưa bị mất nhưng tạm không đọc được do quyền hoặc mạng. Bản sao cũng không tự giúp phục hồi lỗi logic đã được nhân bản.

### 10.2. Quyền phải theo mọi đường truy cập

Quyền của catalog hoặc giao diện truy vấn chưa chắc tự chặn một người đọc trực tiếp đường lưu trữ nếu họ còn thông tin xác thực đủ rộng. Phải xác định ranh giới thực thi và các đường truy cập được phép.

Dữ liệu cục bộ, cache, checkpoint và log cũng có thể chứa nội dung nhạy cảm. Chúng cần quyền, thời hạn và dọn dẹp phù hợp với phân loại, không chỉ lớp dữ liệu chính.

### 10.3. Chi phí không chỉ là giá mỗi GB

Cần xét dung lượng, bản sao, request, truyền, lớp lưu, truy xuất lại, metadata, vận hành, sao lưu và công sức khôi phục. Một lựa chọn dung lượng rẻ có thể tạo chi phí đọc hoặc vận hành cao hơn cho tải sử dụng cụ thể.

Số liệu chi phí thực tế phải được kiểm tra theo dịch vụ, cấu hình và thời điểm áp dụng. Bài không đưa giá của nhà cung cấp; các quyết định dưới đây dựa trên mô hình và phép tính học tập.

## 11. Bài tập định lượng và lựa chọn

### 11.1. Đề bài

Ba tình huống độc lập, không cộng dồn dung lượng giữa chúng. Dùng đơn vị thập phân: `1 TB = 1.000 GB`, `1 GB = 1.000 MB`.

**A — Số tệp.** Một tập dữ liệu có đúng 1 TB. Phương án thứ nhất lưu thành các tệp 1 MB. Phương án thứ hai dùng tệp 250 MB. Giả sử mọi tệp đầy đúng kích thước và bỏ qua metadata để tính số lượng.

**B — Đường truyền.** Cần chuyển 1 TB dữ liệu đã ở dạng cần truyền qua một đường có băng thông hiệu dụng tổng cố định 100 MB/giây. Bỏ qua lỗi và khởi tạo chỉ để tính cận theo mô hình. Nhiều worker chia sẻ cùng giới hạn tổng này.

**C — Dung lượng tạm.** Một tác vụ có 200 GB đĩa cục bộ khả dụng cho nó. Tại thời điểm đỉnh, nó cần đồng thời giữ 80 GB tệp đầu vào cục bộ và 130 GB dữ liệu shuffle/spill. Chưa tính log và vùng trống dự phòng. Nguồn bền nằm ở nơi khác; dữ liệu cục bộ có thể tạo lại nhưng worker có thể bị thay.

Hãy:

1. Tính số tệp của hai phương án ở A. Vì sao chưa thể khẳng định phương án 250 MB luôn nhanh hơn?
2. Tính thời gian truyền ở B theo giây và giờ/phút/giây. Thêm worker có tự giảm con số này nếu giới hạn tổng không đổi không?
3. C có đủ dung lượng không? Thiếu tối thiểu bao nhiêu theo dữ kiện?
4. Nếu checkpoint duy nhất cũng đặt trên vùng cục bộ có thể mất, rủi ro phục hồi là gì?
5. Chọn vai trò hợp lý cho nơi lưu bền, nơi giữ dữ liệu tạm và lớp quản lý bảng trong một pipeline lakehouse; nêu điều phải kiểm chứng cho mỗi phần.

### 11.2. Phần tự đối chiếu

**Câu 1:**

```text
1 TB = 1.000.000 MB
Tệp 1 MB:   1.000.000 / 1 = 1.000.000 tệp
Tệp 250 MB: 1.000.000 / 250 = 4.000 tệp
```

Ít tệp có thể giảm công việc metadata và mở tệp, nhưng hiệu quả còn phụ thuộc mức chọn lọc, định dạng, số tác vụ, song song và cập nhật. 250 MB trong bài chỉ là dữ kiện số học, không phải khuyến nghị kích thước tệp chung.

**Câu 2:**

```text
1.000.000 MB / 100 MB/giây = 10.000 giây
10.000 giây = 2 giờ 46 phút 40 giây
```

Thêm worker không vượt giới hạn tổng 100 MB/giây trong mô hình. Thời gian thực có thể dài hơn do khởi tạo, biến động, lỗi hoặc các công việc khác. Nếu hệ thống thay đổi được băng thông tổng, đó là một phương án khác cần đo.

**Câu 3:** Nhu cầu đồng thời là `80 + 130 = 210 GB`, vượt 200 GB ít nhất **10 GB**, chưa gồm log và dự phòng. Không được lấy 130 làm nhu cầu tối đa chỉ vì đầu vào đã đọc một phần nếu đề đã nói chúng cùng tồn tại ở đỉnh.

Có thể cần tăng tài nguyên, giảm phần chồng lấp, thay chiến lược xử lý hoặc chia phạm vi. Cần đo lại để biết phương án có giữ mức phục vụ và tính đúng không.

**Câu 4:** Khi worker/vùng cục bộ mất, có thể mất checkpoint duy nhất, phải đọc lại xa hơn hoặc không còn cơ sở phục hồi theo thiết kế. Nguồn bền không tự thay thế một checkpoint bị mất nếu trạng thái hoặc tác động đầu ra không tái tạo được. Cần dùng nơi checkpoint được engine hỗ trợ và kiểm chứng phục hồi đầu cuối.

**Câu 5:** Object storage hoặc filesystem phân tán phù hợp có thể giữ dữ liệu bền dùng chung; đĩa cục bộ có thể phục vụ shuffle/cache tái tạo được; lớp bảng/catalog/engine quản lý commit và truy vấn. Cần kiểm chứng lần lượt độ bền/quyền/đọc lại, dung lượng và tạo lại khi mất, cùng semantics bảng và tương thích engine. Không đủ dữ kiện để chỉ định một sản phẩm cụ thể.

## 12. Khung quyết định ngắn

Trước khi chọn nơi lưu cho một thành phần, ghi rõ:

- Dữ liệu có phải nguồn duy nhất hoặc cơ sở phục hồi không?
- Ai cần đọc và ghi, từ những máy hoặc engine nào?
- Tập thao tác thực sự cần: đọc tuần tự, đọc phạm vi, append, thay thế, rename, cập nhật bảng?
- Bảo đảm nhất quán và nguyên tử áp dụng ở ranh giới nào?
- Khối lượng, số tệp, băng thông, đồng thời và dung lượng tạm là bao nhiêu?
- Khi mất worker hoặc dịch vụ, phục hồi thế nào và trong bao lâu?
- Quyền, lưu giữ, metadata và lineage được thực thi ở đâu?
- Chi phí toàn phần và công sức vận hành có phù hợp không?

Nếu một điều kiện bắt buộc chưa được xác minh, hãy ghi đó là khoảng trống của thiết kế. Không lấy giao diện giống filesystem hoặc một lần đọc thành công để suy ra toàn bộ bảo đảm cần cho sản xuất.

## 13. Câu hỏi tự kiểm tra

- Vì sao một prefix có dấu `/` chưa tự là một thư mục có semantics truyền thống?
- Tại sao nhiều đối tượng ghi hoàn tất chưa tự tạo một bảng hoàn chỉnh?
- Khi nào locality hữu ích nhưng vẫn không loại được shuffle qua mạng?
- Một vùng cục bộ bền qua khởi động lại đã đủ cho mục tiêu phục hồi của bạn chưa?
- Vì sao snapshot/phiên bản bảng có thời hạn cần được xem cùng chính sách dọn tệp?
- Thêm worker có thể làm chậm hoặc tăng chi phí ở những giới hạn nào ngoài CPU?

Lựa chọn lưu trữ có cơ sở bắt đầu từ vai trò dữ liệu và các thao tác cần được bảo đảm. Khi object storage, filesystem phân tán và kho cục bộ được đặt đúng trách nhiệm, pipeline có thể tận dụng hiệu năng, giữ khả năng phục hồi và cung cấp dữ liệu đáng tin cậy với chi phí phù hợp.