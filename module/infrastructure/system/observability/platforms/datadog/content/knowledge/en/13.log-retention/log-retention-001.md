# Phân biệt log được nhận, được index và được archive

Một log đã được Datadog tiếp nhận chưa chắc nằm trong tập dữ liệu có thể tìm kiếm thông thường. Một log bị loại khỏi indexing vẫn có thể được gửi tới archive nếu cấu hình archive chọn nó. Một object archive đã tồn tại cũng chưa có nghĩa người dùng có thể truy vấn ngay bản ghi trong Log Explorer.

Ba khái niệm received/ingested, indexed và archived mô tả các trạng thái hoặc đường xử lý khác nhau. Chúng không phải ba loại log tách biệt: cùng một bản ghi có thể vừa được nhận, vừa được index, vừa được archive.

Hiểu đúng giúp thiết kế khả năng điều tra, đọc thông tin sử dụng và chẩn đoán dữ liệu thiếu mà không thay đổi nhầm đường thu.

## 1. Ba khái niệm cốt lõi

| Khái niệm | Ý nghĩa | Điều chưa tự bảo đảm |
| --- | --- | --- |
| Được nhận/ingested | Dữ liệu đã đi vào đường tiếp nhận Datadog theo cơ chế tương ứng | Được index, archive hoặc giữ để truy vấn trong mọi khoảng |
| Được index | Dữ liệu thuộc phạm vi indexing và có khả năng tìm kiếm theo chính sách liên quan | Được giữ vĩnh viễn hoặc chắc chắn có bản archive |
| Được archive | Dữ liệu được ghi qua tuyến archive đã cấu hình vào nơi lưu trữ được hỗ trợ | Truy vấn ngay bằng mọi công cụ hoặc khôi phục được nếu quyền/dữ liệu không còn |

Khả năng dataset và truy vấn còn phụ thuộc các sản phẩm logs đang sử dụng. Bài tập trung vào mô hình ingestion, indexing và archive; không nên dùng ba nhãn này để suy mọi tính năng tài khoản có cùng hành vi.

## 2. Một bản ghi có thể đi qua nhiều nhánh

```mermaid
flowchart LR
    S[Ứng dụng và nguồn logs] --> C[Agent/forwarder/collector]
    C --> I[Datadog tiếp nhận]
    I --> P[Xử lý theo pipeline]
    P --> X[Lựa chọn indexing và retention liên quan]
    P --> A[Lựa chọn archive]
    X --> Q[Truy vấn dữ liệu còn khả dụng]
    A --> O[Nơi lưu archive]
    O --> R[Khôi phục/phân tích theo cơ chế hỗ trợ]
```

Sơ đồ mô tả chức năng. Các sản phẩm và tuyến cụ thể có chi tiết xử lý riêng, cần kiểm tra khi triển khai.

Điều quan trọng là nhánh index và archive không nên được coi là cùng một bộ lọc. Một rule không index một tập logs không tự đồng nghĩa archive cũng bỏ tập đó, hoặc ngược lại.

### Trạng thái của một bản ghi

| Được nhận | Được index | Được archive | Hệ quả cần hiểu |
| --- | --- | --- | --- |
| Có | Có | Có | Có đường tìm kiếm theo retention và thêm bản archive theo cấu hình |
| Có | Có | Không | Có thể truy vấn trong phạm vi giữ của dataset; không tự có fallback archive |
| Có | Không | Có | Không nằm trong tập index tương ứng, nhưng có thể dùng quy trình archive hỗ trợ |
| Có | Không | Không | Đã qua intake nhưng không tự có lịch sử tìm kiếm/archive theo hai nhánh này |
| Không | Không theo tuyến này | Không theo tuyến này | Xử lý phía sau không thể khôi phục thứ chưa đi vào nó |

Nếu cùng nguồn còn có bản lưu ở hệ thống khác, đó là một tuyến/lớp dữ liệu riêng cần được xác định, không phải bằng chứng Datadog đã nhận.

## 3. Được nhận: ranh giới với nguồn và vận chuyển

### 3.1. Các bước trước intake

Một log có thể bị loại hoặc mất ở trước Datadog:

