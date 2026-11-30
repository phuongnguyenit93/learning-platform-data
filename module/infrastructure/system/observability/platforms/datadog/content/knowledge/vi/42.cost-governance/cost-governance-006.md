# Điều chỉnh log indexing, archive và quota theo giá trị sử dụng

Một dòng log lỗi thanh toán và một dòng health check thành công đều chiếm chỗ trong hệ thống log, nhưng chúng không phục vụ cùng một công việc. Dòng thứ nhất có thể cần ngay khi khách hàng không thanh toán được. Dòng thứ hai có thể chỉ đóng góp vào xu hướng hoặc làm mẫu cho việc kiểm tra đường thu thập.

Điều chỉnh chi phí Logs trong Datadog bắt đầu bằng việc xác định log nào cần cho cảnh báo, điều tra và đối soát; cần lấy ra nhanh đến mức nào; và phải giữ khả năng đó trong bao lâu. Từ yêu cầu ấy, đội vận hành mới chọn cách indexing, archive và quota phù hợp.

Bài học thuộc chương **Chi phí và quản trị**, tập trung vào cách đưa ra quyết định và kiểm chứng tác động trên khả năng quan sát. Các tên log, tỷ lệ lấy mẫu, thời hạn và quota trong ví dụ đều là giả định học tập. Chúng không phải mặc định, đơn giá hoặc cấu hình nên áp dụng nguyên xi cho tài khoản Datadog.

## 1. Định nghĩa giá trị sử dụng bằng công việc cụ thể

Một nhóm log có giá trị khi giúp hoàn thành một công việc đã được xác định. “Log quan trọng” là mô tả quá rộng để chọn chính sách; cần nêu rõ người dùng và câu hỏi.

| Công việc giả định | Câu hỏi cần trả lời | Đặc điểm truy cập |
|---|---|---|
| Trực sự cố checkout | Giao dịch đang lỗi ở bước nào? | Cần bằng chứng trong lúc xử lý |
| Kiểm tra rollout | Phiên bản mới có sinh mẫu lỗi khác không? | Truy vấn tập trung quanh lần phát hành |
| Hỗ trợ khách hàng | Giao dịch đã có những lần retry nào? | Tìm theo định danh trong cửa sổ hỗ trợ |
| Đối soát định kỳ | Những sự kiện nào thuộc kỳ đang kiểm tra? | Truy cập theo lịch hoặc theo yêu cầu |
| Theo dõi health check | Nguồn hoặc dịch vụ có ngừng hoạt động không? | Cần số tổng hợp hoặc dấu hiệu bất thường |
| Debug một lỗi đang điều tra | Ngữ cảnh chi tiết ở phạm vi đã chọn là gì? | Nhu cầu tăng tạm thời rồi kết thúc |

Với từng công việc, hãy ghi:

```text
Người sử dụng:
Câu hỏi:
Nguồn log cần có:
Trường dùng để tìm hoặc liên kết:
Thời gian cần nhận được kết quả:
Khoảng lịch sử cần truy cập:
Mức thiếu dữ liệu có thể chấp nhận:
Chủ sở hữu chính sách:
```

Hai nhóm cùng có mức `info` vẫn có thể cần chính sách khác nhau. Một sự kiện nghiệp vụ thành công có thể cần để đối soát; một thông báo thành công lặp lại có thể ít được dùng hơn. Mức log chỉ là một thuộc tính, không phải bảng xếp hạng giá trị sử dụng.

Khi không có người sở hữu hoặc không biết câu hỏi mà nhóm log phục vụ, cần bổ sung thông tin trước khi kéo dài retention hay loại bỏ dữ liệu hàng loạt.

## 2. Tách ba điểm điều khiển và một đường nhận dữ liệu

Đội vận hành cần phân biệt rõ:

| Thành phần | Quyết định được đặt ra | Điều không thể tự suy ra |
|---|---|---|
| Ingestion | Dữ liệu nào đã được nhận vào nền tảng? | Không phải mọi log đã nhận đều nằm trong tập tìm kiếm đang chọn |
| Indexing | Log nào được giữ ở đường tìm kiếm tương ứng? | Indexed events giảm không chứng minh bytes nhận giảm |
| Archive | Bản lưu nào được đưa tới đích dài hạn? | Có cấu hình archive không chứng minh đã lấy lại được dữ liệu |
| Quota | Giới hạn lượng log đi vào index trong chu kỳ đã định | Không phải bảo đảm tổng chi phí của mọi thành phần bị chặn ở cùng mức |

Một sơ đồ tư duy:

```mermaid
flowchart LR
    A[Ứng dụng và hạ tầng] --> B[Thu thập và gửi]
    B --> C[Logs được nhận]
    C --> D[Đường indexing theo chính sách]
    C --> E[Đường archive theo cấu hình]
    C --> F[Đường tổng hợp đã thiết kế]
    D --> G[Truy vấn và tài sản phụ thuộc]
    E --> H[Tìm lại dữ liệu cũ]
```

Sơ đồ chỉ thể hiện các quyết định cần đánh giá; nó không mô tả mọi thành phần nội bộ của Datadog.

Nếu mục tiêu là giảm lượng dữ liệu rời môi trường, cần đánh giá cả nguồn phát hoặc bước trước khi gửi. Nếu mục tiêu là giảm phần log tìm kiếm thường dùng, indexing là điểm cần xem. Nếu mục tiêu là giải quyết yêu cầu hỗ trợ đến muộn, cần đánh giá đường lưu và đường truy cập dữ liệu cũ.

