# Duy trì thứ tự thay đổi và ranh giới transaction khi cần thiết

Một nguồn cập nhật hai tài khoản trong cùng transaction để chuyển tiền. CDC có thể phát hai bản ghi, rồi hai worker hoàn tất xử lý ở thời điểm khác nhau. Nếu đích công bố từng bản ghi, người đọc có thể thấy một tài khoản đã đổi còn tài khoản kia chưa đổi. Thứ tự đúng cho từng khóa và tính nguyên tử của cả transaction là hai yêu cầu khác nhau.

Trong Data Engineering, cần xác định mức nhất quán mà sản phẩm sử dụng, rồi thiết kế thứ tự, đệm, commit và checkpoint phù hợp. Điều này áp dụng cho kho dữ liệu và lakehouse, nạp theo lô hoặc thời gian thực. Spark, các engine được dbt sử dụng, bộ điều phối, metadata, kiểm tra chất lượng, lineage và DataOps chỉ cung cấp những phần của giao thức; không tự mở rộng transaction nguồn thành một transaction đầu cuối.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Phân biệt thứ tự theo khóa, partition, transaction và phạm vi nguồn.
- Tách thời điểm nghiệp vụ, thứ tự commit và thứ tự nhận/xử lý.
- Xác định khi nào trạng thái cuối theo khóa là đủ, khi nào cần công bố nguyên khối.
- Dùng metadata transaction để biết đã thu đủ phần thuộc phạm vi capture.
- Thiết kế đệm bền, checkpoint và công bố có thể phục hồi sau lỗi.
- Kiểm chứng tính nhất quán mà không yêu cầu một thứ tự toàn cục không cần thiết.

## 2. Có nhiều loại thứ tự

| Phạm vi | Câu hỏi | Ví dụ |
|---|---|---|
| Theo thực thể/khóa | Với cùng đối tượng, thay đổi nào mới hơn? | O1 v3 phải không bị O1 v2 ghi lùi |
| Trong một partition/luồng | Các vị trí ở cùng phạm vi nguồn được đọc ra sao? | Cursor p0/105 trước p0/106 theo giao thức |
| Trong transaction | Các thao tác của cùng giao dịch được nhận diện và diễn giải thế nào? | Đổi khóa cũ rồi thêm khóa mới, hoặc nhiều sửa cùng dòng |
| Giữa transaction | Thứ tự các giao dịch có quan hệ phụ thuộc là gì? | T2 đọc/kế thừa kết quả của T1 và commit sau theo lịch nguồn |
| Theo thời gian nghiệp vụ | Sự việc có hiệu lực khi nào? | Điều chỉnh hôm nay có hiệu lực cho tuần trước |
| Theo tiếp nhận/xử lý | Consumer nhận hoặc hoàn tất công việc lúc nào? | Worker xử lý bản sau nhanh hơn bản trước |

Một trường timestamp không thay thế mọi loại thứ tự. Thời điểm bắt đầu transaction cũng không tự là thứ tự commit. ID tự tăng có thể được cấp trước khi giao dịch commit; hai giao dịch có thể commit theo thứ tự khác số đã cấp.

Cần biết metadata nào nguồn/connector thật sự bảo đảm và phạm vi so sánh của nó. Không tự chuyển mọi position thành integer rồi so chéo nguồn hoặc partition.

### 2.1. Thứ tự truyền khác thứ tự hoàn tất

Một nền truyền giữ thứ tự trong partition không bảo đảm mọi worker downstream hoàn tất cùng thứ tự nếu ứng dụng tự xử lý song song và commit tùy lúc.

Tách các giai đoạn: nguồn tạo, connector phát, transport giao, worker xử lý và đích công bố. Thứ tự ở một ranh giới không tự kéo tới ranh giới tiếp theo nếu có phân nhánh, retry hoặc đệm.

### 2.2. Không cần một thứ tự toàn cục cho mọi khóa

