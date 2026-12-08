# Giới hạn số kết quả và phạm vi dữ liệu mà kết quả đại diện

Khi tìm trace trong Jaeger, hai thiết lập quyết định phạm vi kết quả là **khoảng thời gian truy vấn** và **giới hạn số trace trả về**. Khoảng thời gian xác định những trace nào đủ điều kiện được tìm; bộ lọc service, operation, tag và duration tiếp tục thu hẹp tập dữ liệu; `limit` giới hạn số trace tối đa được trả về cho truy vấn. Ba yếu tố này ảnh hưởng trực tiếp đến cách diễn giải kết quả.

Một trang Search hiển thị 100 trace không có nghĩa hệ thống chỉ phát sinh 100 request, cũng không có nghĩa 100 trace đó là mẫu ngẫu nhiên đại diện cho mọi request. Đó là những trace đã được thu thập, lưu trữ, lập chỉ mục và khớp điều kiện truy vấn trong phạm vi thời gian, tối đa theo giới hạn kết quả. Sampling ở SDK hoặc Collector, retention, lỗi export, giới hạn backend và sai lệch đồng hồ có thể khiến nhiều trace khác không xuất hiện.

## 1. Phân biệt result limit, time range và sampling

Ba cơ chế thường bị nhầm lẫn:

| Cơ chế | Tác động | Không có nghĩa là |
|---|---|---|
| Time range / Lookback | Chọn khoảng thời gian mà trace được xét trong truy vấn | Không đảm bảo mọi trace phát sinh trong khoảng đó đều đã được lưu |
| Result limit (`limit`) | Giới hạn số trace tối đa trả về cho một truy vấn | Không phải tỷ lệ lấy mẫu và không thay đổi sampling của ứng dụng |
| Sampling | Quyết định trace nào được ghi nhận hoặc giữ lại trước khi tìm kiếm | Không phải giới hạn số hàng hiển thị trong Search |
| Retention | Xác định dữ liệu còn được backend giữ và có thể truy vấn trong bao lâu | Không phải time range mà người dùng chọn trong UI |

Ví dụ: hệ thống nhận 50.000 request trong 30 phút, SDK lấy mẫu một phần trace, backend giữ dữ liệu trong thời hạn cấu hình và truy vấn Search đặt `limit=100`. Kết quả tối đa 100 trace chỉ đại diện cho phần dữ liệu đã được lưu và khớp filter; nó không đại diện trực tiếp cho toàn bộ 50.000 request.

## 2. `limit` giới hạn số trace, không giới hạn số span

Jaeger Search trả về các **trace** phù hợp với điều kiện truy vấn. Một trace có thể chứa một span hoặc nhiều span từ nhiều service. Do đó:

- `limit=100` có nghĩa là tối đa 100 trace trong kết quả truy vấn, không phải 100 span.
- Một trace trong danh sách có thể chứa hàng chục hoặc hàng nghìn span tùy hệ thống.
- Mở một trace cho phép xem các span của trace đó mà backend cung cấp, không chỉ span đã làm điều kiện lọc khớp.
- Tăng limit có thể làm tăng số trace Query phải đọc, truyền và hiển thị; chi phí phụ thuộc backend, độ lớn trace và bộ lọc.

Không nên đặt limit rất lớn chỉ để tránh chạy nhiều truy vấn. Nếu trace có nhiều span hoặc thuộc tính lớn, trả về nhiều trace cùng lúc có thể làm tăng thời gian phản hồi, tải storage, bộ nhớ Query và dung lượng dữ liệu truyền đến trình duyệt.

## 3. Chọn khoảng thời gian có ý nghĩa

Lookback trong Jaeger UI thường cho phép chọn một khoảng tương đối, chẳng hạn 15 phút, một giờ hoặc 24 giờ gần nhất. Khi cần tái hiện một sự cố ở thời điểm xác định, hãy chọn khoảng thời gian bao quanh lúc xảy ra sự kiện. Với Jaeger Query API, có thể dùng `lookback` hoặc khoảng `start`/`end` theo timestamp mà API yêu cầu.

Ví dụ:

```text
Sự cố được báo lúc:       14:32
Khoảng tìm ban đầu:       14:20 - 14:45
Mục đích:                 bao gồm trước, trong và sau sự cố
```

