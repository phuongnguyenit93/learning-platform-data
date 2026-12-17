# Vai trò của metadata, transaction log và catalog trong lakehouse

Một lakehouse không chỉ là nơi nhiều tệp dữ liệu được đặt chung. Khi có cập nhật, xóa, nhiều writer và nhiều engine, hệ thống phải biết tệp nào thuộc một phiên bản bảng, schema nào được áp dụng và khi nào một thay đổi đã được công bố. Metadata, cơ chế lịch sử giao dịch và catalog cùng giải quyết các phần của bài toán đó.

Trong Data Engineering, những thành phần này nối lưu trữ với bảng có quản lý để phục vụ biến đổi và phân tích. Luồng theo lô hoặc thời gian thực, Spark, engine SQL được dbt sử dụng, bộ điều phối, kiểm tra chất lượng, lineage và DataOps phải tương tác qua những giao diện được hỗ trợ. Không thể suy tính đúng của bảng chỉ từ việc tệp dữ liệu đọc được.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Phân biệt metadata ở cấp tệp, cấp bảng, catalog và quản trị.
- Giải thích cách snapshot và commit xác định trạng thái bảng được công bố.
- Mô tả vai trò của transaction log mà không giả định mọi định dạng có cùng cấu trúc.
- Phân biệt khám phá bảng, thực thi quyền và lineage.
- Phân tích một kịch bản đọc/ghi đồng thời và tệp chưa commit.
- Xác định những thành phần cần kiểm chứng khi có nhiều engine và khi phục hồi.

## 2. Vấn đề: một thư mục tệp không nói đủ trạng thái bảng

Giả sử một bảng có hai tệp F1 và F2. Khi sửa một phần dữ liệu, writer tạo F3 để thay F1. Trong một khoảng, cả F1, F2 và F3 có thể cùng tồn tại vật lý.

Người đọc cần biết:

- F3 đã ghi hoàn tất và được kiểm tra chưa?
- Thay đổi đã commit chưa?
- F1 còn thuộc bảng hiện tại hay chỉ được lịch sử tham chiếu?
- Một reader đang chạy có tiếp tục đọc phiên bản cũ được không?
- Nếu writer khác cũng sửa F1, ai có quyền công bố?

Liệt kê mọi tệp trong thư mục rồi đọc chúng không trả lời được những câu hỏi này. Nó có thể đọc cả dữ liệu cũ/mới hoặc tệp chưa thuộc bảng.

Một định dạng bảng và giao thức commit dùng metadata để xác định tập dữ liệu có nghĩa. Catalog giúp tìm và quản lý các bảng theo giao diện đã chọn; engine phải hiểu đúng các thành phần đó.

## 3. Những lớp metadata khác nhau

| Lớp | Nội dung điển hình | Vai trò |
|---|---|---|
| Metadata tệp | Schema vật lý, số hàng, encoding, codec, thống kê khối/cột tùy định dạng | Giúp đọc tệp và giảm công việc đọc |
| Metadata bảng | Định danh bảng, schema logic, cấu trúc phân vùng, tệp, snapshot, thuộc tính | Xác định và quản lý các phiên bản của bảng |
| Lịch sử giao dịch/commit | Thay đổi được chấp nhận, thứ tự hoặc quan hệ phiên bản, tệp thêm/bỏ theo cơ chế | Công bố trạng thái mới và hỗ trợ đồng thời, lịch sử |
| Catalog/metastore | Namespace, tên bảng, định danh/vị trí hoặc điểm tới metadata có thẩm quyền | Khám phá và truy cập bảng; có thể tham gia commit tùy hệ thống |
| Metadata quản trị | Chủ sở hữu, mô tả, phân loại, quyền, chính sách và chất lượng | Giúp quản lý và sử dụng dữ liệu |
| Metadata vận hành/lineage | Lần chạy, mã logic, đầu vào/đầu ra, kết quả kiểm tra và tiến độ | Truy vết, điều tra và vận hành |

