# Percentile của distribution và giới hạn của trung bình percentile

Một dịch vụ có hai nhóm instance. Nhóm thứ nhất nhận rất nhiều request nhanh, nhóm thứ hai nhận ít request chậm. Mỗi nhóm đều có P95 riêng. Nếu lấy trung bình hai P95 rồi gọi đó là P95 toàn dịch vụ, bạn đã thay đổi câu hỏi và có thể đưa ra kết luận sai.

Percentile là một đặc trưng của **tập quan sát**. Muốn tính phân vị của tập hợp qua nhiều nguồn hoặc nhiều khoảng, cần dữ liệu hỗ trợ việc hợp nhất phân bố. Distribution trong Datadog phục vụ loại tổng hợp này theo những khả năng được cấu hình, thay vì chỉ giữ một số P95 cục bộ.

Bài học giải thích cách đọc truy vấn percentile, xác định phạm vi tập quan sát và tránh trung bình các phân vị. Các số liệu là ví dụ; quy ước phân vị và cách xấp xỉ thực tế cần được hiểu theo công cụ cùng dữ liệu đang dùng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích P50, P95 và P99 bằng một tập quan sát cụ thể.
- Phân biệt phân vị của distribution với gauge chứa phân vị tính sẵn.
- Viết truy vấn percentile theo service, môi trường và nhóm cần kiểm tra.
- Chứng minh vì sao trung bình, kể cả trung bình có trọng số, của P95 không phải P95 toàn tập.
- Phân biệt percentile theo bucket với percentile của cả cửa sổ.
- Nhận diện tác động của ít mẫu, sampling, missing và thay đổi tập công việc.
- Chọn bằng chứng bổ sung để điều tra request chậm.

Bạn nên hiểu distribution nhận các quan sát và có cơ chế tổng hợp riêng. Không cần thay một metric production để làm bài tập.

## 2. Percentile mô tả vị trí trong tập giá trị

Giả sử sắp xếp thời lượng request từ nhỏ tới lớn. P95 mô tả một vị trí ở gần mức mà khoảng 95% quan sát nằm bằng hoặc thấp hơn, tùy quy ước và cách xấp xỉ.

```text
P50: thường được gọi là median.
P95: góc nhìn về phần đuôi chậm hơn so với phần lớn request.
P99: tập trung sâu hơn vào phần đuôi.
```

P95 bằng 200 ms không có nghĩa mọi request mất 200 ms. Nó cũng không cho biết chính xác số request lớn hơn mọi ngưỡng tùy ý hoặc request nào đã chậm.

### Quy ước tính cần được giữ rõ

Với tập nhỏ, các phương pháp chọn hạng hoặc nội suy có thể cho con số khác nhau. Trong ví dụ tính tay, có thể dùng quy ước nearest rank để dễ giải thích. Hệ thống thực tế có thể sử dụng cấu trúc xấp xỉ phù hợp cho quy mô dữ liệu.

Khi ngưỡng vận hành nằm sát giá trị phân vị, cần hiểu đặc tính tính toán và dữ liệu. Không diễn giải nhiều chữ số thập phân trên màn hình như đảm bảo chính xác tuyệt đối.

### Phân vị không phải mức tin cậy

P99 không có nghĩa “99% chắc chắn kết luận này đúng”. Nó nói về vị trí trong phân bố các quan sát đã được dùng, không phải độ chắc chắn của một giả thuyết nguyên nhân.

## 3. Distribution giữ khả năng tổng hợp khác một gauge P95

So sánh hai mô hình:

```text
Mô hình A:
Mỗi nguồn tự tính P95 rồi chỉ gửi một con số.

Mô hình B:
Các nguồn gửi quan sát qua cơ chế distribution,
để nền tảng tổng hợp phân bố theo phạm vi được hỗ trợ.
```

Ở A, dữ liệu đã mất nhiều thông tin về số lượng và hình dạng. Một số P95 không đủ để tái tạo mọi quan sát.