Không nên chọn một khoảng quá hẹp nếu đồng hồ giữa các service, Collector và backend có thể lệch. Trace có thể bắt đầu trước thời điểm người dùng nhận thấy lỗi, hoặc đến Jaeger trễ do batch, retry và mạng. Hãy đồng bộ đồng hồ hệ thống và mở rộng khoảng tìm một cách có kiểm soát khi chưa thấy kết quả.

Khi dùng `start` và `end` qua API, Jaeger Query API biểu diễn timestamp theo microsecond Unix epoch. Cần chuyển đổi đơn vị chính xác; dùng millisecond thay vì microsecond sẽ tạo ra khoảng thời gian sai lệch rất lớn. Nếu dùng `lookback`, giá trị thường là duration như `30m` hoặc `1h`.

## 4. Bộ lọc quyết định tập trace đủ điều kiện

Ngoài thời gian và limit, Search có thể kết hợp các điều kiện:

| Bộ lọc | Cách thu hẹp kết quả | Lưu ý khi diễn giải |
|---|---|---|
| Service | Chọn trace có span từ service cụ thể | Service name phải được instrumentation gửi ổn định |
| Operation | Chọn loại thao tác trong service | Tên operation có thể thay đổi theo framework hoặc semantic conventions |
| Tags | Lọc theo attributes được backend hỗ trợ truy vấn | Tag nhìn thấy trong span chưa chắc đã được lập chỉ mục hoặc hỗ trợ Search |
| Min Duration / Max Duration | Chọn trace có thời lượng trong khoảng chỉ định | Đây là duration của trace theo cách backend truy vấn, không phải mặc nhiên duration của từng span con |
| Trace ID | Mở trực tiếp một trace đã biết ID | Hữu ích khi có trace ID từ log hoặc báo cáo sự cố |

Ví dụ, để tìm các trace tạo đơn hàng chậm có mã phản hồi lỗi, có thể chọn service `checkout`, operation `POST /orders`, đặt Min Duration và lọc tag mã phản hồi nếu backend hỗ trợ khóa đó. Trước khi kết luận không có lỗi, hãy mở span thực tế để xác nhận tên attribute và kiểu dữ liệu. Instrumentation khác phiên bản có thể dùng tên semantic convention khác nhau.

Một trace được tìm thấy bởi span phù hợp với filter vẫn có thể hiển thị toàn bộ hành trình, gồm span của các service khác. Điều này giúp phân tích quan hệ dịch vụ, nhưng cần nhớ filter đang chọn trace có chứa dữ liệu khớp, không nhất thiết mọi span trong trace đều có cùng service, operation hoặc tag.

## 5. Cách hiểu một tập kết quả bị giới hạn

Giả sử Search có 2.400 trace khớp điều kiện trong khoảng thời gian, nhưng truy vấn đặt `limit=100`. Giao diện chỉ nhận tối đa 100 trace. Không thể suy ra tỷ lệ lỗi hoặc phân bố duration của toàn bộ 2.400 trace chỉ bằng cách đếm 100 kết quả này, trừ khi biết rõ cách backend chọn kết quả và có phương pháp thống kê phù hợp.

Đặc biệt, không nên xem 100 kết quả đầu tiên là mẫu thống kê ngẫu nhiên. Backend có thể ưu tiên hoặc trả kết quả theo thứ tự thời gian, theo cách lập chỉ mục hay theo hành vi truy vấn riêng. Việc limit cắt bớt tập kết quả có thể làm thiên lệch quan sát về phía những trace gần thời điểm hiện tại hoặc những trace mà backend tìm thấy trước.

Khi cần thống kê đại diện, hãy ưu tiên metric đã được tổng hợp cho toàn bộ lưu lượng được instrument, ví dụ request rate, error rate và latency histogram. Trace phù hợp để điều tra từng hành trình; Search result list không tự trở thành tập dữ liệu thống kê đầy đủ.

## 6. Sampling làm thay đổi tập dữ liệu trước khi Search