Nếu hai nhóm thay đổi độc lập, có thể xử lý song song trong phạm vi hợp đồng. Ép mọi sự kiện vào một hàng đợi duy nhất có thể tạo điểm nghẽn không mang thêm giá trị.

Tuy nhiên, cần chứng minh tính độc lập theo dữ liệu và nhu cầu sử dụng. Hai khóa khác nhau vẫn có thể nằm trong cùng transaction hoặc cùng một bất biến nghiệp vụ. “Khác key” không đủ để kết luận được công bố riêng.

## 3. Những mức bảo đảm cần chọn

| Mức yêu cầu | Kết quả cần có | Điều chưa tự được bảo đảm |
|---|---|---|
| Trạng thái cuối theo khóa | Sau bắt kịp, mỗi khóa phản ánh phiên bản hợp lệ mới nhất | Reader có thể từng thấy trạng thái lai giữa các khóa |
| Thứ tự thay đổi theo khóa | Các tác động của cùng khóa được diễn giải đúng thứ tự | Một giao dịch nhiều khóa chưa chắc công bố cùng lúc |
| Nguyên tử transaction tại đích | Các phần trong phạm vi transaction được công bố như một đơn vị | Nhiều bảng/hệ ngoài phạm vi giao dịch có thể chưa nhất quán |
| Một prefix đã commit của nguồn | Đích tương ứng một ranh giới giao dịch nguồn được xác định | Không tự có lịch sử đầy đủ hoặc thống nhất với nguồn khác |
| Nhất quán sản phẩm nhiều bảng | Người đọc dùng một thế hệ đầu ra có quan hệ rõ | Cần giao thức reader và công bố liên bảng, không chỉ ghi từng bảng |

Chọn theo tác vụ người dùng. Một dashboard chấp nhận eventual consistency có thể không cần mô phỏng mọi transaction nguồn. Một đối soát phải bảo toàn tổng tại mọi lần công bố có thể cần mức chặt hơn.

“Nhất quán” phải có nghĩa cụ thể trong tài liệu. Không dùng cùng từ cho việc mỗi bảng có snapshot riêng và việc mọi bảng cùng phản ánh một commit nguồn.

## 4. Metadata cần để giữ ranh giới transaction

Một envelope hoặc metadata liên quan có thể cần:

```text
source_namespace
source_stream_generation
transaction_id
commit_position hoặc commit_order trong phạm vi đã định nghĩa
event_id
event_index hoặc metadata thứ tự trong transaction
entity_key và entity_version nếu có
operation và payload có semantics rõ
transaction_start/end hoặc bằng chứng hoàn tất tương đương
số phần kỳ vọng trong phạm vi capture, nếu giao thức cung cấp
schema_version
```

Không phải mọi giao diện cung cấp tất cả các trường. Nếu thiếu metadata bắt buộc, ghi giới hạn và phương án làm rõ, không tự suy transaction chỉ từ những sự kiện có cùng giây timestamp.

### 4.1. Transaction ID không phải luôn duy nhất vô hạn

Cần namespace, vòng đời nguồn hoặc generation phù hợp để tránh nhầm sau reset, di chuyển hoặc cấp lại ID. Event ID có thể cần thêm vị trí/thứ tự record để phân biệt nhiều thao tác trong một transaction.

Một transaction có hai update cùng khóa không được chống trùng chỉ bằng transaction ID + entity key nếu hai thao tác đó cần được giữ riêng.

### 4.2. Dấu kết thúc khác mọi payload đã tới consumer

Metadata commit/end có thể đi qua đường khác dữ liệu hoặc được xử lý nhanh hơn ở worker. Nhận end chưa tự chứng minh mọi record cần thiết đã được nhận, lưu bền và kiểm tra.

Consumer cần cơ chế phát hiện đủ theo giao thức: tập định danh, count có phạm vi, các mốc partition hoặc một điều kiện tương đương. Nếu có count, phải đếm **sự kiện duy nhất**, không count cả bản giao lại.

