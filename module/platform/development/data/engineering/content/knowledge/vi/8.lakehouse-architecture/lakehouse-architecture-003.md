# Quản lý snapshot, transaction và cập nhật đồng thời

Trong lakehouse, nhiều tác vụ có thể cùng đọc một bảng: báo cáo đang chạy, pipeline tiếp nhận ghi dữ liệu mới và một backfill sửa lịch sử. Nếu mỗi tác vụ tự liệt kê tệp rồi ghi đè những tệp nó đã đọc, người dùng có thể nhận dữ liệu ghi dở hoặc một cập nhật hợp lệ bị mất.

Snapshot và transaction tạo ra ranh giới để đọc một trạng thái bảng nhất quán và công bố thay đổi có kiểm soát. Tuy nhiên, giao dịch một bảng không tự bảo vệ mọi quy tắc nghiệp vụ, không tự tạo giao dịch nhiều bảng và không làm mọi retry an toàn. Người thiết kế phải hiểu giao thức bảng, mức cô lập, cơ chế phát hiện xung đột và vòng đời những tệp vẫn được reader sử dụng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích snapshot là một trạng thái logic của bảng, không nhất thiết là bản sao đầy đủ dữ liệu.
- Mô tả vòng đời đọc, chuẩn bị, kiểm tra và commit của một transaction lakehouse.
- Phân biệt atomicity, isolation và durability trong phạm vi bảo đảm thực tế.
- Nhận diện lost update, write skew và các xung đột phụ thuộc cơ chế bảng.
- Thiết kế retry, xử lý kết quả commit chưa rõ và ngăn lần chạy cũ ghi đè kết quả mới.
- Phối hợp Spark, dbt, điều phối, công bố nhiều bảng và dọn snapshot trong quy trình DataOps.

## 2. Snapshot là trạng thái bảng có thể xác định

### 2.1. Dữ liệu vật lý và trạng thái logic khác nhau

Một vùng lưu trữ có thể chứa:

```text
Tệp thuộc trạng thái hiện hành
Tệp thuộc các trạng thái cũ còn giữ
Tệp mới writer đang chuẩn bị
Tệp còn lại sau lần ghi thất bại
Metadata, manifest hoặc log quản lý bảng
```

Không thể lấy mọi tệp đang tồn tại trong prefix rồi coi đó là dữ liệu hiện hành. Giao thức bảng quy định metadata nào xác định những tệp và thao tác hợp thành một trạng thái hợp lệ.

**Snapshot** là một trạng thái logic cụ thể mà reader có thể chọn theo khả năng của hệ thống. Tùy công nghệ, hệ thống có thể dùng snapshot ID, version, commit hoặc một cơ chế tương đương để định danh trạng thái đó.

Không phải mọi sản phẩm dùng cùng cách biểu diễn. Một số cấu trúc lưu metadata trực tiếp, một số tái dựng trạng thái từ log và checkpoint. Khi thiết kế, cần hiểu cơ chế của bảng thực tế thay vì suy từ tên gọi.

### 2.2. Snapshot không bắt buộc sao chép toàn bộ dữ liệu

Hai snapshot có thể cùng tham chiếu nhiều tệp không thay đổi. Một cập nhật chỉ tạo tệp hoặc cấu trúc thay đổi liên quan, rồi công bố metadata mới theo giao thức.

```mermaid
flowchart TD
    S0[Snapshot S0] --> A[Tệp A]
    S0 --> B[Tệp B]
    S1[Snapshot S1] --> A
    S1 --> C[Tệp C thay phần B]
```

Trong ví dụ khái niệm, S0 dùng A/B, S1 dùng A/C. B vẫn có thể cần cho reader S0 hoặc lịch sử còn được giữ. Xóa B ngay khi S1 xuất hiện có thể phá truy vấn đang đọc S0.

Snapshot không tự là backup độc lập. Nếu các snapshot cùng tham chiếu dữ liệu trên một miền lưu trữ và dữ liệu đó bị xóa ngoài giao thức, nhiều snapshot có thể cùng bị ảnh hưởng.

### 2.3. Đọc một snapshot không đồng nghĩa mọi truy vấn dùng cùng snapshot

Một truy vấn có thể được engine gắn với một trạng thái bảng ổn định. Hai truy vấn liên tiếp có thể chọn hai trạng thái khác nhau nếu ở giữa có commit mới và không có cơ chế giữ phiên bản chung.

Nếu một phép đối soát cần cùng ảnh dữ liệu, phải ghi hoặc chọn snapshot/version phù hợp. Không tự suy rằng một notebook hoặc một kết nối SQL đang mở đã tạo giao dịch đọc xuyên mọi câu lệnh theo cùng cách.

Với nhiều bảng, snapshot nhất quán của từng bảng riêng lẻ chưa tạo thành một ảnh nghiệp vụ nhất quán giữa các bảng. Phần công bố nhiều bảng được trình bày ở phía sau.

## 3. Transaction bảo vệ phạm vi nào?

### 3.1. ACID cần được hiểu theo bảo đảm cụ thể

