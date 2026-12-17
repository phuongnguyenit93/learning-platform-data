# Thực hiện compaction, hết hạn snapshot và dọn tệp không còn tham chiếu

Một bảng lakehouse có thể tăng số tệp sau mỗi lần nạp ngắn, giữ các tệp cũ cho truy vấn lịch sử và để lại tệp chuẩn bị khi writer thất bại. Ba nguồn tăng trưởng này cần ba loại xử lý khác nhau. Gộp tệp nhỏ không tự làm lịch sử hết hạn; xóa snapshot cũ không có nghĩa mọi tệp cũ đều không còn dùng; liệt kê được một tệp không nằm trong trạng thái hiện hành cũng chưa đủ căn cứ để xóa.

Bảo trì bảng phải đi qua cơ chế hiểu giao thức bảng, catalog và tham chiếu còn hiệu lực. Mục tiêu là cải thiện khả năng truy vấn và quản lý dung lượng, đồng thời giữ nguyên dữ kiện nghiệp vụ, không phá reader/writer đang hoạt động và không vượt chính sách vòng đời dữ liệu.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt compaction, hết hạn snapshot và dọn tệp không còn tham chiếu.
- Giải thích vì sao tệp không thuộc hiện hành vẫn có thể cần cho lịch sử hoặc công việc đang chạy.
- Chọn phạm vi compaction theo số đo và kiểm chứng nội dung logic trước/sau.
- Thiết kế chính sách snapshot có xét reader, backfill, nhánh/nhãn và mục tiêu phục hồi khi chúng được nền tảng hỗ trợ.
- Lập danh sách ứng viên dọn, kiểm tra thời gian an toàn và phối hợp với writer/metadata.
- Đưa bảo trì vào Spark, dbt, điều phối và quy trình DataOps với bằng chứng và giới hạn rõ ràng.

## 2. Ba thao tác giải quyết ba vấn đề khác nhau

| Thao tác | Thay đổi chính | Mục tiêu | Điều không tự được giải quyết |
|---|---|---|---|
| Compaction | Viết lại một tập dữ liệu logic thành bố cục tệp khác qua commit bảng | Giảm tệp nhỏ hoặc chi phí mở/lập kế hoạch khi phù hợp | Không tự xóa mọi tệp nguồn hoặc lịch sử |
| Hết hạn snapshot | Loại bớt những trạng thái lịch sử theo chính sách và giao thức | Giới hạn lịch sử còn đọc/giữ, mở đường giải phóng dữ liệu không còn cần | Không đồng nghĩa xóa mọi object lớn tuổi |
| Dọn tệp không còn tham chiếu | Xóa những tệp đã được xác định không còn cần bởi các tham chiếu/phạm vi phải giữ | Thu hồi tài nguyên từ phần không còn sử dụng hoặc lần ghi bỏ dở | Không tự quyết định thời hạn nghiệp vụ hay tính đúng của bảng |

Tên API và việc công cụ gộp những bước nào phụ thuộc định dạng bảng, engine và phiên bản. Có công cụ hết hạn snapshot đồng thời thực hiện một phần dọn; có công cụ tách riêng. Cần đọc đúng hành vi thực tế trước khi vận hành.

Bài này dùng mô hình khái niệm, không cung cấp một câu lệnh xóa chung cho mọi lakehouse. Không thay thao tác bảo trì bảng bằng lệnh xóa tệp theo tuổi ngoài giao thức.

## 3. Snapshot và tập tệp được tham chiếu

### 3.1. Một tệp có thể thuộc nhiều trạng thái

```mermaid
flowchart TD
    S1[Snapshot S1] --> A[Tệp A]
    S1 --> B[Tệp B]
    S2[Snapshot S2] --> A
    S2 --> C[Tệp C]
```

A được cả S1 và S2 dùng. B không thuộc S2 nhưng còn cần nếu S1 được giữ. Xóa S1 không làm A trở thành tệp có thể xóa, vì S2 vẫn tham chiếu A.

Một snapshot có thể dựa vào metadata, manifest, log hoặc cấu trúc khác theo giao thức. Không tự xóa metadata “cũ” chỉ vì dữ liệu hiện hành đọc được trong một lần thử; nó có thể cần cho lịch sử, lập kế hoạch hoặc khôi phục.

### 3.2. Hiện hành không phải tập tham chiếu duy nhất

Tùy khả năng nền tảng, cần xét:

- Snapshot hiện hành.
- Những snapshot lịch sử còn được giữ.
- Nhánh, tag hoặc tham chiếu có chức năng giữ phiên bản.
- Reader hoặc công việc đã chọn phiên bản đầu vào.
- Bản sao/clone có phụ thuộc tệp dùng chung theo cơ chế thực tế.
- Writer đang chuẩn bị commit và các cơ chế bảo vệ liên quan.
- Metadata cần để duy trì những trạng thái trên.

Không phải hệ thống nào cũng có tất cả các tính năng đó. Khi có, phải hiểu chúng tác động đến retention/dọn ra sao; khi không có cơ chế pin reader, cần phối hợp bằng chính sách hoặc quy trình phù hợp.

### 3.3. Tệp vật lý có thể gồm nhiều nhóm

```text
Tệp dữ liệu hiện hành
Tệp lịch sử còn được snapshot tham chiếu
Tệp thay đổi/xóa theo giao thức nếu loại bảng dùng chúng
Metadata bảng
Tệp mới chưa commit
Tệp của lần ghi thất bại hoặc bị bỏ dở
Tài nguyên không thuộc bảng nhưng nằm gần đường dẫn
```