### 4.3. Count phải tương ứng phạm vi capture

Nếu transaction nguồn sửa 10 bảng nhưng pipeline chỉ được capture 2, count toàn nguồn có thể không bằng số record pipeline nhận. Bộ lọc bảng/cột, thao tác hỗ trợ và cách connector phát metadata phải được thống nhất.

Không chờ mãi một số lượng không thuộc giao diện, cũng không tự giảm số kỳ vọng để làm transaction đạt. Cần một bằng chứng hoàn tất được nguồn/connector hỗ trợ cho chính phạm vi đang dùng.

## 5. Ví dụ xuyên suốt: hai lần chuyển cùng một số dư

### 5.1. Dữ kiện nguồn

Đây là mô hình học tập, số dư cùng một đơn vị giả định. Bảng trạng thái ban đầu của hai tài khoản:

| Tài khoản | Số dư |
|---|---:|
| A | 100 |
| B | 50 |

Tổng là 150. Không có giao dịch nghiệp vụ nào khác trong phạm vi ví dụ.

Nguồn commit hai transaction theo thứ tự đã được metadata xác nhận:

| Transaction | Commit order của fixture | Thay đổi A | Thay đổi B |
|---|---:|---|---|
| T1 | 10 | 100 → 70 | 50 → 80 |
| T2 | 11 | 70 → 50 | 80 → 100 |

Mỗi transaction có đúng hai sự kiện thuộc phạm vi capture. Chúng mang after đầy đủ của số dư, không phải số gia cần cộng. Source order 10/11 là dữ kiện có nghĩa trong nguồn của fixture; không là quy tắc suy từ timestamp hoặc ID tùy ý.

Đích trong bài cần công bố từng transaction theo thứ tự liên quan T1 rồi T2, không cho reader thấy một nửa transaction. Các trạng thái được phép công bố:

```text
Ban đầu: A=100, B=50  → tổng 150
Sau T1:  A=70,  B=80  → tổng 150
Sau T2:  A=50,  B=100 → tổng 150
```

### 5.2. Các phần xử lý có thể hoàn tất lệch thứ tự

Giả sử sau khi hệ thống phân nhánh công việc, các kết quả sẵn sàng áp vào đích theo thứ tự:

1. T1/B after 80.
2. T2/B after 100.
3. T2/A after 50.
4. T1/A after 70.

Đây là thứ tự hoàn tất phía consumer, không tuyên bố transport đã vi phạm thứ tự partition của nó. Một ứng dụng song song không giữ ranh giới commit có thể tự tạo thứ tự này dù đầu vào ban đầu có thứ tự rõ.

### 5.3. Ghi đè theo lần hoàn tất gây trạng thái sai

Nếu áp từng after khi worker xong và không kiểm soát phiên bản:

| Sau bước | A | B | Tổng |
|---|---:|---:|---:|
| 1 | 100 | 80 | 180 |
| 2 | 100 | 100 | 200 |
| 3 | 50 | 100 | 150 |
| 4 | 70 | 100 | 170 |

Cuối cùng A bị T1 ghi lùi sau T2. Tổng 170 không tương ứng trạng thái nguồn đã commit trong fixture.

### 5.4. Phiên bản theo khóa sửa được phần nào?

Nếu mỗi khóa chỉ chấp nhận source version mới hơn, T1/A đến sau T2/A sẽ bị chặn ghi lùi. Trạng thái cuối có thể đúng A=50/B=100.

Nhưng reader trước khi hoàn tất vẫn có thể thấy A=100/B=80 hoặc A=100/B=100. Đúng trạng thái cuối không chứng minh tính nguyên tử transaction ở những lần công bố trung gian.

Muốn đáp ứng yêu cầu của bài, cần biết đủ hai phần T1, đệm T2 nếu nó hoàn tất trước, công bố T1 nguyên khối rồi T2 theo thứ tự đã xác nhận. Nếu sản phẩm chỉ cần một snapshot cuối được kiểm chứng và chủ đích bỏ các trạng thái trung gian, đó là hợp đồng khác; không đánh đồng hai cách bảo đảm.