| Thuộc tính | Ý nghĩa trong phạm vi giao dịch | Điều không tự được bảo đảm |
|---|---|---|
| Atomicity — nguyên tử | Thay đổi thuộc một commit được công bố theo ranh giới nguyên tử được hỗ trợ | Không tự bao phủ nhiều bảng, API và dashboard |
| Consistency — nhất quán | Những ràng buộc/quy tắc được thực thi được duy trì | Không tự hiểu mọi định nghĩa kinh doanh hoặc khóa chưa cưỡng chế |
| Isolation — cô lập | Tương tác đọc/ghi đồng thời tuân theo mức cô lập đã chọn | Không có nghĩa mọi transaction đều chạy như chỉ có một writer |
| Durability — bền vững | Commit đã được xác nhận được giữ theo bảo đảm hệ thống | Không thay chính sách backup hoặc bảo vệ khỏi thao tác xóa có quyền |

Một bảng có transaction không tự chứng minh `payment_id` duy nhất nếu giao thức/engine không cưỡng chế ràng buộc đó. Hai writer vẫn có thể append cùng sự kiện nếu cơ chế commit không xem đó là xung đột.

### 3.2. Một giao dịch không nhất thiết là một câu SQL

Một transaction bảng có thể được tạo bởi một câu lệnh SQL, một lần ghi DataFrame hoặc một API. Ngược lại, một script gồm ba câu SQL có thể tạo ba commit riêng.

Cần xác minh:

- Đơn vị atomic commit là gì?
- Một lệnh có ghi nhiều partition/bảng không, và phần nào được bảo vệ?
- Các thao tác DDL, dữ liệu và metadata có chung giao dịch không?
- Engine hỗ trợ cách mở/đóng transaction nào trên loại bảng đó?
- Reader của các engine khác có hiểu cùng trạng thái không?

Không dùng tên transaction trong mã ứng dụng để suy ra một giao dịch phân tán thật sự nếu nền tảng không cung cấp bảo đảm đó.

### 3.3. Dữ liệu chuẩn bị có thể tồn tại trước commit

Writer có thể ghi tệp mới trước khi commit metadata. Reader tuân thủ giao thức chưa xem các tệp đó là dữ liệu bảng hiện hành.

Nếu writer thất bại, tệp chuẩn bị có thể còn lại để được dọn sau theo quy trình. Atomicity của trạng thái bảng không bắt buộc mọi tệp vật lý chỉ xuất hiện đúng tại thời điểm commit.

Vì vậy, nhìn thấy tệp mới bằng LIST không có nghĩa transaction đã thành công. Ngược lại, tệp không được snapshot hiện hành tham chiếu chưa chắc là rác có thể xóa ngay.

## 4. Vòng đời một transaction lakehouse

Một mô hình khái niệm thường gặp:

```text
1. Chọn snapshot đầu vào và ghi nhận ý định thao tác
2. Đọc dữ liệu/metadata cần thiết
3. Tính thay đổi và ghi phần dữ liệu chuẩn bị
4. Kiểm tra điều kiện commit và các thay đổi đồng thời
5. Công bố metadata/commit mới theo cơ chế được hỗ trợ
6. Xác nhận kết quả, ghi metadata lần chạy và công bố sản phẩm nếu đủ điều kiện
```

Đây là mô hình giải thích, không phải mô tả thuật toán giống nhau của mọi định dạng bảng. Có hệ thống dùng các mức khóa, dịch vụ điều phối hoặc cấu trúc commit khác nhau.

### 4.1. Read set, write set và predicate

- **Read set:** phần dữ liệu hoặc metadata transaction đã dựa vào.
- **Write set:** phần dữ liệu hoặc metadata transaction định thay đổi.
- **Predicate:** điều kiện xác định phạm vi, chẳng hạn `business_date = D` hoặc “mọi dòng có customer_id = C1”.

Phát hiện xung đột có thể dựa trên file, partition, hàng, predicate hoặc metadata tùy giao thức/engine. Cùng hai phép cập nhật logic nhưng cơ chế khác nhau có thể tạo mức xung đột khác nhau.

Một thao tác đọc toàn bảng rồi thay một phạm vi lớn có thể xung đột nhiều hơn một thao tác có phạm vi hẹp và được cơ chế bảng nhận biết. Tuy vậy, thu hẹp predicate chỉ hợp lệ nếu giữ nguyên ý nghĩa nghiệp vụ.

### 4.2. Optimistic concurrency control

Trong một mô hình **kiểm soát đồng thời lạc quan — OCC**, các writer có thể chuẩn bị công việc đồng thời. Tới lúc commit, hệ thống kiểm tra những thay đổi xảy ra từ snapshot ban đầu và quyết định có thể công bố, cần thử lại hay phải báo xung đột.

Một cập nhật con trỏ metadata có điều kiện có thể là một phần cơ chế, nhưng chỉ so token metadata chưa đủ tự bảo vệ mọi quy tắc dữ liệu. Giao thức còn phải xác định khi trạng thái gốc thay đổi thì các read/write/predicate liên quan có còn hợp lệ không.

Không tự xây một phép ghi đè metadata rồi gọi đó là OCC đầy đủ. Writer và reader phải tuân thủ cùng giao thức được hỗ trợ.