Một sản phẩm có thể đóng gói nhiều lớp trong cùng dịch vụ. Các trách nhiệm vẫn khác nhau. Có mô tả bảng trong catalog không chứng minh dữ liệu đúng; có footer trong tệp không chứng minh tệp đã được commit vào bảng.

Metadata cũng là dữ liệu cần được bảo vệ và quản lý vòng đời. Mất metadata có thể khiến các tệp còn nguyên nhưng không còn cơ sở đáng tin để đọc đúng trạng thái bảng.

## 4. Metadata tệp: hỗ trợ đọc, không thay thế bảng

Các định dạng như Parquet hoặc ORC có thể lưu thông tin cấu trúc và thống kê phù hợp với reader. Engine có thể dùng chúng để:

- Xác định kiểu và cách giải mã.
- Chỉ đọc những cột cần thiết.
- Bỏ qua một số nhóm dữ liệu khi bộ lọc không thể khớp.
- Ước lượng lượng công việc trong phạm vi được hỗ trợ.

Những khả năng đó phụ thuộc writer đã ghi thông tin gì và reader dùng ra sao. Một bộ lọc chọn ít dòng không tự đồng nghĩa đọc ít byte nếu giá trị phân bố trong mọi nhóm.

Metadata tệp không tự biết những tệp khác đang có hiệu lực. Nó cũng không tự thực thi quan hệ khóa, định nghĩa chỉ số hoặc giao dịch cập nhật nhiều tệp.

Nếu schema ở tệp và schema ở bảng không phù hợp, cần cơ chế diễn giải hoặc kiểm tra theo định dạng bảng. Không tự hợp nhất mọi kiểu mà không xem có đổi nghĩa hoặc mất chính xác không.

## 5. Metadata bảng và snapshot

### 5.1. Snapshot xác định một trạng thái

Một snapshot hoặc phiên bản bảng mô tả trạng thái được công bố theo cơ chế hệ thống. Nó có thể tham chiếu các tập tệp, schema, cấu trúc phân vùng và những thông tin khác cần để đọc.

```mermaid
flowchart LR
    A[Định danh bảng] --> B[Phiên bản hoặc snapshot đã chọn]
    B --> C[Metadata tệp và cấu trúc liên quan]
    C --> D[Tập dữ liệu có hiệu lực]
    D --> E[Engine đọc theo semantics bảng]
```

Snapshot không nhất thiết là một bản sao vật lý đầy đủ của mọi byte. Nhiều phiên bản có thể tham chiếu chung những tệp không đổi. Vì vậy cần quản lý tham chiếu khi dọn dữ liệu cũ.

### 5.2. Nguồn thẩm quyền khác với liệt kê vật lý

Trong một bảng có quản lý, tập tệp đang có hiệu lực do cơ chế metadata/commit xác định. Tệp có mặt trong nơi lưu chưa tự thuộc bảng; tệp cũ còn tồn tại chưa tự phải được đọc vào phiên bản hiện tại.

Cụ thể nguồn thẩm quyền là log, metadata pointer, catalog hay một cơ chế phối hợp phụ thuộc định dạng và triển khai. Kiến trúc cần mô tả đúng hệ thống thực tế, không gán một sơ đồ cho mọi nền tảng.

### 5.3. Snapshot và tính nhất quán khi đọc

Một reader có thể đọc theo snapshot được chọn trong phạm vi bảo đảm của engine. Writer công bố phiên bản mới không nhất thiết làm reader đang chạy đổi tập tệp giữa chừng.

Cần kiểm tra cách engine chọn và giữ snapshot, cache metadata và làm mới. “Bảng đã commit phiên bản mới” không tự chứng minh mọi kết nối đã đọc phiên bản đó ngay trong cùng một thời điểm.

## 6. Transaction log: vai trò và giới hạn của thuật ngữ

### 6.1. Vai trò khái quát

Transaction log thường được dùng để nói về thông tin ghi nhận những thay đổi đã được chấp nhận và cách dẫn xuất trạng thái bảng. Nó có thể giúp trả lời:

- Thay đổi nào đã commit?
- Phiên bản mới dựa trên trạng thái nào?
- Tệp hoặc phần dữ liệu nào được thêm, thay thế hoặc bỏ khỏi trạng thái hiện tại?
- Schema hay thuộc tính nào thay đổi cùng commit?
- Có xung đột với writer khác không?

Tùy hệ thống, còn có thể có thông tin thao tác và metric. Không mặc định log chứa đủ mã nghiệp vụ, mọi bản ghi thay đổi hoặc toàn bộ lineage.

### 6.2. Không phải mọi định dạng dùng cùng loại log

Một số định dạng dựa trên chuỗi hành động/phiên bản được ghi theo thứ tự; số khác tổ chức snapshot, manifest, metadata và một điểm tham chiếu được cập nhật; có hệ thống dùng cấu trúc timeline hoặc các tổ hợp khác.

Trong bài, “lịch sử giao dịch” là trách nhiệm khái quát. Khi triển khai, phải xem giao thức cụ thể: commit được nhận diện ở đâu, nguồn thẩm quyền là gì và reader dựng trạng thái bằng cách nào.

Không áp thao tác chỉnh log của một định dạng cho một định dạng khác chỉ vì cả hai được gọi là lakehouse. Mọi thay đổi phải qua giao diện được hỗ trợ.

### 6.3. Log bảng khác log nguồn và log ứng dụng

| Loại | Câu hỏi chính |
|---|---|
| Log thay đổi nguồn/CDC | Nguồn đã thêm, sửa, xóa những gì theo semantics giao diện? |
| Lịch sử commit bảng | Những thay đổi nào đã được chấp nhận vào bảng này? |
| Log tác vụ | Tiến trình thực thi đã làm gì, có lỗi ở đâu? |
| Lineage | Đầu ra liên quan đầu vào, logic và lần chạy nào? |

Một commit thành công không chứng minh đã thu đủ thay đổi nguồn. Một job báo thành công không chứng minh reader đang dùng đúng snapshot. Cần nối các bằng chứng này theo phạm vi đầu cuối.

## 7. Commit và các bảo đảm giao dịch

### 7.1. Quy trình khái quát

```text
Đọc phiên bản đầu vào
→ chuẩn bị thay đổi
→ ghi dữ liệu/metadata mới theo giao thức
→ kiểm tra điều kiện commit
→ công bố trạng thái mới
→ người đọc chọn phiên bản được công bố
```

Chi tiết thay đổi theo hệ thống. Có thể dùng cập nhật metadata có điều kiện, cơ chế catalog hoặc phương thức đồng bộ khác. Việc ghi đủ tệp mới chưa phải commit nếu chưa hoàn thành điểm công bố có thẩm quyền.

### 7.2. ACID phải được hiểu trong phạm vi cụ thể

- **Atomicity:** thay đổi trong phạm vi giao dịch được công bố như một đơn vị theo bảo đảm hệ thống.
- **Consistency:** giao dịch giữ những điều kiện cấu trúc/ràng buộc mà hệ thống thực sự thực thi.
- **Isolation:** các giao dịch đồng thời tương tác theo mức cô lập được hỗ trợ.
- **Durability:** commit được giữ theo cơ chế độ bền được cung cấp.

Consistency không tự nghĩa mọi giá trị nghiệp vụ đều đúng. Nếu chưa có kiểm tra đơn vị tiền hoặc grain, một giao dịch có thể công bố nhất quán một kết quả sai.

Không mặc định giao dịch một bảng bao gồm nhiều bảng, catalog, nguồn và mọi hệ thống ngoài. Cần nêu rõ ranh giới khi cam kết tính đúng đầu cuối.

### 7.3. Ghi đồng thời và xung đột

Với kiểm soát đồng thời lạc quan, writer có thể chuẩn bị thay đổi rồi kiểm tra khi commit. Hai writer sửa cùng dữ liệu có thể xung đột; hai thay đổi tách biệt có thể được chấp nhận trong những điều kiện hệ thống cho phép.