- Ứng dụng không phát hoặc chưa flush.
- Agent không đọc được file/stdout.
- Collector có rule include/exclude.
- Forwarder hoặc mạng gặp lỗi.
- Buffer đầy hoặc nguồn đã xoay vòng/xóa trước khi được đọc.
- Payload hoặc thời gian không đáp ứng yêu cầu tiếp nhận.

Một log như vậy không thể được pipeline archive phía sau tự tạo lại.

### 3.2. HTTP accepted là bằng chứng ở một chặng

Một phản hồi API chấp nhận request cần được đọc theo schema và cơ chế endpoint. Nó chưa xác nhận hợp đồng nghiệp vụ, mọi field đã parse đúng hoặc dữ liệu có mặt trong mọi dataset.

Để kiểm chứng, tạo bản ghi mới có thể nhận diện rồi theo dõi tới khả năng sử dụng tương ứng.

### 3.3. Live Tail có thể giúp xác nhận tiếp nhận

Một bản ghi xuất hiện trong Live Tail theo phạm vi được hỗ trợ là bằng chứng hữu ích về đường tới luồng quan sát đó. Nó không tự cam kết sẽ được index hoặc tìm lại sau này.

Live Tail có thể có giới hạn/lấy mẫu hiển thị. Không dùng số dòng nhìn thấy để đếm đầy đủ mọi log đã được nhận.

## 4. Được index: phục vụ tìm kiếm theo chính sách

### 4.1. Indexing chọn tập dữ liệu có thể dùng

Các cấu hình indexing, routing, exclusion hoặc giới hạn liên quan quyết định những logs nào thuộc tập index tương ứng theo sản phẩm.

Cần xác định:

- Rule chọn nguồn và điều kiện.
- Thứ tự/ưu tiên routing theo cơ chế đang dùng.
- Exclusion hoặc lựa chọn một phần dữ liệu.
- Thời gian lưu giữ của tập đó.
- Quyền truy vấn và phạm vi dataset/index đang chọn.

Không coi tên index là đủ để biết nó chứa mọi logs của service.

### 4.2. Exclusion sau intake khác lọc trước intake

Nếu Agent loại bản ghi trước khi gửi, Datadog không nhận bản ghi đó qua tuyến này. Nếu dữ liệu đã được nhận rồi không được index theo một chính sách, nó đã đi qua ranh giới intake.

Hai việc khác nhau về khả năng xử lý downstream và lượng dữ liệu đã được tạo/vận chuyển. Không mặc định giảm indexing đồng nghĩa giảm mọi phần sử dụng trước đó.

### 4.3. Retention quy định khoảng khả dụng

Một index/dataset có thể có chính sách giữ theo khả năng và cấu hình tài khoản. Khi dữ liệu ngoài phạm vi lưu giữ, query thông thường có thể không còn tìm thấy.

Không nhập những ví dụ số ngày trong thiết kế thành giả định mọi tài khoản đều có cùng lựa chọn. Chọn chính sách dựa trên nhu cầu điều tra và những khả năng thực tế được hỗ trợ.

### 4.4. Tìm thấy một log không chứng minh index đầy đủ

Một bản ghi thành công chỉ chứng minh trường hợp đó có mặt. Để đánh giá độ bao phủ, cần thử nhiều loại nguồn/kết quả và hiểu các rule chọn.

Count trong Explorer cũng phải được đọc theo thời gian, query, quyền và tập dữ liệu. Nó không tự là số logs toàn bộ ứng dụng đã phát.

## 5. Được archive: giữ dữ liệu qua tuyến lưu trữ riêng

### 5.1. Mục đích

Archive cung cấp một đường lưu dữ liệu theo cấu hình, thường vào dịch vụ object storage được hỗ trợ. Các môi trường có thể dùng những đích như S3, Azure Blob Storage hoặc Google Cloud Storage theo khả năng tương ứng.

Nhu cầu có thể là giữ lịch sử để điều tra thưa hơn hoặc duy trì một lớp dữ liệu khác với thời gian tìm kiếm thường xuyên.

### 5.2. Archive có bộ lọc và quyền riêng