### 4.3. Khóa cũng có phạm vi và vòng đời

Một hệ thống có thể dùng khóa để phối hợp một số thao tác. Cần biết khóa áp dụng cho bảng, metadata, partition hay một bước ngắn của commit; ai quản lý timeout/lease; và điều gì xảy ra khi writer mất kết nối.

Có khóa không tự bảo đảm khóa không bị bỏ qua qua một đường ghi khác. Mọi writer có quyền thay bảng cần đi qua cơ chế tương thích.

## 5. Lịch đồng thời: lost update

Tình huống học tập giả định, không phải thiết kế ứng dụng tồn kho sản xuất:

```text
S0 có stock = 10
W1 đọc 10, muốn giảm 6 → chuẩn bị ghi 4
W2 đọc 10, muốn giảm 5 → chuẩn bị ghi 5
W1 công bố 4
W2 ghi đè thành 5 mà không kiểm tra điều kiện
```

Kết quả 5 làm mất ảnh hưởng của W1. Đây là **lost update** theo lịch thao tác vừa nêu. Hai yêu cầu giảm tổng 11 còn vi phạm quy tắc không âm nếu cần cùng được chấp nhận.

### 5.1. Phát hiện xung đột mới là bước đầu

Nếu cơ chế phát hiện W2 dựa vào trạng thái cũ và từ chối commit, dữ liệu không bị ghi đè âm thầm. Nhưng retry đúng không phải chỉ ghi lại giá trị 5 trên snapshot mới.

W2 cần đọc lại trạng thái 4, đánh giá lại điều kiện nghiệp vụ và thấy không thể giảm tiếp 5 theo quy tắc không âm. Kết quả có thể là từ chối yêu cầu hoặc xử lý theo cơ chế nghiệp vụ phù hợp.

Giá trị tuyệt đối đã tính từ dữ liệu cũ không được coi như một phép biến đổi còn đúng sau khi đầu vào thay đổi. Cần phân biệt retry bước commit với chạy lại cả transaction.

### 5.2. Không dùng ví dụ để suy lakehouse luôn phù hợp đường giao dịch trực tuyến

Các ví dụ giúp hiểu tính đúng khi cập nhật. Lựa chọn hệ thống cho một thao tác nghiệp vụ còn phụ thuộc độ trễ, mức đồng thời, ràng buộc và khả năng phục hồi. Kho/lakehouse phục vụ phân tích không tự là lựa chọn cho mọi giao dịch cần kiểm soát tức thời.

## 6. Các mức cô lập và write skew

### 6.1. Snapshot đọc ổn định không tự là serializable

**Snapshot isolation** theo mô hình thường dùng cho phép một transaction đọc một ảnh dữ liệu ổn định và có quy tắc kiểm soát xung đột ghi. Nó có thể vẫn cho phép những lịch đồng thời không tương đương với một thứ tự chạy tuần tự của toàn bộ transaction.

**Serializable** yêu cầu hiệu ứng của các transaction đã commit tương đương một thứ tự tuần tự nào đó, theo phạm vi bảo đảm của hệ thống. Không nhất thiết hệ thống thực sự chạy từng transaction một.

Tên mức cô lập và cách phát hiện xung đột cần đọc theo engine/định dạng bảng thực tế. Không gắn nhãn snapshot isolation hoặc serializable chỉ vì có snapshot ID hoặc một file log giao dịch.

### 6.2. Ví dụ write skew trên hai dòng khác nhau

Một bảng điều khiển giả định có hai tuyến A/B đang ACTIVE. Quy tắc là luôn có ít nhất một tuyến ACTIVE.

```text
W1 đọc snapshot: A ACTIVE, B ACTIVE
W2 đọc cùng snapshot: A ACTIVE, B ACTIVE
W1 thấy B ACTIVE nên đổi A thành INACTIVE
W2 thấy A ACTIVE nên đổi B thành INACTIVE
```

Hai write set không trùng hàng. Nếu cơ chế chỉ ngăn ghi cùng hàng và cho cả hai commit, trạng thái cuối không có tuyến ACTIVE, trái quy tắc. Đây là một ví dụ **write skew**.

Muốn bảo vệ quy tắc cần cơ chế mức cô lập/kiểm tra predicate phù hợp, phối hợp việc ghi hoặc thiết kế lại nơi thực thi ràng buộc. Kiểm tra mỗi transaction trên snapshot riêng là chưa đủ.

Một kiểm tra sau commit có thể phát hiện vi phạm, nhưng không tương đương ngăn nó trước khi người dùng sử dụng. Phải chọn ranh giới bảo vệ theo hậu quả của đầu ra.

### 6.3. Cùng tệp khác hàng có thể vẫn xung đột

Ngược lại, hai transaction sửa hai hàng khác nhau có thể xung đột nếu cơ chế bảo vệ dựa trên tệp hoặc phạm vi rộng hơn. Đây không nhất thiết là lỗi; đó có thể là đánh đổi về đơn vị phát hiện xung đột.

Khi đánh giá concurrency, cần xem cả tính đúng và tỷ lệ commit thất bại/retry. Cấu trúc partition, kích thước tệp và phạm vi ghi có thể ảnh hưởng khả năng chạy song song, nhưng không được tối ưu bằng cách bỏ qua điều kiện cần bảo vệ.

