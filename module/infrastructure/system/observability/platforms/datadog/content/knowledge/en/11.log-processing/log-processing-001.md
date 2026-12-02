# Vòng đời ingestion, pipeline, processor và indexing

Một bản log có thể đã được Agent gửi thành công nhưng không nằm trong tập tìm kiếm mà bạn đang xem. Một trường `level` có trong JSON nhưng severity hiển thị chưa đúng. Một chính sách loại log khỏi index vẫn không làm dữ liệu chưa từng đi qua ingestion. Những tình huống này cần được giải thích bằng vòng đời xử lý logs.

Trong Datadog, cần tách **ingestion**, **pipeline**, **processor** và **indexing**. Mỗi khái niệm giải quyết một phần: tiếp nhận dữ liệu, chọn luồng xử lý, biến đổi record và quyết định khả năng tìm kiếm theo chính sách index.

Bài học xây dựng mô hình từ nguồn tới những điểm sử dụng dữ liệu, đồng thời giải thích thứ tự, dấu mốc kiểm tra và tác động của việc lọc ở những vị trí khác nhau. Cấu hình sản phẩm và khả năng theo organization có thể khác; không suy ra mọi đích lưu hoặc chức năng đều được bật sẵn.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt tiếp nhận với xử lý và indexing.
- Giải thích pipeline chọn record nào và processor làm gì với record đó.
- Nhận diện sự phụ thuộc thứ tự giữa parsing, remapping và routing.
- Phân biệt loại dữ liệu tại nguồn với loại khỏi index.
- Mô tả vai trò của các đường thời gian thực, archive và metrics từ logs khi được cấu hình.
- Điều tra một record không xuất hiện trong kết quả tìm kiếm.
- Kiểm tra thay đổi bằng fixture và dữ liệu mới, không giả định lịch sử tự được xử lý lại.

Bạn nên biết log có message, timestamp, thuộc tính cùng metadata như service, source và tags.

## 2. Một bản đồ vòng đời để định hướng

```mermaid
flowchart LR
    A[Ứng dụng hoặc nguồn log] --> B[Thu thập và xử lý phía nguồn]
    B --> C[Datadog ingestion]
    C --> D[Pipeline và processor]
    D --> E[Index routing và chính sách index]
    E --> F[Tìm kiếm dữ liệu được index theo quyền và lưu giữ]
    D --> G[Các đường sử dụng khác khi được cấu hình]
    G --> H[Thời gian thực / archive / metrics từ logs]
```

Sơ đồ biểu diễn quan hệ trách nhiệm, không khẳng định mọi sản phẩm có cùng toàn bộ nhánh hoặc cùng chi tiết xử lý nội bộ. Điều quan trọng là một record không được index chưa chắc đã bị loại trước ingestion hoặc trước mọi đường sử dụng khác.

Với mỗi câu hỏi, hãy xác định điểm bạn đang kiểm tra:

```text
Nguồn đã tạo record?
Collector đã đọc và gửi?
Nền tảng đã tiếp nhận?
Record đi qua xử lý nào?
Có được index và còn trong phạm vi tìm kiếm không?
```

## 3. Trước ingestion: nguồn và thành phần thu thập

Ứng dụng quyết định sự kiện nào được ghi và dữ liệu nào có trong record. Agent hoặc bộ chuyển tiếp đọc nguồn rồi gửi đi theo cấu hình.

Ở phía nguồn có thể có các bước như:

- Chọn file hoặc container cần đọc.
- Ghép multiline thành một sự kiện logic.
- Loại một số record theo quy tắc.
- Che dữ liệu theo cơ chế được triển khai.
- Gắn service, source và tags ban đầu.

Nếu record bị loại trước khi gửi, các pipeline phía Datadog không thể xử lý dữ liệu chưa nhận được. Archive hoặc log-based metric phía sau cũng không tự khôi phục record đó.

### Ranh giới record cần được làm rõ sớm

Một stack trace Java đã bị gửi như nhiều sự kiện riêng không tự được mọi processor phía sau hiểu là một exception duy nhất. Pipeline xử lý record không nên được mặc định là công cụ khôi phục mọi ranh giới bị mất tại nguồn.

Chọn multiline hoặc định dạng JSON một dòng phù hợp ở nơi thu thập, rồi kiểm tra parsing riêng.