## 6. Giữ thứ tự theo khóa

### 6.1. Cách phân phối công việc

Có thể định tuyến cùng entity key vào cùng miền xử lý có thứ tự, dùng hàng đợi theo khóa hoặc kiểm soát version ở đích theo giao thức. Cần giữ namespace đủ và biết hành vi khi đổi số partition hay rebalance.

Một worker duy nhất theo khóa có thể giảm race, nhưng vẫn cần phục hồi và chống giao lại. Worker mới không tự biết version đã áp nếu trạng thái chỉ còn trong bộ nhớ worker cũ.

### 6.2. Full-state và số gia có yêu cầu khác nhau

Với after đầy đủ và mục tiêu trạng thái cuối, một phiên bản cũ có thể bị bỏ khỏi việc cập nhật hiện tại, đồng thời vẫn được giữ ở raw/lịch sử nếu cần.

Với số gia hoặc patch phụ thuộc trạng thái, bỏ phiên bản trung gian có thể làm mất đóng góp. Áp số gia hai lần cũng làm sai. Cần sổ sự kiện đã áp, chuỗi thay đổi hoặc cơ chế trạng thái được thiết kế theo semantics nguồn.

Không viết một thuật toán “giữ max version” rồi dùng cho mọi kiểu payload.

### 6.3. Cùng phiên bản khác payload

Nếu hợp đồng nguồn bảo đảm version duy nhất, cùng khóa/version mà khác giá trị là xung đột. Không chọn bằng thứ tự đến hoặc mã ngẫu nhiên.

Phiên bản cũ, bản giao lại và payload xung đột là những loại khác nhau. Metric, audit và hành vi công bố cần giữ sự phân biệt đó.

## 7. Đệm và hoàn tất transaction

### 7.1. Một trạng thái đệm có thể quản lý

```text
transaction key = source namespace + generation + transaction_id
expected boundary / expected events theo giao thức
received unique event IDs và payload references
commit order/position
schema và validation status
publication status và target commit reference
```

Đệm có thể ở kho bền thay vì giữ toàn bộ payload trong bộ nhớ. Transaction lớn có thể vượt bộ nhớ, nên cần giới hạn, spill hoặc cơ chế được nền tảng hỗ trợ.

Không tự chia một transaction lớn thành nhiều lần công bố nhỏ rồi vẫn tuyên bố nguyên tử. Nếu phải thay hợp đồng vì giới hạn, cần quyết định rõ và đánh giá tác động.

### 7.2. State machine

```mermaid
flowchart LR
    A[Observed] --> B[Capturing/Staged]
    B --> C[Complete theo giao thức]
    C --> D[Validated]
    D --> E[Đủ điều kiện thứ tự công bố]
    E --> F[Committed ở đích]
    F --> G[Checkpoint/ACK theo phạm vi]
    B --> H[Chưa đủ hoặc lỗi có dấu vết]
    H --> B
```

Một transaction đã complete có thể chưa được công bố nếu transaction trước liên quan còn thiếu. Trạng thái “chờ thứ tự” khác với “chưa nhận đủ payload”.

### 7.3. Đừng giả định commit order là dãy số liên tục

Trong fixture biết T1 rồi T2. Trong nguồn thật, vị trí có thể có khoảng trống vì thao tác khác, bảng ngoài phạm vi hoặc định dạng log. Không đợi mọi số nguyên giữa hai position nếu giao thức không nói chúng đều là record pipeline phải nhận.

Muốn xác định không có transaction liên quan bị bỏ, cần metadata tiến độ/hoàn tất của nguồn và phạm vi capture. `MAX(commit_position)` quan sát được không tự chứng minh mọi thay đổi trước đó đã có.

### 7.4. Timeout không biến transaction thiếu thành đủ