Một thay đổi có thể tác động nhiều công việc cùng lúc. Vì vậy, ghi rõ “đang điều chỉnh ở đâu” giúp người duyệt biết chỉ tiêu nào nên đổi và khả năng nào cần được kiểm chứng.

## 3. Phân loại bằng thuộc tính ổn định và có chủ sở hữu

Một chính sách tốt cần nhận diện được nhóm log bằng dữ liệu có cấu trúc. Nếu chỉ dựa vào một từ trong message, thay đổi nội dung thông báo có thể làm quy tắc đổi hành vi.

Ví dụ một bản ghi giả định:

```json
{
  "service": "checkout",
  "env": "lab",
  "status": "info",
  "event_type": "payment_completed",
  "log_purpose": "business_record",
  "transaction_id": "TX-LAB-042",
  "message": "Payment workflow completed"
}
```

Các trường `event_type` và `log_purpose` trong ví dụ do bài học đặt ra. Chúng chỉ hữu ích nếu ứng dụng hoặc bước xử lý thực sự tạo chúng đúng cách. Không nên viết filter rồi mặc định mọi nguồn đã có cùng cấu trúc.

Bảng phân nhóm giả định:

| Nhóm | Căn cứ nhận diện | Người xác nhận |
|---|---|---|
| Lỗi nghiệp vụ cần điều tra | Loại sự kiện và dịch vụ | Đội ứng dụng |
| Sự kiện cần đối soát | Mục đích bản ghi đã định nghĩa | Đội nghiệp vụ và chủ sở hữu dữ liệu |
| Health check thành công | Loại sự kiện cùng kết quả | Đội vận hành |
| Debug tạm thời | Phạm vi tính năng hoặc đợt điều tra | Người phụ trách sự cố |
| Nhóm chưa phân loại | Thiếu hoặc không khớp thuộc tính | Đội sở hữu nguồn phát |

Nhóm chưa phân loại cần được quan sát. Nếu mọi dữ liệu mới rơi vào một nhóm chung không ai xem, chính sách có thể bỏ sót nguồn giá trị hoặc nguồn gây tăng usage.

Phải thử cả trường hợp thiếu thuộc tính, giá trị sai và loại sự kiện mới. Một quy tắc có vẻ đúng với vài log mẫu chưa bảo đảm hành vi đúng khi nguồn phát không đồng nhất.

Quản trị log có liên hệ trực tiếp với chất lượng tags và attributes: dữ liệu được đặt tên rõ ràng giúp chính sách chi phí bớt phụ thuộc vào việc đoán nội dung message.

## 4. Thiết kế thứ tự index và exclusion có chủ đích