## 4. Ingestion: dữ liệu được tiếp nhận

Ingestion nói về đường dữ liệu đi vào nền tảng theo cơ chế hỗ trợ. Nó khác với việc lưu trong một index mà người dùng có thể tìm kiếm trong khoảng nhất định.

Một collector gửi được dữ liệu cần tiếp tục được kiểm tra ở đúng site và organization. Nếu dùng nhầm organization, dữ liệu có thể đi vào nơi khác với màn hình bạn đang xem.

### Những điều ingestion chưa tự chứng minh

- Timestamp đã được hiểu đúng như thời điểm sự kiện.
- Severity hoặc service đã được chuẩn hóa.
- Các trường số đã có đúng kiểu.
- Record đã được index.
- Người dùng hiện tại có quyền và bộ lọc phù hợp.
- Mọi đích như archive đã được cấu hình và nhận record.

Đừng dùng một trạng thái gửi thành công để kết luận mọi bước phía sau hoàn tất.

### Timestamp tiếp nhận khác timestamp sự kiện

Log có thể đến hôm nay nhưng mang thời điểm sự kiện cũ. Nếu một date remapper dùng timestamp đó, record có thể nằm ngoài cửa sổ “gần đây” mà bạn đang tìm.

Khi điều tra, ghi rõ thời điểm nguồn, thời điểm gửi và khoảng truy vấn. Không gọi mọi record không có trong 15 phút gần nhất là chưa ingest.

## 5. Pipeline: chọn phạm vi và tổ chức các bước xử lý

Pipeline là một luồng xử lý có điều kiện chọn logs và những bước được cấu hình. Nó giúp áp dụng quy tắc cho đúng loại nguồn hoặc dịch vụ.

Ví dụ một phạm vi:

```text
source:checkout-json
```

Ý định là xử lý những logs thuộc nguồn checkout JSON đã định nghĩa. Bộ lọc cần dựa trên những trường có sẵn tại điểm đánh giá tương ứng.

### Vì sao cần phạm vi rõ?

Một parser dành cho access log không phù hợp với mọi log Java hoặc JSON. Một remapper dùng trường `application` không nên vô tình đổi service của nguồn khác có cùng tên trường nhưng ý nghĩa khác.

Giới hạn pipeline giúp thay đổi có thể kiểm chứng và giảm tác động ngoài dự kiến.

### Một record có thể liên quan nhiều pipeline

Trong cơ chế xử lý pipelines, các luồng phù hợp có thể được áp dụng theo thứ tự và điều kiện cấu hình. Không mặc định pipeline đầu tiên khớp sẽ chặn mọi pipeline sau giống một số kiểu routing.

Kiểm tra thứ tự, trạng thái thuộc tính và ngữ nghĩa của processor. Nếu pipeline sau cần trường mà pipeline trước tạo, sự phụ thuộc đó phải được thiết kế rõ.

Các pipeline có sẵn cho integration cũng là một phần cấu hình cần xem xét. Trước khi thêm luồng tùy chỉnh, xác định những xử lý đã tồn tại để tránh làm hai việc cạnh tranh trên cùng trường.

## 6. Processor: một thao tác trên record

Processor là bước thực hiện một nhiệm vụ cụ thể. Tùy khả năng được hỗ trợ, có thể gặp:

| Nhóm processor | Mục đích | Ví dụ |
| --- | --- | --- |
| Parsing | Trích cấu trúc từ nội dung | Đọc timestamp, level hoặc thời lượng từ message |
| Remapping | Đưa trường nguồn vào thuộc tính có ngữ nghĩa chuẩn | Dùng `level` làm status hoặc `application` làm service |
| Chuẩn hóa thuộc tính | Thống nhất tên và kiểu | Chuyển thời lượng chuỗi thành số theo quy tắc |
| Phân loại hoặc bổ sung | Tạo nhóm để truy vấn | Gán loại kết quả từ các điều kiện |
| Tính toán theo khả năng | Tạo giá trị dẫn xuất | Đổi đơn vị hoặc kết hợp các trường khi được hỗ trợ |

Mỗi loại có điều kiện, lựa chọn và hành vi lỗi riêng. Không mặc định mọi processor ghi đè trường cũ hoặc mọi remapper đều có cùng quy tắc ưu tiên.

### Trường custom khác thuộc tính chuẩn