Ở B, cơ chế phân bố giữ thông tin cần thiết cho các phép tổng hợp hỗ trợ, thường dưới dạng cấu trúc tổng hợp thay vì một event có ID cho từng quan sát. Không nên suy ra rằng mọi raw request đã được lưu để tìm lại.

### Tên metric không xác định kiểu

Một metric tên `checkout.latency.p95` có thể chỉ là gauge chứa phân vị tính sẵn. Nó không tự trở thành distribution.

Muốn dùng các phép percentile của distribution, kiểm tra kiểu nguồn, đường gửi, metadata và khả năng phân vị đã được cấu hình cho metric. Đổi tên hoặc metadata không khôi phục những quan sát cũ đã không được giữ.

## 4. Truy vấn percentile trong Datadog

Giả sử `lab.checkout.duration_ms` là distribution đúng ngữ nghĩa, với các khả năng percentile cần dùng đã được cấu hình.

Ví dụ:

```text
p50:lab.checkout.duration_ms{env:lab,service:checkout-api}
p95:lab.checkout.duration_ms{env:lab,service:checkout-api}
p99:lab.checkout.duration_ms{env:lab,service:checkout-api}
```

Những truy vấn này cần được đọc theo:

- Metric distribution nào đang dùng.
- Tag nào giới hạn tập quan sát.
- Khoảng thời gian và rollup hiện tại.
- Các nhóm được giữ lại hoặc được hợp nhất.
- Đơn vị và phạm vi thao tác được đo.

Không dùng cú pháp percentile như một cách sửa nguồn gauge. Nguồn phải cung cấp dữ liệu phù hợp cho phép tổng hợp.

### Phân nhóm để tìm phạm vi

Ví dụ xem theo vùng:

```text
p95:lab.checkout.duration_ms{env:lab,service:checkout-api} by {region}
```

Mỗi nhóm trả lời câu hỏi về phân bố của nhóm đó trong phạm vi truy vấn. Bỏ `by {region}` có thể cho một góc tổng hợp theo cơ chế distribution, nhưng không có nghĩa lấy trung bình các giá trị P95 trên màn hình.

Chọn chiều phân nhóm ổn định và có ý nghĩa vận hành. Không group theo request ID để tìm từng request từ một metric tổng hợp.

## 5. Ví dụ vì sao trung bình P95 sai câu hỏi

Giả sử trong cùng cửa sổ có 1.000 request và toàn bộ quan sát đầy đủ:

| Nhóm | Số request | Thời lượng mỗi request | P95 cục bộ trong ví dụ |
| --- | --- | --- | --- |
| A | 980 | 10 ms | 10 ms |
| B | 20 | 1.000 ms | 1.000 ms |

Trung bình không trọng số:

```text
(10 + 1.000) / 2 = 505 ms
```

Nhưng khi gộp toàn bộ quan sát, 980 giá trị đầu là 10 ms. Với quy ước nearest rank, vị trí P95 là 950 trong tập 1.000 nên P95 toàn tập bằng 10 ms.

505 ms không phải P95 của toàn bộ request.

### Trung bình có trọng số vẫn không sửa được phép phân vị

Nếu dùng số request làm trọng số:

```text
(980 × 10 + 20 × 1.000) / 1.000 = 29,8 ms
```

29,8 ms cũng không phải P95 toàn tập. Trong bộ số đặc biệt này, đó là trung bình thời lượng vì mỗi nhóm chỉ có một mức thời lượng.

Trọng số giúp hợp nhất trung bình khi có thông tin đúng, nhưng phân vị là phép tính khác. Không dùng công thức của mean cho quantile.

### Thông tin đã mất không thể tạo lại từ một số

Nhiều phân bố khác nhau có thể cùng P95 cục bộ. Chỉ biết P95 cùng số lượng của mỗi nhóm vẫn không mô tả đủ hình dạng để tính mọi phân vị của tập hợp.