## 7. Tình huống xuyên suốt: tiếp nhận, hiệu chỉnh và snapshot báo cáo

Dữ kiện dưới đây là giả định học tập. Tiền là **VND nguyên**. Bảng `payment_current` có grain một payment ở phiên bản nguồn hiện hành; khóa `(source_system, payment_id)` và source_version tăng đáng tin theo payment.

### 7.1. Trạng thái đầu S0

| payment_id | source_version | business_date | amount_vnd |
|---|---:|---|---:|
| P1 | 1 | 2026-05-01 | 100000 |
| P2 | 1 | 2026-05-01 | 200000 |

Tổng S0 là **300000**. Nguồn của cả hai dòng là SHOP_A. Bài không có nhiều tiền tệ, hoàn tiền hoặc thay đổi ngày.

Hai writer cùng bắt đầu từ S0:

- W1 nhận payment mới P3 version 1, ngày 02/05, tiền 50000.
- W2 nhận hiệu chỉnh P1 version 2, ngày 01/05, tiền 120000.

Hợp đồng yêu cầu giữ cả payment mới và hiệu chỉnh hợp lệ. Không dùng thời điểm commit làm thứ tự phiên bản nguồn.

### 7.2. Một lịch commit hợp lệ về kết quả

Giả sử W1 commit trước, tạo S1:

```text
P1 v1 = 100000
P2 v1 = 200000
P3 v1 = 50000
Tổng S1 = 350000
```

Sau khi xử lý thay đổi đồng thời theo cơ chế bảng, W2 commit thành công tạo S2:

```text
P1 v2 = 120000
P2 v1 = 200000
P3 v1 = 50000
Tổng S2 = 370000
```

Cơ chế có thể cho phép W2 commit sau kiểm tra, hoặc yêu cầu đọc/tính lại tùy phạm vi và giao thức. Không khẳng định luôn không xung đột chỉ vì hai writer tác động payment khác nhau.

W2 không được dùng cách “ghi lại toàn bộ S0 đã sửa P1” rồi làm mất P3. Ghi thay toàn bảng từ một ảnh cũ là phạm vi khác với cập nhật đúng P1.

### 7.3. Reader có thể thấy những gì?

Một báo cáo gắn đúng S0 trong suốt truy vấn đọc tổng 300000, dù S1/S2 được commit khi truy vấn còn chạy. Báo cáo chọn S1 đọc 350000; báo cáo chọn S2 đọc 370000.

Những số này không tự mâu thuẫn. Cần ghi phiên bản và thời điểm được sử dụng. Nếu yêu cầu báo cáo mới nhất sau S2, tiếp tục dùng S0 có thể không đạt độ mới dù truy vấn S0 hoàn toàn nhất quán.

Nếu hai truy vấn độc lập lần lượt đọc S1 rồi S2, người dùng có thể thấy hai tổng khác nhau. Muốn một trang gồm nhiều truy vấn có cùng phiên bản, cần cách truyền/giữ phiên bản được engine và ứng dụng hỗ trợ.

### 7.4. Gửi lại P3 không được tạo thêm payment

Nếu W3 cũng nhận P3 version 1 cùng nội dung, hợp đồng nghiệp vụ chỉ có một P3 hiện hành. Giao thức transaction không tự tạo tính duy nhất payment nếu writer append mà không kiểm tra khóa.

Cần cơ chế xử lý gửi lại theo danh tính, quy tắc phiên bản, cách ghi và kiểm soát đồng thời đủ mạnh. Một bước “kiểm tra chưa có rồi append” có thể vẫn bị race khi hai writer cùng kiểm tra trên snapshot cũ.

Sau mọi xử lý gửi lại hợp lệ, kết quả mục tiêu vẫn là ba payment, tổng 370000. Nếu có P3 cùng phiên bản nhưng tiền khác, đó là xung đột nội dung cần xử lý, không phải một bản mới được chọn theo commit sau.

## 8. Phân loại xung đột trước khi retry

| Tình huống | Câu hỏi cần giải quyết | Phản ứng có thể cần |
|---|---|---|
| Metadata thay đổi nhưng phạm vi dữ liệu không ảnh hưởng | Giao thức có cho kiểm tra và rebase an toàn không? | Thực hiện cơ chế retry/commit được hỗ trợ |
| Hai writer cập nhật cùng dữ liệu | Dữ liệu cũ đã bị thay thế, ý định còn hợp lệ không? | Đọc lại và tính lại transaction; không ghi đè tùy ý |
| Append làm thay tập thỏa predicate | Transaction đọc tập cũ để quyết định gì? | Kiểm tra predicate/mức cô lập và chạy lại khi cần |
| Schema hoặc giao thức bảng đổi | Writer có còn hiểu đúng kiểu/tính năng không? | Dừng, cập nhật tương thích hoặc khởi động lại phù hợp |
| Lô nguồn có khóa/phiên bản xung đột | Quy tắc thẩm quyền nào giải quyết? | Cách ly/báo lỗi dữ liệu, không retry mù quáng |
| Commit trả kết quả không rõ | Đã được chấp nhận hay chưa? | Xác minh bằng metadata/ID thao tác theo cơ chế hỗ trợ |
| Writer cũ hoàn tất sau phiên bản nguồn mới | Có làm quay trạng thái về quá khứ không? | Bảo vệ điều kiện source_version và phạm vi công bố |