Một lần LIST không tự phân biệt được các nhóm này. Quét mọi object dưới một prefix rộng rồi lấy hiệu với danh sách tệp hiện hành có thể chọn nhầm tệp lịch sử, writer hoặc bảng khác.

## 4. Khi nào cần compaction?

### 4.1. Đo vấn đề trước khi gộp

Những biểu hiện có thể liên quan tệp nhỏ:

- Thời gian liệt kê/lập kế hoạch lớn so với thời gian tính toán.
- Số request mở/metadata tăng cao.
- Tác vụ có rất nhiều công việc nhỏ và overhead lớn.
- Truy vấn đọc ít byte nhưng vẫn chậm do phải mở nhiều tệp.
- Dữ liệu mới mỗi lần nạp tạo quá nhiều tệp so với nhu cầu truy cập.

Đó là giả thuyết cần kiểm chứng. Truy vấn chậm cũng có thể do join sai, dữ liệu lệch, thiếu tài nguyên, tổ chức partition hoặc cache. Compaction không sửa lỗi grain và không thay thế mô hình dữ liệu đúng.

### 4.2. Chọn mục tiêu theo tải

Không có kích thước tệp tối ưu chung cho mọi bảng. Xét:

- Engine và cơ chế đọc.
- Kích thước dữ liệu, độ rộng dòng và mức nén.
- Bộ lọc phổ biến, partition và khả năng bỏ qua dữ liệu.
- Mức đồng thời và mức song song mong muốn.
- Tần suất cập nhật/xóa.
- Chi phí viết lại và khoảng thời gian bảo trì.

Tệp lớn hơn có thể giảm số lần mở nhưng làm một cập nhật phải viết lại nhiều hơn hoặc làm đọc dư trong một số cách bố trí. Quá ít tệp cũng có thể hạn chế mức song song.

Giữ mục tiêu dưới dạng khoảng/phạm vi và số đo thực tế, không một con số được áp cho mọi bảng chỉ vì một thử nghiệm từng thành công.

### 4.3. Sửa cả nguyên nhân tạo tệp nhỏ

Có thể xem lại tần suất nạp, số partition ghi, phân bố khóa, cách phân vùng và cơ chế writer. Nếu liên tục tạo hàng triệu tệp nhỏ rồi gộp lại ngay, nền tảng có thể trả chi phí đọc/ghi/compute lớn cho một vòng lặp có thể giảm từ nguồn.

Tăng khoảng nạp có thể giảm tệp nhưng tăng độ trễ. Giảm số tác vụ ghi có thể tạo tệp lớn hơn nhưng giảm song song hoặc làm worker quá tải. Cần đánh giá theo hợp đồng độ mới và hiệu năng, không tối ưu storage riêng lẻ.

## 5. Compaction phải giữ nguyên nội dung logic nào?

### 5.1. Compaction không phải làm sạch nghiệp vụ

Nếu mục tiêu là chỉ đổi bố cục vật lý, kết quả trước/sau cần giữ cùng dữ liệu logic theo snapshot đầu vào và giao thức. Không nhân cơ hội gộp tệp để tùy ý loại bản ghi trùng, đổi ngày hoặc sửa trạng thái mà không có hợp đồng riêng.

Ví dụ, hai payment khác khóa cùng số tiền là hai dữ kiện hợp lệ. `DISTINCT` trên mọi cột hoặc một số cột không tự là một bước compaction đúng.

Khi công cụ có thêm tính năng sắp xếp, clustering hoặc tổ chức dữ liệu, cần biết mục tiêu nào đã được bật và đo riêng. Gộp số tệp và tối ưu thứ tự dữ liệu là những thay đổi vật lý có thể đi cùng nhưng không hoàn toàn đồng nghĩa.

### 5.2. Phải đọc đúng trạng thái bảng

Nếu giao thức có cấu trúc xóa hoặc thay đổi ngoài tệp dữ liệu nền, tác vụ rewrite phải áp dụng đúng để giữ nội dung logic hiện hành. Chỉ ghép các tệp nền có thể làm bản ghi đã xóa xuất hiện lại.

Dùng reader/writer và thao tác bảo trì tương thích với tính năng bảng. Nhiều engine đọc được cùng định dạng tệp không chứng minh chúng cùng hiểu mọi cấu trúc xóa, schema hoặc phiên bản giao thức.

### 5.3. Compaction là một writer

Quy trình khái niệm:

```text
Chọn snapshot và phạm vi tệp
→ đọc dữ liệu logic qua giao thức bảng
→ ghi tệp thay thế
→ kiểm tra/xác thực thay đổi đồng thời
→ commit tập tệp mới
→ giữ tệp cũ khi còn tham chiếu hoặc trong thời gian an toàn
```

Nếu nguồn bảng đổi trong lúc compaction, cơ chế commit phải xác định thao tác còn hợp lệ hay cần retry/tính lại. Không công bố bằng cách xóa tệp cũ rồi lần lượt đưa tệp mới vào thư mục đang được reader quét.

Một reader đang ở snapshot cũ có thể tiếp tục dùng tệp cũ nếu chính sách và giao thức bảo vệ được. Compaction thành công không cho quyền xóa ngay mọi tệp đầu vào.