Cần biết:

| Thành phần | Câu hỏi |
| --- | --- |
| Tập chọn | Bản ghi nào được gửi archive? |
| Đích | Account/container/bucket/prefix nào? |
| Danh tính ghi | Thành phần được phép ghi vào đâu? |
| Bảo vệ dữ liệu | Cấu hình mã hóa/quyền/lifecycle nào áp dụng? |
| Sức khỏe | Có lỗi ghi hoặc độ trễ ngoài dự kiến không? |
| Phục hồi | Ai/cơ chế nào đọc lại và đưa dữ liệu vào phạm vi phân tích? |

Một bucket đã được tạo không chứng minh logs đang được ghi. Một rule index loại dữ liệu cũng không tự chứng minh archive đã chọn và nhận nó.

### 5.3. Archive không nhất thiết là raw log ban đầu

Dữ liệu archive đi qua một giai đoạn xử lý theo tính năng và tuyến. Cần biết schema, metadata và nội dung nào thực sự được ghi.

Không mặc định nó là bản byte-for-byte của file ứng dụng trước mọi parser/che dữ liệu. Nếu cần một nguồn gốc cụ thể, phải xác định ranh giới lưu đáp ứng yêu cầu đó.

### 5.4. Object count khác log count

Một object có thể chứa nhiều logs và dữ liệu có thể được đóng gói/nén. Đếm số object không cho ra số bản ghi.

Dung lượng archive cũng không nên được so trực tiếp với một số đo ingestion có đơn vị/cách tính khác rồi kết luận thất lạc. Cần cùng định nghĩa quần thể và đại lượng.

## 6. Index exclusion và archive tương tác thế nào?

Giả sử một nhóm chọn:

```text
Log lỗi quan trọng:
  tìm kiếm thường xuyên và archive

Log thành công khối lượng lớn:
  chỉ một phần vào tập tìm kiếm theo chính sách
  archive theo phạm vi đã chọn

Debug thử nghiệm:
  chính sách riêng theo mục đích và dữ liệu được phép giữ
```

Đây là ý định thiết kế, không phải một bộ rule mặc định hoặc yêu cầu mọi hệ thống dùng cùng cách.

Điều phải kiểm chứng:

1. Log bị loại khỏi indexing có còn đi vào archive theo cấu hình không?
2. Archive filter có vô tình hẹp hơn ý định không?
3. Có dữ liệu bị lọc ở Agent trước cả hai nhánh không?
4. Chính sách downstream có phụ thuộc field do pipeline tạo không?
5. Có giới hạn/lỗi khiến kết quả thực khác rule logic không?

Tên “archive all” trong một tài liệu không thay thế việc kiểm tra filter và dữ liệu thực tế.

## 7. Archive không đồng nghĩa truy vấn ngay

Một object lưu trữ và một dataset được Log Explorer phục vụ là hai trạng thái khác nhau. Để phân tích archive, có thể cần rehydration/khôi phục hoặc công cụ tương ứng mà sản phẩm hỗ trợ.

### Điều kiện cần cho việc tìm lại

- Object vẫn tồn tại và thuộc phạm vi muốn điều tra.
- Danh tính xử lý có quyền đọc cần thiết.
- Khóa/cơ chế giải mã còn khả dụng khi liên quan.
- Định dạng cùng công cụ xử lý được hỗ trợ.
- Chọn đúng khoảng thời gian và bộ lọc.
- Có phạm vi đích, thời gian khả dụng và quyền truy vấn phù hợp.

Không xem archive là một lời hứa khôi phục vô điều kiện nếu lifecycle đã xóa object hoặc quyền không còn.

### Không mặc định áp lại mọi cấu hình hiện tại

Khi dùng một quy trình phục hồi, cần hiểu dữ liệu nào được đọc và những bước nào được áp dụng. Không giả định mọi pipeline/index rule hiện tại đều tự chạy lại theo đúng ý định hoặc toàn bộ metadata lịch sử tự chuyển thành giá trị hiện tại.

Ghi rõ cách khôi phục và giới hạn trước khi dựa vào archive cho một cuộc điều tra.

## 8. Retention của từng lớp là độc lập