Không retry mọi lỗi với cùng chính sách. Xung đột do dữ liệu hoặc schema có thể cần quyết định khác với lỗi mạng tạm thời.

### 8.1. Commit thành công nhưng client mất xác nhận

Writer có thể gửi commit, phía dịch vụ chấp nhận rồi kết nối bị ngắt trước khi client nhận kết quả. Nếu client append lại cùng dữ liệu mà không xác minh, có thể tạo hiệu ứng lặp.

Cần định danh operation/run hoặc transaction token theo cơ chế nền tảng hỗ trợ, khả năng tra commit và quy tắc xử lý chưa rõ. Không giả định timeout đồng nghĩa transaction chưa xảy ra.

Một run ID do ứng dụng ghi trong log hữu ích cho truy vết, nhưng chỉ tạo idempotency nếu đường ghi/commit thật sự dùng nó để nhận diện hoặc đối soát hiệu ứng. Tên trường không tự có bảo đảm giao dịch.

### 8.2. Retry có thể cần toàn bộ dữ liệu mới

Nếu phép tính dựa vào tổng, phiên bản dimension hoặc một predicate đã thay đổi, chỉ thử lại thao tác metadata là chưa đủ. Đọc lại snapshot phù hợp và đánh giá lại điều kiện.

Một số giao thức có cơ chế retry tự động cho những loại thao tác được chứng minh an toàn. Hãy dùng theo phạm vi được hỗ trợ, không sao chép một quy tắc retry append sang overwrite/merge hoặc phép tính có điều kiện khác.

### 8.3. Giới hạn số lần và thời gian

Theo dõi số lần retry, thời gian chờ, phạm vi xung đột và deadline. Nhiều writer liên tục xung đột có thể cần đổi lịch, chia phạm vi, giảm transaction quá rộng hoặc bổ sung điều phối.

Thêm retry vô hạn không làm hệ thống ổn định. Nó có thể tăng tệp chuẩn bị, request, compute và thời gian chờ, đồng thời che một thiết kế nhiều writer không phù hợp.

## 9. Cập nhật, xóa và bảo trì bảng có thể tương tác

### 9.1. Cơ chế cập nhật vật lý không luôn giống nhau

Một engine/giao thức có thể ghi lại tệp, dùng cấu trúc thay đổi/xóa riêng hoặc một tổ hợp cách hiện thực. Chi phí và đơn vị xung đột vì vậy khác nhau.

Không suy từ SQL `UPDATE` rằng chỉ một byte hay một hàng vật lý được thay đổi. Cũng không suy mọi update luôn phải ghi lại toàn bảng. Cần xem cơ chế thực tế và kế hoạch thực thi.

### 9.2. Compaction là writer có quản lý

Gộp tệp có thể giữ nguyên nội dung logic nhưng thay tập tệp và metadata. Nó có thể chạy đồng thời với reader/writer theo những cơ chế được hỗ trợ, hoặc gây xung đột cần retry.

Dùng công cụ bảo trì tương thích với giao thức. Không tự đọc vài tệp, ghi tệp gộp rồi xóa bản cũ ngoài commit bảng, vì metadata và reader có thể vẫn cần chúng.

### 9.3. Schema evolution là thay đổi hợp đồng

Thêm cột, đổi kiểu, đổi tên hoặc bật tính năng giao thức có thể ảnh hưởng writer đang chạy và engine đọc khác. Không mặc định mọi thay đổi đều an toàn chỉ vì engine hiện tại chấp nhận.

Cần ma trận tương thích của engine, connector, catalog và phiên bản bảng. Có thể phải dừng/khởi động lại một số tác vụ hoặc triển khai theo thứ tự; quy trình phụ thuộc khả năng thực tế.

## 10. Giao dịch một bảng và công bố nhiều bảng

### 10.1. Hai commit thành công vẫn có thể tạo khoảng không đồng bộ

Một sản phẩm gồm:

```text
payment_current
cash_daily_summary
```

W1 cập nhật fact từ tổng 350000 lên 370000, sau đó xây summary. Nếu summary lỗi, người dùng có thể đọc fact mới với tổng hợp cũ.

Mỗi bảng có thể hoàn toàn hợp lệ riêng. Điều chưa đạt là hợp đồng sản phẩm gồm hai bảng cùng phạm vi/phiên bản.

### 10.2. Những cách giải quyết cần được chọn rõ

Tùy nền tảng và nhu cầu, có thể:

- Dùng giao dịch nhiều bảng nếu hệ thống thật sự hỗ trợ đúng phạm vi.
- Xây những phiên bản đầu ra riêng, kiểm tra rồi công bố một manifest sản phẩm trỏ đến tập phiên bản được chọn.
- Dùng lớp phục vụ chỉ cho phép truy cập phiên bản đã kiểm tra qua một cơ chế chuyển tham chiếu có bảo đảm phù hợp.
- Chấp nhận độ lệch giới hạn giữa đầu ra khi mục đích cho phép, có phép đo và thông báo rõ.