### 5.4. Kiểm tra trước/sau

Với thay đổi thuần vật lý, có thể đối chiếu:

- Tập khóa và số dòng logic theo phạm vi.
- Giá trị quan trọng theo khóa hoặc phép đối soát phù hợp.
- Tổng theo kỳ/nhóm và tổng toàn phạm vi.
- Schema, kiểu, đơn vị và trạng thái xóa.
- Hiệu năng truy vấn đại diện, số tệp và byte thực đọc.
- Khả năng reader cũ/mới đọc snapshot tương ứng.

Tổng và số dòng giống nhau chưa loại bỏ mọi sai lệch bù nhau. Với phạm vi nhỏ hoặc dữ liệu quan trọng, đối chiếu chi tiết có thể cần thiết.

## 6. Hết hạn snapshot theo mục đích giữ lịch sử

### 6.1. Xác định lịch sử cần cho việc gì

Các mục đích có thể gồm:

- Time travel để điều tra lỗi.
- Tái lập báo cáo, tập huấn luyện hoặc một đầu vào backfill.
- Khôi phục từ mốc tốt.
- Reader lâu cần giữ ảnh dữ liệu ổn định.
- Thử nghiệm hoặc nhánh công việc được nền tảng hỗ trợ.

Mỗi mục đích cần thời gian và phạm vi cụ thể. Không giữ mọi snapshot vô hạn theo quán tính; cũng không áp chính sách ngắn hơn độ trễ phát hiện lỗi mà không có phương án khôi phục khác.

### 6.2. Chính sách có thể có nhiều điều kiện

Một chính sách khái niệm có thể kết hợp tuổi, số phiên bản tối thiểu, snapshot hiện hành và các tham chiếu được giữ. Công cụ có thể áp dụng những điều kiện đó theo cách khác nhau; cần xác minh thực tế.

Ví dụ, “cũ hơn bảy ngày” chưa đủ nếu một tag hợp lệ giữ một snapshot cũ. Ngược lại, giữ ít nhất năm snapshot không tương đương giữ năm ngày khi tần suất commit thay đổi.

Ghi rõ:

```text
Thời hạn theo thời gian hoặc số phiên bản
Múi giờ và ranh giới đánh giá
Hiện hành/tham chiếu nào luôn được giữ
Reader và công việc nào cần bảo vệ
Ngoại lệ, owner và hạn xem lại
Điều gì xảy ra khi hết hạn
Mục tiêu phục hồi và vòng đời dữ liệu liên quan
```

### 6.3. Hết hạn có thể làm mất khả năng time travel

Sau khi một trạng thái không còn được giữ và tệp/metadata cần thiết bị xử lý theo giao thức, không nên cam kết vẫn đọc được nó. Lịch sử lệnh hoặc tên snapshot từng tồn tại không tái tạo byte đã mất.

Snapshot không tự là backup độc lập. Nếu cần khôi phục sau mất dữ liệu/metadata ở cùng miền, phải có phương án phù hợp khác, cùng bằng chứng diễn tập.

### 6.4. Retention phải phối hợp yêu cầu xóa

Giữ lịch sử có thể làm bản ghi không còn trong hiện hành vẫn tồn tại ở phiên bản cũ. Nếu chính sách yêu cầu xử lý vòng đời trong một hạn cụ thể, cần xét toàn bộ phạm vi lịch sử và sao lưu liên quan.

Không tự giữ dữ liệu thêm vì đang có tag. Tag/ngoại lệ cũng phải có căn cứ, quyền và vòng đời. Mâu thuẫn giữa khả năng tái lập, reader và thời hạn xử lý cần được giải quyết ở thiết kế/chủ sở hữu, không che bằng một job báo thành công.

## 7. Dọn tệp không còn tham chiếu

### 7.1. “Không còn tham chiếu” là kết luận theo phạm vi

Một tệp chỉ đủ điều kiện xem xét khi không còn cần bởi những tham chiếu và công việc phải giữ theo giao thức/chính sách áp dụng. Đường dẫn gần bảng không tự chứng minh nó thuộc bảng.

Tệp do lần ghi thất bại để lại thường là một nguồn cần xử lý. Nhưng tệp chưa được commit của writer đang hoạt động trông có thể giống tệp bị bỏ dở nếu chỉ nhìn metadata hiện hành.

Vì vậy, cần cơ chế nhận diện phạm vi và thời gian an toàn, cùng phối hợp hoạt động. Không lấy hiệu giữa LIST toàn prefix và tệp snapshot hiện hành rồi xóa ngay.

### 7.2. Thời gian an toàn cần dựa trên thời lượng hoạt động

Một công cụ dọn có thể dùng mốc tuổi hoặc ngưỡng chờ để giảm nguy cơ chọn tệp của transaction chưa hoàn tất. Ngưỡng cần xét:

- Writer chạy lâu, retry và mất kết nối.
- Reader/snapshot còn được bảo vệ.
- Thời gian commit/điều phối và cơ chế phục hồi.
- Độ tin cậy của timestamp dùng để tính tuổi.
- Hành vi metadata/listing và khả năng đồng thời của công cụ.

Ngưỡng 24 hoặc 48 giờ không phải bảo đảm chung. Chỉ chọn sau khi hiểu hệ thống và giữ cơ chế xử lý trường hợp vượt ngưỡng. Một writer hợp lệ chạy lâu hơn khoảng chờ vẫn có thể bị phá nếu công cụ không có bảo vệ khác.