Trong Datadog, log đi vào index đầu tiên có filter phù hợp. Bên trong index, exclusion được xét theo thứ tự; chỉ exclusion đầu tiên đang hoạt động và phù hợp quyết định việc xử lý ở bước đó. Loại khỏi index không đồng nghĩa bỏ trước ingestion; các đường khác còn phụ thuộc cấu hình của chúng. [Tài liệu Log Indexes](https://docs.datadoghq.com/logs/log_configuration/indexes/).

Có thể dùng bảng định tuyến giả định để kiểm tra thiết kế trước khi cấu hình:

| Thứ tự ý định | Tập log | Đường dự kiến |
|---|---|---|
| 1 | Sự kiện đối soát đã được xác nhận | Nhóm chính sách đối soát |
| 2 | Lỗi cần trực sự cố | Nhóm chính sách điều tra |
| 3 | Health check thành công lặp lại | Nhóm chính sách lưu lượng lớn |
| 4 | Phần còn lại | Nhóm mặc định được theo dõi |

Đây là bảng ý định, không phải bản cấu hình có thể nhập trực tiếp.

Vấn đề cần kiểm tra là giao nhau giữa các tập. Một log có thể vừa là lỗi vừa thuộc quy trình đối soát. Chính sách nào phải có hiệu lực với log đó? Câu trả lời phải được quyết định trước, không để thứ tự vô tình trả lời thay.

Tương tự, một quy tắc rất rộng đặt trước quy tắc hẹp có thể làm quy tắc hẹp không còn xử lý dữ liệu như người viết mong muốn. Việc chỉ nhìn tên filter chưa đủ; cần cho các log mẫu đi qua theo đúng thứ tự.

Một bảng kiểm chứng tối thiểu nên có:

```text
Log mẫu:
Các điều kiện mà log phù hợp:
Quy tắc đầu tiên phù hợp:
Đường thực sự nhận log:
Phần được giữ tìm kiếm:
Phần còn được lưu ở đường khác:
```

Không nên xóa index để thực hiện một thay đổi thử về bộ lọc. Hãy chọn thao tác phù hợp với mục tiêu và xác minh tác động của chính thao tác đó.

## 5. Exclusion và sampling cần bảo vệ ngữ cảnh điều tra

Với một nhóm log lặp lại, đội có thể đề xuất giữ một phần trong tập tìm kiếm. Nhưng một tỷ lệ phần trăm không mô tả đầy đủ chất lượng bằng chứng.

Xét luồng giả định của một giao dịch:

```text
Bắt đầu -> kiểm tra tồn kho -> gọi thanh toán -> retry -> hoàn tất
```

Nếu chỉ giữ các sự kiện rời rạc, người điều tra có thể thấy bước retry nhưng thiếu phần bắt đầu hoặc kết quả. Nếu mục tiêu là dựng trình tự giao dịch, cần đánh giá cách giữ ngữ cảnh ở cấp thực thể thích hợp, với trường liên kết thực sự tồn tại.

Các câu hỏi cần trả lời:

- Đang chọn log độc lập hay chọn theo một thực thể có liên kết?
- Các nguồn cùng một giao dịch có dùng cùng định danh không?
- Lỗi hiếm có thể bị mất khỏi tập tìm kiếm như thế nào?
- Có nhóm sự kiện nào cần chính sách riêng?
- Mẫu còn lại phục vụ xem xu hướng hay phục vụ xác minh một trường hợp cụ thể?

Không nên tính tỷ lệ lỗi nghiệp vụ trực tiếp từ tập log đã bị chọn lọc nếu chưa hiểu cách chọn và mẫu số. Chẳng hạn, giữ phần lớn lỗi nhưng chỉ một phần thành công sẽ làm tỷ lệ lỗi trong tập tìm kiếm khác tỷ lệ của luồng gốc.

Ví dụ giả định:

| Luồng gốc | Số sự kiện | Phần giữ trong bài toán |
|---|---:|---:|
| Thành công | 9.900 | 990 |
| Thất bại | 100 | 100 |

Tỷ lệ thất bại của luồng gốc là 1%. Trong tập giữ gồm 1.090 sự kiện, tỷ lệ khoảng 9,17%. Hai tỷ lệ trả lời hai câu hỏi khác nhau.

Ví dụ là phép tính minh họa về mẫu số, không phải cấu hình sampling được đề xuất. Khi cần cảnh báo tỷ lệ, hãy xác định một nguồn đo có phạm vi phù hợp thay vì suy diễn từ tập tìm kiếm đã thay chính sách.

## 6. Chọn retention và tầng truy vấn theo hạn xử lý công việc

Thời hạn lưu cần được gắn với công việc: cửa sổ điều tra của đội trực, độ trễ nhận yêu cầu hỗ trợ hoặc chu kỳ đối soát. “Càng lâu càng tốt” không giúp đánh giá giá trị của phần chi phí thêm.

Bảng yêu cầu giả định:

| Nhóm log | Cần kết quả trong | Khoảng lịch sử | Phép dùng cần có |
|---|---|---|---|
| Lỗi đang xảy ra | Trong ca xử lý | Cửa sổ gần | Lọc, đọc ngữ cảnh và liên kết |
| Điều tra rollout | Khi đánh giá phát hành | Các đợt cần so sánh | Phân nhóm theo phiên bản |
| Đối soát theo yêu cầu | Trong hạn nghiệp vụ | Dài hơn cửa sổ trực | Tìm lại tập giao dịch liên quan |
| Debug tạm thời | Khi xử lý lỗi cụ thể | Phạm vi đợt debug | Đọc chi tiết đã chọn |

Các thời gian cần được đội điền bằng căn cứ thật; bảng không ấn định số ngày chung.

Nếu xem xét Flex Logs, cần kiểm tra tính năng phù hợp. Tài liệu hiện hành mô tả Flex cho lưu dài và truy vấn khi cần; Flex hỗ trợ dashboard nhưng không hỗ trợ monitors và Watchdog. Một nhóm log dùng trong monitor cần được đánh giá trước khi đổi đường lưu. [Tài liệu Flex Logs](https://docs.datadoghq.com/logs/log_configuration/flex_logs/).

Đừng nghiệm thu bằng câu “log vẫn còn xem được”. Cần kiểm chứng thao tác cụ thể: tổng hợp theo trường nào, dùng trên tài sản nào và với độ trễ nào.

Kéo dài một thời hạn lưu mới cũng không tự tạo lại dữ liệu đã hết hạn hoặc chưa từng được giữ. Khi lập kế hoạch, hãy tách tác động tới luồng mới và khả năng hiện có của dữ liệu cũ.

## 7. Archive phải có bằng chứng dữ liệu đến đích

Datadog Log Archives có thể chuyển logs đã ingest sang cloud storage của tổ chức, gồm cả logs không indexed theo cấu hình archive. Tài liệu cũng cung cấp `datadog.archives.logs.bytes` và `datadog.archives.logs.count` để quan sát dữ liệu archive thành công. Cần xác định đường đang dùng là archive từ Datadog hay đường trực tiếp từ môi trường qua Observability Pipelines. [Tài liệu Log Archives](https://docs.datadoghq.com/logs/log_configuration/archives/).

Một thiết kế archive cần được kiểm chứng ở nhiều tầng:

| Tầng kiểm chứng | Bằng chứng cần có |
|---|---|
| Phạm vi | Nhóm log cần lưu có phù hợp filter không? |
| Đường ghi | Dữ liệu mẫu có thực sự đến đúng đích không? |
| Nội dung | Các trường dùng để tìm và liên kết còn không? |
| Vòng đời | Bản dữ liệu còn trong khoảng cần giữ không? |
| Đường đọc | Có thể lấy lại dữ liệu bằng cơ chế dự kiến không? |
| Người sử dụng | Người phụ trách có đủ quyền và hướng dẫn không? |

Một trạng thái cấu hình hợp lệ hỗ trợ kiểm tra thiết lập, nhưng chưa thay thế việc tìm lại một tập log biết trước. Cần giữ bằng chứng có mốc thời gian và định danh mẫu rõ ràng.

Ví dụ, đội đặt một giao dịch lab với mã `TX-LAB-042`, ghi mốc UTC và các sự kiện mong đợi. Sau khi dữ liệu được xử lý, họ kiểm tra đúng đích lưu và đường tìm lại. Không cần dùng dữ liệu khách hàng thật để thực hiện bài học về đường dữ liệu.

Ngoài ra, hãy ghi người sở hữu storage và người sở hữu Logs. Nếu quyền ghi bị thay đổi hoặc vòng đời bucket được chỉnh, ai sẽ phát hiện và ai sửa? Một chính sách archive không có trách nhiệm vận hành rõ ràng sẽ khó dùng khi cần gấp.

Việc giảm indexing chỉ nên dựa vào archive như một đường bằng chứng thay thế khi đường đó đã được kiểm chứng cho công việc liên quan.

## 8. Đánh giá cả đường tìm lại và chi phí điều tra

Archive Search có thể tìm trực tiếp trên archive mà không rehydrate trước. Chế độ Search hiển thị kết quả trên trang riêng và có giới hạn phân tích; để có khả năng sử dụng rộng hơn trong nền tảng hoặc giữ kết quả lâu hơn, cần xem các lựa chọn Search & Rehydration. [Tài liệu Archive Search](https://docs.datadoghq.com/logs/explorer/archive_search/).

Điều này đặt ra hai yêu cầu nghiệm thu khác nhau:

| Công việc | Kết quả cần chứng minh |
|---|---|
| Đọc một số sự kiện của giao dịch cũ | Tìm đúng bản ghi và nội dung cần đối soát |
| Phân tích đợt lỗi cũ theo nhiều chiều | Đường truy cập hỗ trợ phép phân tích và tập dữ liệu cần dùng |

Không nên lấy việc mở được một bản ghi để chứng minh mọi dashboard hay notebook đều truy cập được cùng dữ liệu.

Một phiếu tìm lại có thể dùng mẫu:

```text
Câu hỏi điều tra:
Khoảng thời gian UTC:
Nguồn hoặc archive:
Định danh hoặc điều kiện tìm:
Trường phải có trong kết quả:
Đường truy cập dự kiến:
Giới hạn quét hoặc khôi phục:
Người chịu trách nhiệm:
Điều kiện mở rộng phạm vi:
```

Trong bài toán chi phí, cần tính cả dữ liệu quét, storage, đường truyền và công sức vận hành theo cấu hình thực tế. Một tập dữ liệu ít được truy vấn có thể phù hợp với đường lưu khác; nhưng nếu người hỗ trợ phải mở rất nhiều lần hoặc mất quá lâu để tìm lại, thiết kế cần được đánh giá lại.

Thu hẹp khoảng thời gian và phạm vi giúp cuộc điều tra có thể kiểm soát. Tuy nhiên, ít kết quả không tự chứng minh ít dữ liệu được đọc. Hãy quan sát số liệu của cơ chế tìm lại, thay vì chỉ nhìn số dòng kết quả.

Các giới hạn và lựa chọn tầng storage còn phụ thuộc nhà cung cấp cùng tính năng đang dùng. Trước khi đổi vòng đời storage, cần xác minh đường đọc vẫn hỗ trợ lớp lưu trữ được chọn, không chỉ xem giá lưu mỗi đơn vị.

## 9. Hiểu đúng giới hạn mà daily quota đặt ra

Daily quota giới hạn số log được index trong một ngày, sau bước exclusion. Khi chạm quota, log mới không còn được index vào index đó; các đường như Live Tail, archive và log-based metrics vẫn có thể tiếp tục theo cấu hình. Quota này không phải công tắc dừng toàn bộ ingestion. [Tài liệu daily quota của Log Indexes](https://docs.datadoghq.com/logs/log_configuration/indexes/#set-daily-quota).

Hệ quả vận hành cần được viết thành lời trước khi đặt quota:

> Nếu nhóm dữ liệu vượt mức, đội nào sẽ thiếu dữ liệu trên đường tìm kiếm này, trong khoảng nào và sẽ dùng đường nào để tiếp tục làm việc?

Một giới hạn có thể hữu ích để ngăn sự tăng đột biến của nhóm log có giá trị thấp, nhưng vẫn có khả năng làm mất bằng chứng tìm kiếm của nhóm được đặt chung trong index đó. Do đó, cần xem phạm vi index cùng với quota.

Ví dụ suy luận giả định:

- Một nguồn debug phát rất nhiều log ngoài dự kiến.
- Nhóm lỗi nghiệp vụ dùng chung một index với nguồn debug.
- Cả hai cùng chịu một giới hạn lượng của nhóm.
- Nếu giới hạn được dùng hết trước khi lỗi cần điều tra xuất hiện, đường tìm kiếm có thể không đáp ứng như đội mong muốn.

Ví dụ không khẳng định log lỗi luôn được ưu tiên hoặc luôn bị bỏ. Nó chỉ ra rằng giới hạn lượng không tự đánh giá giá trị nghiệp vụ của từng sự kiện.

Hãy quyết định cách bảo vệ nhóm thiết yếu bằng thiết kế phạm vi, chính sách chọn dữ liệu và phương án phản ứng khi usage tăng. Không dùng một quota chung như thay thế cho việc phân loại.

Cũng không nên tự giả định log vượt quota sẽ rơi sang index phía sau hoặc xuất hiện trở lại sau reset. Muốn có đường khác, cần thiết kế và kiểm chứng đường đó; dữ liệu đã không được index cần được đánh giá qua bản lưu thực sự tồn tại.

## 10. Tính quota từ tải và thời gian phản ứng

Một quota cần có căn cứ về tải thông thường, biến động hợp lệ và khả năng phản ứng của đội. Đặt quá sát mức bình thường có thể gây gián đoạn tìm kiếm; đặt rất xa có thể không tạo tín hiệu kiểm soát hữu ích.

Đối với bài tập, đặt:

```text
Q = quota giả định, tính bằng events trong một chu kỳ
U = lượng đã dùng trong đúng chu kỳ đó
R = tốc độ dùng quota giả định nếu giữ ổn định
H = Q - U, phần còn lại

Thời gian còn lại theo giả định tốc độ ổn định = H / R
```

Phép tính chỉ là mô hình dự báo ngắn hạn, không phải bộ dự báo hoặc cách tổng hợp nội bộ của Datadog. Nếu tốc độ thay đổi, kết quả sẽ đổi.

Ví dụ giả định:

| Đại lượng | Giá trị |
|---|---:|
| Q | 1.000.000 events |
| U | 700.000 events |
| R | 20.000 events/phút |
| H | 300.000 events |
| Thời gian còn lại ở tốc độ đã giả định | 15 phút |

Một ngưỡng cảnh báo 70% trong ví dụ có vẻ sớm, nhưng nếu đội mất 30 phút mới phản ứng thì khoảng đệm 15 phút chưa đủ. Chọn ngưỡng theo phần trăm cần đi kèm tốc độ và thời gian xử lý.

Cần kiểm tra cả chu kỳ reset. API của Datadog có các trường cho quota, ngưỡng cảnh báo và thời điểm reset với UTC offset; thay đổi bằng API cần hiểu cấu hình được gửi có ngữ nghĩa thay thế như thế nào. Trong bài này chỉ thiết kế chính sách, không thực hiện lời gọi cập nhật. [Tài liệu Update an index](https://docs.datadoghq.com/api/latest/logs-indexes/update-an-index/).

Một chu kỳ nghiệp vụ theo giờ Việt Nam có thể không trùng chu kỳ quota đang cấu hình. Báo cáo nên ghi rõ mốc reset và múi giờ, tránh so sánh tổng “hôm nay” của hai cửa sổ khác nhau.

## 11. Cảnh báo quota phải có hành động đi kèm

Cảnh báo “sắp hết quota” có ích khi người nhận biết phải làm gì. Một thông báo chỉ chứa con số thường khiến đội mất thêm thời gian tìm index, nguồn tăng và chính sách đang áp dụng.

Datadog hướng dẫn theo dõi usage Logs riêng cho lượng nhận và lượng indexed, trong đó có cách sử dụng estimated usage cùng các chiều như service và index. Hướng dẫn cũng đề cập theo dõi sự kiện đạt quota. Cần chọn cửa sổ đo phù hợp với chu kỳ mà chính sách sử dụng. [Tài liệu Best Practices for Log Management](https://docs.datadoghq.com/logs/guide/best-practices-for-log-management/).

Mẫu thông báo do bài học đề xuất:

```text
Nhóm dữ liệu:
Index và môi trường:
Đã dùng / quota / chu kỳ reset:
Tốc độ gần đây và nguồn tăng:
Công việc có thể bị ảnh hưởng:
Chủ sở hữu cần phản hồi:
Đường xem chính sách và truy vấn usage:
Đường tìm dữ liệu thay thế đã kiểm chứng:
Hành động đầu tiên:
```

Các hành động có thể bao gồm kiểm tra rollout, xem nguồn debug mới bật, kiểm tra phân loại sai hoặc liên hệ người sở hữu dữ liệu. Không mặc định tăng quota luôn là câu trả lời đúng.

Nên có một bảng lựa chọn đã thống nhất:

| Tình huống giả định | Hướng xem xét |
|---|---|
| Tải nghiệp vụ tăng hợp lệ | Đánh giá lại dự báo và mức sử dụng được chấp nhận |
| Debug bị bật quá rộng | Thu hẹp hoặc kết thúc đợt debug theo trách nhiệm đã giao |
| Nguồn mới chưa phân nhóm | Xác nhận mục đích và chọn chính sách phù hợp |
| Mẫu lỗi tăng do sự cố | Ưu tiên điều tra, giữ bằng chứng thiết yếu và theo dõi usage |
| Quy tắc chọn dữ liệu không đúng | Sửa phạm vi với tập mẫu và readback cấu hình |

Cảnh báo quota và cảnh báo sức khỏe đường thu thập cần được xem cùng nhau. Một biểu đồ usage giảm có thể do chính sách thành công, nhưng cũng có thể do nguồn ngừng gửi. Người trực cần biết cả hai khả năng để kiểm tra.

## 12. Dùng log-based metrics cho xu hướng khi phù hợp

Datadog có thể tạo count hoặc distribution metrics từ luồng log ingest, độc lập với phần log được giữ qua exclusion để tìm kiếm. Metrics tạo từ logs được tính là custom metrics; filter tạo metric có những giới hạn riêng, nên cần kiểm tra metric thực sự phát điểm trước khi dựa vào nó. [Tài liệu Generate Metrics from Ingested Logs](https://docs.datadoghq.com/logs/logs_to_metrics/).

Ví dụ thiết kế giả định:

```text
Cần theo dõi:
  số health check theo service, env và nhóm kết quả

Cần tìm kiếm chi tiết:
  lỗi health check và một tập bằng chứng phù hợp

Không cần cho phép metric:
  nhóm theo từng request_id hoặc toàn bộ nội dung message
```

Số tổng hợp có thể giúp theo dõi xu hướng trong khi chính sách tìm kiếm chi tiết được chọn riêng. Nhưng số tổng hợp không chứa mọi trường của các bản ghi gốc.

Trước khi thay log detail bằng một chỉ số, hỏi:

1. Chỉ số có đủ mẫu số để trả lời câu hỏi không?
2. Những chiều nào thực sự cần cho cảnh báo?
3. Có trường định danh nào đang vô tình tạo cardinality lớn?
4. Khi xảy ra một trường hợp cụ thể, bằng chứng chi tiết nằm ở đâu?
5. Đường đo có được thử với dữ liệu biết trước không?

Một thiết kế chuyển chi phí từ Logs sang Metrics cần được đánh giá tổng thể. Không nên tạo metric phân nhóm theo từng giao dịch chỉ để giảm indexed logs rồi coi mọi phần còn lại là miễn phí.

Đặc biệt, đừng lấy truy vấn trong Log Explorer làm bằng chứng duy nhất rằng filter tạo metric sẽ có dữ liệu. Các cơ chế xử lý có thể hỗ trợ khác nhau; cần quan sát đầu ra của chính đường tổng hợp đã cấu hình.

## 13. Tính tác động bằng đơn vị riêng cho từng đường

Xét một ngày giả định có 10 triệu log nhận vào. Bốn nhóm đã được phân loại đầy đủ và không giao nhau:

| Nhóm | Log nhận, triệu events | Tỷ lệ giữ tìm kiếm trong mô hình | Log giữ tìm kiếm, triệu events |
|---|---:|---:|---:|
| Lỗi cần điều tra | 0,2 | 100% | 0,2 |
| Sự kiện nghiệp vụ đã xác nhận | 0,8 | 100% | 0,8 |
| Access log thành công thường gặp | 3,0 | 20% | 0,6 |
| Health check thành công lặp lại | 6,0 | 5% | 0,3 |
| Tổng | 10,0 | Không dùng một tỷ lệ chung | 1,9 |

Các tỷ lệ là giả định để luyện tính, không phải chính sách được khuyến nghị. Bảng cũng giả định lượng giữ đúng theo mô hình, không dự báo kết quả ngẫu nhiên của một bộ lấy mẫu thật.

Nếu trước đó cả 10 triệu được giữ trong đường tìm kiếm đang xét, phương án làm phần này giảm 8,1 triệu events, tức 81%. Từ bảng chỉ có thể kết luận về chỉ tiêu đó.

Không thể tự kết luận:

- Ingested bytes đã giảm 81%.
- Chi phí archive giảm 81%.
- Tổng chi phí Logs giảm 81%.
- Khả năng điều tra giữ nguyên.
- Mọi log lỗi đều sẽ có trong đường tìm kiếm bất kể quota.

Để quyết định, còn cần đo lượng bytes, trạng thái archive, quota, truy vấn phụ thuộc và usage theo điều kiện thực tế. Số events không có kích thước giống nhau: 100.000 log stack trace có thể khác đáng kể 100.000 thông báo ngắn.

Nếu phương án archive được thiết kế bao phủ cả bốn nhóm, hãy ghi điều đó như một yêu cầu riêng. Lượng archive thực tế phải được kiểm chứng; không lấy tổng bảng làm bằng chứng rằng storage đã nhận đủ.

Báo cáo rõ ràng có thể viết:

> Trong mô hình được xét, lượng giữ tìm kiếm giảm từ 10 xuống 1,9 triệu events. Ingestion chưa thay đổi theo thiết kế. Chưa kết luận tiền hoặc chất lượng điều tra cho tới khi hoàn thành các kiểm chứng đã liệt kê.

## 14. Lập baseline và theo dõi trước, sau thay đổi

Một baseline cần mô tả tải nghiệp vụ và trạng thái hệ thống, không chỉ lưu một ảnh chụp tổng Logs.

| Chiều cần ghi | Lý do |
|---|---|
| Dịch vụ và môi trường | Tránh so dữ liệu khác phạm vi |
| Lưu lượng nghiệp vụ | Phân biệt tăng tải với tăng độ ồn |
| Thời điểm rollout hoặc debug | Giải thích thay đổi nguồn log |
| Events và bytes nhận | Quan sát ingestion riêng |
| Events indexed theo nhóm | Đánh giá mục tiêu chọn dữ liệu |
| Kết quả archive | Đánh giá đường bằng chứng khác |
| Quota, phần đã dùng và reset | Đánh giá thời gian còn lại trong chu kỳ |
| Truy vấn và monitor thiết yếu | Đánh giá khả năng quan sát |

Khi so sánh, ưu tiên các cửa sổ có điều kiện tương đương hoặc ghi rõ khác biệt. “Hôm qua nhiều hơn hôm nay” có thể chỉ phản ánh ngày khuyến mại đã kết thúc.

Datadog phân biệt estimated usage gần thời gian thực và finalized usage đã xử lý để phản ánh usage tính phí. Estimated usage hữu ích cho phản ứng sớm, còn kết luận về kỳ tính cần đối chiếu nguồn usage phù hợp. [Tài liệu Usage Metrics](https://docs.datadoghq.com/account_management/billing/usage_metrics/).

Một kế hoạch theo dõi có thể chia hai thời điểm:

1. **Sau khi áp dụng:** xác minh đúng phạm vi, dữ liệu mẫu, trạng thái tài sản và dấu hiệu usage ban đầu.
2. **Sau khi đủ dữ liệu:** đối chiếu tải, chu kỳ quota, usage hoàn tất và công việc điều tra thực tế.

Đừng kết luận tiết kiệm khi dữ liệu đã ngừng đến do Agent hoặc đường gửi gặp vấn đề. Cần một kiểm tra độc lập rằng nguồn vẫn hoạt động.

Cũng không nên mở rộng thử nghiệm chỉ vì chưa chạm quota trong một cửa sổ ngắn. Nếu đợt tăng thật chỉ xảy ra vào cuối ngày hoặc cuối kỳ, cần kế hoạch quan sát bao phủ tình huống đó.

## 15. Kiểm chứng filter với tập log dương, âm và giao nhau

Một filter chính sách cần được thử trên các log nên khớp, không nên khớp và log nằm trong nhiều nhóm. Dữ liệu mẫu giúp phát hiện việc chính sách lấy nhầm môi trường hoặc loại bỏ sai sự kiện.

Ví dụ query dùng trên schema giả định của bài:

```text
env:lab service:checkout @event_type:healthcheck status:info
```

Trong cú pháp Logs của Datadog, thuộc tính riêng được tìm bằng `@`; reserved attributes như `service` và `status` không cần tiền tố đó. Các cơ chế filter cũng có giới hạn khác truy vấn full-text trong Explorer; không mặc định mọi query xem kết quả đều dùng được nguyên xi ở mọi cấu hình. [Tài liệu Log Search Syntax](https://docs.datadoghq.com/logs/explorer/search_syntax/).

Query trên chỉ là ví dụ cho dữ liệu có các trường đã nêu. Nó không chứng minh mọi health check đều dùng `info`, cũng không tự xác định log nào có giá trị thấp.

Tập mẫu nên bao gồm:

| Trường hợp | Mục tiêu kiểm tra |
|---|---|
| Health check lab thành công | Query có khớp đúng nhóm dự kiến không? |
| Health check production | Có lọt qua phạm vi môi trường không? |
| Health check failed | Có bị coi nhầm như bản ghi thành công không? |
| Log khác chứa từ healthcheck trong message | Có bị chọn chỉ vì nội dung text không? |
| Log thiếu `event_type` | Đi vào chính sách nào? |
| Sự kiện lỗi đồng thời thuộc nhóm đối soát | Thứ tự quy tắc xử lý ra sao? |
| Loại sự kiện mới | Nhóm mặc định có được theo dõi không? |

Sau khi kiểm tra từng filter, cần kiểm tra thứ tự đầy đủ. Hai filter riêng đều hợp lý vẫn có thể tạo hành vi không đúng khi đặt cùng nhau.

Một kết quả kiểm chứng nên ghi tên log mẫu, điều kiện khớp, quy tắc thực sự áp dụng và đường còn bằng chứng. Không chỉ ghi “filter chạy được” hoặc “có trả kết quả”.

## 16. Triển khai từng bước với chủ sở hữu và hạn kết thúc ngoại lệ

Một thay đổi chính sách có thể được mô tả bằng phiếu:

```text
Vấn đề:
  Nhóm log nào tăng và công việc nào đang dùng?

Phạm vi:
  Dịch vụ, môi trường, index và cửa sổ áp dụng.

Thay đổi:
  Filter, phần giữ tìm kiếm, retention, archive hoặc quota nào?

Kỳ vọng:
  Chỉ tiêu usage nào thay đổi, đơn vị gì?

Bảo vệ:
  Truy vấn, monitor và đường tìm lại nào phải còn hoạt động?

Kiểm chứng:
  Tập mẫu, thời điểm đọc lại cấu hình và bằng chứng sau áp dụng.

Phản ứng:
  Ai quyết định điều chỉnh hoặc khôi phục, trong trường hợp nào?

Thời hạn:
  Khi nào xem lại, đặc biệt với debug hoặc quota tạm tăng?
```

Không cần thay tất cả thành phần trong một lần. Nếu vừa đổi phân loại, tỷ lệ giữ, retention và quota, đội sẽ khó giải thích nguyên nhân khi một truy vấn mất dữ liệu.

Một thứ tự thử có thể là: xác minh phân nhóm và archive trước; thay một chính sách chọn dữ liệu ở phạm vi lab; theo dõi; rồi mới đánh giá quota hoặc mở rộng phạm vi. Thứ tự thực tế cần phù hợp hệ thống, nhưng mỗi bước nên có bằng chứng riêng.

Với debug tạm thời, cần có người chịu trách nhiệm và mốc kết thúc. Một ngoại lệ không có hạn dễ trở thành nguồn chi phí thường trực.

Với quota tạm tăng trong sự cố, hãy ghi lý do cùng hạn xem lại. Không nên tự động hạ trở lại vào thời điểm làm gián đoạn cuộc điều tra vẫn đang diễn ra; cần gắn việc kết thúc ngoại lệ với trạng thái công việc và người phụ trách.

Đọc lại cấu hình sau khi lưu giúp xác nhận chính sách thực tế đúng với ý định. Kiểm chứng dữ liệu sau đó mới cho thấy tác động vận hành, và cả hai đều cần được ghi riêng.

## 17. Thực hành trên giấy: quota có thể chặn bằng chứng xuất hiện muộn

Bài tập này dùng mô hình rời rạc, thứ tự tuần tự và quota nhỏ để dễ tính. Đây không phải giới hạn tối thiểu của giao diện Datadog hoặc mô phỏng chính xác thời điểm xử lý của nền tảng. Không cần thay đổi tài khoản thật.

### Dữ liệu

Có 12 sự kiện theo thứ tự:

| Thứ tự | Nhóm | Định danh |
|---:|---|---|
| 1 | Health check thành công | H1 |
| 2 | Health check thành công | H2 |
| 3 | Nghiệp vụ | B1 |
| 4 | Lỗi cần điều tra | E1 |
| 5 | Health check thành công | H3 |
| 6 | Nghiệp vụ | B2 |
| 7 | Lỗi cần điều tra | E2 |
| 8 | Health check thành công | H4 |
| 9 | Nghiệp vụ | B3 |
| 10 | Health check thành công | H5 |
| 11 | Health check thành công | H6 |
| 12 | Lỗi cần điều tra | E3 |

Giả định filter của mô hình loại H1, H2, H3 và H4 khỏi tập dự định giữ tìm kiếm. Những sự kiện còn lại cùng đi vào một nhóm có quota 6. Bài tập coi archive là một đường riêng đã được thiết kế; việc có bản archive phải được kiểm chứng độc lập.

### Bước 1: xác định tập sau filter

Tập còn lại theo thứ tự:

```text
B1, E1, B2, E2, B3, H5, H6, E3
```

Có 8 sự kiện. Nếu chỉ nhìn tỷ lệ loại, có thể nói đã giảm phần dự định giữ từ 12 xuống 8. Nhưng cần xét quota.

### Bước 2: áp dụng giới hạn của mô hình

Với quota 6, sáu sự kiện đầu còn trong đường tìm kiếm của mô hình:

```text
B1, E1, B2, E2, B3, H5
```

H6 và E3 không nằm trong tập đó. E3 có giá trị điều tra nhưng xuất hiện sau khi phần quota của mô hình đã dùng hết.

Điểm cần học: một giới hạn lượng không tự thực hiện ưu tiên nghiệp vụ. Chỉ thêm nhãn “quan trọng” trong tài liệu không làm bản ghi được bảo vệ nếu thiết kế đường dữ liệu chưa thể hiện điều đó.

### Bước 3: đề xuất phương án

Người học có thể chọn các hướng và nêu đánh đổi:

| Hướng | Điều cần đánh giá |
|---|---|
| Giảm phần health check trong nhóm tìm kiếm | Có còn phát hiện được health check lỗi và nguồn ngừng gửi không? |
| Tách nhóm thiết yếu khỏi nhóm chịu nhiễu | Quy tắc giao nhau, thứ tự và quota của từng nhóm có đúng không? |
| Tăng quota có căn cứ | Tải hợp lệ, chi phí và khoảng đệm phản ứng là gì? |
| Dùng đường archive để tìm E3 | Có lấy được trong hạn xử lý sự cố không? |
| Tạo chỉ số tổng hợp phù hợp | Có đủ mẫu số và không tạo quá nhiều chiều metric không? |

Không có một đáp án duy nhất nếu yêu cầu vận hành khác nhau. Tuy nhiên, phương án phải nói được log nào giữ, đường nào tìm, quota ảnh hưởng ra sao và bằng chứng nào còn thiếu.

### Bước 4: lập nghiệm thu

Viết ít nhất bốn kiểm chứng:

1. Tìm đúng các log lỗi mẫu E1, E2 và E3 bằng đường đã giao trách nhiệm.
2. Xác nhận nhóm bị giảm đúng là log thành công đã phân loại.
3. Xác nhận cảnh báo hoặc chỉ số health check vẫn phản ánh dữ liệu cần thiết.
4. Xác nhận đường archive có dữ liệu và có thể truy cập bằng quyền phù hợp.

Nếu thực hành trên lab được cho phép, dùng định danh mẫu và thời gian UTC biết trước. Không cần cố làm cạn quota production để chứng minh hiểu cơ chế; mô hình cùng kiểm tra cấu hình và dữ liệu có phạm vi đủ để hoàn thành bài học.

## 18. Duyệt chính sách bằng bằng chứng sử dụng

Một phiên xem lại chính sách có thể xoay quanh các câu hỏi:

**Nhóm log này đã giúp hoàn thành công việc nào?**

Tìm bằng chứng từ sự cố, yêu cầu hỗ trợ, đối soát hoặc truy vấn có mục đích. Việc ít được xem gần đây chưa đủ để khẳng định vô dụng nếu có nhu cầu theo kỳ hoặc tình huống hiếm đã xác nhận.

**Phần tìm kiếm nhanh có đang dành cho dữ liệu đúng giá trị không?**

Xem nguồn lớn, nhóm lặp lại và dữ liệu chưa phân loại. So sánh với các truy vấn cần thiết, không chỉ xếp hạng theo kích thước.

**Archive có thực sự là đường sử dụng được không?**

Cần kết quả tìm lại mẫu, thời gian hoàn thành và quyền phù hợp. Một bản lưu chưa được kiểm chứng không nên được coi là lời giải đã hoàn tất.

**Quota đã từng tạo khoảng thiếu dữ liệu nào?**

Đối chiếu sự kiện quota, thời điểm và công việc chịu ảnh hưởng. Xác định cần chỉnh quota, cách phân nhóm hay nguồn log gây nhiễu.

**Tỷ lệ lỗi hoặc xu hướng đang dùng có đúng mẫu số không?**

Nếu tập logs thay chính sách giữ, cần kiểm tra chỉ số và monitor có còn dựa trên nguồn phù hợp. Không mặc định một tập log đã chọn lọc đại diện đầy đủ cho luồng nghiệp vụ.

**Kết luận về tiền đã có căn cứ chưa?**

Ghi rõ usage, đơn vị, kỳ tính và phần chi phí được xét. Phân biệt giảm indexed events với giảm ingestion, giảm storage hoặc giảm tổng tiền.

Một chính sách log được quản trị tốt phải cho biết nhóm nào cần tìm ngay, nhóm nào có thể tìm qua archive, giới hạn nào đang áp dụng và ai xử lý khi đường dữ liệu không còn đáp ứng công việc đã giao.
