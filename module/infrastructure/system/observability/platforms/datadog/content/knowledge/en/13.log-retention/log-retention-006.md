# Tìm dữ liệu trực tiếp bằng Archive Search khi khả dụng

Khi một sự kiện đã nằm ngoài thời gian giữ của index, tìm lại cùng truy vấn trong Log Explorer có thể không còn trả dữ liệu. Nếu log đã được lưu vào archive, vẫn có thể còn bằng chứng để điều tra.

**Archive Search** cho phép tìm log trực tiếp trong archive mà không cần rehydrate trước. Trong bài này, ta học cách chọn đúng archive, giới hạn phạm vi quét, kiểm tra truy vấn và đọc kết quả một cách thận trọng. [Tài liệu Archive Search](https://docs.datadoghq.com/logs/explorer/archive_search/)

Cụm “khi khả dụng” là điều kiện thực hành quan trọng: phải kiểm tra tính năng trong tổ chức, quyền người dùng, cấu hình archive và khả năng đọc dữ liệu từ storage. Một menu xuất hiện chưa chứng minh dữ liệu cần tìm đã được lưu hoặc có thể đọc.

Các tên archive, ID, thời gian và sự kiện dưới đây đều là ví dụ cho môi trường lab. Bài không thực hiện một lượt quét thật trên tài khoản Datadog.

## 1. Chọn đúng cách truy cập dữ liệu lịch sử

| Nhu cầu | Điểm bắt đầu phù hợp |
|---|---|
| Log vẫn còn trong index đang truy vấn được | Log Explorer |
| Tìm một số sự kiện cũ theo request, order hoặc trace ID | Archive Search ở chế độ Search |
| Cần phân tích sâu hoặc dùng log lịch sử trong các phần khác của nền tảng | Cân nhắc Search & Rehydration |
| Chưa có dữ liệu được archive | Kiểm tra nguồn lưu khác và thiết kế lưu trữ cho tương lai |

Archive Search có hai hướng sử dụng: Search giữ kết quả tạm trên trang riêng; Search & Rehydration đưa kết quả phù hợp vào dạng giữ lâu hơn để dùng rộng hơn trong Datadog. Theo tài liệu hiện tại, Search giữ tối đa 100.000 log trong 24 giờ. [Tài liệu API Logs Archive Searches](https://docs.datadoghq.com/api/latest/logs-archive-searches/)

Giới hạn này thuộc kết quả tạm, không phải lời cam kết rằng archive chỉ có 100.000 log hay rằng toàn bộ log khớp đã được trình bày.

### Archive là nơi đã lưu dữ liệu, không phải khả năng khôi phục vô điều kiện

Một log không có trong index có thể do retention, exclusion hoặc quota. Muốn tìm qua archive, log đó phải thực sự được chuyển tới nơi lưu archive và vẫn còn ở đó.

Cần phân biệt ba câu:

- “Tổ chức có một archive”.
- “Archive đó nhận loại log đang cần điều tra”.
- “Dữ liệu của đúng thời điểm đã được ghi và vẫn đọc được”.

Chỉ câu thứ ba mới trực tiếp hỗ trợ cuộc tìm kiếm hiện tại.

Datadog cho phép archive log đã ingest, gồm cả log không được index, tới storage cloud của tổ chức. Archive có cấu hình và phạm vi riêng. [Tài liệu Log Archives](https://docs.datadoghq.com/logs/log_configuration/archives/)

## 2. Kiểm tra điều kiện sử dụng theo từng lớp

Trước khi viết truy vấn, xác nhận các lớp sau:

| Lớp | Điều cần xác nhận | Sai lầm dễ gặp |
|---|---|---|
| Tính năng | Archive Search có thể dùng trong tổ chức và giao diện hiện tại | Cho rằng mọi tài khoản có cùng khả năng |
| Archive | Đã cấu hình, đúng nguồn và đúng thời kỳ | Chọn archive có tên gần giống nhưng khác phạm vi |
| Storage | Object còn tồn tại và thuộc lớp lưu trữ được hỗ trợ | Dữ liệu đã bị lifecycle chuyển sang lớp không đọc trực tiếp được |
| Quyền Datadog | Được phép chạy loại tìm kiếm và đọc archive đích | Có quyền xem index nên mặc nhiên có quyền đọc archive |
| Quyền cloud | Datadog đọc được bucket hoặc container tương ứng | Chỉ kiểm tra quyền ghi archive |
| Dữ liệu | Có trường, tag và timestamp phù hợp | Dùng schema hiện nay để tìm log cũ |

Các vấn đề ở những lớp này không được sửa bằng cách mở rộng time range vô hạn.

### Quyền chạy tìm kiếm và quyền đọc archive

Theo tài liệu RBAC:

- `logs_archive_search` cho phép chế độ Search.
- `logs_write_historical_view` cho phép cả Search và Search & Rehydration.
- Người dùng cần thêm `logs_read_archives` trên từng archive muốn tìm.

Quyền thực hiện thao tác và quyền đối với archive là hai phần cần kiểm tra cùng nhau. [Tài liệu Logs RBAC Permissions](https://docs.datadoghq.com/logs/guide/logs-rbac-permissions/#logs_archive_search)

Ví dụ:

| Người dùng | Quyền tính năng | Quyền archive lab-apps | Khả năng dự kiến |
|---|---|---|---|
| A | Search | Có | Có thể chạy Search trên archive đó |
| B | Search | Không | Chưa đủ quyền cho archive đó |
| C | Search & Rehydration | Có | Có thể dùng hai chế độ theo cấu hình |
| D | Đọc index thông thường | Chưa xác nhận | Không suy ra được quyền Archive Search |

Các restriction query và hạn chế dữ liệu vẫn cần được tính tới khi đọc kết quả. Hai người có thể không thấy cùng một tập bản ghi vì quyền truy cập khác nhau. [Tài liệu Archive Search](https://docs.datadoghq.com/logs/explorer/archive_search/#permissions)

### Quyền đọc cloud là một đường kiểm tra riêng

Đối với archive cloud, Datadog cần thông tin xác thực và quyền đọc phù hợp. Tài liệu hướng dẫn các cách như IAM role cho S3, Microsoft Entra ID cho Azure và service account cho Google Cloud Storage. [Tài liệu Rehydrating from Archives](https://docs.datadoghq.com/logs/log_configuration/rehydrating/#permissions-and-authentication)

Người vận hành nên kiểm tra cấu hình đã được tổ chức quản lý, thay vì tự đổi bucket thành public hoặc dùng một bộ khóa khác chỉ để thử truy vấn.

## 3. Kiểm tra storage class trước khi gọi dữ liệu là “sẵn sàng”

Archive Search phụ thuộc khả năng đọc object từ lớp lưu trữ đang dùng. Có những lựa chọn lưu trữ cần xử lý trước khi đọc; tên “archive” trong một sản phẩm cloud không tự chứng minh có thể truy vấn trực tiếp.

Ví dụ theo tài liệu Datadog, S3 Glacier Instant Retrieval được hỗ trợ, nhưng không suy rộng điều đó sang mọi lớp có chữ Glacier. Azure cũng có giới hạn access tier tương ứng. Kiểm tra bảng hỗ trợ cho đúng nhà cung cấp và cấu hình thực tế. [Tài liệu storage class của Log Archives](https://docs.datadoghq.com/logs/log_configuration/archives/#storage-class)

Một kiểm tra thực tế nên hỏi:

```text
Object của ngày cần tìm có còn tồn tại không?
Lifecycle đã chuyển nó sang lớp nào?
Danh tính Datadog có liệt kê và đọc được không?
Nếu có mã hóa riêng, cấu hình truy cập liên quan còn hoạt động không?
Archive Search có hỗ trợ lớp đang dùng không?
```

Không tạo kết luận “không có log” từ một lỗi đọc storage.

Nếu cần thay đổi lớp lưu trữ hoặc phục hồi object trước, đó là một công việc vận hành storage riêng, có thời gian và chi phí cần đánh giá. Sau khi dữ liệu đọc được mới tiếp tục cuộc tìm kiếm.

## 4. Xác định câu hỏi điều tra trước khi quét

Tình huống mẫu:

> Ngày 20/10/2026, một thao tác checkout trong lab thất bại rồi được thử lại. Cần tìm các log liên quan tới order ORD-LAB-2048 vào khoảng 09:12 giờ Việt Nam.

Giả định:

- Log ứng dụng đã được gửi vào archive `lab-apps`.
- Archive này có dữ liệu của cả `shop-api` và `payment-worker`.
- Thời gian cần tìm đã nằm ngoài retention của index thông thường.
- `env` được lưu dưới dạng tag.
- Order ID được lưu trong thuộc tính `order_id`.
- Các giả định sẽ được kiểm tra bằng mẫu log, không coi là đương nhiên đúng.

Thông tin tìm kiếm ban đầu:

```text
Archive: lab-apps
Ngày: 2026-10-20
Thời gian địa phương dự kiến: khoảng 09:12, UTC+07:00
Khoảng UTC ban đầu: 02:00 đến 02:30
Dịch vụ bắt đầu: shop-api
Định danh: ORD-LAB-2048
Mục tiêu: dựng lại các bước liên quan đến một lần checkout
```

Giờ địa phương cần được chuyển đúng sang giờ dùng trong truy vấn. Trong ví dụ, 09:12 ở UTC+07:00 tương ứng 02:12 UTC cùng ngày.

### Bắt đầu từ phạm vi có lý do

Không chọn ngay “mọi archive trong một năm” khi đã biết service, ngày và ID.

Một lộ trình tìm hợp lý:

1. Archive ứng dụng có khả năng chứa sự kiện.
2. Cửa sổ 30 phút quanh thời điểm được báo.
3. Một dịch vụ và một định danh.
4. Sau khi thấy ngữ cảnh, mở rộng dịch vụ hoặc thời gian theo bằng chứng.

Nếu chưa biết thời gian chính xác, ghi rõ mức độ không chắc chắn. Có thể dùng các thông tin phụ như thời điểm triển khai, sự kiện nghiệp vụ hoặc ticket để thu hẹp trước khi quét.

## 5. Viết truy vấn theo schema được lưu trong archive

Truy vấn ban đầu:

```text
env:lab service:shop-api @order_id:"ORD-LAB-2048"
```

Trong cú pháp log, thuộc tính thông thường dùng tiền tố `@`; các thuộc tính dành riêng như `service`, `status` và `trace_id` không dùng tiền tố đó. Dùng dấu ngoặc kép thẳng cho giá trị cần trích dẫn. [Tài liệu Log Search Syntax](https://docs.datadoghq.com/logs/explorer/search_syntax/)

Với ID có cấu trúc, chọn trường chính xác thường rõ nghĩa hơn tìm một từ mơ hồ trong toàn bộ message.

### Mẫu log cần kiểm tra

```json
{
  "timestamp": "2026-10-20T02:12:01Z",
  "service": "shop-api",
  "env": "lab",
  "order_id": "ORD-LAB-2048",
  "request_id": "lab-checkout-r17",
  "event": {
    "name": "checkout_failed"
  },
  "status": "error",
  "message": "Checkout failed after dependency timeout"
}
```

Cần xác nhận bản ghi lưu trong archive thực sự có cấu trúc tương ứng. Nếu log cũ dùng:

```json
{
  "order": {
    "id": "ORD-LAB-2048"
  }
}
```

thì điều kiện cần xem xét là:

```text
@order.id:"ORD-LAB-2048"
```

Đây là hai đường dẫn khác nhau. Việc pipeline hiện tại đã chuẩn hóa tên trường không đủ để chứng minh các object lịch sử cũng có trường mới.

### Đừng thêm điều kiện lỗi quá sớm

Nếu chỉ tìm:

```text
env:lab service:shop-api @order_id:"ORD-LAB-2048" status:error
```

ta có thể bỏ mất các bước bắt đầu, retry và hoàn tất. Truy vấn đó phù hợp khi muốn đọc lỗi; nó chưa phù hợp để dựng toàn bộ chuỗi sự kiện của order.

Bắt đầu bằng định danh và phạm vi cần thiết. Sau khi hiểu các bước, dùng thêm status hoặc event name để trả lời câu hỏi cụ thể.

## 6. Dùng Query Preview để kiểm tra cấu trúc

Query Preview cung cấp mẫu log trước khi chạy lượt quét đầy đủ, giúp kiểm tra cách viết và cấu trúc dữ liệu. [Ví dụ sử dụng Archive Search của Datadog](https://www.datadoghq.com/blog/reduce-cdn-log-costs-with-searchable-archives/)

Theo tài liệu hiện tại, preview lấy mẫu tối đa 1.000 log; mẫu này có thể không chứa sự kiện khớp truy vấn. [Tài liệu Archive Search](https://docs.datadoghq.com/logs/explorer/archive_search/#query-preview)

Vì vậy:

```text
Preview không thấy order cần tìm
≠
Archive không có order đó
```

Những việc phù hợp với preview:

- Kiểm tra timestamp có định dạng dự kiến.
- Xem `order_id` nằm ở đâu.
- Xác nhận `service` có đúng tên lịch sử.
- Kiểm tra `env` là tag hay thuộc tính.
- Nhận ra một trường từng đổi tên.
- Phát hiện đang chọn nhầm archive hoặc giai đoạn dữ liệu.

Những kết luận chưa nên rút ra:

- Có đúng bao nhiêu sự kiện lỗi trong toàn thời kỳ.
- Không có order hoặc request cụ thể.
- Mọi log có cùng schema.
- Trường hiếm chắc chắn không được lưu.

### Ví dụ điều chỉnh sau preview

Giả sử preview cho thấy môi trường được lưu trong thuộc tính `deployment.environment`, còn không có tag `env`.

Truy vấn thử nghiệm cần đổi theo dữ liệu thật:

```text
@deployment.environment:lab service:shop-api
@order_id:"ORD-LAB-2048"
```

Không giữ cả `env:lab` lẫn thuộc tính mới chỉ để “chắc chắn hơn” khi tag cũ không tồn tại. Điều đó có thể làm query không khớp gì.

Mỗi lần sửa, ghi điều đã học từ mẫu để tránh quay lại cùng giả thuyết trong lần tìm tiếp theo.

## 7. Khởi chạy một lượt Search có phạm vi kiểm soát

Trong giao diện, vào **Logs > Archive Search > New Search**, chọn archive, thời gian, query và chế độ Search rồi khởi chạy. Kết quả được chuyển dần tới trang riêng trong khi quét. [Tài liệu Archive Search](https://docs.datadoghq.com/logs/explorer/archive_search/#launching-a-search)

Một cấu hình bài tập:

```text
Tên: lab-order-2048-oct20
Archive: lab-apps
Từ: 2026-10-20T02:00:00Z
Đến: 2026-10-20T02:30:00Z
Query: env:lab service:shop-api @order_id:"ORD-LAB-2048"
Mode: Search
```

Trước khi chạy, đối chiếu lại câu hỏi với cấu hình:

| Nội dung | Kiểm tra |
|---|---|
| Archive | Có chứa shop-api vào ngày đó không? |
| Time range | Đã chuyển đúng UTC chưa? |
| Query | Có dùng tên trường được lưu không? |
| Mode | Chỉ cần đọc sự kiện tạm hay cần đưa vào nền tảng để phân tích? |
| Scan estimate | Phù hợp giới hạn của archive và nhu cầu điều tra không? |
| Tên | Có đủ để người khác nhận ra mục đích? |

Nếu cấu hình có giới hạn scan, tài liệu yêu cầu ước lượng trước khi chạy; khi ước lượng vượt giới hạn, cần thu hẹp khoảng thời gian. [Tài liệu maximum scan size](https://docs.datadoghq.com/logs/log_configuration/archives/#define-maximum-scan-size)

### Theo dõi trạng thái, không chỉ đếm dòng đang thấy

Trong khi tìm, các kết quả đã xuất hiện là bằng chứng của phần dữ liệu đã được xử lý. Chưa có dòng phù hợp ở một thời điểm không có nghĩa toàn bộ lượt quét sẽ không có kết quả.

Trước khi mô tả một cuộc tìm kiếm là hoàn tất, kiểm tra:

- Lượt quét còn chạy hay đã kết thúc.
- Có lỗi đọc hoặc trạng thái giới hạn không.
- Có bị hủy không.
- Có đạt giới hạn kết quả tạm không.
- Phạm vi nào đã thực sự được dùng.

Các điểm này cần đi cùng số lượng dòng hiển thị khi báo cáo.

## 8. Dựng chuỗi sự kiện từ kết quả

Giả sử lượt tìm đầu trả về năm sự kiện của shop-api:

| UTC | Service | Event | Request |
|---|---|---|---|
| 02:11:58 | shop-api | order_started | r17 |
| 02:12:00 | shop-api | payment_call_started | r17 |
| 02:12:01 | shop-api | checkout_failed | r17 |
| 02:12:10 | shop-api | checkout_retried | r18 |
| 02:12:12 | shop-api | checkout_completed | r18 |

Đây là dữ liệu giả định của bài tập, không phải kết quả đã chạy trong Datadog.

Những điều có thể ghi nhận:

- Có một lần phục vụ thất bại trước lần thử lại.
- Request ID đã đổi từ r17 sang r18.
- Order ID vẫn nối hai lần thử.
- Khoảng thời gian cần xem tập trung vào vài giây quanh 02:12.

Những điều chưa thể kết luận:

- Phụ thuộc nào thực sự gặp lỗi.
- Có hay không xử lý trùng ở phía phụ thuộc.
- Lỗi bắt nguồn từ network, timeout cấu hình hay dịch vụ ngoài.
- Mọi bước đều đã được ghi log đầy đủ.

### Mở rộng theo bằng chứng

Vì archive giả định có cả payment-worker và shop-api, có thể bỏ filter service nhưng giữ order và thời gian:

```text
env:lab @order_id:"ORD-LAB-2048"
```

Giả sử tìm thêm hai sự kiện:

| UTC | Service | Event | Liên hệ |
|---|---|---|---|
| 02:12:01 | payment-worker | gateway_timeout | Lần r17 |
| 02:12:11 | payment-worker | payment_captured | Lần r18 |

Bảy sự kiện giúp dựng giả thuyết rõ hơn về timeout và lần thử lại. Tuy nhiên, thông báo `gateway_timeout` vẫn là quan sát của thành phần ghi log, chưa tự xác định nguyên nhân gốc.

Nếu payment-worker không thuộc archive đang chọn, bỏ filter service cũng không tìm được nó. Khi ấy cần xác nhận archive khác và thực hiện cuộc tìm kiếm có phạm vi phù hợp ở đó.

### Tìm theo trace hoặc request

Sau khi có ID thực tế, dùng nó để đọc ngữ cảnh liên quan:

```text
env:lab @request_id:"lab-checkout-r17"
```

Hoặc với trace ID đã được chuẩn hóa:

```text
trace_id:1234567890123456789
```

Giữ nguyên định dạng ID quan sát được; không tự cắt, đổi kiểu số hoặc chuyển biểu diễn chỉ để giống một ví dụ. Tìm được log chứa trace ID cũng không bảo đảm trace tương ứng vẫn còn retention để mở.

## 9. Phân biệt lọc kết quả và quét thêm dữ liệu

Sau một cuộc tìm kiếm, thu hẹp các dòng trên trang kết quả giúp đọc phần đã tìm được. Khi câu hỏi mở rộng sang dữ liệu ngoài phạm vi ban đầu, cần xác định có phải chạy lượt quét khác hay không.

Ví dụ:

```text
Lượt đầu:
shop-api, 02:00–02:30, order ORD-LAB-2048
```

Nếu bây giờ cần:

```text
mọi service, 01:00–04:00, cùng order
```

đó là một phạm vi đầu vào rộng hơn. Không coi thao tác bỏ bộ lọc trên tập kết quả cũ là bằng chứng đã quét phần mới.

Một cách ghi chép để tránh nhầm:

| Lượt | Archive | Thời gian | Query gốc | Mục tiêu |
|---|---|---|---|---|
| A | lab-apps | 02:00–02:30 | service + order | Xác nhận chuỗi checkout |
| B | lab-apps | 02:00–02:30 | order | Xem các service liên quan |
| C | lab-apps | 01:00–04:00 | order | Kiểm tra bước sớm hoặc muộn hơn |

Không nhất thiết chạy cả ba. Chỉ mở rộng khi thông tin hiện có chưa trả lời được câu hỏi và có lý do để tin phạm vi mới chứa bằng chứng.

## 10. Hiểu giới hạn phân tích của chế độ Search

Kết quả Search nằm ở trang riêng, không có đầy đủ aggregation, visualization và truy vấn từ các phần khác như dashboard hoặc Log Explorer. Khi cần những khả năng đó, phải xem xét rehydrate kết quả. [Tài liệu giới hạn Archive Search](https://docs.datadoghq.com/logs/explorer/archive_search/#limitations)

Vì vậy, hai công việc sau khác nhau:

| Công việc | Cách tiếp cận |
|---|---|
| Đọc bảy log để dựng chuỗi sự kiện của một order | Search thường đã đủ cho câu hỏi |
| Tính phân bố độ trễ của hàng triệu sự kiện lịch sử | Cần thiết kế bước phân tích khác, có thể rehydrate |
| Tạo dashboard so sánh nhiều nhóm từ dữ liệu đã tìm | Cân nhắc Search & Rehydration |
| Kiểm tra một ID trong khoảng hẹp | Bắt đầu bằng Search |

Không suy ra “order này có hai log error” thành “toàn bộ dịch vụ có hai lỗi trong ngày”. Cuộc tìm kiếm đã chọn riêng một order và một khoảng hẹp.

### Kết quả tạm không phải toàn bộ dân số phân tích

Giả sử trang kết quả đã giữ 100.000 log. Con số này chưa đủ chứng minh chỉ có 100.000 log phù hợp trong archive.

Trước khi dùng một tổng số cho báo cáo, làm rõ:

- Đó là số bản ghi hiển thị, số giữ tạm hay một số liệu khác?
- Lượt quét có hoàn tất không?
- Có giới hạn nào đã tác động?
- Quyền truy cập có thu hẹp phần nhìn thấy không?
- Query có chọn một tập con theo service, ID hoặc loại sự kiện không?

Các câu hỏi này quan trọng hơn việc xuất được một bảng số.

## 11. Tối ưu lượt quét bằng thời gian và cấu trúc archive

Số log trả về và lượng dữ liệu quét là hai đại lượng khác nhau.

Một truy vấn trả ba log có thể vẫn cần đọc nhiều file nếu dữ liệu không có cấu trúc giúp loại bỏ phần không liên quan. Không hứa rằng thêm một điều kiện ID sẽ luôn giảm lượng quét theo cùng tỷ lệ với số dòng trả về.

Các bước hữu ích:

1. Xác định thời gian nhỏ nhất có cơ sở.
2. Chọn archive chứa đúng nguồn.
3. Dùng service hoặc môi trường nếu chúng giúp chọn phạm vi.
4. Dùng ID cụ thể để tìm sự kiện liên quan.
5. Xem ước lượng và kết quả scan thực tế.
6. Mở rộng từng bước khi cần.

### Partition và Lookup

Archive có thể cấu hình Partition Attributes để hỗ trợ lọc theo chiều ít giá trị như service hoặc env; Lookup Attributes phục vụ định danh nhiều giá trị như trace ID. Các cấu hình này giúp tránh đọc những phần dữ liệu không liên quan. [Tài liệu cấu hình archive](https://docs.datadoghq.com/logs/log_configuration/archives/#archive-partition-attribute)

Ví dụ thiết kế, không phải cấu hình bắt buộc:

| Kiểu | Trường cân nhắc | Câu hỏi phục vụ |
|---|---|---|
| Partition | service | Chỉ xem một dịch vụ |
| Partition | env | Chỉ xem môi trường cần điều tra |
| Lookup | trace_id | Tìm một trace cụ thể |
| Lookup | order_id | Tìm một định danh nghiệp vụ có nhiều giá trị |

Tính hữu ích phụ thuộc cách tổ chức tìm dữ liệu. Nếu hầu hết câu hỏi bắt đầu bằng request ID, cần đánh giá cấu trúc hỗ trợ định danh đó thay vì chỉ dựa vào partition theo status.

Các cơ chế tăng tốc được thiết lập khi ghi archive, nên không tự tăng tốc dữ liệu cũ đã được lưu trước khi cấu hình tương ứng. [Tài liệu tối ưu Archive Search](https://docs.datadoghq.com/logs/explorer/archive_search/#search-performance-and-optimization)

### Bài toán ước lượng độc lập với bảng giá

Giả sử dữ liệu của một ngày có 240 GB cần xét, phân bố đều theo giờ trong ví dụ lý tưởng:

```text
Một giờ ≈ 240 / 24 = 10 GB
Ba mươi phút ≈ 5 GB
```

Đây chỉ là mô hình minh họa. File thực tế, phân bố tải và cách bỏ qua dữ liệu có thể làm lượng quét khác.

Nếu mỗi lần mở rộng đều chạy lại toàn bộ ngày, tổng lượng quét của nhiều lần thử có thể lớn hơn một kế hoạch tìm kiếm có chủ đích.

Archive Search tính phí theo dữ liệu scan; ngoài ra cần xem chi phí storage và truyền dữ liệu của nhà cung cấp cloud trong môi trường thực tế. Không coi việc giữ kết quả tạm không tính phí index là một lượt tìm hoàn toàn miễn phí. [Tài liệu API Logs Archive Searches](https://docs.datadoghq.com/api/latest/logs-archive-searches/), [Tài liệu Archive Search](https://docs.datadoghq.com/logs/explorer/archive_search/#search-performance-and-optimization)

## 12. Khi nào chuyển sang Search & Rehydration?

Search phù hợp khi cần đọc một tập sự kiện và xử lý câu hỏi trong thời gian kết quả còn tồn tại.

Cân nhắc Search & Rehydration khi:

- Cần dữ liệu lâu hơn cửa sổ giữ tạm.
- Cần nhiều kết quả hơn giới hạn Search.
- Cần sử dụng log trong Log Explorer, dashboard hoặc notebook.
- Cần aggregation hoặc phân tích sâu hơn.
- Có nhiều người phải làm việc trên cùng tập dữ liệu lịch sử.

Rehydration đưa dữ liệu archive trở lại dạng có thể truy vấn và phân tích trong Datadog theo query, khoảng thời gian và retention được chọn. [Tài liệu Rehydrating from Archives](https://docs.datadoghq.com/logs/log_configuration/rehydrating/)

Trước khi chuyển, xác định:

```text
Cần giữ đúng tập nào?
Trong bao lâu?
Có cần mọi service hay chỉ một số nguồn?
Khối lượng dự kiến là bao nhiêu?
Ai được phép đọc?
Có giới hạn rehydration nào không?
Ai chịu trách nhiệm sử dụng và kết thúc công việc?
```

Đừng rehydrate một tháng dữ liệu chỉ vì cần dựng timeline của một order trong vài phút.

### Chuẩn bị trước khi kết quả tạm hết hạn

Nếu cuộc điều tra cần kéo dài, đưa quyết định giữ dữ liệu vào kế hoạch sớm. Một liên kết tới kết quả Search không phải cách lưu bằng chứng lâu dài.

Bản ghi điều tra nên giữ được query, time range, archive và những kết luận đã xác nhận theo quy trình lưu tài liệu của tổ chức. Nếu cần tiếp tục phân tích trong Datadog, dùng chế độ lưu phù hợp thay vì trông chờ trang kết quả tạm tồn tại mãi.

## 13. Đọc đúng kết quả rỗng, lỗi và lượt quét bị dừng

| Tình huống | Chưa thể kết luận | Kiểm tra tiếp |
|---|---|---|
| Preview không thấy ID | ID không tồn tại trong archive | Mẫu có đủ liên quan không, schema có đúng không |
| Search chưa trả dòng khi còn chạy | Không có kết quả | Tiến độ, phạm vi và trạng thái lỗi |
| Search hoàn tất nhưng rỗng | Ứng dụng chưa từng phát sinh sự kiện | Quyền, archive, schema, thời gian và đường lưu |
| Không đọc được archive | Archive không có log | Danh tính cloud, quyền đọc, lớp lưu trữ |
| Có một phần log của order | Các bước còn lại không xảy ra | Service khác, archive khác, ID đổi hoặc log không được ghi |
| Chạm giới hạn | Đã lấy toàn bộ dữ liệu phù hợp | Loại giới hạn, phạm vi cần tách và chế độ giữ |
| Kết quả không mở lại được sau thời gian dài | Dữ liệu archive đã mất | Hạn giữ kết quả tạm và khả năng tìm lại |
| Truy vấn hiện tại không khớp log cũ | Dịch vụ cũ không hoạt động | Thay đổi tên trường, tag và service trong lịch sử |

Có thể hủy lượt Search đang chạy; các log đã lấy được vẫn được giữ theo cơ chế kết quả của nó. Việc dừng sớm không làm phần kết quả đó trở thành một cuộc khảo sát đầy đủ của archive. [Tài liệu quản lý Archive Search](https://docs.datadoghq.com/logs/explorer/archive_search/#manage-searches)

Nếu phát hiện sai archive hoặc sai múi giờ, dừng để sửa phạm vi thay vì chờ một lượt quét không trả lời được câu hỏi.

### Cách diễn đạt một kết luận âm

Thay vì:

> Không có lỗi checkout ngày đó.

Hãy viết theo phạm vi kiểm chứng:

> Trong lượt tìm đã hoàn tất trên archive lab-apps, từ 02:00 đến 02:30 UTC, với query của order ORD-LAB-2048 và phạm vi truy cập hiện tại, chưa tìm thấy sự kiện checkout_failed.

Câu thứ hai cho phép người đọc đánh giá bằng chứng và biết điều gì cần thay đổi khi kiểm tra lại.

## 14. Bài thực hành và mẫu bàn giao

### Thực hành có kiểm soát

Dùng archive lab đã hoạt động và một định danh thử có thể đối chiếu từ nguồn phát sinh. Không cần dùng dữ liệu production để học quy trình.

1. Xác nhận archive có dữ liệu của phiên thử.
2. Ghi thời điểm, service và ID từ nguồn thử.
3. Chọn khoảng hẹp với múi giờ rõ.
4. Xem preview để kiểm tra schema.
5. Chạy Search và chờ trạng thái kết thúc phù hợp.
6. Đọc các log liên quan và dựng timeline.
7. Mở rộng một chiều theo bằng chứng nếu cần.
8. Ghi giới hạn của dữ liệu.
9. Quyết định có cần rehydrate để tiếp tục công việc không.

Tài liệu bàn giao mẫu:

```text
Câu hỏi:
Checkout của order ORD-LAB-2048 diễn ra thế nào?

Archive:
lab-apps

Khoảng thời gian:
2026-10-20T02:00:00Z đến 2026-10-20T02:30:00Z

Query:
env:lab @order_id:"ORD-LAB-2048"

Mode:
Search

Trạng thái:
Ghi trạng thái kết thúc, lỗi hoặc giới hạn thực tế

Quan sát:
Liệt kê những sự kiện đã đọc, service, timestamp và ID liên quan

Diễn giải:
Giả thuyết được các sự kiện hỗ trợ

Giới hạn:
Archive được chọn, quyền truy cập, giới hạn kết quả và phần chưa kiểm chứng

Bước tiếp theo:
Nguồn cần đối chiếu hoặc lý do cần rehydrate
```

### Bài tập A — sửa phạm vi thời gian

Người báo sự cố nói 09:12 giờ Việt Nam, nhưng lượt tìm chọn 09:00–09:30 UTC. Vì sao kết quả rỗng chưa có ý nghĩa?

Khoảng đã chọn lệch bảy giờ so với giả định ban đầu. Cần xác nhận múi giờ rồi chuyển sang khoảng UTC tương ứng trước khi đánh giá sự có mặt của sự kiện.

### Bài tập B — preview và sự kiện hiếm

Preview cho thấy nhiều log shop-api nhưng không có order cần tìm. Có nên dừng và kết luận order không được archive không?

Chưa. Preview là mẫu để kiểm tra, có thể không chứa sự kiện hiếm. Xác nhận query, phạm vi và cấu trúc trước khi quyết định lượt quét phù hợp.

### Bài tập C — cần dashboard lịch sử

Đã tìm được các log cần thiết bằng Search và muốn tạo timeseries độ trễ theo route từ tập đó. Cần thay đổi gì?

Chế độ Search chưa cung cấp đầy đủ aggregation và khả năng dùng kết quả trên toàn nền tảng. Cần xem xét rehydrate đúng tập dữ liệu với retention phù hợp, sau đó mới xây dựng phân tích tương ứng.

### Câu hỏi tự kiểm tra

1. Archive Search khác tìm kiếm trong index ở nguồn dữ liệu nào?
2. Vì sao “đã cấu hình archive” chưa đủ chứng minh log của ngày cần tìm tồn tại?
3. Quyền chạy Search khác quyền đọc archive đích như thế nào?
4. Storage class có thể làm một archive chưa đọc trực tiếp được ra sao?
5. Preview không thấy log cần tìm có phải bằng chứng vắng mặt không?
6. Vì sao phải phân biệt query gốc của lượt quét với bộ lọc trên kết quả đã có?
7. Ba log trả về có thể đi kèm lượng dữ liệu scan lớn như thế nào?
8. Khi nào Partition Attributes hoặc Lookup Attributes giúp ích?
9. Khi nào cần chuyển sang Search & Rehydration?
10. Báo cáo một kết quả rỗng cần nêu những giới hạn nào?

Bạn đã nắm được chủ đề khi có thể tìm một sự kiện lịch sử bằng phạm vi có lý do, xác nhận điều kiện đọc archive và giải thích được kết quả đang đại diện cho phần dữ liệu nào.