Muốn hợp nhất, cần dữ liệu hoặc cấu trúc tổng hợp có khả năng phù hợp.

## 6. P95 tốt vẫn có thể bỏ sót một nhóm bị ảnh hưởng

Trong ví dụ trên, P95 toàn tập là 10 ms nhưng 20 request mất 1.000 ms. Với quy ước đã nêu, P99 rơi vào phần chậm.

Điều này không làm P95 sai. P95 đang trả lời một câu hỏi khác với “có bất kỳ người dùng nào bị chậm không?” hoặc “nhóm B có trải nghiệm tốt không?”.

Các góc nhìn bổ sung có thể gồm:

- P50, P95 và P99 khi dữ liệu hỗ trợ.
- Số quan sát cùng lưu lượng.
- Phân bố theo route, vùng hoặc phiên bản quan trọng.
- Tỷ lệ đạt một ngưỡng thời gian nếu cơ chế dữ liệu hỗ trợ.
- Traces mẫu và logs để điều tra chi tiết.

Không chọn một phân vị càng cao càng tốt theo thói quen. Chọn theo trải nghiệm cần bảo vệ, lượng mẫu và hành động vận hành.

### Tỷ lệ vi phạm ngưỡng không được xác định đầy đủ chỉ từ P95

Trong tập ví dụ, bạn có thể tính chính xác 2% request lớn hơn 300 ms vì biết toàn bộ bộ số. Chỉ nhìn P95 không cho mọi thông tin đó.

Nếu yêu cầu là tỷ lệ request đạt ngưỡng, thiết kế dữ liệu và phép truy vấn phù hợp cho tỷ lệ đó. Không thay bằng một P95 riêng lẻ rồi suy ra mọi số đếm vi phạm.

## 7. Phân vị theo bucket khác phân vị cả cửa sổ

Một timeseries thường có nhiều điểm theo các bucket thời gian. Mỗi điểm P95 có thể là phân vị của phân bố trong bucket tương ứng theo cơ chế truy vấn.

Ví dụ:

```text
10:00–10:01: P95 của bucket thứ nhất.
10:01–10:02: P95 của bucket thứ hai.
10:02–10:03: P95 của bucket thứ ba.
```

Nếu lấy avg của ba con số đó, kết quả là trung bình những P95 theo bucket. Nó không tự là P95 của mọi request trong ba phút.

### Muốn một giá trị cho cả khoảng

Xác nhận công cụ hoặc widget đang thực hiện:

```text
Percentile trên phân bố hợp nhất của khoảng cần xem?

Hay một phép tổng hợp trên các điểm percentile đã tính?
```

Hai thao tác không tương đương. Khi dùng widget một giá trị hoặc công thức bổ sung, kiểm tra ngữ nghĩa time aggregation thay vì chỉ nhìn nhãn P95 trong query.

Distribution có cách tổng hợp riêng. Không áp mọi tham số rollup avg của gauge vào distribution rồi kỳ vọng giữ nguyên ý nghĩa phân vị.

### Bucket cuối và dữ liệu muộn

Bucket đang mở có thể mới chứa một phần request. Những request dài chưa hoàn tất hoặc mẫu đến trễ có thể làm kết quả thay đổi sau đó.

So sánh những khoảng có độ bao phủ tương đương và ghi timestamp rõ ràng. Không mặc định một giá trị tại thời điểm mới nhất đã đại diện trọn vẹn cả bucket.

## 8. Tập quan sát phải được định nghĩa trước khi so sánh

Một metric latency có thể bao gồm:

- Request HTTP phía server.
- Lời gọi HTTP phía client.
- Từng span nội bộ.
- Tác vụ hoàn tất thành công.
- Cả thành công, lỗi và timeout theo thiết kế.

Nếu một request sinh nhiều span và tất cả span được gửi vào cùng distribution, phân vị của metric đó mô tả tập thao tác đã ghi, không phải tự động là phân vị request đầu vào.

Giữ rõ đơn vị quan sát:

```text
Một giá trị = một lần xử lý nào?
Bắt đầu và kết thúc ở đâu?
Có bao gồm chờ queue không?
Có ghi ở đường lỗi hoặc hủy không?
```

### Request chưa kết thúc có thể chưa có duration

Nếu chỉ ghi khi hoàn tất, một request rất chậm đang chạy chưa đóng góp giá trị duration. Trong khoảng đó, những request nhanh đã hoàn tất có thể chiếm phần lớn dữ liệu hiện có.

Kết hợp in-flight, queue, timeout và tình trạng dịch vụ để hiểu tác động đang diễn ra. Không dùng một percentile tạm thời tốt làm bằng chứng duy nhất rằng không có request bị kẹt.

## 9. Ít mẫu và sampling ảnh hưởng cách diễn giải

### Ít mẫu

Với 10 quan sát, một phân vị rất cao có thể gần giá trị lớn nhất theo quy ước tính. Một thay đổi nhỏ trong tập quan sát có thể làm kết quả nhảy mạnh.

Không có một số mẫu tối thiểu chung cho mọi mục tiêu. Cần xem số lượng, mức biến thiên và mức độ quan trọng của quyết định. Khi so hai nhóm, nhóm có ít request cần được đọc khác với nhóm có tải lớn.

### Sampling và dữ liệu được chọn lọc

Nếu nguồn chỉ ghi một phần request, phân bố quan sát phản ánh phần được ghi theo cơ chế đó. Nếu chỉ lấy request chậm hoặc chỉ đường thành công, tập dữ liệu có thể không đại diện cho toàn dịch vụ.

Không mặc định distribution tự sửa mọi sai lệch do chọn mẫu. Cũng không dùng các cờ sampling tùy ý nếu client và metric type không hỗ trợ cách diễn giải mong muốn.

Với metrics được sinh từ một pipeline khác, xác định chúng dựa trên tập dữ liệu nào. Dữ liệu được tạo trước chọn lọc và dữ liệu chỉ dựa trên những sự kiện còn được giữ có thể có phạm vi khác nhau.

### Missing nguồn

Nếu một nhóm instance chậm ngừng gửi, P95 tổng hợp có thể giảm vì tập quan sát đã đổi. Kiểm tra độ bao phủ, freshness và số nguồn, không chỉ giá trị percentile.

## 10. So sánh version và route đúng phạm vi

Giả sử version mới có P95 cao hơn. Cần giữ hoặc kiểm tra:

```text
Organization / site:
Environment:
Service:
Metric và đơn vị:
Route hoặc loại công việc:
Khoảng thời gian:
Số quan sát và lưu lượng:
Chính sách ghi nhận:
Điều kiện rollout:
```

Nếu canary nhận riêng request nặng, chênh lệch P95 có thể phản ánh thành phần tải. Nếu version cũ và mới dùng ranh giới đo khác nhau, con số cũng không tương đương.

Có thể phân nhóm theo version hoặc route để thu hẹp, nhưng cần kiểm tra số mẫu và các chiều còn lại. Không nhân danh “toàn dịch vụ” để che một route quan trọng có ít lưu lượng.

### Tên và đơn vị phải đồng nhất

Nếu một nguồn gửi mili giây còn nguồn khác gửi giây vào cùng distribution, phân bố bị trộn hai thang đo. Đổi đơn vị hiển thị không biết giá trị nào cần chuyển riêng.

Sửa nguồn, dùng hợp đồng metric nhất quán và ghi rõ khoảng dữ liệu có thể không đáng tin cậy.

## 11. Một cấu hình nguồn đơn giản để hiểu dữ liệu

Ví dụ một quan sát gửi qua DogStatsD distribution:

```text
lab.checkout.duration_ms:120|d|#env:lab,service:checkout-api,route:create_order,result:success
```

Trong ví dụ:

- 120 là thời lượng một quan sát theo đơn vị ms.
- Route là giá trị chuẩn hóa, không chứa mã đơn hàng.
- `result` là tập kết quả hữu hạn.
- Không có request ID trong tag.