Một thuộc tính JSON tên `level` có thể tồn tại nhưng chưa tự là status chuẩn mà các bộ lọc dựa vào. Một trường tên `application` cũng chưa tự là service.

Cần xác định khi nào nền tảng đã nhận diện tự động và khi nào cần remapper. Tránh thêm nhiều remapper cạnh tranh chỉ để “chắc chắn có một cái đúng”.

### Giữ giá trị nguồn khi cần kiểm chứng

Nếu cấu hình hỗ trợ lựa chọn giữ trường gốc, cân nhắc nhu cầu điều tra và dữ liệu nhạy cảm. Giữ raw và thuộc tính gốc có ích cho đối chiếu nhưng có thể tăng dữ liệu hoặc giữ thông tin không cần thiết.

Không coi thao tác đổi tên hoặc che ở một bước là bằng chứng mọi bản sao trước đó đã biến mất.

## 7. Ví dụ từ payload tới record có ngữ nghĩa

Giả sử metadata thu thập có:

```text
source: checkout-json
tag: env:lab
```

Payload nguồn:

```json
{
  "ts": "2026-02-10T09:00:00Z",
  "level": "ERROR",
  "application": "checkout-api",
  "message": "Lab payment timed out",
  "elapsed_ms": "2500",
  "route": "/orders/123",
  "request_id": "lab-r001"
}
```

Timestamp trên chỉ là ví dụ. Khi kiểm tra record mới, dùng thời điểm phù hợp với cửa sổ thử thay vì gửi ngày cũ rồi tìm trong khoảng gần hiện tại.

Một hợp đồng xử lý mong muốn có thể là:

| Đầu vào | Kết quả mong muốn | Lý do |
| --- | --- | --- |
| `ts` | Timestamp sự kiện chuẩn | Tìm và đối chiếu đúng thời gian |
| `level` | Status `error` | Dùng severity nhất quán |
| `application` | Service `checkout-api` | Liên hệ với dịch vụ |
| `elapsed_ms` dạng chuỗi | Thuộc tính thời lượng số theo ms | Tổng hợp hoặc so sánh theo giá trị |
| Route chứa ID | Thuộc tính route chuẩn hóa nếu cần | Phân nhóm theo loại thao tác |
| `request_id` | Thuộc tính sự kiện được quản lý | Tìm record cụ thể khi được phép |

Đây là mô tả kết quả, không phải payload API hay cấu hình processor hoàn chỉnh.

### Thứ tự có ý nghĩa

Nếu trường chưa được parse, processor đọc trường đó có thể không có đầu vào. Nếu chưa chuẩn hóa service, routing index theo service mới có thể không khớp như mong muốn.

Với remapper hoặc trường có ngữ nghĩa đặc biệt, kiểm tra quy tắc ưu tiên của đúng processor. Không suy ra đơn giản rằng bước cuối luôn thắng mọi bước trước.

## 8. Indexing: khả năng tìm kiếm theo chính sách

Indexing liên quan việc đưa logs vào phạm vi lưu và tìm kiếm của index tương ứng theo cấu hình, thời gian lưu và quyền truy cập.

Index không chỉ là một nhãn hiển thị. Nó là một quyết định dữ liệu sau xử lý cần được quản lý cùng nhu cầu điều tra, retention và mức sử dụng.

### Routing theo filter và thứ tự

Trong mô hình index routing logs thông thường, record được định tuyến tới index đầu tiên khớp filter theo thứ tự cấu hình. Vì vậy, một index rộng đặt trước có thể nhận logs mà bạn dự định đưa vào index cụ thể hơn.

Ví dụ thiết kế:

```text
Index cho production checkout: filter cụ thể.
Index cho lab: filter env:lab.
Index mặc định: phạm vi còn lại theo chính sách.
```

Không đặt một filter bao phủ mọi thứ trước rồi kỳ vọng các index sau luôn tiếp tục nhận cùng record.

### Exclusion ở index không có nghĩa chuyển sang index sau

Nếu một record đã được định tuyến vào index và sau đó bị exclusion theo chính sách index đó, không mặc định nó sẽ rơi tiếp xuống một index phía sau để được lưu.

Kiểm tra routing và exclusion như hai quyết định liên quan. Đừng dùng một index catch-all phía sau như cơ chế dự phòng chưa được cấu hình để cứu mọi record bị loại.