### 7.3. Không xóa phạm vi đã chọn nếu trạng thái đã đổi

Giữa lúc lập danh sách ứng viên và lúc thực thi, một writer có thể commit hoặc một tham chiếu mới được tạo. Cần cơ chế công cụ hoặc quy trình phối hợp đủ để không dùng kế hoạch đã cũ.

Một danh sách xem trước hữu ích để rà phạm vi, nhưng không tự là giấy bảo đảm mọi tệp vẫn an toàn để xóa nhiều giờ sau. Tái kiểm tra, khóa/phối hợp hoặc điều kiện tương ứng phải dựa trên khả năng thực tế.

### 7.4. Metadata và quyền cần được quản lý riêng

Không xóa log, manifest, checkpoint hay thư mục metadata bằng cách suy nó không nằm trong danh sách data files. Giao thức có cơ chế vòng đời riêng cho từng loại tài nguyên.

Tài khoản dọn cần quyền đúng phạm vi, không mặc định xóa mọi bucket. Khi dịch vụ giữ version object, xóa key hiện tại cũng chưa chắc xử lý mọi version; phải hiểu phạm vi hành động và yêu cầu vòng đời.

Không báo hoàn tất chỉ vì đã gửi request xóa. Theo dõi lỗi, phần bị giữ, quyền, trạng thái và tài nguyên còn lại theo khả năng dịch vụ.

## 8. Tình huống xuyên suốt: tệp dùng chung giữa các snapshot

Các dữ kiện sau là giả định học tập. Tên tệp chỉ là ký hiệu. Dữ liệu không có thay đổi/xóa ngoài các tập đã nêu. Thời điểm đánh giá là **10/01/2026 12:00 UTC**.

### 8.1. Lịch sử và tập tệp

| Snapshot | Thời điểm commit UTC | Tập tệp dữ liệu | Trạng thái cần chú ý |
|---|---|---|---|
| S1 | 01/01 08:00 | A, E | Có thể hết hạn theo chính sách của bài |
| S2 | 07/01 08:00 | A, B, D | Được một công việc giữ phiên bản bảo vệ |
| S3 | 09/01 08:00 | A, B, C | Snapshot trước compaction |
| S4 | 10/01 10:00 | F, C | Hiện hành sau compaction |

Compaction ở S4 thay A/B bằng F, giữ C. Các snapshot cũ không bị đổi nội dung bởi thao tác này.

Đầu vào A/B/C ở S3:

| Tệp | Dòng logic | Tổng tiền, VND | Kích thước minh họa |
|---|---:|---:|---:|
| A | 3 | 100000 | 12 MiB |
| B | 4 | 200000 | 16 MiB |
| C | 3 | 150000 | 30 MiB |

F có 7 dòng, tổng 300000. Để phép tính dung lượng đơn giản, giả sử F bằng 28 MiB; đây không phải tỷ lệ nén hoặc mục tiêu tệp khuyến nghị.

S3 và S4 đều có **10 dòng logic, tổng 450000**. Số tệp hiện hành giảm từ ba xuống hai; dữ liệu hiện hành vẫn là 58 MiB theo giả định. Compaction không tự giảm byte nghiệp vụ trong ví dụ.

### 8.2. Dung lượng có thể tăng ngay sau compaction

Nếu A/B vẫn cần cho lịch sử, F được ghi thêm nhưng A/B chưa thể xóa. Riêng thao tác compaction làm tăng thêm 28 MiB được giữ trong giai đoạn này, trước khi tính các tệp/metadata khác.

Giảm số tệp của snapshot hiện hành không đồng nghĩa tổng số object hoặc tổng dung lượng lưu trữ giảm ngay. Các số đo cần phân biệt trạng thái hiện hành với mọi dữ liệu còn được giữ.

### 8.3. Chính sách snapshot của bài

Giả sử chính sách được công cụ hỗ trợ và đã xác nhận:

- Giữ hiện hành S4.
- Giữ snapshot từ **08/01 00:00 UTC** trở đi trong lần đánh giá này, nên S3 được giữ.
- Giữ S2 vì công việc có tham chiếu hợp lệ đang sử dụng.
- S1 không có tham chiếu bảo vệ và được cho phép hết hạn.

Sau bước hết hạn S1, các tập tham chiếu phải giữ vẫn gồm S2/S3/S4:

```text
S2: A, B, D
S3: A, B, C
S4: F, C
Hợp các tệp được snapshot giữ: A, B, C, D, F
```

E không còn được các snapshot giữ trong phạm vi bài tham chiếu. Nó là ứng viên dọn sau các kiểm tra và khoảng an toàn phù hợp, không tự bị coi đã xóa chỉ vì S1 hết hạn.

A/B không được xóa: cả S2 lẫn S3 còn dùng chúng. D không thuộc hiện hành nhưng S2 còn cần.

### 8.4. Khi từng tham chiếu kết thúc

Trong các lần bảo trì tương lai độc lập, giả sử chính sách đã cho phép:

1. Công việc dùng S2 kết thúc, S2 được hết hạn, S3 vẫn giữ: D có thể trở thành ứng viên; A/B vẫn cần cho S3.
2. S3 cũng được hết hạn sau khi không còn mục đích/tham chiếu phải giữ: A/B mới có thể trở thành ứng viên nếu không có phụ thuộc khác.
3. F/C vẫn thuộc S4 hiện hành nên không được xóa theo các bước này.