Không nên xử lý mọi xung đột bằng cách lặp lại nguyên thao tác ghi đè cũ. Có thể cần đọc phiên bản mới, lập kế hoạch lại và áp quy tắc nguồn. Thử lại phải giữ idempotency, không cộng lại hoặc bỏ mất dữ liệu của writer khác.

## 8. Catalog: tìm đúng bảng và quản lý giao diện truy cập

### 8.1. Từ tên tới định danh và metadata

Người dùng thường truy vấn qua tên như:

```text
analytics.sales.orders
```

Catalog có thể ánh xạ namespace/tên tới định danh bảng, vị trí hoặc thông tin metadata cần thiết. Trong một số kiến trúc nó còn tham gia cập nhật điểm metadata khi commit; trong kiến trúc khác, bảng có thể được mở bằng vị trí qua cơ chế khác.

Do đó, không phải mọi bảng lakehouse bắt buộc dùng cùng một catalog tập trung. Nhưng nếu nhiều engine dùng tên hoặc catalog khác nhau, cần bảo đảm chúng thực sự trỏ tới cùng định danh và nguồn thẩm quyền theo thiết kế.

### 8.2. Catalog khác vị trí lưu trữ

Catalog không nhất thiết chứa toàn bộ dữ liệu bảng. Ngược lại, biết một đường dẫn lưu trữ chưa đủ để biết schema logic, phiên bản và chính sách đọc.

Đổi tên bảng, chuyển vị trí hoặc sao chép tệp cần được xử lý theo giao thức để không tạo hai tên tưởng cùng bảng nhưng lịch sử đã tách, hoặc một tên trỏ tới metadata không còn phù hợp.

### 8.3. Catalog và quản trị

Một dịch vụ catalog có thể cung cấp mô tả, chủ sở hữu, phân loại, quyền và các tính năng quản trị khác. Phải kiểm tra những tính năng nào được engine thực thi ở đường truy cập đang dùng.

Nếu người dùng có quyền đọc trực tiếp lưu trữ bằng một thông tin xác thực khác, quyền ở giao diện SQL chưa chắc chặn đường đó. Cần thiết kế các ranh giới thực thi quyền nhất quán, không chỉ gắn nhãn hạn chế vào catalog.

Lineage cũng có thể được hiển thị trong catalog nhưng phải được thu thập từ các tác vụ và engine liên quan. Có bảng trong catalog không tự tạo lineage hoàn chỉnh.

### 8.4. Khi catalog không sẵn sàng

Ảnh hưởng phụ thuộc engine, cache và thao tác. Một số truy vấn đang chạy có thể tiếp tục với metadata đã có; các thao tác mở bảng mới, ghi, đổi schema hoặc phục hồi có thể cần catalog ngay.

Cần thử các kịch bản thực tế thay vì khẳng định mọi thứ dừng ngay hoặc mọi thứ tiếp tục vô thời hạn. Catalog có thể là phụ thuộc quan trọng ngay cả khi một luồng đang chạy chưa bị ảnh hưởng tức thời.

## 9. Ví dụ đọc/ghi đồng thời

### 9.1. Snapshot ban đầu

Giả sử S0 tham chiếu:

| Tệp | Nội dung logic trong ví dụ |
|---|---|
| F1 | O1, amount 100 |
| F2 | O2, amount 200 |

S0 có hai đơn, tổng amount 300. Đơn vị amount là đơn vị giả định của bài; không tự gán tên tiền tệ.

### 9.2. Writer A cập nhật O1

A đọc S0, ghi F3 chứa O1 amount 120 để thay F1, rồi commit S1:

```text
S0: {F1, F2} → tổng 300
S1: {F3, F2} → tổng 320
```

F1 có thể vẫn còn vật lý vì S0 hoặc reader cũ còn cần nó. Một reader đọc S0 vẫn thấy 300 nếu khả năng giữ snapshot và tệp được bảo đảm. Reader chọn S1 thấy 320.

### 9.3. Writer B cũng dựa trên S0