Không đặt tên một chuỗi job là `transaction` rồi coi cả chuỗi có atomicity. Một file `_SUCCESS` chung cũng không tự tạo giao dịch nếu reader không tuân theo nó hoặc nội dung bên dưới có thể đổi sau đó.

### 10.3. Metadata công bố sản phẩm

Một bản ghi có thể chứa:

```text
product_version
phạm vi nguồn và data_cutoff
snapshot/version của từng bảng
code_version và phiên bản quy tắc liên quan
validation_status
published_at
trạng thái tạm/chốt nếu có
```

Reader phải dùng các snapshot hoặc giao diện đã được chỉ định. Chỉ ghi manifest nhưng để dashboard luôn đọc trạng thái mới nhất của từng bảng độc lập sẽ không thực thi hợp đồng cùng phiên bản.

### 10.4. Hoàn tác có thể là một commit mới

Một thao tác đưa bảng về trạng thái cũ, nếu được hỗ trợ, có thể công bố một trạng thái mới tương ứng với dữ liệu quá khứ. Cần biết nó ảnh hưởng những commit đến sau và những đầu ra phụ thuộc ra sao.

Không hoàn tác snapshot bảng fact như cách sửa duy nhất khi summary lỗi nếu fact mới hợp lệ và có thể xây lại summary. Cũng không hoàn tác một bảng rồi để các bảng khác giữ khóa/giá trị không còn tương thích.

Lựa chọn phục hồi phải dựa vào nguyên nhân, dữ liệu đã công bố và phạm vi có thẩm quyền.

## 11. Giữ snapshot và dọn tệp an toàn

### 11.1. Thời hạn lịch sử phải phù hợp reader và phục hồi

Snapshot cũ có thể cần cho:

- Truy vấn đang chạy.
- Tái lập báo cáo hoặc điều tra sự cố.
- So sánh trước/sau một thay đổi.
- Backfill từ một ảnh đầu vào được xác định.
- Khôi phục theo mục tiêu đã đặt.

Tăng thời hạn làm tăng nhu cầu quản trị và có thể tăng dung lượng. Giảm quá ngắn có thể phá các mục tiêu trên. Cần phối hợp thời lượng reader, lịch backfill và chính sách dữ liệu.

### 11.2. Hết hạn snapshot khác xóa mọi tệp cũ

Tệp có tuổi lớn vẫn có thể thuộc snapshot hiện hành. Tệp không thuộc hiện hành vẫn có thể thuộc snapshot cũ còn giữ. Dọn phải dựa trên metadata/giao thức chứ không chỉ ngày tạo object.

Tệp chuẩn bị của một lần ghi chưa kết thúc cũng cần thời gian và trạng thái đủ để xác định có thể dọn. Một thao tác LIST không tự biết tệp nào thuộc transaction đang hoạt động.

### 11.3. Xóa logic không luôn hoàn tất vòng đời vật lý

Một bản ghi không còn trong snapshot hiện hành có thể vẫn xuất hiện ở lịch sử, cache, version object hoặc backup theo thiết kế. Nếu có yêu cầu vòng đời/xóa cụ thể, cần xác định mức hoàn tất và phạm vi bằng chứng.

Backfill hoặc khôi phục không được tự đưa dữ liệu đã bị loại theo quyết định còn hiệu lực trở lại đường phục vụ. Lịch sử transaction không tạo quyền giữ dữ liệu vô hạn.

### 11.4. Metadata và quyền cũng cần bảo vệ

Một người có quyền sửa trực tiếp log/manifest hoặc xóa tệp ngoài giao thức có thể phá các bảo đảm mà engine cung cấp. Quyền ghi nên hướng đến các danh tính/cơ chế được phép; quyền đọc tệp cũng phải phù hợp phân loại dữ liệu.

Sao lưu và phục hồi cần xét dữ liệu, metadata, catalog, cấu hình và quyền liên quan. Giữ tệp mà không khôi phục đúng trạng thái bảng có thể chưa đủ để phục vụ lại người dùng.

## 12. Phối hợp Spark, dbt, điều phối và DataOps

### 12.1. Spark cần reader/writer tương thích

Spark có thể thực hiện append, merge, update hoặc các thao tác khác khi engine, connector và loại bảng hỗ trợ. Không suy khả năng giao dịch của một bảng chỉ từ việc tác vụ Spark chạy được.

Kiểm tra giao thức bảng, catalog, cấu hình commit, mức cô lập và tính năng được bật. Mọi engine cùng ghi phải hiểu những bảo đảm cần thiết; đọc được cùng tệp dạng cột chưa đủ.

Trước merge, xử lý nhiều phiên bản nguồn cùng khóa theo hợp đồng. Nhiều hàng nguồn cùng khớp một hàng đích cần được xác định rõ, không để một cú pháp merge quyết định nghiệp vụ thay cho mô hình.

### 12.2. dbt quản lý mô hình nhưng phạm vi transaction phụ thuộc nền tảng