Đây là lý do phải xét hợp các tham chiếu, không chỉ tuổi tệp hoặc snapshot hiện hành.

### 8.5. Tệp bỏ dở và writer đang hoạt động

Ngoài các tệp trên, cùng phạm vi bảng có:

- O: tệp chuẩn bị tạo 72 giờ trước; metadata và trạng thái tác vụ xác nhận lần ghi đã bị bỏ dở, không tham chiếu hợp lệ.
- W: tệp tạo một giờ trước, thuộc writer đang hoạt động.
- X: một tài nguyên của công việc khác, không thuộc phạm vi bảng được bảo trì.

Giả sử trong bài đã xác nhận khoảng chờ 48 giờ phù hợp với loại tác vụ và có kiểm tra trạng thái hoạt động. O có thể vào danh sách ứng viên sau kiểm tra; W không được chọn; X nằm ngoài phạm vi nên không được tác vụ này xử lý.

Khoảng 48 giờ chỉ là dữ kiện của tình huống. Không áp nó cho nền tảng khác hoặc coi tuổi 72 giờ tự chứng minh một tệp bị bỏ dở nếu chưa có các bằng chứng vừa nêu.

## 9. Trình tự bảo trì có kiểm soát

Một luồng tổng quát:

```mermaid
flowchart TD
    M[Đọc catalog, lịch sử và số đo bảng] --> P[Chọn phạm vi compaction/chính sách lịch sử]
    P --> C[Compaction qua giao thức và kiểm tra]
    C --> S[Đánh giá snapshot/tham chiếu phải giữ]
    S --> E[Hết hạn snapshot đủ điều kiện]
    E --> O[Nhận diện tệp không còn cần trong phạm vi]
    O --> V[Kiểm tra khoảng an toàn, writer, reader và kế hoạch hiện tại]
    V --> D[Dọn bằng cơ chế được hỗ trợ]
    D --> R[Đối chiếu kết quả, thử đọc và lưu bằng chứng]
```

Không bắt buộc chạy cả ba loại trong mọi chu kỳ. Một bảng chưa có vấn đề tệp nhỏ có thể chỉ cần đánh giá lịch sử. Một lần compaction không nhất thiết đi ngay với hết hạn snapshot nếu người dùng còn cần các phiên bản trước đó.

### 9.1. Preflight trước thao tác

Xác định:

```text
Định danh bảng và root/path được quản lý
Engine/connector/catalog/giao thức cùng phiên bản đã kiểm tra
Phạm vi dữ liệu và loại thao tác
Snapshot hiện hành và tham chiếu còn giữ
Writer/reader/backfill đang hoạt động
Policy version, mốc thời gian và ngoại lệ
Quyền tác vụ, giới hạn tài nguyên và deadline
Phương án khi thất bại và nguồn phục hồi còn lại
```

Root phải đúng bảng, không phải thư mục cha chứa nhiều bảng. Kiểm tra cả cách so đường dẫn/URI mà công cụ dùng, đặc biệt khi có nhiều dạng biểu diễn trỏ cùng vị trí.

### 9.2. Xem trước danh sách khi công cụ hỗ trợ

Với xóa, một báo cáo ứng viên nên có loại tệp, lý do, tuổi, dung lượng, snapshot/tham chiếu đã xét và phạm vi. So với kỳ vọng, chẳng hạn E/O trong tình huống, giúp phát hiện chọn nhầm D hoặc X.

Bước xem trước không thay thế kiểm soát đồng thời lúc thực thi. Nếu danh sách thay đổi bất thường, điều tra thay vì chỉ tăng ngưỡng số tệp được xóa.

### 9.3. Giới hạn một lần xử lý

Có thể chia theo bảng, partition hoặc phạm vi được công cụ hỗ trợ để quản lý compute/I/O và tác động. Thứ tự và mức song song cần tránh gây tranh chấp với pipeline phục vụ.

Một phạm vi nhỏ giúp quan sát nhưng không tự đủ an toàn nếu dùng cơ chế xóa sai. Tính đúng vẫn cần metadata và giao thức.

### 9.4. Đối chiếu sau thực hiện

Kiểm tra:

- Hiện hành và các snapshot còn giữ đọc được theo hợp đồng.
- Compaction giữ nội dung logic cần bảo toàn.
- Snapshot đã hết hạn đúng phạm vi, snapshot được bảo vệ còn lại.
- Số tệp/byte xử lý phù hợp danh sách và trạng thái thực tế.
- Lỗi quyền, hold, timeout hoặc phần chưa thực hiện được được ghi rõ.
- Writer/reader tiếp theo vẫn hoạt động và không xuất hiện tệp bị thiếu.

Một lần query nhỏ không đọc đúng partition có thể không chạm tệp bị xóa nhầm. Bộ xác minh cần bao phủ phạm vi và snapshot quan trọng, không chỉ `SELECT 1`.

## 10. Concurrency, retry và trạng thái chưa rõ

### 10.1. Compaction xung đột với writer

Hai tác vụ có thể cùng thay một tập tệp hoặc predicate. Cơ chế bảng có thể cho phép, từ chối hoặc yêu cầu retry theo phạm vi được hỗ trợ.

Khi retry, đọc trạng thái mới và dùng cơ chế công cụ. Không ghi đè metadata hiện hành bằng kế hoạch từ snapshot cũ nếu đã có commit hợp lệ khác.

