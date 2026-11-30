# Tổng hợp thành timeseries, top list và bảng

Khi điều tra sự cố trong Datadog, danh sách từng log giúp đọc thông báo lỗi và tìm bằng chứng cụ thể. Để biết lỗi bắt đầu lúc nào, route nào chịu ảnh hưởng lớn và phiên bản nào cần kiểm tra trước, ta cần tổng hợp nhiều bản ghi thành số liệu.

Bài này thuộc phần **Phân tích logs** của lộ trình học Datadog. Mục tiêu là xây dựng ba góc nhìn từ cùng một tập sự kiện: timeseries để thấy diễn biến, top list để chọn nhóm ưu tiên và bảng để so sánh nhiều đại lượng. Các ví dụ kết nối số lượng log, độ trễ và thông tin phiên bản để hỗ trợ điều tra; chúng không giả định rằng mọi log đều tương ứng với một yêu cầu ứng dụng.

## 1. Viết rõ câu hỏi trước khi chọn biểu đồ

Ba người có thể nhìn cùng dữ liệu nhưng cần ba câu trả lời khác nhau:

| Câu hỏi vận hành | Góc nhìn phù hợp | Đại lượng cần xác định |
|---|---|---|
| Lỗi tăng ở thời điểm nào? | Timeseries | Số sự kiện lỗi trong từng khoảng thời gian |
| Route nào có nhiều lỗi nhất trong cửa sổ điều tra? | Top list | Số lỗi theo route |
| Route nào vừa chậm vừa có nhiều lỗi? | Bảng | Số yêu cầu, số lỗi, độ trễ và tỷ lệ lỗi |
| Phiên bản mới có liên quan đến thay đổi hành vi không? | Timeseries và bảng theo phiên bản | Diễn biến và mức độ ảnh hưởng của từng phiên bản |
| Nhóm đứng đầu có chứa thông báo lỗi nào? | Mở log của nhóm | Bản ghi và ngữ cảnh cụ thể |

Tên biểu đồ chỉ mô tả cách hiển thị. Ý nghĩa của con số còn phụ thuộc vào điều kiện lọc, tập dữ liệu có thể truy vấn, phép tính và cách chia nhóm.

Trước khi thao tác, hãy viết một câu như:

> Trong các log hoàn tất HTTP request của shop-api ở môi trường lab, từ 10:00 đến trước 10:03 UTC, đếm các phản hồi 5xx theo phút và theo route.

Câu này đã nêu đơn vị quan sát, phạm vi, thời gian, tiêu chí lỗi và chiều phân tích. Nó giúp tránh trường hợp một biểu đồ đếm mọi log ứng dụng nhưng lại được đặt tên “Số request lỗi”.

## 2. Mô hình của một phép tổng hợp

Có thể mô tả một góc nhìn bằng bộ thông tin:

```text
Phạm vi dữ liệu
  + khoảng thời gian
  + truy vấn lọc
  + phép tổng hợp
  + trường đo hoặc trường đếm duy nhất
  + chiều chia nhóm
  + thứ tự xếp hạng và giới hạn nhóm
  + cách hiển thị
```