B đã chuẩn bị F4 để sửa O1 thành 80 từ cùng dữ liệu F1. Nếu cơ chế đồng thời xác định đây là thay đổi xung đột với A, commit của B không được âm thầm thay mất kết quả đã công bố.

B cần xử lý theo giao thức và quy tắc nguồn: kiểm tra lại phiên bản, thứ tự nghiệp vụ, có cần tính lại hay từ chối. Đề không cho thứ tự thay đổi nghiệp vụ giữa 120 và 80, nên không đủ dữ kiện để chọn một giá trị cuối khác S1 bằng cách đoán.

Một xung đột kỹ thuật được phát hiện là cơ hội bảo vệ dữ liệu; không chỉ là lỗi cần tắt đi để job xanh.

### 9.4. Tệp mới chưa commit

Giả sử một writer tạo F5 cho O3 amount 50 nhưng lỗi trước commit. F5 không tự thuộc S1. Đọc đúng bảng S1 vẫn có O1/O2, tổng 320.

Nếu đọc trực tiếp mọi tệp vật lý F1/F2/F3/F4/F5, có thể cộng nhiều trạng thái O1 và cả dữ liệu chưa công bố. Đây là một kết quả khác với bảng, không phải bằng chứng bảng snapshot bị trùng.

Dọn F4/F5 hoặc F1 cần theo cơ chế xác định tham chiếu, tác vụ còn hoạt động và retention. Không xóa theo tên hoặc tuổi tệp một cách tự suy.

## 10. Metadata hỗ trợ tối ưu và lịch sử nhưng có giới hạn

### 10.1. Lập kế hoạch và bỏ qua dữ liệu

Thông tin phân vùng, thống kê và tập tệp giúp engine chọn phạm vi đọc. Hiệu quả phụ thuộc chất lượng metadata, tổ chức dữ liệu và khả năng reader.

Thiếu thống kê không được diễn giải thành “không có dữ liệu”. Một cơ chế tối ưu phải giữ tính đúng khi metadata chưa đủ. Không tự sửa thống kê hoặc metadata để buộc bỏ qua dữ liệu ngoài giao thức.

### 10.2. Schema và cấu trúc phân vùng

Metadata bảng có thể quản lý schema và cách tổ chức dữ liệu qua phiên bản. Nhưng hỗ trợ thêm/đổi tên/đổi kiểu hoặc thay phân vùng phụ thuộc định dạng và engine.

Đọc được một phiên bản cũ không chứng minh writer có thể ghi mọi tính năng mới. Cần ma trận tương thích cho các engine, connector và phiên bản giao thức thực sự dùng.

### 10.3. Time travel không tự là sao lưu đầy đủ

Khả năng đọc một phiên bản cũ cần metadata và những tệp nó tham chiếu còn đọc được, cùng quyền và hỗ trợ engine. Hết hạn lịch sử hoặc dọn tệp có thể làm phiên bản đó không còn truy cập được.

Một bản sao trực tiếp có thể phản ánh lỗi logic. Cần kế hoạch phục hồi phù hợp RTO/RPO và kiểm chứng, không chỉ dựa vào việc có một danh sách phiên bản.

### 10.4. Compaction và kết quả logic

Compaction có thể thay tập tệp nhưng giữ cùng giá trị logic theo hợp đồng. Metadata/commit cho phép công bố tệp thay thế mà không buộc đọc cả cũ lẫn mới.

Không tự sửa hoặc xóa tệp bên dưới một bảng có quản lý. Việc đó có thể làm snapshot tham chiếu nội dung thiếu, phá lịch sử hoặc khiến engine khác thấy trạng thái không tương thích.

## 11. Ba loại checkpoint dễ bị nhầm

| Loại | Vai trò | Không tự thay thế |
|---|---|---|
| Checkpoint metadata/log của bảng nếu định dạng sử dụng | Giúp dựng trạng thái metadata mà không xử lý lại quá nhiều lịch sử | Tiến độ đọc nguồn và trạng thái ứng dụng streaming |
| Checkpoint xử lý luồng | Giữ vị trí nguồn, trạng thái tính toán và thông tin phục hồi theo engine | Lịch sử snapshot và commit của bảng |
| Snapshot/backup vận hành | Hỗ trợ phục hồi thành phần hoặc dữ liệu theo thiết kế | Mọi bảo đảm đồng thời và tính đúng của phép biến đổi |