## 9. Lọc tại nguồn khác loại khỏi index

| Vị trí | Điều xảy ra | Các chặng sau còn có dữ liệu không? |
| --- | --- | --- |
| Nguồn hoặc collector trước gửi | Record bị loại trước ingestion của luồng đó | Không có record để các chặng Datadog phía sau sử dụng |
| Chính sách index | Record có thể đã được tiếp nhận và xử lý nhưng không được giữ trong index đó | Có thể còn trong các đường khác đã được cấu hình |
| Query của người dùng | Record không thuộc kết quả truy vấn hiện tại | Có thể vẫn tồn tại trong phạm vi lưu phù hợp |

Ba trạng thái có thể cùng cho một màn hình tìm kiếm trống, nhưng nguyên nhân và khả năng phục hồi khác nhau.

### Tác động chi phí khác nhau

Giảm dữ liệu gửi từ nguồn có thể giảm dữ liệu đi qua các chặng sau, đồng thời làm mất bằng chứng tương ứng. Loại khỏi index không tự làm ingestion chưa từng xảy ra.

Cách tính mức sử dụng và chi phí phụ thuộc sản phẩm, loại dữ liệu cùng thỏa thuận. Không dùng “không index” như từ đồng nghĩa “miễn phí” hoặc “không còn ở bất kỳ đâu”.

## 10. Các đường sử dụng ngoài tìm kiếm index

Tùy cấu hình và quyền, logs sau tiếp nhận cùng xử lý có thể phục vụ những mục đích khác.

### Góc xem thời gian thực

Một công cụ thời gian thực có thể giúp xác nhận dữ liệu đang đi vào, nhưng cần hiểu giới hạn, chọn lọc và quyền của công cụ đó. Không dùng việc nhìn thấy một số record làm chứng minh toàn bộ dữ liệu đã được lưu lâu dài.

### Metrics từ logs

Có thể cấu hình tạo metrics từ tập logs theo khả năng sản phẩm. Những metrics này có thể không phụ thuộc việc cùng record được giữ trong index, nếu đường xử lý được cấu hình như vậy.

Nhưng nếu record bị loại tại nguồn trước khi tới nền tảng, đường tạo metrics phía sau không có dữ liệu đó. Tag của log-based metric cũng cần kiểm soát cardinality; request ID không nên trở thành chiều mặc định.

### Archive

Archive cần được cấu hình với phạm vi, đích, quyền và chính sách phù hợp. Không mặc định mọi log hoặc mọi organization đã có archive.

Dữ liệu archive có thể là dữ liệu đã qua xử lý của luồng tương ứng. Đừng coi đó tự động là bản sao raw trước mọi pipeline.

Khi cần đưa dữ liệu archive trở lại khả năng tìm kiếm, cơ chế rehydration hoặc lựa chọn được hỗ trợ có điều kiện và mức sử dụng riêng. Nó không khôi phục record chưa từng được lưu vào archive đó.

## 11. Retention và dữ liệu lịch sử

Một log có thể đã từng được index nhưng không còn trong phạm vi lưu giữ đang dùng. Một log chỉ có archive có thể cần bước xử lý riêng để tìm theo khả năng được cung cấp.

Khi không thấy dữ liệu cũ, hỏi:

- Record được tạo và tiếp nhận lúc nào?
- Timestamp chuẩn của nó là gì?
- Index nào đã nhận?
- Chính sách lưu tại thời điểm đó là gì?
- Có exclusion hoặc quota liên quan không?
- Có archive phù hợp và quyền sử dụng không?

Không giả định thay một filter hôm nay sẽ đưa trở lại những logs trước đây đã không được giữ. Cũng không giả định thay parser sẽ tự xử lý lại mọi lịch sử.

Một thay đổi cấu hình cần có mốc thời gian để giải thích dữ liệu trước và sau.

## 12. Điều tra record không xuất hiện trong tìm kiếm

Dùng chuỗi kiểm tra:

1. Xác nhận bản ghi có ở nguồn và chưa bị loại trước gửi.
2. Kiểm tra collector đúng nguồn, quyền đọc và trạng thái chuyển tiếp.
3. Xác nhận site cùng organization đích.
4. Kiểm tra record có đi vào luồng tiếp nhận theo bằng chứng phù hợp không.
5. Xem pipeline filter, thứ tự và kết quả processor trên dữ liệu đại diện.
6. Kiểm tra timestamp, service và các trường dùng để tìm.
7. Kiểm tra index routing, exclusion, retention và quyền.
8. Nếu cần, kiểm tra archive hoặc đường khác đã được cấu hình.