Khi chờ quá lâu, có thể cảnh báo, retry, cách ly phạm vi hoặc dùng quy trình rebuild. Không bỏ một record lỗi rồi công bố phần còn lại như transaction nguyên vẹn.

Một transaction thiếu có thể làm chặn prefix công bố và tăng độ trễ. Cần thiết kế khả năng vận hành, giới hạn đệm và ưu tiên xử lý; không che tình trạng đó bằng cách tiến checkpoint qua khoảng trống.

## 8. Commit tại đích trong một phạm vi giao dịch

Nếu đích hỗ trợ transaction phù hợp cho mọi dòng liên quan, có thể xử lý theo giao thức khái niệm:

```text
BEGIN target transaction

Nhận quyền công bố/khóa tiến độ cho miền liên quan.
Nếu source transaction đã commit ở đích:
    xác nhận cùng định danh/nội dung/phạm vi;
    trả lại bằng chứng cũ, không áp thêm.
Nếu chưa:
    xác nhận đủ các sự kiện duy nhất và kết quả kiểm tra;
    xác nhận điều kiện thứ tự nguồn được đáp ứng;
    áp tất cả các dòng thuộc source transaction trong phạm vi;
    ghi ledger đã áp và target commit metadata;
    cập nhật tiến độ nếu nó thuộc cùng transaction này.

COMMIT
```

Đây là mô hình giao thức, không phải script SQL chạy chung mọi engine. Những thao tác claim, khóa, unique và kiểm tra phải được thực thi đúng dưới đồng thời; một SELECT trước rồi INSERT sau ở hai tiến trình không tự loại race.

### 8.1. Ghi dữ liệu và ledger phải có quan hệ phục hồi rõ

Nếu ledger đánh dấu đã áp trước dữ liệu ở một transaction riêng, lỗi có thể làm retry bỏ transaction chưa thực hiện. Nếu dữ liệu commit rồi ledger thất bại, retry có thể áp lại nếu không có cơ chế nhận diện.

Có thể dùng cùng transaction khi khả thi, hoặc một giao thức commit/tra trạng thái/idempotency được kiểm chứng khi các thành phần tách rời. Không chỉ thêm một cột status rồi suy ra đã có nguyên tử đầu cuối.

### 8.2. Một transaction nguồn vào một bảng lakehouse

Nếu các thay đổi liên quan được chuẩn bị và commit trong một bảng có snapshot đúng, người đọc có thể chọn snapshot trước hoặc sau theo bảo đảm engine. Cần đọc qua giao diện bảng, không quét cả tệp cũ/mới vật lý.

Khả năng đó phụ thuộc định dạng, engine và commit thực tế. Một batch Spark hoàn tất không tự chứng minh nó chứa đúng các phần của một transaction hoặc mọi query dùng cùng snapshot.

## 9. Nhiều bảng hoặc nhiều hệ thống đích

### 9.1. Commit từng bảng chưa tạo commit cả sản phẩm

Nguồn có thể sửa đơn và thanh toán trong cùng transaction, nhưng pipeline ghi hai bảng lakehouse bằng hai commit riêng. Reader giữa hai commit có thể thấy một bảng mới, một bảng cũ.

Mức cô lập của mỗi bảng không tự tạo tính nguyên tử liên bảng. Cần xem nền tảng có hỗ trợ phạm vi giao dịch đó không hoặc thiết kế một lớp công bố sản phẩm.

### 9.2. Công bố theo thế hệ đầu ra

Một phương án là dựng các bảng/phiên bản ứng viên, kiểm tra, rồi công bố một tham chiếu thế hệ cho reader. Thế hệ xác định rõ snapshot nào của mỗi bảng được dùng cùng nhau.

```text
Generation G1 → orders snapshot O10, payments snapshot P8
Generation G2 → orders snapshot O11, payments snapshot P9
```

Reader phải lấy và giữ một generation trong phạm vi truy vấn/công việc cần nhất quán. Nếu mỗi lần mở bảng lại đọc “latest” độc lập, nó vẫn có thể trộn G1/G2.