Một checkpoint log bảng mới không chứng minh consumer streaming đã xử lý tới cùng mốc. Một checkpoint streaming tồn tại cũng không chứng minh mọi tệp đầu ra hoặc metadata bảng còn đủ.

Khi phục hồi, phải xác định các thành phần có nhất quán với nhau không. Khởi động lại tiến trình thành công chưa đủ nếu nó đọc lại sai vị trí hoặc cộng lặp tác động.

## 12. Thiết kế cho nhiều engine và vận hành

### 12.1. Ma trận tương thích cần có

| Nội dung | Câu hỏi kiểm chứng |
|---|---|
| Định dạng bảng và phiên bản | Reader/writer nào hỗ trợ đúng giao thức đang bật? |
| Catalog | Các engine có cùng định danh bảng và cơ chế commit hợp lệ không? |
| Schema | Kiểu tiền, timestamp, null và cấu trúc lồng có được giữ nghĩa không? |
| Cập nhật/xóa | Engine có đọc đúng thông tin xóa hoặc thay đổi theo định dạng không? |
| Quyền | Chính sách được thực thi qua mọi đường đọc/ghi liên quan chưa? |
| Đồng thời | Có phát hiện xung đột và xử lý thử lại đúng không? |
| Lịch sử | Time travel, retention và consumer có tương thích không? |
| Bảo trì | Ai chạy compaction, dọn snapshot/metadata và theo lịch nào? |

Dùng chung tệp không tự bằng dùng chung một bảng có semantics tương đương. Nếu một engine bỏ qua metadata có thẩm quyền và quét đường dẫn như dữ liệu thô, nó đang dùng một giao diện khác.

### 12.2. Vai trò của Spark và dbt

Spark có thể đọc/ghi qua connector của định dạng bảng và catalog; cấu hình phải phù hợp giao thức. Một lệnh ghi tệp thông thường không tự trở thành một commit bảng.

dbt quản lý mô hình biến đổi qua engine và adapter; phạm vi giao dịch, schema evolution và bảng vật lý vẫn phụ thuộc nền tảng. Kiểm tra dbt đạt chỉ phản ánh các quy tắc đã chạy trên phạm vi của nó, không thay kiểm chứng giao thức đồng thời.

### 12.3. DataOps và bằng chứng

Phiên bản hóa cấu hình, schema, mã và các thay đổi tính năng bảng. Ghi liên kết giữa lần chạy, snapshot nguồn/đích, kiểm tra và thời điểm công bố. Chọn metric về thời gian lập kế hoạch, commit, xung đột, trạng thái catalog và phần dữ liệu chưa xử lý.

Bảo vệ metadata, catalog và quyền không kém tệp dữ liệu. Một tài khoản có thể thay điểm metadata hoặc schema có thể ảnh hưởng lớn dù không trực tiếp sửa byte của mọi tệp.

## 13. Phục hồi và xử lý bất nhất

Khi có sự cố, trước hết xác định nguồn thẩm quyền và phạm vi:

1. Dữ liệu đã commit hay mới ghi tệp?
2. Catalog có trỏ đúng định danh và metadata không?
3. Snapshot cần đọc còn đủ tệp, schema và quyền không?
4. Reader có dùng metadata cache hoặc giao diện khác không?
5. Các writer có cùng giao thức và phiên bản hỗ trợ không?
6. Việc dọn lịch sử hoặc tệp có vượt điều kiện an toàn không?

Sau đó dùng quy trình phục hồi được nền tảng hỗ trợ, đối soát dữ liệu và kiểm chứng người đọc. Không tạo lại “trạng thái bảng” bằng cách tự thêm mọi tệp nhìn thấy vào metadata: có thể đưa cả dữ liệu cũ hoặc chưa commit vào bảng.