Theo dõi xung đột, số lần thử và thời gian. Xung đột liên tục có thể cần đổi lịch, chia phạm vi hoặc giới hạn writer, không phải tăng retry vô hạn.

### 10.2. Commit không rõ khác tệp không còn tham chiếu

Client có thể mất kết nối sau khi commit đã được chấp nhận. Không tự xem mọi tệp của lần chạy timeout là bỏ dở.

Tra run/operation/commit metadata theo khả năng công cụ để xác minh. Nếu không rõ, giữ trạng thái chưa xác định và đường điều tra phù hợp, thay vì dọn ngay để “làm sạch”.

Một ID chỉ được in trong log hỗ trợ truy vết nhưng không tự tạo tính lặp an toàn. Cần liên kết nó với thao tác và kết quả được quản lý.

### 10.3. Dọn lại sau thất bại phải nhận diện đúng tài nguyên

Xóa một phần rồi retry cần phân biệt đã xóa, còn tồn tại và bị chặn. Nếu key đã được writer khác ghi lại, thao tác theo key hiện tại có thể khác với xóa version từng được chọn.

Dùng cơ chế công cụ và định danh/version/điều kiện phù hợp với nền tảng. Không tự xây retry xóa mọi key trong một danh sách cũ mà bỏ qua trạng thái mới.

### 10.4. Reader lâu cần chính sách được thực thi

Nếu công cụ không tự theo dõi reader, retention an toàn và quy trình phối hợp phải bao phủ thời lượng reader được hỗ trợ. Query chạy lâu hơn giới hạn cần cách xử lý rõ, không giả định nó vẫn an toàn mãi.

Một backfill khởi động từ snapshot cũ cũng là consumer cần được xét. Bảo trì trước lịch backfill có thể làm nó mất đầu vào ngay khi bắt đầu.

## 11. Chi phí: giảm tệp chưa chắc giảm tổng chi phí ngay

### 11.1. Đường tính cần đủ phạm vi

Compaction tạo chi phí đọc dữ liệu, ghi tệp mới, compute và có thể giữ dữ liệu song song. Hết hạn/dọn tạo các thao tác metadata, liệt kê và xóa theo cấu trúc phí áp dụng.

Lợi ích có thể gồm giảm request đọc, thời gian lập kế hoạch, shuffle trong một số trường hợp bố trí hoặc lượng quét khi có tối ưu tổ chức dữ liệu. Không mặc định mọi khoản cùng giảm theo tỷ lệ số tệp.

Một tệp lớn có thể cần nhiều range request; một query có thể vẫn phải đọc cùng byte. Khi có cache, số request tới object storage cũng không bằng số lần gọi hàm đọc trong code.

### 11.2. Đo ba thời điểm

| Thời điểm | Điều cần đo |
|---|---|
| Trước bảo trì | Số tệp hiện hành/toàn bộ, byte, request, thời gian query và dung lượng lịch sử |
| Ngay sau compaction | Nội dung logic, file layout mới, byte giữ song song và tài nguyên đã dùng |
| Sau lịch sử/dọn đủ điều kiện | Byte thực còn tính phí, snapshot còn lại, reader và chi phí truy cập |

Trong tình huống S3/S4, số tệp hiện hành giảm nhưng byte hiện hành vẫn 58 MiB theo giả định. Toàn bộ vùng còn tăng F 28 MiB khi A/B được giữ. Chỉ sau khi những tham chiếu cần A/B hết hiệu lực và dọn đúng thì phần đó mới có thể giảm.

Không dùng kích thước thống kê của một bảng hiện hành làm tổng dung lượng được tính phí. Version storage, snapshot, tệp thừa hoặc metadata có thể là các khoản khác cần khảo sát.

### 11.3. Lịch và mức kích hoạt theo bằng chứng

Có thể ưu tiên bảng/partition có nhiều tệp nhỏ, số truy cập cao hoặc lịch sử tăng nhanh. Chọn ngưỡng theo số đo và yêu cầu, ghi lại tác động của từng lần.

Không cần gộp mọi partition mỗi đêm nếu không tạo lợi ích. Viết lại dữ liệu ổn định thường xuyên có thể tăng chi phí và tạo thêm lịch sử mà không cải thiện truy vấn đáng kể.

## 12. Phối hợp Spark, dbt, điều phối và DataOps

### 12.1. Spark cần thao tác bảo trì đúng bảng

Spark có thể chạy thao tác rewrite hoặc bảo trì khi engine/connector/giao thức hỗ trợ. Cần xác minh câu lệnh/API và quyền trên loại bảng thật; không có một câu `OPTIMIZE`/`VACUUM` chung mang cùng ý nghĩa ở mọi môi trường.

Đừng tự đọc các tệp Parquet rồi ghi đè folder của một bảng được quản lý. Cách đó có thể bỏ qua xóa logic, commit và lịch sử, khiến số liệu hoặc metadata sai.

### 12.2. dbt tạo tải và phụ thuộc cần được tính

Một mô hình incremental/full refresh có thể tạo hoặc thay nhiều tệp theo materialization và engine. Lịch bảo trì nên biết những lần ghi/backfill đó và các kiểm tra quan trọng.

dbt tổ chức mô hình trên nền tảng được hỗ trợ; nó không tự cung cấp cùng cơ chế dọn snapshot cho mọi adapter. Nếu dùng hook hoặc tác vụ ngoài để bảo trì, phải rõ phạm vi, quyền và hành vi lỗi.