Có thể có các vòng đời khác nhau:

```text
Nguồn cục bộ/cloud source retention
Bộ đệm hoặc luồng chuyển tiếp
Dataset/index Datadog retention
Archive object lifecycle
Dữ liệu sau quy trình khôi phục
```

Tăng thời gian giữ của index không tự khôi phục nguồn đã bị xóa trước intake. Giữ archive lâu hơn cũng không tự tăng thời gian tìm kiếm thông thường.

### Ví dụ thiết kế giả định

Một nhóm có thể muốn dữ liệu gần đây tìm nhanh và dữ liệu xa hơn lưu ở lớp archive. Những con số ngày, khả năng phục hồi và lựa chọn sản phẩm phải được xác định theo tài khoản cùng yêu cầu thực tế.

Mục tiêu không chỉ là “giữ lâu”. Cần biết dữ liệu nào phải được tìm trong thời gian phản ứng nhanh và dữ liệu nào có thể cần một quy trình phục hồi trước.

## 9. Thời gian nào dùng để đối chiếu?

Một log có thể có:

```text
Event time: lúc ứng dụng ghi nhận sự kiện
Intake time: lúc đi vào nền tảng
Archive delivery time: lúc dữ liệu được ghi thành object
Query availability time: lúc người dùng có thể tìm trong dataset
```

Các mốc không nhất thiết trùng nhau. Khi đối chiếu số lượng hoặc phạm vi, phải chọn cùng quần thể và quy tắc thời gian.

### Một tình huống dễ nhầm

Log sự kiện 10:00 được gửi muộn lúc 10:05. Người học thấy object archive mới tạo lúc 10:06 nhưng tìm Explorer chỉ quanh 10:06. Nếu thời gian chính thức là event time, cửa sổ đó có thể không chứa log.

Cũng không suy partition/object naming luôn dựa trên đúng mốc mình đang nghĩ. Dùng metadata và cơ chế truy xuất được hỗ trợ để xác định tập dữ liệu.

## 10. Kiểm chứng bằng các bản ghi tổng hợp

Thiết kế một lượt thử nhỏ ở môi trường được phép. Ví dụ các nhóm:

| Nhóm thử | Ý định ingestion | Ý định index | Ý định archive |
| --- | --- | --- | --- |
| Lỗi lab cần tìm nhanh | Nhận | Có | Có |
| Hoạt động lab không cần index theo rule thử | Nhận | Không theo rule đã chọn | Có |
| Nguồn thử không archive | Nhận | Theo cấu hình | Không |
| Bản ghi bị rule nguồn loại trước gửi | Không qua tuyến | Không qua tuyến | Không qua tuyến |

Chỉ áp dụng các trường hợp đã được phép cấu hình trong lab; không thay chính sách nguồn production để làm một bài thử.

Một bản ghi có thể dùng:

```json
{
  "service": "learning-checkout-api",
  "env": "lab",
  "event_name": "retention_route_test",
  "sequence": 1,
  "message": "Synthetic retention path test"
}
```

Timestamp cần được nguồn tạo hợp lệ theo hợp đồng. Sequence thuộc nội dung thử, không cần trở thành tag metric.

### Bước 1: xác nhận nguồn và nhận dữ liệu

Kiểm tra nguồn có bản ghi mới, collector không lỗi và góc quan sát tiếp nhận phù hợp khi có. Không dựa duy nhất vào việc request gửi trả thành công.

### Bước 2: xác nhận indexing/query

Tìm trong đúng dataset/index, thời gian và quyền. Kiểm tra rule chọn, exclusion và phạm vi retention khi một nhóm không xuất hiện.

### Bước 3: xác nhận archive

Kiểm tra trạng thái đường ghi theo khả năng cung cấp, object mới và một bằng chứng nội dung chứa bản ghi thử bằng công cụ/quyền được phép.

Một object mới không đủ nếu chưa biết nó chứa nhóm dữ liệu cần kiểm tra. Ngược lại, archive có thể đóng batch nên cần xem độ trễ hợp lý thay vì kỳ vọng mỗi log tạo ngay một object.