Mục tiêu phục hồi là dữ liệu và giao diện trở lại điều kiện phục vụ, với phạm vi mất dữ liệu được xác định. Tệp còn tồn tại hoặc dịch vụ catalog khởi động lại chỉ là một phần bằng chứng.

## 14. Bài tập thực hành

### 14.1. Đề bài

Dùng S0/S1 và các tệp ở phần 9. Xét các câu hỏi:

1. S0 và S1 tham chiếu những tệp nào, tổng amount bao nhiêu?
2. Vì sao F1 còn vật lý sau S1 nhưng không được cộng vào truy vấn S1?
3. F5 đã ghi xong nhưng chưa commit có làm S1 tăng thành 370 không?
4. Writer B muốn sửa F1 dựa trên S0 gặp xung đột. Vì sao không nên bỏ kiểm tra rồi ép công bố?
5. Nếu catalog có tên bảng nhưng metadata/tệp của snapshot cần đọc đã bị dọn, tên bảng có đủ để time travel không?
6. Nêu ít nhất bốn kiểm tra trước khi cho một engine khác cùng ghi bảng.
7. Phân biệt checkpoint log bảng với checkpoint của pipeline streaming đọc nguồn.

### 14.2. Phần tự đối chiếu

**Câu 1:** S0 dùng F1/F2, tổng 300. S1 dùng F3/F2, tổng 320. Chỉ đọc các tập tệp theo metadata của phiên bản được chọn.

**Câu 2:** F1 có thể phục vụ snapshot/reader cũ. Tồn tại vật lý không tự bằng có hiệu lực trong bảng hiện tại. Commit S1 đã thay tham chiếu F1 bằng F3 theo mô hình.

**Câu 3:** Không. F5 chưa được công bố vào S1. Dữ liệu chưa commit cần quy trình xử lý riêng, không tự nhập vào bảng bằng việc liệt kê prefix.

**Câu 4:** B có thể ghi đè hoặc bỏ mất thay đổi A. Cần kiểm tra lại giao thức, trạng thái và thứ tự nghiệp vụ. Đề chưa đủ để quyết định 120 hay 80 là trạng thái đúng cuối cùng; ép commit chỉ che mất điều chưa được làm rõ.

**Câu 5:** Không. Cần metadata, dữ liệu được tham chiếu, quyền và reader phù hợp. Catalog không tạo lại những byte hoặc phiên bản đã hết vòng đời.

**Câu 6:** Định dạng/phiên bản giao thức, catalog/định danh, schema/kiểu dữ liệu, cập nhật/xóa, quyền, xung đột và thử lại, retention, bảo trì. Phải thử những thao tác engine thực sự dùng, không chỉ một câu đọc thành công.

**Câu 7:** Checkpoint log bảng phục vụ dựng trạng thái metadata nếu định dạng có cơ chế đó. Checkpoint streaming phục vụ tiến độ nguồn và trạng thái tính toán theo engine. Chúng liên quan khi vận hành đầu cuối nhưng không thể dùng thay nhau.

## 15. Câu hỏi tự kiểm tra

- Metadata tệp và metadata bảng giải quyết hai vấn đề nào khác nhau?
- Khi nào catalog tham gia commit, và vì sao phải kiểm tra kiến trúc cụ thể?
- Một giao dịch bảng nhất quán có thể vẫn công bố chỉ số sai như thế nào?
- Vì sao đọc cùng đường dẫn tệp chưa đủ chứng minh hai engine đang đọc cùng bảng?
- Những thành phần nào phải còn tồn tại để đọc lại một phiên bản cũ?
- Cần metadata vận hành nào để nối một lần chạy dbt hoặc Spark với snapshot được công bố?

Lakehouse dựa vào sự phối hợp giữa byte dữ liệu, metadata, giao thức commit và giao diện catalog. Khi trách nhiệm và nguồn thẩm quyền được làm rõ, nhóm có thể đọc/ghi đồng thời, tối ưu và phục hồi bảng mà vẫn giữ được tính đúng cùng khả năng truy vết từ nguồn đến đầu ra.