Một lần chạy nhiều mô hình cũng không tự có một transaction xuyên toàn sản phẩm. Không dọn đầu vào mà mô hình tiếp theo cần chỉ vì mô hình trước đã hoàn tất.

### 12.3. Điều phối quản lý phụ thuộc và cạnh tranh tài nguyên

Có thể tách lịch compaction, hết hạn lịch sử và dọn tệp, truyền đúng run/scope. Đặt giới hạn compute/I/O để không làm pipeline hoặc báo cáo vi phạm thời hạn.

Không lên lịch hai cơ chế dọn khác nhau cho cùng root mà không biết tương tác. Lifecycle rule storage, công cụ bảng và script thủ công có thể tác động cùng tài nguyên với những hiểu biết khác nhau.

Tài khoản điều phối không nhất thiết cần quyền xóa trực tiếp mọi dữ liệu. Cấp danh tính tác vụ theo phạm vi thực thi và khả năng nền tảng.

### 12.4. DataOps quản lý chính sách như code có ảnh hưởng

Lưu policy version, cấu hình, engine/giao thức, bằng chứng xem trước, kết quả và ngoại lệ. Thay retention từ dài sang ngắn có thể khiến nhiều snapshot/tệp đủ điều kiện ngay lần đầu; cần tính phạm vi và mục tiêu phục hồi trước khi áp dụng.

Lineage giúp biết công việc nào còn cần snapshot và đầu ra nào bị ảnh hưởng. Catalog/metadata tốt cũng giảm nhu cầu LIST toàn lake trong mỗi lần điều tra.

Sau sự cố, sửa nguyên nhân và thêm ca có khả năng phát hiện lỗi đó. Ví dụ dọn nhầm tệp lịch sử cần kiểm tra tham chiếu; một kiểm tra tổng hiện hành khác có thể vẫn bỏ qua việc time travel đã hỏng.

## 13. Runbook bảo trì tham khảo

1. Đọc đúng định danh bảng, giao thức, catalog và phạm vi root.
2. Ghi snapshot hiện hành, tham chiếu phải giữ, writer/reader và policy version.
3. Xác nhận vấn đề tệp nhỏ và chọn phạm vi compaction nếu cần.
4. Thực hiện rewrite qua cơ chế hỗ trợ, kiểm tra nội dung logic và commit.
5. Đánh giá/hết hạn những snapshot thật sự đủ điều kiện theo chính sách.
6. Tạo và kiểm tra danh sách ứng viên tệp không còn cần; loại phần ngoài phạm vi/đang hoạt động.
7. Tái xác minh trạng thái hoặc dùng cơ chế phối hợp mà công cụ cung cấp trước xóa.
8. Thực thi dọn có giới hạn, ghi kết quả và lỗi theo phạm vi.
9. Kiểm tra bảng hiện hành, snapshot còn giữ, các consumer và dung lượng thực tế.
10. Lưu bằng chứng, xử lý ngoại lệ và xem lại lịch/ngưỡng theo số đo.

Đây là quy trình khái niệm. Chi tiết thao tác phải theo cơ chế và quyền thực tế; không thực hiện xóa từ một đường dẫn suy đoán hoặc một danh sách chưa xác nhận còn đúng.

## 14. Bộ tình huống nghiệm thu

| Ca độc lập | Điều cần chứng minh |
|---|---|
| Compaction thuần vật lý | Tập dữ liệu logic giữ nguyên, không làm sống lại bản ghi đã xóa |
| Hai snapshot chia sẻ tệp | Hết hạn một snapshot không xóa tệp snapshot khác còn dùng |
| Reader giữ lịch sử | Còn đọc được trong phạm vi được bảo vệ |
| Writer chưa commit | Tệp chuẩn bị hợp lệ không bị chọn như bỏ dở |
| Writer timeout sau commit | Xác minh trạng thái trước khi dọn tệp của lần chạy |
| Tag/nhánh/backfill giữ snapshot | Chính sách thật sự tôn trọng tham chiếu hoặc báo mâu thuẫn |
| Root có tài nguyên khác | Không xóa ngoài phạm vi bảng |
| Metadata thay đổi sau xem trước | Kế hoạch cũ không gây xóa nhầm |
| Rule storage theo tuổi | Không phá tệp bảng hiện hành/lịch sử được giữ |
| Lỗi quyền hoặc cơ chế giữ | Trạng thái chưa hoàn tất được ghi rõ |
| Retry sau xóa một phần | Không xử lý nhầm version mới hoặc nhân tác động ngoài phạm vi |
| Restore/backfill sau vòng đời | Không tái công bố dữ liệu đáng ra bị loại theo quyết định còn hiệu lực |

Dùng dữ liệu tổng hợp và môi trường có phạm vi rõ. Các phép thử hữu hạn xác nhận tích hợp đã thử, không thay bảo đảm chính thức của engine/giao thức hoặc chứng minh mọi lịch concurrency đều an toàn.

## 15. Bài tập tự kiểm tra

### Bài 1: Ba loại bảo trì

Một nhóm gộp mười tệp thành hai tệp rồi kết luận đã xóa lịch sử và không còn tệp thừa.

Vì sao kết luận chưa có cơ sở? Hãy nêu điều cần kiểm tra riêng cho compaction, snapshot và tệp không còn tham chiếu.