Một lần chạy dbt có nhiều mô hình không tự là một transaction duy nhất. Materialization, hook, câu lệnh và adapter có hành vi phụ thuộc engine.

Với incremental, kiểm chứng khóa, phiên bản, dữ liệu muộn và retry. Full refresh đúng không chứng minh mọi update từng phần giữ cùng kết quả.

Các kiểm tra trước/sau mô hình và điều kiện công bố cần phản ánh bảo đảm sản phẩm. Kiểm tra sau khi bảng đã công khai có thể phát hiện lỗi, nhưng chưa chắc ngăn người dùng đọc lỗi trước đó.

### 12.3. Điều phối quản lý nhiều writer theo phạm vi

Có thể tách tiếp nhận, chuẩn hóa, backfill và bảo trì thành các nhóm tải khác nhau. Nhưng compute riêng vẫn có thể cùng tranh chấp bảng, metadata, storage và catalog.

Cần giới hạn chạy chồng theo bảng/partition hoặc loại thao tác khi cần, truyền run ID/scope và chốt ai có quyền công bố. Không để job cũ hoàn tất muộn tự chuyển sản phẩm về đầu vào cũ hơn.

### 12.4. DataOps lưu hợp đồng cùng bằng chứng

Quản lý phiên bản code, schema, cấu hình concurrency, materialization, kiểm tra và quyền. Khi đổi cơ chế ghi hoặc nâng giao thức bảng, xem lại các engine và tình huống lỗi bị ảnh hưởng.

Lineage nên nối được sản phẩm với snapshot đầu vào, phiên bản code và commit đầu ra phù hợp. Nhật ký cần đủ request/run/transaction ID được phép, thời điểm và trạng thái, tránh lưu bí mật hoặc toàn payload nhạy cảm không cần thiết.

## 13. Kiểm chứng concurrency trước khi vận hành

Dùng môi trường và dữ liệu tổng hợp có phạm vi rõ. Các lịch lỗi phải được tạo có chủ đích; một lần thử thuận lợi không chứng minh mọi lịch đồng thời đều an toàn.

| Ca | Điều cần chứng minh |
|---|---|
| Reader đang đọc, writer commit | Reader giữ trạng thái theo hợp đồng và không đọc trộn tệp |
| Hai append hợp lệ độc lập | Không mất dữ liệu; hành vi xung đột/retry đúng cơ chế |
| Hai writer cùng khóa nguồn | Không tạo hai fact hiện hành hoặc chọn bản cũ |
| Hai update cùng dữ liệu | Phát hiện/giải quyết lost update theo hợp đồng |
| Write skew/predicate | Mức bảo vệ đáp ứng quy tắc liên quan nhiều dòng nếu cần |
| Writer chết sau ghi tệp, trước commit | Reader không nhận phần chuẩn bị như dữ liệu đã commit |
| Client mất xác nhận commit | Retry/xác minh không nhân hiệu ứng |
| Merge có nhiều dòng nguồn cùng khóa | Xử lý được định nghĩa, không chọn tùy ý |
| Compaction đồng thời | Nội dung logic và snapshot reader còn đúng |
| Schema đổi khi writer đang chạy | Từ chối hoặc xử lý tương thích theo khả năng được xác nhận |
| Hết hạn lịch sử và reader lâu | Dọn không phá các snapshot còn được bảo vệ |
| Fact mới, summary lỗi | Không công bố tập bảng như phiên bản hoàn tất ngoài hợp đồng |

### 13.1. Chỉ số cần theo dõi

- Tỷ lệ commit thành công, xung đột và lỗi theo loại thao tác.
- Số lần retry, thời gian commit và thời gian đầu cuối.
- Phạm vi đọc/ghi, số tệp chuẩn bị và tệp chưa được tham chiếu.
- Khóa trùng, phiên bản nguồn giảm hoặc xung đột cùng phiên bản.
- Snapshot/version đang phục vụ so với phiên bản đủ điều kiện mới nhất.
- Dung lượng lịch sử, thời hạn snapshot và reader lâu.
- Chi phí compute, I/O và tác vụ bị chạy lại.

Một tỷ lệ commit cao không chứng minh chỉ tiêu nghiệp vụ đúng. Một tỷ lệ xung đột cao cũng chưa đủ kết luận hệ thống sai; có thể nó đang từ chối những lịch không an toàn, nhưng cần tối ưu cách tổ chức tải để đáp ứng thời hạn.

## 14. Bài tập tự kiểm tra

### Bài 1: Snapshot và tệp

S0 tham chiếu A/B, S1 tham chiếu A/C. Một reader còn dùng S0. Người vận hành định xóa B vì nó không thuộc snapshot hiện hành.

Vì sao chưa đủ căn cứ xóa? Cần xét reader, thời hạn lịch sử và cơ chế bảo trì nào? Có được đọc mọi tệp A/B/C rồi gọi đó là S1 không?

### Bài 2: Kết quả sau hai writer

Dùng tình huống payment. W1 thêm P3 50000, W2 sửa P1 từ 100000 lên 120000. P2 giữ 200000.