Tham chiếu generation cần cơ chế công bố nguyên tử/được hỗ trợ của chính nó. Một tệp latest do nhiều writer tự thay không tự tạo giao thức đồng thời đúng.

### 9.3. Tác động bên ngoài

Gửi thông báo hoặc gọi API ngoài không tự rollback cùng transaction bảng. Có thể cần một sổ ý định tác động với định danh ổn định và cơ chế giao nhận phù hợp.

Không gọi exactly once cho mọi hiệu ứng nếu hệ thống nhận không tham gia bảo đảm. Phải nêu rõ ranh giới, cách nhận diện giao lại và tình huống phản hồi bị mất.

## 10. Checkpoint không được nhảy qua khoảng chưa xử lý

### 10.1. Mốc đã thấy khác mốc đã hoàn tất

Một worker thấy position 105 đã xử lý nhưng position 104 chưa hoàn tất không được mặc định tiến checkpoint “mọi dữ liệu tới 105 đã xong”. Cần mốc hoàn tất liên tục theo semantics nguồn, hoặc tập trạng thái từng phần có cơ chế phục hồi tương đương.

Với nhiều partition, tiến độ thường có cấu trúc theo từng phạm vi. Không gộp MAX offset của tất cả thành một scalar mất thông tin.

### 10.2. Transaction trải nhiều partition

Nếu một transaction có dữ liệu trên nhiều partition, cần biết những phần nào đã được capture và commit ở đích. Mỗi partition tiến độc lập có thể đòi hỏi cơ chế staging/transaction coordinator phù hợp yêu cầu.

ACK có thể xác nhận đã lưu bền raw trước khi đã công bố nghiệp vụ, nếu ledger bền bảo đảm phần chờ xử lý không bị quên. Khi đó cần hai loại tiến độ hoặc trạng thái phân biệt; không gọi cả hai là “đã đồng bộ xong”.

### 10.3. Điểm lỗi sau commit trước ACK

Transaction đã có thể nhìn thấy ở đích nhưng nguồn/điều phối chưa nhận xác nhận. Retry phải nhận diện source transaction/event đã áp và không cộng lại.

Đặc biệt với số gia, một lần replay có thể làm số dư lệch nếu ledger và dữ liệu không có giao thức nhất quán. Khởi động lại tiến trình thành công chưa đủ để nghiệm thu phục hồi.

## 11. Tải, phân vùng và độ trễ

### 11.1. Đánh đổi của việc chờ đủ

Giữ ranh giới transaction có thể tăng độ trễ khi một phần tới muộn hoặc lỗi. Transaction lớn có thể cần nhiều đĩa staging và thời gian commit. Cần đo phần việc chờ, không chỉ tốc độ sự kiện/giây.

Có thể song song hóa chuẩn bị những miền độc lập, nhưng thứ tự công bố phải giữ những phụ thuộc được yêu cầu. Không ép một thứ tự toàn nguồn nếu sản phẩm chỉ cần một miền nhỏ và đã xác định được mức độc lập.

### 11.2. Head-of-line blocking

Một phần lỗi ở transaction trước có thể chặn các transaction sau trong cùng prefix cần công bố. Có thể tách miền công bố khi có cơ sở, nhưng không tự bỏ quan hệ transaction hoặc bất biến chung để giảm hàng chờ.

Cần đường xử lý dữ liệu lỗi có chủ sở hữu, retention đủ và cảnh báo trước khi lịch sử nguồn không còn đọc lại được. Một hàng chờ bền không tạo dung lượng vô hạn.

### 11.3. Hợp nhất hay bỏ trạng thái trung gian

Với sản phẩm chỉ yêu cầu snapshot cuối, có thể chủ đích gộp nhiều thay đổi vào một lần công bố nếu giữ đúng semantics. Nhưng không dùng việc này để tuyên bố đã phục vụ mọi transaction trung gian.