Nhiều nguồn có thể phát cùng hợp đồng metric với tag nguồn phù hợp. Cơ chế distribution hỗ trợ tổng hợp theo phạm vi truy vấn được cấu hình; không cần gửi P95 cục bộ thay cho các quan sát đó.

Với triển khai thật, kiểm tra client, batching, đường gửi, khả năng percentile và mức sử dụng. Payload không có ACK riêng cho từng quan sát nếu đi qua UDP, nên cần đánh giá độ bao phủ theo pipeline.

## 12. Từ percentile tới điều tra nguyên nhân

Một P95 tăng chỉ ra rằng hình dạng hoặc mức độ trễ của tập quan sát đã thay đổi. Nó chưa chỉ ra cơ sở dữ liệu, CPU hay một deployment là nguyên nhân.

Một vòng điều tra có thể là:

1. Xác nhận service, môi trường, đơn vị và dữ liệu mới.
2. Xem số quan sát cùng lưu lượng.
3. Phân tách theo route, vùng hoặc version có ý nghĩa.
4. Đối chiếu mốc triển khai và phụ thuộc.
5. Mở traces hoặc logs mẫu cùng phạm vi nếu đã được thu thập.
6. Kiểm chứng giả thuyết bằng nhiều nguồn dữ liệu phù hợp.

Một trace chậm giải thích một mẫu cụ thể. Không coi nó đại diện mọi request nếu chưa đối chiếu với phân bố cùng số liệu tổng hợp.

Trùng thời điểm là manh mối, chưa phải quan hệ nhân quả đã xác nhận.

## 13. Cảnh báo percentile cần nhìn cả lưu lượng và freshness

Trước khi đặt monitor, xác định:

- Phân vị nào phản ánh mục tiêu trải nghiệm?
- Cửa sổ cần bao phủ và số mẫu thực tế ra sao?
- Tập quan sát gồm những kết quả nào?
- Hành vi khi không có request hoặc dữ liệu missing là gì?
- Có độ trễ dữ liệu và bucket chưa hoàn tất không?
- Nhóm nào có trách nhiệm phản ứng?

Một monitor P99 ở nhóm rất ít request có thể biến động mạnh. Một monitor P95 toàn dịch vụ có thể không phát hiện nhóm nhỏ bị ảnh hưởng nặng. Cần lựa chọn theo tác động và thiết kế phục vụ.

Đừng điền zero vào latency thiếu dữ liệu để xem như request rất nhanh. Không có quan sát khác với độ trễ bằng 0.

## 14. Chi phí và cardinality vẫn cần được kiểm soát

Distribution có thể hỗ trợ câu hỏi phân vị qua nhiều nguồn, nhưng mức sử dụng phụ thuộc tag, cấu hình thống kê và mô hình sản phẩm. Không đưa ra kết luận chi phí chỉ từ một tên metric.

Tag ổn định như `env`, `service`, route chuẩn hóa và version khi cần thường dễ quản lý hơn ID từng người dùng hoặc request.

Bỏ group-by trong query không tự loại các chiều đã được thu thập. Nếu muốn giảm số tổ hợp, xem lại nguồn và cấu hình quản lý dữ liệu có hiệu lực.

Khi chuyển từ gauge P95 hoặc histogram sang distribution, đánh giá phụ thuộc dashboard, monitor và dữ liệu lịch sử. Phân bố của dữ liệu mới không làm lịch sử cũ có lại những quan sát đã mất.

## 15. Quy trình kiểm chứng bằng tập số nhỏ

Chọn metric lab riêng và một bộ dữ liệu biết trước. Ví dụ hai nhóm với số lượng và thời lượng như bảng 980 request nhanh cùng 20 request chậm ở trên.

Không cần gửi tải lớn để hiểu phép toán; trước hết tính trên giấy hoặc một bảng dữ liệu nhỏ. Nếu thực hiện thử trên hệ thống, dùng phạm vi được phép, số lượng phù hợp và tập tag hữu hạn.