### Bước 4: xác nhận đường tìm lại nếu có yêu cầu

Với fixture được lưu và quy trình hỗ trợ, thử tìm lại bằng cơ chế phục hồi trong phạm vi nhỏ. Ghi điều kiện, thời gian, quyền và phạm vi query sau đó.

Một cấu hình archive chưa từng thử đọc lại chỉ có bằng chứng về đường ghi, chưa đủ về khả năng điều tra lịch sử.

## 11. Các triệu chứng và hướng kiểm tra

| Triệu chứng | Hướng kiểm tra |
| --- | --- |
| Nguồn có log nhưng không có dấu hiệu nhận | Agent/forwarder, bộ lọc trước intake, mạng, xác thực và timestamp |
| Live Tail thấy nhưng Explorer không thấy | Index/dataset, exclusion, thời gian, quyền và độ trễ query |
| Explorer thấy nhưng archive không có bản ghi thử | Archive filter, quyền ghi, sức khỏe, batch và phạm vi object |
| Archive có nhưng không tìm trực tiếp trong Explorer | Cơ chế query/khôi phục cùng phạm vi dữ liệu thực tế |
| Dữ liệu index cũ không còn | Retention, thời gian và dataset đang chọn |
| Object đã bị xóa | Lifecycle của nơi lưu trữ; không tự có khả năng phục hồi |
| Count giữa các lớp không bằng nhau | Filter, sampling, thời gian, batch, đơn vị count và dữ liệu lỗi |
| Chi phí chưa giảm như kỳ vọng sau exclusion | Đang giảm chặng nào, lượng intake/forwarding nào vẫn giữ nguyên |
| Khôi phục không đọc được | Quyền, khóa, object, định dạng và cấu hình quy trình |

## 12. Ảnh hưởng tới metrics và cảnh báo

Metric tạo từ logs có thể sử dụng luồng đã tiếp nhận phù hợp tại giai đoạn tương ứng, không chỉ tập index đang được tìm. Vì vậy, số liệu metric có thể khác count Explorer mà không có mâu thuẫn ngay lập tức.

Nếu lọc trước intake, tập đầu vào metric phía sau cũng thay đổi. Nếu chỉ thay indexing/retention, ảnh hưởng lên mỗi khả năng cần được xác định theo cơ chế sản phẩm.

Monitor logs có query, cửa sổ và nguồn dữ liệu riêng. Archive không tự làm monitor thông thường liên tục đánh giá lại mọi dữ liệu lịch sử, và một bản ghi mới phục hồi không nên được mặc định có cùng ngữ nghĩa cảnh báo như log vừa phát sinh.

Cần kiểm tra thiết kế monitor cùng đường dữ liệu, thay vì suy từ một nhãn “đã được giữ”.

## 13. Quyền và bảo vệ dữ liệu ở từng lớp

Dữ liệu không còn trong một index có thể vẫn tồn tại trong archive hoặc nguồn cloud. Kết thúc khả năng query ở một nơi không tự kết thúc vòng đời mọi bản sao.

Cần biết ai có thể:

- Cấu hình ingestion và pipeline.
- Sửa indexing/exclusion/retention.
- Xem dữ liệu trong từng phạm vi.
- Ghi/đọc/xóa object archive theo quyền được cấp.
- Khởi tạo quy trình khôi phục và truy cập kết quả.

Archive không tự là một bản sao bất biến chỉ vì nằm trong object storage. Khả năng chống sửa/xóa và lifecycle cần cấu hình theo cơ chế nơi lưu cùng yêu cầu thực tế.

Không đưa khóa hoặc dữ liệu thật vào fixture. Khi chia sẻ bằng chứng, chỉ giữ ngữ cảnh cần thiết và tránh xuất cả object chứa nguồn ngoài phạm vi điều tra.

## 14. Quản lý sử dụng và chi phí

Phân biệt những đại lượng:

```text
Dữ liệu được ứng dụng tạo
Dữ liệu đã vận chuyển và tiếp nhận
Dữ liệu được giữ trong tập query/index
Dữ liệu ghi vào archive
Dữ liệu được đọc/phục hồi để phân tích
```