Sau khi cả hai được áp dụng hợp lệ, số payment và tổng phải là bao nhiêu? Nếu W2 ghi lại toàn S0 đã sửa và làm mất P3, đó là vấn đề gì? Những giả định về phạm vi ghi nào cần kiểm tra?

### Bài 3: Retry sau lost update

Stock ban đầu 10. W1 giảm 6 và commit còn 4. W2 dựa trên giá trị 10 để chuẩn bị 5, bị từ chối vì xung đột.

Có nên chỉ thử lại ghi 5 không? Nếu quy tắc không âm áp dụng cho yêu cầu giảm 5 của W2, cần đọc/tính lại thế nào và có thể đưa ra kết quả nghiệp vụ gì?

### Bài 4: Hai hàng khác nhau

A/B đang ACTIVE, mỗi writer thấy tuyến kia ACTIVE và tự tắt tuyến mình. Cơ chế chỉ kiểm tra xung đột ghi cùng hàng.

Vì sao hai commit có thể làm hỏng quy tắc ít nhất một ACTIVE? Snapshot đọc ổn định có đủ không? Nêu loại bảo vệ cần khảo sát, không tự gắn nhãn mức cô lập cho một sản phẩm chưa kiểm chứng.

### Bài 5: Timeout chưa biết commit

Một append gửi xong nhưng client timeout trước xác nhận. Lần retry lập tức append lại với operation ID mới.

Nguy cơ là gì? Cần giữ định danh và xác minh trạng thái nào? Vì sao một run ID chỉ in trong log chưa tự tạo idempotency?

### Bài 6: Công bố nhiều bảng

Fact đã ở S2 tổng 370000, bảng tổng hợp vẫn ở phiên bản từ S1 tổng 350000. Cả hai bảng đều có atomic commit riêng.

Có đủ bằng chứng sản phẩm cùng phiên bản chưa? Hãy đề xuất một cơ chế công bố và cách consumer phải sử dụng nó. Vì sao chỉ ghi một manifest mà consumer không đọc theo manifest vẫn chưa đủ?

## 15. Gợi ý tự đối chiếu

**Bài 1:** B vẫn cần cho reader S0 và có thể cho lịch sử được giữ. Chỉ dọn qua cơ chế hiểu tham chiếu/snapshot và thời hạn của bảng. S1 dùng A/C theo metadata, không phải hợp mọi tệp đang tồn tại; đọc A/B/C có thể trùng dữ liệu hoặc gộp trạng thái không hợp lệ.

**Bài 2:** Có ba payment, tổng 370000. Mất P3 là mất ảnh hưởng của một commit hợp lệ do thay toàn bộ từ ảnh cũ; cần kiểm tra read/write set, phạm vi overwrite và cơ chế kiểm tra xung đột. Không khẳng định mọi cập nhật khác khóa đều được commit ngay vì đơn vị bảo vệ có thể là file/partition hoặc phạm vi khác.

**Bài 3:** Không ghi lại giá trị 5 đã tính từ đầu vào cũ. Đọc trạng thái 4, đánh giá lại yêu cầu giảm 5 và quy tắc không âm; yêu cầu có thể bị từ chối hoặc xử lý theo nghiệp vụ phù hợp. Retry transaction khác retry một bước metadata đã có nội dung cố định.

**Bài 4:** Hai write set khác nhau nhưng cả hai quyết định dựa trên điều kiện chung. Nếu cả hai commit, không còn tuyến ACTIVE. Đây là write skew theo lịch đã nêu; chỉ có ảnh đọc ổn định chưa đủ. Cần khảo sát serializability/predicate validation, phối hợp writer hoặc thiết kế lại chỗ thực thi ràng buộc phù hợp.

**Bài 5:** Commit đầu có thể đã thành công nên append lần hai tạo hiệu ứng lặp. Giữ operation/transaction ID phù hợp và tra metadata/commit theo cơ chế được hỗ trợ trước quyết định retry. ID chỉ nằm trong log hỗ trợ điều tra; phải được liên kết với đường ghi/xác minh thật sự mới góp phần bảo đảm tính lặp an toàn.

**Bài 6:** Chưa đủ. Có thể công bố manifest sản phẩm chứa snapshot fact S2 và phiên bản summary đã được xây/kiểm tra từ S2, hoặc dùng giao dịch nhiều bảng nếu hệ thống hỗ trợ đúng phạm vi. Consumer phải truy cập tập phiên bản chỉ định. Nếu vẫn đọc latest của từng bảng độc lập, metadata công bố chưa thực thi tính nhất quán sản phẩm.

## 16. Ghi nhớ

Snapshot xác định một trạng thái logic để đọc; transaction công bố thay đổi theo phạm vi atomicity và isolation được hỗ trợ. Cần kiểm tra read/write/predicate, danh tính nguồn, thứ tự phiên bản và kết quả commit khi nhiều writer cùng hoạt động.

Không mở rộng bảo đảm một bảng thành giao dịch nhiều bảng hoặc bảo đảm nghiệp vụ không được thực thi. Phối hợp reader/writer, retry, công bố, vòng đời snapshot và quyền trong Spark, dbt, điều phối cùng DataOps để lakehouse giữ được dữ liệu đúng, có thể phục hồi và giải thích được.