Kiểm tra lần lượt:

1. Nguồn có phát quan sát đúng đơn vị và tập kết quả không?
2. Metric có được nhận diện là distribution không?
3. Khả năng percentile đã được cấu hình chưa?
4. Query tổng và query theo nhóm dùng cùng phạm vi thời gian không?
5. Một giá trị toàn cửa sổ được tính từ phân bố hay từ các điểm percentile?
6. Số quan sát có phù hợp với phép thử và độ bao phủ không?

Ghi giới hạn do cửa sổ, xấp xỉ, sampling hoặc missing thay vì yêu cầu mọi con số phải khớp tuyệt đối với một mô hình chưa cùng điều kiện.

## 16. Mẫu ghi nhận truy vấn percentile

```text
Câu hỏi trải nghiệm:
Metric / kiểu distribution / đơn vị:
Một quan sát đại diện cho:
Tập thành công, lỗi, timeout được bao phủ:

Organization / site / env / service:
Khoảng thời gian và múi giờ:
Tag lọc và nhóm:
Percentile cần xem:
Phạm vi time aggregation / rollup:
Số quan sát và nguồn có dữ liệu:

Sampling hoặc chọn lọc:
Độ trễ và freshness:
Khả năng tính cho toàn cửa sổ đã xác nhận:
Traces hoặc logs dùng để điều tra tiếp:
Giới hạn còn tồn tại:
```

Mẫu giúp người khác đánh giá đúng con số. Một ảnh P95 không có số mẫu, phạm vi và đơn vị thường chưa đủ để so sánh hai lần triển khai.

## 17. Bài tập thực hành tư duy

Hai vùng có dữ liệu đầy đủ trong cùng cửa sổ:

```text
Vùng A: 900 request, mỗi request 20 ms.
Vùng B: 100 request, mỗi request 800 ms.
```

Hãy trả lời theo nearest rank cho tập tính tay:

1. P95 của từng vùng là bao nhiêu?
2. P95 của toàn bộ 1.000 request là bao nhiêu?
3. Trung bình hai P95 là bao nhiêu và vì sao không trả lời câu 2?
4. Trung bình có trọng số của hai P95 có chắc là phân vị toàn tập không?
5. Nếu vùng B ngừng gửi dữ liệu, P95 quan sát được có thể thay đổi thế nào?
6. Nếu widget lấy avg các P95 từng phút, cần kiểm tra gì trước khi gọi đó là P95 của cả giờ?
7. Những dữ liệu nào cần bổ sung để điều tra nguyên nhân vùng B chậm?

Bài làm đạt yêu cầu khi gộp các quan sát để tính vị trí, giữ đúng phạm vi và không dùng trung bình phân vị như phép hợp nhất.

## 18. Tự kiểm tra

1. Percentile nói về vị trí dữ liệu hay mức tin cậy của kết luận?
2. Gauge P95 khác distribution ở khả năng giữ thông tin nào?
3. Vì sao weighted average P95 vẫn không phải P95 toàn tập?
4. P95 tốt có thể bỏ sót nhóm ảnh hưởng nhỏ như thế nào?
5. Percentile mỗi bucket khác percentile cả cửa sổ ra sao?
6. Ít mẫu, sampling và missing nguồn có thể tác động cách diễn giải thế nào?
7. Vì sao request chưa hoàn tất có thể chưa hiện trong metric duration?
8. Điều kiện nào cần giữ khi so sánh hai version?
9. Những bằng chứng nào cần có trước khi dùng percentile để kết luận nguyên nhân?

Hãy trả lời bằng tập quan sát, đơn vị, tag và cửa sổ cụ thể. Percentile hữu ích nhất khi phạm vi phân bố rõ ràng và mọi phép tổng hợp tiếp theo vẫn giữ đúng câu hỏi về trải nghiệm cần bảo vệ.