Sampling xảy ra trước khi Search trả kết quả. Với head sampling, SDK quyết định có ghi trace ngay khi trace bắt đầu. Trace không được lấy mẫu thường không được gửi đến Jaeger. Với tail sampling, Collector nhận span rồi quyết định giữ hoặc loại trace theo chính sách. Adaptive sampling có thể điều chỉnh xác suất theo service và operation.

Vì vậy, tập trace có thể tìm được phụ thuộc vào:

- Sampling rate hoặc xác suất được áp dụng ở SDK.
- Chiến lược remote/adaptive sampling mà SDK đã nhận tại thời điểm tạo trace.
- Tail sampling policy và khả năng định tuyến các span cùng trace đến cùng Collector.
- Filter hoặc processor loại span trước khi exporter ghi storage.
- Lỗi mạng, exporter, queue hoặc backend khiến dữ liệu không được lưu.

Nếu một service lấy mẫu 10%, Search chỉ thấy phần trace được chọn và ghi thành công, không phải toàn bộ request của service. Nếu xác suất khác nhau theo service/operation, hai tập kết quả không thể so sánh trực tiếp bằng cách đếm trace thô mà không tính đến chính sách sampling.

Ngay cả khi trace được lấy mẫu, trace có thể không đầy đủ nếu một service downstream không instrument, mất trace context, exporter lỗi hoặc một số span bị filter. Có trace ID trong Search không bảo đảm mọi span của hành trình đều tồn tại.

## 7. Retention và giới hạn backend cũng quyết định dữ liệu có thể tìm

Time range trong UI chỉ chọn phạm vi truy vấn. Backend chỉ có thể trả dữ liệu còn được giữ và có thể truy vấn. Nếu retention là bảy ngày, truy vấn Lookback 30 ngày không thể khôi phục trace đã bị xóa sau bảy ngày.

Ngoài retention, backend có thể áp dụng giới hạn về:

- Số trace tối đa được trả về cho một truy vấn.
- Thời gian thực thi truy vấn hoặc kích thước phản hồi.
- Khả năng tìm kiếm tag/attribute và các trường được lập chỉ mục.
- Phân trang hoặc cơ chế sắp xếp được hỗ trợ.
- Tài nguyên storage, shard, index, tenant và quyền truy cập.

Giới hạn có thể đến từ Jaeger Query, storage plugin hoặc chính backend. Không nên giả định tăng `limit` ở client sẽ vượt qua giới hạn cấu hình phía server. Nếu truy vấn trả ít kết quả hơn mong đợi, kiểm tra log Query và backend, cấu hình giới hạn cùng trạng thái index thay vì chỉ tăng limit.

## 8. Dùng Query API để đặt result limit rõ ràng

Jaeger Query cung cấp endpoint tìm trace, thường là `GET /api/traces`. Ví dụ dưới đây tìm tối đa 100 trace của service `checkout` trong 30 phút gần nhất:

```bash
curl -G 'http://localhost:16686/api/traces' \
  --data-urlencode 'service=checkout' \
  --data-urlencode 'operation=POST /orders' \
  --data-urlencode 'lookback=30m' \
  --data-urlencode 'limit=100' \
  --data-urlencode 'minDuration=100ms'
```

Các tham số trong ví dụ:

- `service` và `operation` xác định service cùng thao tác cần tìm.
- `lookback=30m` giới hạn dữ liệu theo khoảng 30 phút gần nhất.
- `limit=100` yêu cầu tối đa 100 trace.
- `minDuration=100ms` chỉ lấy trace có duration từ ngưỡng này trở lên.

Tên tham số, định dạng duration và giới hạn server cần được đối chiếu với phiên bản Jaeger Query đang chạy. Nếu cần khoảng thời gian tuyệt đối, có thể dùng `start` và `end` theo Unix epoch microseconds thay cho lookback. Không nên trộn nhiều cách xác định time range nếu API phiên bản đó không yêu cầu.

Khi truy vấn tag, API thường nhận một đối tượng JSON khóa–giá trị được URL encode. Ví dụ:

```bash
curl -G 'http://localhost:16686/api/traces' \
  --data-urlencode 'service=checkout' \
  --data-urlencode 'tags={"http.response.status_code":"500"}' \
  --data-urlencode 'lookback=1h' \
  --data-urlencode 'limit=50'
```