Trong Log Explorer, tìm kiếm kết hợp truy vấn với khoảng thời gian do người dùng chọn. Vì vậy, sao chép riêng chuỗi truy vấn chưa đủ để tái tạo một kết quả điều tra. [Tài liệu Search Logs](https://docs.datadoghq.com/logs/explorer/search/)

Ví dụ, hai người cùng dùng:

```text
env:lab service:shop-api @event.name:http_request_completed
```

nhưng một người chọn ba phút, người kia chọn một giờ. Số lượng, thứ hạng và giá trị trung bình của họ có thể khác nhau mà cả hai truy vấn vẫn hợp lệ.

Cũng cần xác nhận phạm vi index và quyền truy cập. Một người chỉ thấy dữ liệu của một nhóm dịch vụ sẽ không có cùng mẫu quan sát với người thấy toàn bộ hệ thống.

### Đếm, đếm duy nhất và thống kê trả lời các câu hỏi khác nhau

Với Fields aggregation, Datadog hỗ trợ đếm log, đếm giá trị duy nhất và thống kê trên trường số. Một log có nhiều giá trị ở chiều chia nhóm có thể xuất hiện trong nhiều nhóm. Phép tổng hợp thông thường trong Log Explorer áp dụng cho indexed logs. [Tài liệu Log Analytics](https://docs.datadoghq.com/logs/explorer/analytics/)

Diễn giải các phép tính trong bài:

| Phép tính | Câu hỏi | Điều kiện diễn giải |
|---|---|---|
| Count | Có bao nhiêu bản ghi phù hợp? | Chưa mặc nhiên là số request hoặc người dùng |
| Count unique của request ID | Có bao nhiêu ID request khác nhau? | ID phải có mặt và có ý nghĩa thống nhất |
| Count unique của session ID | Có bao nhiêu session khác nhau? | Một session có thể xuất hiện ở nhiều thời điểm hoặc route |
| Average của duration | Trung bình các giá trị duration được quan sát là bao nhiêu? | Trường phải là số, cùng đơn vị và cùng loại sự kiện |
| Max của duration | Giá trị lớn nhất trong mẫu là bao nhiêu? | Dễ chịu ảnh hưởng bởi một sự kiện bất thường |
| Percentile của duration | Phân bố độ trễ có đuôi dài đến mức nào? | Cần đủ mẫu và phải biết mẫu đại diện cho tập nào |

Một ứng dụng có thể ghi mười log cho một request. Trong trường hợp đó, Count của mọi log đo mức phát sinh bản ghi, không đo lưu lượng request.

## 3. Chuẩn bị trường chia nhóm và trường đo

Bài dùng các trường sau:

| Trường | Vai trò trong bài | Ví dụ |
|---|---|---|
| `service` | Phạm vi dịch vụ | `shop-api` |
| Tag `env` | Phạm vi môi trường | `lab` |
| `event.name` | Chọn đúng loại sự kiện | `http_request_completed` |
| `http.route` | Chiều chia nhóm | `/checkout` |
| `version` | Chiều điều tra thay đổi | `v2` |
| `http.status_code` | Xác định phản hồi 5xx | `500` |
| `duration_ms` | Đại lượng độ trễ | `900` |
| `request_id` | Nhận diện request | `r05` |
| `session_id` | Đếm session duy nhất | `c4` |

Facet định tính phục vụ các chiều phân tích; measure phục vụ đại lượng số. Measure cần dữ liệu số và có thể được gán đơn vị. Đơn vị khai báo không tự sửa các nguồn đang gửi giá trị với quy ước khác nhau. [Tài liệu Log Facets](https://docs.datadoghq.com/logs/explorer/facets/)

Trong thực hành, kiểm tra một số log trước khi tổng hợp:

- `duration_ms` là số `900`, không phải chuỗi `"900 ms"`.
- Mọi giá trị của trường này đều dùng mili giây.
- `http.route` là route ổn định, không chứa ID của từng giao dịch.
- `http.status_code` có kiểu phù hợp để lọc khoảng số.
- `session_id` không bị nhầm với request ID.
- Loại sự kiện hoàn tất chỉ được ghi một lần cho mỗi request theo hợp đồng của ứng dụng.

Có thể tìm kiếm một thuộc tính dù chưa tạo facet cho nó; việc thấy truy vấn trả log không chứng minh trường đã sẵn sàng cho mọi thao tác phân tích. Chuẩn bị facet hoặc measure phù hợp cho các trường sẽ dùng trong bài. [Tài liệu Log Facets](https://docs.datadoghq.com/logs/explorer/facets/)

## 4. Tập dữ liệu mẫu và giả định

Đây là dữ liệu minh họa để tính bằng tay, chưa được gửi vào Datadog. Khi thực hành trên tài khoản thật, dùng dữ liệu thử nghiệm và thời gian phù hợp với retention đang có.

Giả định:

1. Cả 12 bản ghi đều thuộc `env:lab`, `service:shop-api`.
2. Tất cả có `event.name=http_request_completed`.
3. Mỗi dòng là đúng một sự kiện hoàn tất của một request.
4. Các dòng đều có mặt trong phạm vi indexed logs được truy vấn.
5. Timestamp nằm trong ngày minh họa 2026-11-20 và dùng UTC.
6. Không có bản ghi bổ sung trong cửa sổ này.

| Thời gian UTC | Request | Route | Version | HTTP | duration_ms | Session |
|---|---|---|---|---:|---:|---|
| 10:00:05 | r01 | /checkout | v1 | 200 | 100 | c1 |
| 10:00:15 | r02 | /checkout | v1 | 200 | 200 | c2 |
| 10:00:25 | r03 | /search | v1 | 200 | 50 | c1 |
| 10:00:35 | r04 | /search | v1 | 500 | 650 | c3 |
| 10:01:05 | r05 | /checkout | v2 | 500 | 900 | c4 |
| 10:01:15 | r06 | /checkout | v2 | 500 | 1100 | c5 |
| 10:01:25 | r07 | /search | v1 | 200 | 60 | c2 |
| 10:01:35 | r08 | /search | v1 | 200 | 80 | c6 |
| 10:02:05 | r09 | /checkout | v2 | 200 | 300 | c7 |
| 10:02:15 | r10 | /checkout | v2 | 500 | 700 | c4 |
| 10:02:25 | r11 | /search | v1 | 200 | 70 | c8 |
| 10:02:35 | r12 | /search | v1 | 200 | 90 | c1 |

Một bản ghi có thể có cấu trúc:

```json
{
  "timestamp": "2026-11-20T10:01:05Z",
  "service": "shop-api",
  "env": "lab",
  "version": "v2",
  "event": {
    "name": "http_request_completed"
  },
  "http": {
    "route": "/checkout",
    "status_code": 500
  },
  "duration_ms": 900,
  "request_id": "r05",
  "session_id": "c4",
  "message": "HTTP request completed"
}
```

Ở đây `env` được giả định đã xuất hiện dưới dạng tag để dùng `env:lab`. Nếu hệ thống thực tế giữ nó ở thuộc tính khác, thay truy vấn cho đúng cấu trúc đang được lưu. Tương tự, không sao chép tên trường mẫu khi log của tổ chức dùng schema khác.

### Phạm vi chung cho cả ba góc nhìn

```text
env:lab service:shop-api @event.name:http_request_completed
```

Khoảng thời gian dự kiến:

```text
2026-11-20 10:00:00 UTC
đến trước
2026-11-20 10:03:00 UTC
```

Để chỉ chọn phản hồi 5xx, bổ sung:

```text
@http.status_code:[500 TO 599]
```

Trong bài, “lỗi” có nghĩa là phản hồi HTTP 5xx. Đây là định nghĩa của bài tập, không phải kết luận rằng mọi vấn đề nghiệp vụ đều dùng mã 5xx hoặc mọi `status:error` đều đại diện cho một request lỗi.

## 5. Timeseries: tìm lúc hành vi thay đổi

Timeseries đặt thời gian lên trục ngang và giá trị tổng hợp lên trục dọc. Với log analytics, có thể điều chỉnh rollup và kiểu hiển thị; dạng cột phù hợp để đọc số đếm, dạng đường hữu ích khi theo dõi thống kê. [Tài liệu Log Visualizations](https://docs.datadoghq.com/logs/explorer/visualize/#timeseries)

Bắt đầu với cấu hình đơn giản:

```text
View: Timeseries
Filter: phạm vi chung + điều kiện HTTP 5xx
Compute: Count
Group by: chưa chia nhóm
Interval: 1 phút, nếu lựa chọn này có trong cửa sổ đang xem
```

Tên lựa chọn cụ thể có thể khác theo giao diện. Cần kiểm tra cấu hình đang áp dụng, nhất là interval thực tế sau khi đổi khoảng thời gian.

Kết quả tính tay của tập mẫu:

| Khoảng một phút | Tất cả request | Request 5xx | Tỷ lệ 5xx |
|---|---:|---:|---:|
| 10:00 đến trước 10:01 | 4 | 1 | 25% |
| 10:01 đến trước 10:02 | 4 | 2 | 50% |
| 10:02 đến trước 10:03 | 4 | 1 | 25% |

Đồ thị số lỗi sẽ nổi bật ở phút 10:01. Tuy nhiên, chỉ từ ba cột này chưa xác định được nguyên nhân. Bước tiếp theo là chia theo `http.route`:

| Phút | /checkout: số 5xx | /search: số 5xx |
|---|---:|---:|
| 10:00 | 0 | 1 |
| 10:01 | 2 | 0 |
| 10:02 | 1 | 0 |

Góc nhìn này cho biết phần tăng ở phút 10:01 nằm ở `/checkout`. Sau đó có thể lọc route này rồi chia theo `version` để tìm nhóm log cần đọc.

### Số đếm theo khoảng chưa phải request mỗi giây

Nếu một cột có giá trị 60 trong khoảng một phút, ý nghĩa tự nhiên của Count là 60 sự kiện trong khoảng đó. Chỉ khi định nghĩa và phép biến đổi đã chuẩn hóa theo thời gian mới nên đặt đơn vị là request/giây.

Trong ví dụ:

```text
4 request / 60 giây ≈ 0,0667 request/giây
```

Không đổi nhãn trục từ “count” thành “rps” mà giữ nguyên giá trị 4.

### Chọn interval theo câu hỏi

Khoảng một phút giúp thấy một đợt tăng kéo dài vài phút. Khoảng một giờ có thể làm đợt tăng đó hòa vào phần còn lại. Khoảng quá nhỏ trên dữ liệu ít lại tạo nhiều ô có ít mẫu.

Khi so sánh hai hình, ghi rõ cả cửa sổ thời gian lẫn interval. Cửa sổ ba phút với ba ô một phút khác cửa sổ ba phút được chia thành nhiều ô ngắn hơn, dù cùng tổng số sự kiện.

Nếu ô cuối chỉ bao gồm một phần khoảng thời gian đang diễn ra, đừng so trực tiếp số đếm của nó với một ô đã đủ độ dài để kết luận lưu lượng giảm.

## 6. Top list: chọn nhóm cần điều tra trước

Top list xếp hạng các giá trị của một chiều theo đại lượng được chọn. [Tài liệu Log Visualizations](https://docs.datadoghq.com/logs/explorer/visualize/#top-list)

Câu hỏi của ví dụ là:

> Trong ba phút, route nào có nhiều sự kiện hoàn tất với HTTP 5xx nhất?

Cấu hình đề xuất:

```text
View: Top List
Filter: phạm vi chung + HTTP 5xx
Compute: Count
Group by: http.route
Order: giảm dần theo Count
Limit: đủ để thấy cả hai route trong bài tập
```

Kết quả:

| Hạng | Route | Số 5xx |
|---:|---|---:|
| 1 | /checkout | 3 |
| 2 | /search | 1 |

Top list trả lời nhóm nào cần xem trước theo tiêu chí này. Nó không thể hiện rằng ba lỗi checkout đều xảy ra sau thời điểm 10:01; thông tin ấy cần timeseries.

### Xếp hạng theo đại lượng khác sẽ đổi câu hỏi

Nếu bỏ điều kiện 5xx và xếp theo số request, cả hai route có 6 request. Nếu xếp theo độ trễ trung bình:

```text
/checkout:
(100 + 200 + 900 + 1100 + 300 + 700) / 6 = 550 ms

/search:
(50 + 650 + 60 + 80 + 70 + 90) / 6 ≈ 183,33 ms
```

Cả hai kiểu xếp hạng đều có ích, nhưng tên biểu đồ phải nêu đúng đại lượng.

Tên rõ ràng:

- “Route có nhiều phản hồi 5xx nhất — số sự kiện trong 3 phút”.
- “Độ trễ trung bình theo route — ms, mọi HTTP status”.

Tên quá mơ hồ:

- “Top route”.
- “Route tệ nhất”.

Một route có 1 lỗi trên 1 request và route khác có 100 lỗi trên 100.000 request đặt ra hai ưu tiên khác nhau. Số lỗi tuyệt đối phản ánh khối lượng ảnh hưởng; tỷ lệ phản ánh xác suất thất bại trong tập quan sát. Khi cần ra quyết định, nên xem cả tử số và mẫu số.

### Top N là phần được chọn để hiển thị

Giả sử hệ thống có 200 route nhưng top list chỉ hiển thị 10 route. Cộng mười dòng không cho biết tổng toàn bộ route, trừ khi có bằng chứng những nhóm còn lại bằng 0.

Đặc biệt, nếu chỉ giữ Top 1 trong tập mẫu, biểu đồ hiển thị 3 lỗi của checkout. Tổng lỗi của tập vẫn là 4. Một bản xuất của góc nhìn đứng đầu cũng cần được hiểu trong phạm vi các nhóm đã chọn.

Khi điều tra một route cụ thể, lọc trực tiếp route đó. Việc nó không còn đứng đầu sau khi đổi cửa sổ thời gian không chứng minh vấn đề đã biến mất.

## 7. Bảng: đặt nhiều đại lượng cạnh nhau

Bảng thích hợp khi muốn đọc tên nhóm, so sánh số liệu và đi sâu vào nhóm bất thường. Bảng tổng hợp khác danh sách log: một hàng tổng hợp đại diện cho nhóm sự kiện, thay vì một bản ghi đơn lẻ.

Với bảng nhiều measure trong Log Explorer, measure đầu tiên chi phối việc chọn nhóm đứng đầu hoặc cuối. Bảng lồng nhau chỉ hiển thị tập con được chọn; subtotal có thể khác tổng các dòng con đang thấy, và giá trị chiều rỗng không được hiển thị như nhóm con. [Tài liệu Log Visualizations](https://docs.datadoghq.com/logs/explorer/visualize/#nested-tables)

Một bảng phân tích mong muốn cho dữ liệu mẫu:

| Route | Request | 5xx | Tỷ lệ 5xx | Avg duration | Max duration |
|---|---:|---:|---:|---:|---:|
| /checkout | 6 | 3 | 50% | 550 ms | 1100 ms |
| /search | 6 | 1 | 16,67% | 183,33 ms | 650 ms |

Đây là thiết kế phân tích và đáp án tính tay. Để dựng nó trong giao diện, cần phân biệt các cột dùng cùng tập log với các cột cần truy vấn riêng:

- Request, average và max dùng phạm vi chung.
- 5xx dùng phạm vi chung kèm điều kiện 5xx.
- Tỷ lệ được tính từ hai số đếm có cùng chiều và cùng thời gian.

Không dùng một truy vấn đã lọc 5xx để tính “độ trễ trung bình mọi request”. Trong tập mẫu, độ trễ trung bình riêng lỗi checkout là:

```text
(900 + 1100 + 700) / 3 = 900 ms
```

Giá trị 900 ms khác 550 ms vì tập đầu vào khác nhau, không phải do đổi loại biểu đồ.

### Chia thêm theo version để xây dựng giả thuyết

Bảng tính tay theo route và version:

| Route | Version | Request | 5xx | Avg duration |
|---|---|---:|---:|---:|
| /checkout | v1 | 2 | 0 | 150 ms |
| /checkout | v2 | 4 | 3 | 750 ms |
| /search | v1 | 6 | 1 | 183,33 ms |

Ở dữ liệu mẫu, checkout v2 có nhiều lỗi và chậm hơn checkout v1. Đây là bằng chứng để ưu tiên đọc log v2, kiểm tra thay đổi cấu hình hoặc đối chiếu trace liên quan.

Chưa nên kết luận “v2 gây lỗi” chỉ từ bảng. Hai nhóm có thể khác thời điểm, tải, loại đầu vào hoặc phụ thuộc bên ngoài. Bảng tạo hướng điều tra; log chi tiết và các tín hiệu khác giúp kiểm tra hướng đó.

### Thứ tự chiều chia nhóm mang ý nghĩa

Nếu nhóm trước theo route rồi theo version, ta đọc các version nổi bật bên trong từng route. Nếu nhóm trước theo version rồi theo route, ta đọc các route bên trong từng version.

Với giới hạn nhóm, hai cách này không nhất thiết chọn cùng tập dòng. Hãy ghi rõ thứ tự chiều khi bàn giao kết quả và hạn chế thêm nhiều chiều chỉ để “có đủ thông tin”.

## 8. Dùng nhiều truy vấn để tính tỷ lệ có nghĩa

Timeseries và Table hỗ trợ nhiều truy vấn trong Log Explorer. Khi áp dụng công thức giữa các truy vấn chia nhóm, các truy vấn phải dùng cùng trường chia nhóm. [Tài liệu Log Analytics](https://docs.datadoghq.com/logs/explorer/analytics/#multiple-queries)

Thiết kế hai truy vấn:

```text
A — số sự kiện 5xx:
env:lab service:shop-api @event.name:http_request_completed
@http.status_code:[500 TO 599]

B — mọi sự kiện hoàn tất:
env:lab service:shop-api @event.name:http_request_completed

Compute của cả A và B: Count
Group by của cả A và B: http.route
Formula: 100 * a / b
```

Trong khối trên, `A` và `B` là tên mô tả; công thức dùng chữ cái mà trình soạn thảo gán cho truy vấn thực tế.

Điều kiện để đọc kết quả như tỷ lệ request 5xx trong bài:

1. Một request có một sự kiện hoàn tất.
2. A là tập con của B.
3. Hai truy vấn có cùng phạm vi dữ liệu và khoảng thời gian.
4. Khi chia theo route, hai bên dùng cùng trường route.
5. Mẫu số thực sự tồn tại và lớn hơn 0.
6. Các nhóm cần xem không bị bỏ khỏi một bên bởi lựa chọn top N.

Với toàn bộ tập mẫu:

```text
100 × 4 / 12 ≈ 33,33%
```

Nếu mẫu số bằng 0 hoặc không có dữ liệu, tỷ lệ không xác định. Tự thay mẫu số bằng 1 hoặc thay mọi kết quả thiếu bằng 0 sẽ tạo một thông điệp khác với quan sát ban đầu.

### Không lấy trung bình đơn giản của mọi tỷ lệ nhóm

Trong tập mẫu, hai route có cùng 6 request nên trung bình hai tỷ lệ tình cờ bằng tỷ lệ chung. Không suy rộng điều này.

Ví dụ khác:

```text
Nhóm A: 1 lỗi / 1 request = 100%
Nhóm B: 9 lỗi / 99 request ≈ 9,09%

Trung bình hai phần trăm ≈ 54,55%
Tỷ lệ toàn bộ = (1 + 9) / (1 + 99) = 10%
```

Tỷ lệ toàn bộ phải dùng tổng tử số chia tổng mẫu số nếu đó là câu hỏi cần trả lời.

## 9. Những phép cộng dễ làm sai kết luận

### Không cộng unique count để tìm unique count toàn cửa sổ

Trong ba phút của dữ liệu mẫu:

| Khoảng | Session khác nhau | Số lượng |
|---|---|---:|
| 10:00 | c1, c2, c3 | 3 |
| 10:01 | c4, c5, c2, c6 | 4 |
| 10:02 | c7, c4, c8, c1 | 4 |

Cộng ba số được 11, nhưng cả cửa sổ chỉ có 8 session khác nhau: c1 đến c8. Session lặp lại giữa các phút đã bị đếm lại.

Tương tự, checkout có 5 session khác nhau và search có 5. Tổng 10 khác 8 vì c1 và c2 xuất hiện ở cả hai route.

Muốn biết số session duy nhất toàn cửa sổ, thực hiện phép đếm duy nhất trên chính cửa sổ đó, không cộng các unique count con.

### Không lấy trung bình của trung bình khi kích thước nhóm khác nhau

Giả sử một nhóm có 1 request với average 1000 ms và nhóm khác có 99 request với average 100 ms:

```text
Trung bình hai average = (1000 + 100) / 2 = 550 ms

Average toàn bộ =
(1 × 1000 + 99 × 100) / 100
= 109 ms
```

Cần số lượng mẫu để tính trung bình có trọng số. Nếu một số log không có duration hợp lệ, số log tổng cộng cũng chưa chắc bằng số mẫu tham gia tính average.

Percentile lại có tính chất khác: không lấy trung bình các p95 của từng phút để gọi là p95 của toàn cửa sổ. Muốn biết percentile chung cần phép tính trên tập giá trị phù hợp, không chỉ các percentile đã tóm tắt.

### Nhóm chồng lấn làm tổng nhóm khác tổng sự kiện

Nếu một log được gán hai nhóm sở hữu, chẳng hạn `team:checkout` và `team:payments`, cùng một sự kiện có thể đóng góp vào cả hai nhóm. Đây là quan hệ nhiều giá trị, không phải mặc nhiên có bản ghi bị gửi trùng.

Trước khi dùng phép cộng nhóm để đối chiếu tổng, xác nhận các nhóm tạo thành những phần không chồng lấn của cùng một tập dữ liệu.

## 10. Indexed logs là mẫu quan sát cần hiểu rõ

Exclusion filters có thể loại log khỏi index trong khi các log đó vẫn có thể đi qua Live Tail hoặc những đường xử lý khác đã được cấu hình. Việc tắt exclusion filter tác động đến log mới; nó không tự khôi phục các bản ghi đã bị loại trước đó. [Tài liệu Indexes](https://docs.datadoghq.com/logs/log_configuration/indexes/)

Ví dụ về sai lệch chọn mẫu:

```text
Ứng dụng thực tế:
900 request thành công
100 request lỗi

Được giữ trong index để phân tích:
90 log thành công
100 log lỗi
```

Tỷ lệ lỗi trong ứng dụng là:

```text
100 / 1000 = 10%
```

Tỷ lệ lỗi trong tập indexed logs đang nhìn là:

```text
100 / 190 ≈ 52,63%
```

Công thức trên biểu đồ vẫn tính đúng với dữ liệu nó nhận. Sai lầm nằm ở việc gọi kết quả ấy là tỷ lệ lỗi của toàn bộ request.

Trước khi dùng log analytics như chỉ số vận hành, tìm hiểu:

- Ứng dụng có ghi đủ loại sự kiện cần đếm không?
- Có retry hoặc gửi trùng không?
- Có loại bỏ log ở nguồn thu thập hoặc trên đường truyền không?
- Chính sách index có giữ các loại phản hồi với tỷ lệ khác nhau không?
- Khoảng thời gian còn nằm trong retention không?
- Phạm vi người dùng đang được phép đọc có đủ không?

Nếu chưa xác nhận độ bao phủ, đặt tên theo đúng quan sát, chẳng hạn “Tỷ lệ 5xx trong log hoàn tất được index”. Với chỉ số cần theo dõi dài hạn, thiết kế cách thu thập phù hợp cùng metrics và APM thay vì suy rộng từ một mẫu log chưa rõ độ đại diện.

## 11. Kiểm tra khoảng trống, trường thiếu và cardinality

### Khoảng trống không tự giải thích nguyên nhân

Không thấy điểm dữ liệu có thể đến từ không có sự kiện, thiếu trường đo, giới hạn phạm vi hoặc gián đoạn thu thập. Một ô trống trên đồ thị chưa đủ để khẳng định “không có lỗi”.

Cách điều tra có ích:

1. Giữ thời gian và phạm vi dịch vụ.
2. Bỏ điều kiện lỗi để xem sự kiện hoàn tất có còn xuất hiện không.
3. Xem một vài log và kiểm tra trường cần đo.
4. Đối chiếu tình trạng thu thập và một tín hiệu độc lập.
5. Chỉ biểu diễn số 0 khi đã có cơ sở cho cách diễn giải đó.

### Tìm trường chia nhóm còn thiếu

Trước khi tin bảng theo route, kiểm tra riêng:

```text
env:lab service:shop-api @event.name:http_request_completed
-@http.route:*
```

Đây là hướng tìm các sự kiện thiếu trường route. Nếu có nhiều log như vậy, bảng route không đại diện đầy đủ cho mọi request hoàn tất. Cần xử lý schema hoặc đặt phạm vi báo cáo rõ ràng.

Đừng tạo route giả như `/unknown` rồi coi đó là một endpoint thật. Nếu dùng nhóm thay thế để quan sát dữ liệu thiếu, ghi rõ ý nghĩa của nhóm.

### Chọn chiều ổn định để kết quả dễ đọc

Route mẫu `/orders/{order_id}` thường hữu ích hơn đường dẫn cụ thể chứa hàng triệu order ID. Request ID thích hợp để tìm một yêu cầu hoặc đếm duy nhất, nhưng thường không phù hợp để tạo một top list phục vụ ưu tiên vận hành.

Mỗi chiều bổ sung có thể tạo thêm nhiều tổ hợp. Bắt đầu từ service hoặc route, sau đó mới chia version, region hoặc host theo câu hỏi. Giới hạn số nhóm là một phần cấu hình phân tích cần được ghi lại, không phải chi tiết trang trí.

## 12. Quy trình thực hành từ biểu đồ đến bằng chứng

Thực hiện trong môi trường thử nghiệm có dữ liệu phù hợp:

1. **Xác nhận một vài sự kiện.** Đọc log gốc, kiểm tra tên sự kiện, route, mã HTTP, duration và timestamp.
2. **Cố định phạm vi.** Dùng cùng filter, index và khoảng thời gian tuyệt đối cho các lần so sánh.
3. **Tạo timeseries tổng số hoàn tất.** Ghi lại Count và interval; kiểm tra mức phát sinh dữ liệu.
4. **Tạo timeseries 5xx.** Giữ nguyên phạm vi, chỉ thêm điều kiện 5xx.
5. **Chia theo route.** Xác định route đóng góp vào đợt tăng.
6. **Tạo top list cho cửa sổ điều tra.** Xếp route theo Count của 5xx, ghi giới hạn nhóm.
7. **Tạo bảng so sánh.** Bổ sung số request và duration; tính tỷ lệ với tử số, mẫu số cùng phạm vi.
8. **Lọc nhóm nghi vấn.** Trong ví dụ là checkout v2 ở những phút có lỗi.
9. **Mở các log cụ thể.** Đọc message, loại lỗi, request ID và trace ID nếu có.
10. **Đối chiếu tín hiệu.** Kiểm tra trace, metrics hoặc sự kiện triển khai liên quan trước khi kết luận nguyên nhân.

Một ghi nhận điều tra tốt cho tập mẫu:

> Trong cửa sổ ba phút, có 4 sự kiện hoàn tất HTTP 5xx trên 12 sự kiện hoàn tất. Checkout chiếm 3 trong 4 lỗi; cả ba nằm ở v2 trong hai phút cuối. Cần xem log và trace của các request đó để kiểm tra giả thuyết về thay đổi ở v2.

Ghi nhận này phân biệt rõ điều đã quan sát với bước cần kiểm chứng.

## 13. Lưu góc nhìn để người khác tái tạo

Log Explorer có thể lưu hoặc xuất góc nhìn sang các hình thức như Saved View, widget và CSV, tùy loại tổng hợp. [Tài liệu Export Logs](https://docs.datadoghq.com/logs/explorer/export/)

Khi lưu phục vụ điều tra, kèm ít nhất:

```text
Mục đích: tìm route đóng góp vào 5xx sau thời điểm thay đổi
Phạm vi: env:lab, service:shop-api, sự kiện http_request_completed
Thời gian: 10:00–10:03 UTC, ngày minh họa 2026-11-20
Phép tính: Count; Avg(duration_ms); Max(duration_ms)
Tiêu chí lỗi: HTTP status từ 500 đến 599
Nhóm: http.route, sau đó version
Timeseries: interval 1 phút
Xếp hạng: theo số sự kiện 5xx giảm dần
Giới hạn nhóm: ghi đúng lựa chọn đang áp dụng
Giả định: một sự kiện hoàn tất cho mỗi request; các log cần đếm đều được index
```

Đặt tiêu đề theo đại lượng và phạm vi. Một biểu đồ được chụp hoặc xuất mà mất filter có thể gây hiểu nhầm nhiều hơn một danh sách số liệu ngắn nhưng có ngữ cảnh.

Khi dùng CSV để đối chiếu, xác nhận file chứa kết quả tổng hợp hay các bản ghi riêng lẻ. Không cộng một cột average hoặc unique count chỉ vì dữ liệu đã nằm trong bảng tính.

## 14. Bài tập và tự kiểm tra

### Bài tập A — ba hình, một phạm vi

Dùng tập mẫu để thiết kế:

- Timeseries số 5xx theo phút.
- Top list route theo số 5xx trong toàn cửa sổ.
- Bảng route có Count của mọi hoàn tất, Count của 5xx và average duration của mọi hoàn tất.

Đáp án tính tay:

```text
Timeseries 5xx: 1, 2, 1
Top list: /checkout = 3; /search = 1
Bảng:
  /checkout: 6 request; 3 lỗi; average 550 ms
  /search: 6 request; 1 lỗi; average khoảng 183,33 ms
```

### Bài tập B — đọc đúng giới hạn nhóm

Chỉ hiển thị route đứng đầu theo số 5xx. Tổng dòng đang thấy là 3.

Có thể kết luận toàn bộ hệ thống có 3 lỗi không?

Không. Dữ liệu mẫu còn 1 lỗi ở search. Giới hạn hiển thị đã loại nhóm đó khỏi góc nhìn hiện tại.

### Bài tập C — thay đổi tập đầu vào

Giữ filter 5xx rồi tính average duration theo route. Tại sao checkout cho 900 ms thay vì 550 ms?

Vì phép tính chỉ dùng ba sự kiện 5xx của checkout. Muốn biết average mọi request phải dùng truy vấn không lọc 5xx.

### Bài tập D — session duy nhất

Vì sao cộng unique session theo phút được 11 trong khi unique toàn cửa sổ là 8?

Vì c1, c2 và c4 xuất hiện ở nhiều phút. Phép đếm duy nhất phụ thuộc phạm vi thực hiện, không có tính cộng như Count của những tập không chồng lấn.

### Bài tập E — thiếu dữ liệu thành công

Nếu index giữ mọi log lỗi nhưng chỉ một phần log thành công, tỷ lệ 5xx tính từ hai Count có còn là tỷ lệ lỗi của toàn bộ request không?

Chưa có cơ sở. Cần biết chính sách giữ dữ liệu và cách xây dựng mẫu số; không thể sửa bằng cách đổi từ top list sang bảng.

### Câu hỏi tự giải thích

1. Trước khi gọi Count là số request, bạn cần xác nhận hợp đồng phát sinh log nào?
2. Cùng một query nhưng khác time range sẽ làm top list thay đổi ra sao?
3. Vì sao timeseries cần interval và đơn vị rõ ràng?
4. Tại sao số lỗi lớn nhất và tỷ lệ lỗi cao nhất có thể thuộc hai nhóm khác nhau?
5. Cần đồng bộ những gì giữa tử số và mẫu số trong công thức tỷ lệ?
6. Vì sao không cộng unique count hoặc lấy trung bình các p95 để tìm giá trị chung?
7. Khi bảng theo route thiếu một phần log, bạn sẽ tìm nguyên nhân ở đâu?
8. Từ một nhóm nổi bật trên biểu đồ, bước nào giúp chuyển sang bằng chứng lỗi cụ thể?

Bạn đã nắm được chủ đề khi có thể xây dựng ba góc nhìn từ cùng phạm vi, giải thích từng con số bằng tập log đầu vào và nhận biết khi nào dữ liệu chưa đủ để suy ra hành vi của toàn bộ ứng dụng.