Đừng chỉ tăng khoảng tìm kiếm mà bỏ qua việc service đã bị remap sang tên khác. Đừng thay API key để sửa một date remapper khiến log nằm ở quá khứ.

### Ghi ranh giới đã xác nhận

Ví dụ:

```text
Đã xác nhận Agent gửi probe mới vào đúng organization.
Pipeline preview cho thấy service được chuẩn hóa đúng.
Chưa xác nhận index đích giữ record.
Bước tiếp theo: kiểm tra thứ tự index và exclusion của index đã khớp.
```

Cách ghi này cụ thể hơn câu “logs bị mất” và giúp đúng người xử lý phần tiếp theo.

## 13. Kiểm thử pipeline bằng fixture có chủ đích

Một tập mẫu nên gồm:

- Record bình thường đủ trường.
- Record lỗi có timestamp và severity khác nhau.
- Record thiếu trường mà processor cần.
- Giá trị số không hợp lệ, chẳng hạn thời lượng là `N/A`.
- Timestamp sai định dạng hoặc có múi giờ khác.
- Record từ nguồn khác không được phép bị thay đổi.
- Dữ liệu có nội dung cần che, sử dụng giá trị giả để thử.

Đặt kết quả mong muốn cho từng mẫu: trường nào được tạo, record nào vẫn giữ khả năng điều tra và index nào dự kiến nhận.

### Không biến lỗi parse thành dữ liệu bình thường giả

Nếu thời lượng không đọc được, gán 0 có thể làm hệ thống trông nhanh hơn. Nếu timestamp không hợp lệ, cần biết hành vi fallback và cách nhận diện lỗi theo cấu hình.

Chọn hành vi có chủ đích và kiểm tra output. Không dựa vào việc parser “không báo lỗi” mà không xem các trường đã được tạo đúng chưa.

### Preview khác đường thực tế

Preview hoặc thử processor xác nhận một phần logic trên mẫu. Nó chưa chứng minh collector đang gửi cùng dữ liệu, pipeline thực tế nhận đúng phạm vi hoặc index đang giữ record.

Sau thử logic, dùng một ít record mới có dấu mốc và xác nhận đầu cuối.

## 14. Thứ tự thay đổi cần được quản lý

Các thay đổi có thể ảnh hưởng những phần khác:

| Thay đổi | Phụ thuộc cần kiểm tra |
| --- | --- |
| Đổi service | Query, dashboard, routing index và correlation |
| Đổi date remapper | Cửa sổ tìm kiếm, độ trễ biểu kiến và phép đếm theo thời gian |
| Đổi status | Bộ lọc lỗi, log-based metric và cảnh báo |
| Đổi tên hoặc kiểu thuộc tính | Formula, facet, measure hoặc truy vấn phụ thuộc |
| Đổi pipeline filter | Nguồn nào được hoặc không được xử lý |
| Đổi index/exclusion | Khả năng tìm kiếm, retention và mức sử dụng |

Ghi mốc và phạm vi thay đổi. Nếu chỉ một phần nguồn đã chuyển format, pipeline có thể cần hỗ trợ giai đoạn quá độ theo thiết kế rõ ràng.

Không để nhiều quy tắc cạnh tranh mà không kiểm chứng vì chúng có cùng vẻ ngoài “chuẩn hóa log”.

## 15. Tình huống: debug logs không được index

Một nguồn lab gửi cả info, error và debug. Organization cấu hình nhận cùng xử lý nguồn đó, đưa vào index lab rồi áp dụng exclusion cho debug theo chính sách.

Có thể xảy ra:

- Agent gửi thành công.
- Pipeline chuẩn hóa status và service.
- Info cùng error có trong tập index theo cấu hình.
- Debug không nằm trong tập tìm kiếm index đó.
- Debug có thể còn phục vụ những đường khác nếu đã được cấu hình tương ứng.

Không nên kết luận Agent bỏ debug chỉ vì tìm kiếm index không có. Cũng không nên khẳng định debug đã được archive hoặc tạo metric nếu chưa có bằng chứng cấu hình.