Ví dụ dùng giá trị chuỗi `"500"`; hãy kiểm tra kiểu attribute thực tế trong span và cách storage backend so khớp tag. API thành công chỉ cho biết Query trả kết quả theo điều kiện; nó không cho biết có bao nhiêu trace đã bị sampling hoặc hết retention trước đó.

## 9. Khi cần nhiều kết quả hơn limit

Nếu một truy vấn trả đủ số trace bằng limit, có thể tập kết quả đã bị cắt. Trước tiên, tăng limit trong phạm vi server cho phép và đánh giá tải Query/storage. Nếu vẫn cần điều tra tập lớn hơn, chia khoảng thời gian thành các cửa sổ nhỏ, áp dụng cùng bộ lọc và hợp nhất kết quả theo trace ID.

Ví dụ, thay vì truy vấn một giờ với limit 1000, có thể truy vấn thành sáu cửa sổ mười phút với limit thấp hơn cho từng cửa sổ. Khi chia cửa sổ:

1. Ghi lại ranh giới thời gian chính xác và múi giờ dùng khi chuyển đổi.
2. Giữ một khoảng chồng lấn nhỏ ở ranh giới nếu có nguy cơ lệch đồng hồ hoặc quy tắc biên thời gian không rõ.
3. Loại bản ghi trùng bằng trace ID khi hợp nhất.
4. Ghi lại limit, filter và khoảng thời gian của từng truy vấn để có thể tái hiện.
5. Kiểm tra từng cửa sổ có chạm giới hạn kết quả hay không; nếu có, tiếp tục chia nhỏ.

Không phải mọi Jaeger Query/storage backend đều cung cấp phân trang ổn định theo offset/cursor cho mọi API. Vì vậy, không tự giả định có thể tăng page number để lấy phần tiếp theo mà không trùng hoặc bỏ sót. Chia time window là phương án dễ kiểm soát hơn khi API không cung cấp cơ chế phân trang phù hợp.

## 10. Tránh kết luận sai từ số lượng kết quả

Một số cách diễn giải dễ gây nhầm lẫn:

| Quan sát | Kết luận không nên đưa ra | Cách diễn giải phù hợp |
|---|---|---|
| Search trả đúng 100 trace khi limit là 100 | Chỉ có 100 trace xảy ra | Truy vấn có thể đã chạm giới hạn và còn trace khớp ở backend |
| Search trả 12 trace khi limit là 100 | Chỉ có 12 request trong khoảng thời gian | Chỉ có 12 trace được lưu và khớp điều kiện mà Query trả về |
| Không tìm thấy trace lỗi | Không có request lỗi | Có thể sampling, filter, retention hoặc tag filter khiến trace không xuất hiện |
| Hai service có số trace tìm được khác nhau | Service có ít trace hơn chắc chắn ít request hơn | Cần so sánh sampling, lưu lượng, filter, retention và operation naming |
| Trace có mặt nhưng thiếu span downstream | Service downstream không được gọi | Có thể mất context, instrumentation, export hoặc span bị loại |
| Tăng limit làm kết quả tăng | Hệ thống đã thu thập thêm trace | Query chỉ trả thêm dữ liệu đã tồn tại trong backend |

Khi cần đo tỷ lệ lỗi hoặc phân vị độ trễ của toàn bộ lưu lượng, hãy dùng metric được tổng hợp từ nguồn phù hợp. Trace Search cung cấp ví dụ chi tiết để điều tra nguyên nhân, không phải lúc nào cũng là nguồn dữ liệu thống kê đầy đủ.

## 11. Quy trình tìm kiếm có kiểm soát

Khi điều tra một sự cố, thực hiện theo trình tự:

1. Xác định thời điểm và service liên quan; đồng bộ timezone và kiểm tra clock skew.
2. Chọn Lookback hoặc `start`/`end` đủ rộng để bao phủ sự cố.
3. Đặt result limit ban đầu vừa phải để tránh truy vấn quá nặng.
4. Chọn service và operation đã xác minh từ dữ liệu thực tế.
5. Thêm tag hoặc duration sau khi đã có kết quả cơ bản.
6. Nếu kết quả chạm limit, tăng giới hạn trong mức cho phép hoặc chia time window.
7. Mở trace đại diện cho từng tình huống để kiểm tra span, status, attributes và quan hệ service.
8. Đối chiếu với metric, log, sampling policy và retention trước khi kết luận về toàn bộ hệ thống.
9. Ghi lại truy vấn, limit, khoảng thời gian và trace ID dùng làm bằng chứng.