### Bài 2: Tập tệp còn phải giữ

Dùng tình huống S1/S2/S3/S4. Sau khi chỉ S1 hết hạn, snapshot S2 còn được công việc giữ, S3/S4 còn trong chính sách.

Những tệp nào vẫn được snapshot tham chiếu? E có thể được xem xét thế nào? Vì sao D, A và B chưa được xóa?

### Bài 3: Lịch sử lần lượt kết thúc

Trong các lần sau, S2 được hết hạn nhưng S3 còn giữ. Sau đó S3 cũng được hết hạn, chỉ S4 cần giữ. Giả sử không có tham chiếu khác và các điều kiện an toàn được kiểm tra riêng.

Tệp nào mới trở thành ứng viên ở mỗi bước? Có được xóa C/F trong quy trình này không?

### Bài 4: Tuổi và trạng thái writer

O tạo 72 giờ trước đã được xác nhận bỏ dở; W tạo một giờ trước thuộc writer hoạt động; X nằm ngoài bảng. Bài đã xác nhận khoảng chờ 48 giờ phù hợp với loại tác vụ và có kiểm tra trạng thái.

Tác vụ dọn có thể xét tệp nào? Nếu một writer hợp lệ chạy 60 giờ, chỉ dùng ngưỡng 48 giờ có đủ bảo vệ không? Cần bổ sung bằng chứng/phối hợp gì?

### Bài 5: Đọc sai tệp để compact

Bảng có cấu trúc xóa theo giao thức. Một script chỉ đọc mọi tệp nền, ghi tệp gộp rồi xóa bản cũ trực tiếp trên object storage.

Nguy cơ đối với dữ liệu logic, metadata và reader là gì? Cần thay cách thực hiện và bộ đối chiếu nào?

### Bài 6: Giảm số tệp và chi phí

S3 có A/B/C tổng 58 MiB. S4 dùng F/C vẫn 58 MiB; F được ghi thêm 28 MiB trong khi A/B còn giữ cho lịch sử.

Byte hiện hành và byte toàn vùng có cùng giảm ngay không? Cần đo ở những thời điểm nào và những loại request/compute nào trước khi kết luận lợi ích kinh tế?

## 16. Gợi ý tự đối chiếu

**Bài 1:** Compaction thay bố cục hiện hành và tạo commit, không tự làm snapshot hết hạn hoặc mọi tệp nguồn biến mất. Cần kiểm chứng nội dung logic, chính sách/tham chiếu snapshot và danh sách tệp không còn cần theo giao thức cùng thời gian an toàn. Tên thao tác không thay bằng chứng cho từng kết quả.

**Bài 2:** Hợp các tệp còn giữ là A/B/C/D/F. E không còn được các snapshot giữ trong phạm vi bài tham chiếu nên có thể là ứng viên sau kiểm tra an toàn; không tự là đã xóa. D còn thuộc S2, A/B còn thuộc S2 và S3. Chỉ nhìn S4 sẽ bỏ sót các phụ thuộc này.

**Bài 3:** Khi S2 hết hạn và S3 còn, D mới không còn được những snapshot giữ tham chiếu; A/B vẫn thuộc S3. Khi S3 hết hạn, A/B mới có thể là ứng viên nếu không có phụ thuộc khác. C/F vẫn thuộc S4 nên không được xóa theo các bước đó. Các ngưỡng và trạng thái hoạt động phải kiểm tra trước thực thi.

**Bài 4:** Có thể xét O trong phạm vi bài; W đang hoạt động không được chọn, X ngoài phạm vi không thuộc tác vụ. Writer 60 giờ cho thấy tuổi 48 giờ đơn thuần chưa đủ. Cần trạng thái/lease/phối hợp hoặc cơ chế công cụ bảo vệ tác vụ đang dùng tệp, và chính sách cho thời lượng vượt giả định; không tự gọi mọi tệp cũ là orphan.

**Bài 5:** Có thể làm bản ghi đã xóa xuất hiện lại, bỏ qua thay đổi/schema, không tạo commit đúng và xóa tệp reader/lịch sử cần. Dùng reader/writer và thao tác rewrite/bảo trì tương thích giao thức. So tập khóa/giá trị, số dòng logic, trạng thái xóa và thử đọc các snapshot phải giữ, không chỉ đếm số tệp.

**Bài 6:** Byte hiện hành không đổi trong giả định; toàn vùng còn tăng F 28 MiB khi A/B giữ. Đo trước, ngay sau compaction và sau khi lịch sử/dọn đủ điều kiện. Tính đọc/ghi/metadata/range request, compute, dữ liệu song song và byte tính phí thực tế; tỷ lệ giảm tệp không tự bằng tỷ lệ giảm tổng chi phí.

## 17. Ghi nhớ

Compaction tối ưu bố cục dữ liệu hiện hành; hết hạn snapshot quản lý lịch sử; dọn tệp thu hồi phần không còn cần theo giao thức và chính sách. Ba việc liên quan nhưng có điều kiện và bằng chứng riêng.

Hãy xét mọi tham chiếu phải giữ, writer/reader, phạm vi root và thời gian an toàn trước thao tác xóa. Kiểm chứng nội dung logic, khả năng đọc lịch sử và chi phí sau bảo trì; quản lý thay đổi cùng Spark, dbt, điều phối và DataOps để lakehouse gọn hơn mà vẫn phục hồi và giải thích được.