Nếu chuyển sang loại debug tại collector, đường dữ liệu thay đổi: debug không còn tới các chặng Datadog phía sau của luồng đó. Quyết định cần gắn với mục tiêu chi phí và bằng chứng cần giữ.

## 16. Dữ liệu nhạy cảm phải được xem theo toàn vòng đời

Log có thể có nhiều bản sao tại nguồn, buffer, collector, nền tảng và archive theo hệ thống. Che một trường trong một pipeline không tự chứng minh mọi bản sao trước hoặc ngoài pipeline đã được xử lý.

Ưu tiên không ghi secret ngay từ đầu. Với dữ liệu cần xử lý, xác định rõ bước nào thực hiện, những đích nào còn nhận và quyền truy cập liên quan.

Không dùng index exclusion như cơ chế duy nhất để “xóa” dữ liệu nhạy cảm khỏi mọi nơi. Nó là chính sách index, không phải khẳng định về toàn vòng đời dữ liệu.

Trong lab, dùng giá trị giả có thể nhận diện để kiểm tra việc che và routing. Không gửi secret thật để thử một quy tắc.

## 17. Mẫu bản đồ vòng đời của một nguồn

```text
Nguồn / service / env:
Collector và đường gửi:
Xử lý hoặc loại dữ liệu trước ingestion:
Site / organization:

Metadata và payload đầu vào:
Pipeline filter và thứ tự:
Processor cùng các trường phụ thuộc:
Timestamp / status / service sau xử lý:
Thuộc tính nhạy cảm và bước xử lý:

Index đầu tiên dự kiến khớp:
Exclusion và retention:
Đường thời gian thực nếu dùng:
Archive nếu đã cấu hình:
Metrics từ logs nếu đã cấu hình:

Fixture và kết quả mong đợi:
Bằng chứng record mới đi hết đường:
Giới hạn và khả năng phục hồi dữ liệu:
```

Mẫu là ghi chú vận hành, không phải một schema API. Không đưa giá trị secret hoặc toàn bộ payload nhạy cảm vào tài liệu.

## 18. Bài tập thực hành tư duy

Một record có `level=ERROR` và `application=checkout-api` đã được collector gửi. Pipeline của dự án lọc theo service chuẩn mới nhưng service chưa được remap. Một index rộng ở đầu danh sách nhận toàn bộ lab logs và loại debug khỏi index. Người dùng tìm theo ngày hiện tại, trong khi date remapper dùng timestamp cũ trong payload.

Hãy trả lời:

1. Những lớp nào đã có bằng chứng và lớp nào còn chưa rõ?
2. Pipeline filter đang phụ thuộc vào trường nào chưa được chuẩn hóa?
3. Thứ tự index có thể ảnh hưởng routing như thế nào?
4. Vì sao index sau không mặc định nhận lại record bị exclusion ở index trước?
5. Timestamp cũ có thể làm kết quả tìm kiếm trống ra sao?
6. Cần bằng chứng gì trước khi nói record có trong archive?
7. Nếu muốn giảm ingest, thay đổi tại nguồn khác index exclusion thế nào?
8. Bạn sẽ dùng một probe mới để kiểm tra đường thực tế ra sao?

Bài làm đạt yêu cầu khi tách tiếp nhận, biến đổi, routing và truy vấn; không coi mọi record không tìm được là chưa ingest.

## 19. Tự kiểm tra

1. Ingestion khác indexing về mục đích và bằng chứng như thế nào?
2. Pipeline khác processor ra sao?
3. Vì sao thứ tự parsing và remapping có thể quyết định kết quả?
4. Trường custom `level` hoặc `application` có tự là status hoặc service không?
5. Loại tại collector khác loại khỏi index ở những đường dữ liệu nào?
6. Vì sao archive không mặc định là raw backup của mọi nguồn?
7. Thay cấu hình hôm nay có tự sửa dữ liệu lịch sử không?
8. Preview processor chưa chứng minh những chặng nào của đường thực tế?
9. Khi thay service, status hoặc timestamp cần kiểm tra những phụ thuộc nào?

Hãy trả lời bằng một record cụ thể và chặng cuối đã được xác nhận. Bản đồ vòng đời rõ ràng giúp bạn tìm đúng dữ liệu, giải thích chính sách lưu và điều chỉnh xử lý logs theo nhu cầu vận hành thực tế.