Sổ sự kiện có thể vẫn giữ lịch sử dù bảng phục vụ gộp công bố. Hai đầu ra có grain và bảo đảm khác nhau; cần tài liệu riêng để người dùng không suy quá phạm vi.

## 12. Kiểm chứng tính đúng

| Phép thử | Bằng chứng cần xem |
|---|---|
| Hai thay đổi cùng khóa hoàn tất ngược | Không ghi lùi; semantics patch/số gia được giữ |
| Transaction hai khóa có một phần trễ | Reader không thấy nửa transaction nếu hợp đồng yêu cầu |
| Commit marker tới trước payload | Không công bố chỉ vì đã thấy end |
| Bản gửi lại làm count tăng | Hoàn tất dựa trên sự kiện duy nhất, không đếm trùng |
| Transaction sau đủ trước transaction trước | Chờ/điều hòa đúng điều kiện thứ tự được chọn |
| Lỗi sau đích commit trước ACK | Không tạo thêm hiệu ứng |
| Transaction nhiều bảng | Reader dùng đúng thế hệ hoặc phạm vi giao dịch được hứa |
| Snapshot handoff có giao dịch đang chạy | Không thiếu/chồng sai, trạng thái ở mốc xác định khớp nguồn |
| Schema/DDL xen với dữ liệu | Dùng schema đúng phiên bản, không diễn giải tùy ý |
| Vượt retention/đệm | Phát hiện không đủ cơ sở tiếp tục và có đường phục hồi |

Một kiểm tra tổng 150 ở cuối chưa chứng minh reader không từng thấy 180/200. Muốn nghiệm thu tính nguyên tử cần quan sát những snapshot hoặc lần đọc trong quá trình commit theo giao thức reader.

Một test cuối cũng không phát hiện mọi giá trị bù nhau. So A/B, phiên bản, transaction ledger và phạm vi nguồn, không chỉ tổng.

## 13. Metadata, quan sát và DataOps

Theo dõi transaction đang staged, complete nhưng chờ thứ tự, đã commit nhưng chưa ACK, số byte đệm, tuổi transaction chưa xong, xung đột và lag theo từng phạm vi nguồn. Metric sự kiện tổng có thể che một transaction nhỏ bị kẹt lâu.

Giữ liên kết source transaction/position với batch, phiên bản mã, target snapshot/generation và kết quả kiểm tra. Lineage bảng giúp tìm downstream; metadata giao dịch/tiến độ giúp xác định phạm vi cần replay hoặc đối soát.

Spark có thể xử lý song song và staging, nhưng checkpoint của một query không tự bảo đảm nguyên tử của nhiều hệ đích. Các mô hình dbt được điều phối theo phụ thuộc cũng không tự cùng một transaction chỉ vì chạy trong cùng DAG. Phải xem phạm vi engine và cách người dùng đọc.

DataOps quản lý cấu hình thứ tự, mapping metadata, schema, cổng công bố và runbook. Khi đổi số partition, routing key, connector hoặc kiểu payload, đánh giá lại bảo đảm chứ không chỉ so throughput.

Quyền và retention áp dụng cho staging, before image, checkpoint và log. Có thể giữ tham chiếu được bảo vệ để truy vết thay vì đưa toàn payload nhạy cảm vào mọi log lỗi.

## 14. Bài tập phân tích

### 14.1. Đề bài

Dùng T1/T2 và thứ tự hoàn tất ở phần 5. Đích yêu cầu từng transaction được công bố nguyên khối theo thứ tự nguồn của fixture.