Chúng có thể có đơn vị, nén, cách tổng hợp và cách ghi nhận sử dụng khác nhau. Chi phí cụ thể phụ thuộc sản phẩm, cấu hình và dịch vụ lưu trữ.

Các cách tối ưu cần gắn đúng chặng:

- Giảm log lặp hoặc trường không cần từ nguồn.
- Chọn tập index theo nhu cầu tìm kiếm/phản ứng.
- Chọn archive filter và lifecycle có mục đích.
- Tránh chuyển tiếp trùng.
- Theo dõi quy trình phục hồi và phạm vi dữ liệu đọc.
- Giữ đủ bằng chứng cho những sự cố quan trọng.

Một thiết kế rẻ hơn nhưng không thể trả lời câu hỏi vận hành cần thiết chưa đạt mục tiêu quan sát.

## 15. Một bản chính sách dễ đọc

Có thể mô tả bằng bảng cho từng nhóm log:

| Mục | Cần ghi |
| --- | --- |
| Nhóm dữ liệu | Service/source/env và loại sự kiện |
| Lý do giữ | Câu hỏi điều tra hoặc vận hành cần trả lời |
| Trước intake | Có lọc/che/lấy mẫu gì và ở đâu |
| Index/query | Phạm vi chọn, retention, quyền và giới hạn |
| Archive | Phạm vi, đích, lifecycle cùng chủ sở hữu |
| Khôi phục | Điều kiện, quy trình và bằng chứng đã thử |
| Phụ thuộc | Metric, monitor và báo cáo dùng dữ liệu |
| Kiểm chứng | Fixture mới và kết quả ở từng nhánh |

Khi đổi rule, kiểm tra cả dữ liệu mới và khả năng đọc lịch sử theo cấu hình trước. Không giả định mọi thay đổi tương lai sẽ viết lại những gì đã lưu.

## 16. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu phù hợp |
| --- | --- |
| Đã nhận nghĩa là tìm được mãi | Query phụ thuộc chính sách dữ liệu và quyền |
| Không index nghĩa là chưa từng tới Datadog | Dữ liệu có thể đã qua intake |
| Exclusion index cũng tự loại archive | Hai phạm vi chọn cần được xác nhận riêng |
| Có archive nghĩa là tìm trực tiếp ngay | Có thể cần quy trình phục hồi/khả năng riêng |
| Một object là một log | Object có thể chứa batch và dữ liệu nén |
| Archive là raw file ứng dụng | Phụ thuộc giai đoạn và schema được ghi |
| Tăng retention sẽ lấy lại dữ liệu đã mất trước intake | Không khôi phục dữ liệu chưa vào tuyến |
| Giảm index là giảm mọi khối lượng | Chỉ tác động đúng chặng của chính sách |
| Có cấu hình ghi là đã có khả năng phục hồi | Cần kiểm tra cả đường đọc và quyền |

## 17. Bài thực hành phân biệt ba trạng thái

Trong môi trường được phép:

1. Chọn một nguồn log tổng hợp và vẽ đường tới Datadog.
2. Ghi các bộ lọc trước intake, indexing và archive.
3. Tạo các bản ghi thử có kỳ vọng khác nhau theo từng nhánh.
4. Xác nhận nhận dữ liệu bằng bằng chứng phù hợp.
5. Kiểm tra dữ liệu query/index theo thời gian và phạm vi đúng.
6. Kiểm tra archive có nội dung fixture theo công cụ được phép.
7. Giải thích một trường hợp được nhận nhưng không index.
8. Mô tả điều kiện để tìm lại một log chỉ còn trong archive.
9. Đối chiếu retention của nguồn, index và object storage.
10. Ghi chủ sở hữu, giới hạn và một phép thử phục hồi nhỏ nếu đó là yêu cầu của thiết kế.

Bài học hoàn tất khi người học biết một log đang ở trạng thái nào và dữ liệu đó còn có thể dùng bằng cách nào. Tách ingestion, indexing và archive giúp thiết kế lưu giữ Datadog theo nhu cầu điều tra thực tế, đồng thời hiểu đúng phạm vi chi phí và những giới hạn phục hồi.