Ví dụ: khi P95 của `checkout` tăng lúc 14:30, chọn khoảng 14:15–14:45, service `checkout`, operation `POST /orders` và ngưỡng duration phù hợp. Nếu limit 100 được lấp đầy, chia khoảng 30 phút thành các cửa sổ nhỏ hơn. Mở trace chậm ở từng cửa sổ và kiểm tra span con gọi `payment` hoặc database. Dùng metric latency toàn bộ lưu lượng để xác nhận mức độ phổ biến của hiện tượng.

## 12. Bài thực hành: xác định phạm vi mà Search result đại diện

Thực hiện trong môi trường thử nghiệm có trace đã lưu:

1. Gửi một lượng request có kiểm soát đến service `checkout`, ghi lại tổng request và thời điểm.
2. Xác nhận sampling policy đang áp dụng cho service và operation.
3. Chọn khoảng thời gian bao phủ các request và tìm kiếm với `limit=10`.
4. Ghi số trace trả về; nếu kết quả đủ 10, ghi nhận truy vấn có thể đã chạm limit.
5. Tăng limit lên 50 hoặc giá trị được server cho phép, chạy lại cùng filter và time range.
6. So sánh số trace trả về, không coi chênh lệch đó là số request mới phát sinh.
7. Chia time range thành các cửa sổ nhỏ, chạy lại truy vấn và hợp nhất theo trace ID.
8. So sánh trace tìm được với request count/error rate từ metric để thấy khác biệt giữa trace được lưu và tổng lưu lượng.
9. Nếu có dữ liệu cũ, thử truy vấn ngoài retention và ghi nhận giới hạn của backend.

Kết quả đạt yêu cầu khi giải thích được limit giới hạn số trace trả về, time range xác định phạm vi truy vấn, sampling quyết định dữ liệu nào được gửi/giữ và retention quyết định dữ liệu còn có thể truy vấn. Người học cần chỉ ra vì sao Search result không mặc nhiên là mẫu ngẫu nhiên đại diện cho toàn bộ request.

## 13. Checklist trước khi báo cáo kết quả tìm kiếm

- [ ] Đã ghi lại time range và timezone của truy vấn.
- [ ] Đã xác minh service, operation và tag theo dữ liệu thực tế.
- [ ] Đã ghi result limit và xác định kết quả có chạm limit không.
- [ ] Đã phân biệt số trace với số span và số request của ứng dụng.
- [ ] Đã kiểm tra sampling policy theo service/operation.
- [ ] Đã kiểm tra retention và khả năng truy vấn của backend.
- [ ] Đã xem xét clock skew, batch/export delay và khoảng thời gian tìm kiếm.
- [ ] Đã chia time window khi cần thu thập nhiều kết quả hơn limit.
- [ ] Đã khử trùng theo trace ID khi hợp nhất các cửa sổ có overlap.
- [ ] Đã dùng metric/log bổ sung nếu cần kết luận về toàn bộ lưu lượng.
- [ ] Đã lưu lại truy vấn và trace ID để tái hiện kết quả.

Giới hạn kết quả và phạm vi thời gian giúp Jaeger Search hoạt động hiệu quả, nhưng cũng xác định ranh giới của bằng chứng mà người vận hành nhìn thấy. Hãy diễn giải kết quả như tập trace đã được thu thập, lưu trữ và khớp điều kiện trong một truy vấn có giới hạn. Khi cần kết luận về toàn bộ lưu lượng, phải tính đến sampling, retention và giới hạn backend, đồng thời đối chiếu trace với metric và log.

## Tài liệu tham khảo

- [Jaeger v2 - APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/)
- [Jaeger v2 - Query Service](https://www.jaegertracing.io/docs/2.23/deployment/)
- [Jaeger v2 - Sampling](https://www.jaegertracing.io/docs/2.23/architecture/sampling/)
- [Jaeger v2 - Storage](https://www.jaegertracing.io/docs/2.23/deployment/#storage-backends)