1. Tính trạng thái cuối nếu ghi đè theo thứ tự worker hoàn tất, không version guard.
2. Nếu có version guard theo khóa, trạng thái cuối có thể đúng nhưng những trạng thái trung gian nào vẫn vi phạm yêu cầu?
3. T2 đã đủ hai sự kiện, T1 chỉ có B. Có được công bố T2 ngay theo hợp đồng đề không?
4. Commit marker T1 tới, nhưng phần A chưa được lưu bền. T1 đã đủ điều kiện công bố chưa?
5. Một bản T1/B giao lại làm số dòng nhận của T1 thành 2 dù vẫn thiếu A. Count đơn thuần có an toàn không?
6. Nguồn metadata có position không liên tục. Có được đợi mọi số nguyên giữa 10 và 20 mà không biết semantics không?
7. Lỗi sau commit T1 trước ACK cần bằng chứng gì để replay an toàn?
8. Nếu A/B ở hai bảng đích không có transaction chung, nêu một hướng công bố và yêu cầu phía reader.

### 14.2. Phần tự đối chiếu

**Câu 1:** Sau B80, B100, A50, A70, đích cuối A70/B100, tổng 170. A đã bị ghi lùi từ trạng thái T2 về T1.

**Câu 2:** Guard có thể giữ A50/B100, tổng 150 ở cuối. Nhưng A100/B80 tổng 180 và A100/B100 tổng 200 có thể đã được công bố trước đó. Chúng không tương ứng một prefix transaction hoàn chỉnh của nguồn trong fixture.

**Câu 3:** Không theo hợp đồng đã chọn: phải công bố T1 rồi T2. T2 có thể staged/validated chờ điều kiện thứ tự. Nếu muốn chỉ công bố một snapshot cuối bỏ trạng thái trung gian, cần hợp đồng khác được thiết kế rõ; không tự thay yêu cầu giữa lúc lỗi.

**Câu 4:** Chưa. Marker không chứng minh mọi payload đã nhận/lưu bền. Cần điều kiện hoàn tất đúng phạm vi và kết quả kiểm tra.

**Câu 5:** Không. Hai lần nhận cùng T1/B là một sự kiện duy nhất. Cần tập ID hoặc count duy nhất và những mốc hoàn tất phù hợp; nếu không có thể công bố transaction chỉ chứa B.

**Câu 6:** Không. Số vị trí có thể có khoảng trống hoặc chứa thao tác ngoài scope. Dùng metadata tiến độ theo giao thức, không tự tạo một tập kỳ vọng từ mọi số nguyên.

**Câu 7:** Cần source transaction/event ID ổn định, trạng thái commit/ledger có quan hệ phục hồi đúng với dữ liệu, target snapshot hoặc tham chiếu tương đương và cách tra/khóa dưới đồng thời. Retry không được áp số gia hoặc tạo hiệu ứng lần nữa chỉ vì ACK mất.

**Câu 8:** Có thể dựng snapshot của hai bảng theo một generation rồi công bố tham chiếu generation bằng cơ chế phù hợp. Reader phải giữ cùng generation để mở cả hai; đọc latest riêng từng bảng vẫn có thể trộn phiên bản. Nền tảng hỗ trợ transaction nhiều bảng cũng có thể là lựa chọn nếu đã kiểm chứng phạm vi bảo đảm.

## 15. Câu hỏi tự kiểm tra

- Vì sao thứ tự nhận khác thứ tự commit và thứ tự hoàn tất?
- Một bảng mới nhất theo khóa đã đủ cho bất biến nhiều khóa trong những điều kiện nào?
- Metadata transaction phải tương ứng bộ lọc capture ra sao để không chờ sai count?
- Checkpoint theo partition cần bảo vệ khoảng chưa hoàn tất thế nào?
- Trường hợp nào được bỏ phiên bản cũ của full-state nhưng không được bỏ một patch/số gia?
- Khi nào một generation sản phẩm thất bại trong việc bảo đảm nhất quán dù mọi bảng riêng lẻ đều commit đúng?

Duy trì thứ tự và ranh giới transaction bắt đầu từ mức nhất quán mà người dùng cần. Khi phạm vi nguồn, metadata hoàn tất, đệm bền và giao thức công bố được xác định rõ, nhóm có thể song song hóa phần việc phù hợp mà vẫn giữ phiên bản đúng, phục hồi sau lỗi và chứng minh những trạng thái người đọc được phép nhìn thấy.