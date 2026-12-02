# Đọc trang dịch vụ và các chỉ số request, error, duration

Một dịch vụ có thể xử lý ít request hơn nhưng tỷ lệ lỗi cao hơn. Độ trễ trung bình có thể gần như không đổi trong khi một nhóm nhỏ request rất chậm. Một biểu đồ error giảm cũng có thể là hệ quả người dùng không còn gửi được yêu cầu vào dịch vụ.

Trang dịch vụ trong Datadog APM tập hợp những góc nhìn để đọc hành vi của một service. Ba nhóm chỉ số quan trọng là **request**, **error** và **duration**: lượng công việc, kết quả lỗi theo định nghĩa instrumentation, và thời gian xử lý được đo.

Bài học hướng dẫn đọc ba nhóm cùng nhau, giữ đúng phạm vi và dùng traces để kiểm tra giả thuyết. Bố cục, lựa chọn thao tác cùng dữ liệu hiển thị có thể khác theo sản phẩm, quyền, runtime và phiên bản; mục tiêu là hiểu ý nghĩa thay vì ghi nhớ một vị trí nút cố định.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Xác nhận service, env, thời gian và operation trước khi đọc số liệu.
- Phân biệt request count với request rate.
- Phân biệt error count, error rate và thất bại nghiệp vụ.
- Đọc duration, đơn vị, trung bình cùng các percentile.
- Nhận diện ảnh hưởng của rollup, bucket chưa đầy và dữ liệu thiếu.
- Phân tách theo resource, version hoặc nhóm nguồn có ý nghĩa.
- Dùng traces cùng tín hiệu phụ thuộc để kiểm chứng một nhận định.

Bạn nên hiểu tracer tạo spans cho các thao tác được instrument, còn những dữ liệu được giữ có chính sách thu thập và thời gian lưu riêng.

## 2. Trang dịch vụ đại diện cho phạm vi nào?

Service là danh tính logic của một thành phần, chẳng hạn `checkout-api`. Một service có thể có nhiều instance, version và loại thao tác.

Trước khi đọc một con số, xác định:

```text
Organization và site.
Environment.
Service.
Khoảng thời gian và múi giờ.
Operation hoặc loại thao tác đang được thống kê.
Các filter hoặc nhóm khác đang áp dụng.
```

Chỉ cần một chiều sai, biểu đồ có thể trả lời một câu hỏi khác.

### Ví dụ phạm vi đúng

```text
Production.
Service checkout-api.
HTTP server operation theo instrumentation của ứng dụng.
09:00–09:15 UTC trong ngày điều tra.
Tất cả instance của service thuộc các filter đã chọn.
```

Không mặc định một service chỉ chứa HTTP request. Nó có thể gồm công việc nền, thao tác messaging hoặc nhiều operation. Từ “request” trên một góc nhìn cần được đọc theo đơn vị công việc của dữ liệu đang dùng.

### Tên dịch vụ chưa chắc giống tên Deployment

Service được quyết định bởi instrumentation cùng cấu hình như `env`, `service`, `version` theo cơ chế hỗ trợ. Một tên repository hoặc pod không tự chứng minh giá trị trong APM.

Nếu tên thay qua triển khai, lưu lượng có thể chuyển sang danh tính mới. Kiểm tra dữ liệu thực tế trước khi gọi service cũ đã ngừng hoạt động.

## 3. Xem cấu trúc trang như những câu hỏi liên tiếp

Một cách đọc hữu ích:

```mermaid
flowchart TD
    A[Phạm vi service / env / time / operation] --> B[Request: công việc vào nhiều hay ít?]
    B --> C[Error: lỗi bao nhiêu và theo tỷ lệ nào?]
    C --> D[Duration: thời gian xử lý thay đổi ra sao?]
    D --> E[Resource / version / nhóm nguồn nào khác biệt?]
    E --> F[Trace cùng logs và phụ thuộc để kiểm chứng]
```

Những phần bổ sung như tài nguyên hạ tầng, dependency, bản đồ dịch vụ hoặc mốc triển khai giúp đặt bối cảnh nếu được tích hợp và có dữ liệu.

Không phải section trống nào cũng là trạng thái khỏe. Nó có thể chưa có instrumentation, thiếu quyền, không khớp filter hoặc không thuộc khả năng đang bật.

## 4. Request count: số thao tác trong tập được đo

Request count nói về số lần thực thi được dữ liệu thống kê theo một phạm vi và khoảng thời gian.

Cần biết một lần được đếm là gì:

- Một HTTP request phía server?
- Một lần gọi client tới phụ thuộc?
- Một message được xử lý?
- Một span của loại operation khác?

Một request đầu vào có thể tạo nhiều span. Không đếm mọi span trong trace rồi gọi đó là số HTTP request đã tới service.

### Những ranh giới có thể làm số đếm khác nhau

API gateway có thể nhận request mà ứng dụng không bao giờ thấy. Một lời gọi có retry tạo nhiều attempts tới phụ thuộc. Một batch có thể chứa nhiều phần tử nhưng được instrument bằng một thao tác batch.

Số request APM không tự là số người dùng, số đơn hàng hoặc số giao dịch đã hoàn tất. Những đại lượng nghiệp vụ cần định nghĩa và dữ liệu riêng phù hợp.

### Traces tìm được khác số liệu tổng hợp

Trang dịch vụ có thể sử dụng dữ liệu metrics hoặc thống kê APM, trong khi danh sách trace được tìm là tập dữ liệu được thu thập và giữ theo cơ chế khác.

Không mặc định đếm trace đang hiển thị bằng tổng request. Sampling, retention và cách chọn span có thể làm hai tập khác nhau.

Cũng không khẳng định mọi dữ liệu APM luôn độc lập mọi lựa chọn sampling. Xác định nguồn cùng phạm vi của chỉ số cụ thể đang dùng.

## 5. Request rate: cường độ công việc theo thời gian

Rate thường biểu diễn số thao tác mỗi đơn vị thời gian, chẳng hạn request/giây.

Ví dụ trong một cửa sổ năm phút có 60.000 request theo dữ liệu đầy đủ của bài toán:

```text
Năm phút = 300 giây.
Rate trung bình = 60.000 / 300 = 200 request/giây.
```

60.000 là số lượng trong cửa sổ. 200 là cường độ trung bình theo giây. Chúng không thể đọc thay nhau.

### Tổng số và hình dạng lưu lượng

Hai cửa sổ cùng có 60.000 request có thể khác:

- Một cửa sổ đều khoảng 200 request/giây.
- Một cửa sổ có đợt burst cao rồi ít hoạt động.

Mức tải cực đại và tính phân bố theo thời gian có thể ảnh hưởng queue, pool và tài nguyên. Đừng chỉ nhìn tổng số.

### Khi thấy request giảm

Cần kiểm tra:

- Người dùng thực sự ít hoạt động hơn không?
- Có gateway, mạng hoặc frontend lỗi trước khi tới service không?
- Traffic được chuyển sang version hoặc service khác không?
- Một phần instrumentation hoặc nguồn đã mất dữ liệu không?
- Cửa sổ cuối có còn đang mở không?

Request giảm không tự là cải thiện. Nó cũng không tự là sự cố nếu dịch vụ có giờ hoạt động hoặc lưu lượng theo lịch đã biết.

## 6. Error count: lỗi theo ngữ nghĩa instrumentation

Error count liên quan những thao tác được ghi nhận lỗi trong dữ liệu APM theo integration cùng cấu hình. Cách xác định có thể dựa vào exception, trạng thái phản hồi hoặc thông tin được instrumentation đặt.

Cần biết:

```text
Loại operation đang đo.
Điều kiện đánh dấu error của instrumentation.
Những lỗi được mã xử lý hoặc chuyển thành kết quả khác.
Các cấu hình thay đổi phân loại nếu có.
```

Không tự suy error count là mọi HTTP 5xx, mọi exception trong tiến trình hoặc mọi thất bại nghiệp vụ mà không kiểm tra hợp đồng.

### Lỗi span con khác kết quả request cha

Một lần gọi phụ thuộc có thể lỗi rồi được retry thành công. Span client của attempt lỗi có thông tin lỗi, nhưng request đầu vào cuối cùng có thể thành công.

Nếu đếm cả error spans của phụ thuộc và request cha rồi gọi đó là số request đầu vào lỗi, bạn đã trộn nhiều đơn vị.

Chọn đúng operation và kết quả cần theo dõi. Trace giúp đọc chuỗi retry, fallback và tác động cuối.

### Lỗi nghiệp vụ có thể không được đánh dấu như lỗi hệ thống

“Không đủ hàng” có thể là một kết quả dự kiến và được trả có chủ đích. Một response HTTP thành công cũng có thể chứa kết quả nghiệp vụ không đạt mục tiêu.

Cần bổ sung dữ liệu kết quả nghiệp vụ khi câu hỏi vận hành yêu cầu. Không dùng màu trạng thái APM để thay mọi định nghĩa thành công của sản phẩm.

## 7. Error rate: luôn đọc cùng mẫu số

Một mô hình tỷ lệ:

```text
Error rate = số thao tác lỗi / tổng số thao tác × 100%.
```

Ví dụ cùng service, operation, filter và cửa sổ:

```text
1.200 thao tác lỗi / 60.000 thao tác = 2%.
```

Tử số và mẫu số phải cùng định nghĩa. Không lấy số lỗi của client span chia cho tổng request server rồi coi đó là tỷ lệ lỗi request.

### Số lượng và tỷ lệ bổ sung cho nhau

| Nhóm minh họa | Request | Error | Error rate |
| --- | --- | --- | --- |
| A | 1 | 1 | 100% |
| B | 10.000 | 20 | 0,2% |

Nhóm A có tỷ lệ cao nhưng ít mẫu. Nhóm B có nhiều lỗi tuyệt đối hơn. Mức ưu tiên còn cần tác động của thao tác, người dùng và yêu cầu dịch vụ.

### Tổng hợp đúng qua nhiều nhóm

Giả sử:

```text
Nhóm 1: 10 lỗi / 1.000 request = 1%.
Nhóm 2: 5 lỗi / 10 request = 50%.
```

Tỷ lệ lỗi trên toàn bộ request:

```text
(10 + 5) / (1.000 + 10) ≈ 1,49%.
```

Trung bình hai tỷ lệ là 25,5%, một câu hỏi khác. Kiểm tra cách trang hoặc truy vấn tổng hợp, không tự lấy trung bình những tỷ lệ nhóm rồi gọi là toàn service.

### Zero và missing cần xử lý riêng

Không có lỗi trong 100 request đã được bao phủ khác với không có request hoặc không có dữ liệu. Phép chia 0/0 không tự là error rate 0%.

Khi số liệu trống hoặc bằng zero, xem lưu lượng cùng freshness trước khi kết luận dịch vụ khỏe.

## 8. Duration: thời gian trong ranh giới được instrument

Duration của một span đo khoảng từ bắt đầu tới kết thúc theo cơ chế tracer. Trên trang service, cần biết loại span hoặc thống kê đang được tổng hợp.

HTTP server duration có thể bao phủ phần xử lý trong ứng dụng, nhưng không tự bằng mọi phần thời gian người dùng cảm nhận:

```text
DNS, kết nối và truyền dữ liệu.
Chờ ở gateway hoặc một chặng trước ứng dụng.
Xử lý backend được instrument.
Truyền response về.
Xử lý và hiển thị phía client.
```

Phạm vi có thể khác theo stack. Đọc tên cùng đơn vị và hợp đồng instrumentation, không chỉ chữ duration.

### Elapsed time khác CPU time

Một span dài có thể do chờ mạng, pool, khóa, I/O hoặc retry. CPU thấp không loại trừ request đang chờ lâu.

CPU cao cũng chưa tự chứng minh là nguyên nhân nếu lưu lượng tăng và duration vẫn phù hợp.

### Một request chưa kết thúc có thể chưa vào tập duration hoàn tất

Nếu dữ liệu được tạo khi thao tác kết thúc, những request đang bị kẹt có thể chưa đóng góp đầy đủ vào thống kê hiện tại.

Kết hợp in-flight, queue, timeout và kiểm tra độc lập khi cần. Một chỉ số latency tạm tốt không tự loại trừ công việc đang chờ chưa kết thúc.

## 9. Trung bình và percentile trả lời khác nhau

| Chỉ số | Cách đọc khái niệm | Giới hạn |
| --- | --- | --- |
| Trung bình | Tổng thời lượng chia số quan sát phù hợp | Có thể che phần đuôi và bị ảnh hưởng bởi các giá trị lớn |
| P50 | Vị trí giữa tập quan sát theo cách tính | Chưa nói đầy đủ về nhóm chậm |
| P95 | Khoảng 95% giá trị bằng hoặc thấp hơn mốc đó theo tập và phương pháp | Không phải mọi request cùng thời lượng |
| P99 | Góc nhìn sâu hơn vào phần đuôi | Cần đọc số mẫu và tính biến thiên |

Những lựa chọn có sẵn phụ thuộc dữ liệu và chức năng đang dùng. Phân vị có thể được tính xấp xỉ theo cơ chế hệ thống; không coi nhiều chữ số hiển thị là đảm bảo chính xác tuyệt đối.

### Ví dụ một nhóm nhỏ request chậm

Nếu 95 request khoảng 100 ms và 5 request khoảng 2.000 ms, trung bình là:

```text
(95 × 100 + 5 × 2.000) / 100 = 195 ms.
```

Theo quy ước nearest rank của ví dụ tính tay, P95 là 100 ms, còn một phân vị cao hơn có thể rơi vào nhóm chậm. Điều đó cho thấy cần đọc nhiều góc cùng tác động, không chỉ một con số.

Phân vị của tập dữ liệu thực tế còn theo quy ước và cách tổng hợp của hệ thống. Nêu rõ phạm vi khi so sánh.

### Không trung bình phân vị từng nguồn

Avg các P95 của nhiều instance không tự là P95 của mọi request service. Cần dữ liệu cùng phép tổng hợp phân bố được hỗ trợ cho câu hỏi toàn cục.

## 10. Đơn vị, rollup và bucket cuối

Trước khi so hai biểu đồ, kiểm tra duration dùng giây, ms hay đơn vị khác. Một giá trị 0,2 giây là 200 ms, không phải 0,2 ms.

Khoảng xem dài có thể làm độ phân giải thay đổi. Một đỉnh ngắn có thể bớt nổi bật khi được tổng hợp theo khoảng lớn hơn.

Cần ghi:

- Khoảng thời gian tuyệt đối và timezone.
- Rate hay count trong cửa sổ.
- Phép tổng hợp theo nguồn cùng theo thời gian.
- Bucket mới nhất đã đủ thời gian chưa.
- Có dữ liệu trễ hoặc nguồn vắng mặt không.

Không so tổng request của 10 giây đầu bucket một phút với một phút đầy đủ rồi kết luận traffic giảm mạnh.

### Missing có thể làm hình dạng thay đổi

Một nhóm instance chậm ngừng gửi dữ liệu có thể làm duration tổng quan sát được giảm. Một đường được giữ giá trị hoặc nội suy có thể che khoảng trống.

Đối chiếu số nguồn, lỗi collector và tập request. Dữ liệu quan sát tốt hơn chỉ có ý nghĩa khi độ bao phủ còn phù hợp.

## 11. Đọc ba nhóm chỉ số cùng nhau

| Mẫu quan sát | Những giả thuyết cần kiểm tra |
| --- | --- |
| Request tăng, duration tăng, error tăng | Năng lực hoặc phụ thuộc chịu áp lực; cần kiểm chứng |
| Request gần ổn định, duration tăng, error chưa tăng rõ | Chờ phụ thuộc, pool, khóa hoặc thao tác chậm mà vẫn hoàn tất |
| Request giảm mạnh, error count giảm | Có thể ít tải hơn, lỗi trước service hoặc mất telemetry |
| Error rate tăng trong khi request rất thấp | Tập nhỏ, thao tác đặc biệt hoặc lỗi thật cần đánh giá tác động |
| Duration giảm nhưng error tăng | Request có thể thất bại nhanh, timeout/cấu hình đổi hoặc tập công việc thay đổi |
| Mọi số liệu cùng biến mất | Nguồn ngừng, routing đổi, filter hoặc đường thu thập có vấn đề |

Bảng là hướng đặt giả thuyết, không ánh xạ chắc chắn một hình dạng sang một nguyên nhân.

Ví dụ fail-fast có thể làm latency thấp hơn trong khi trải nghiệm xấu hơn. Không đánh giá hiệu quả vận hành chỉ từ duration giảm.

## 12. Từ service tới resource

Một service có thể có nhiều route với chi phí khác nhau. Sau khi phát hiện thay đổi, xem những resource liên quan theo chức năng được cung cấp.

Ví dụ:

```text
GET /products
POST /orders
GET /orders/{order_id}
```

Cần kiểm tra:

- Resource nào chiếm lưu lượng lớn?
- Resource nào có error rate hoặc duration thay đổi?
- Resource quan trọng ít lưu lượng có bị số tổng che không?
- Tên có được chuẩn hóa hay đang chứa ID động không?

Một danh mục quá nhiều URL thực làm dữ liệu chia vụn. Một tên duy nhất cho mọi endpoint lại có thể quá thô. Dùng resource có ý nghĩa công việc.

### Thay thành phần request làm số tổng đổi

Nếu hôm nay có nhiều request thuộc route vốn chậm hơn, duration toàn service có thể tăng dù từng route không thay đổi. Đây là thay đổi traffic mix cần phân biệt với một regression trong route.

So trong cùng resource hoặc tập công việc khi muốn kiểm tra hiệu năng bản triển khai.

## 13. So sánh version, vùng hoặc nhóm instance

Các chiều như version, vùng và metadata hạ tầng có thể giúp thu hẹp nếu dữ liệu đã được gắn đúng và giao diện hỗ trợ.

Giữ những điều kiện:

```text
Cùng service và env.
Cùng loại operation hoặc resource logic.
Khoảng thời gian phù hợp.
Số lượng mẫu được xem.
Đơn vị và định nghĩa error/duration.
Độ bao phủ của những nhóm so sánh.
```

Version mới có P95 cao hơn chưa tự chứng minh mã mới gây chậm. Canary có thể nhận loại request khác hoặc nằm trên một nhóm tài nguyên khác.

Một instance có ít request nhưng duration cao cần được kiểm tra theo tác động. Không lấy trung bình những thống kê nhóm không tương đương để thay số tổng.

### Mốc triển khai là manh mối

Độ trễ tăng sau rollout là một liên hệ thời gian đáng kiểm tra. Cần đối chiếu version, route, phụ thuộc và những thay đổi cùng lúc trước khi kết luận nguyên nhân.

Nếu thay tên service hoặc operation qua nâng tracer, hình dạng dữ liệu có thể bị chia vì danh tính thay đổi. Kiểm tra hợp đồng telemetry cùng thay đổi ứng dụng.

## 14. Dùng dependency và hạ tầng làm bối cảnh

Những tín hiệu bổ sung có thể giúp đặt câu hỏi:

- Thời gian cùng lỗi khi gọi phụ thuộc.
- Pool kết nối, queue và thời gian chờ theo dữ liệu được thu.
- CPU, bộ nhớ, restart hoặc giới hạn tài nguyên.
- Mốc triển khai và cấu hình.
- Quan hệ service quan sát được.

Một đường phụ thuộc không xuất hiện trên bản đồ không tự chứng minh không có lời gọi. Nó có thể chưa được instrument hoặc không thuộc dữ liệu trong cửa sổ.

CPU trung bình toàn nhóm bình thường không loại trừ một instance quá tải. Cũng không loại trừ một lời gọi chờ I/O hoặc mạng.

Chỉ ra dữ liệu nào đang ủng hộ hoặc làm yếu giả thuyết. Đặt hai biểu đồ cạnh nhau chưa tự chứng minh quan hệ nhân quả.

## 15. Đi từ biểu đồ tới trace mẫu

Khi duration tăng ở `POST /orders`, chọn trace trong đúng khoảng và phạm vi. Tập trace tìm được chịu chính sách giữ, nên dùng nó để điều tra mẫu cụ thể.

Đọc:

- Span đầu vào thuộc đúng service cùng env không?
- Resource, version và thời điểm có đúng không?
- Thao tác nào chiếm thời gian quan sát được?
- Có retry, exception hoặc khoảng chưa instrument không?
- Các thao tác có chạy song song hoặc lồng nhau không?
- Log hay metadata liên quan còn sẵn theo cơ chế correlation không?

Không cộng mọi duration span để gọi đó là tổng thời gian request. Không lấy một trace chậm làm đại diện mọi request mà chưa đối chiếu thống kê.

### Một span chậm chỉ ra nơi cần kiểm tra

Span gọi database dài có thể gồm chờ kết nối, truyền request hoặc xử lý theo ranh giới instrumentation. Cần biết nó đo phần nào trước khi khẳng định database server là nguyên nhân.

Tương tự, một span HTTP client dài có thể liên quan bên gọi, mạng hoặc đích. Kết hợp dữ liệu phù hợp ở hai phía nếu đã thu thập.

## 16. Tình huống minh họa: request ổn định, phần đuôi chậm hơn

Giả sử cùng cửa sổ năm phút và cùng operation HTTP server:

| Chỉ số | Trước triển khai | Sau triển khai |
| --- | --- | --- |
| Request count | 60.000 | 61.500 |
| Request rate trung bình | 200/giây | 205/giây |
| Error rate | 0,5% | 2,5% |
| P50 duration | 80 ms | 85 ms |
| P95 duration | 400 ms | 2.200 ms |

Các giá trị chỉ minh họa một hướng đọc.

### Điều có thể nhận xét

Lưu lượng gần mức trước, tỷ lệ lỗi tăng và phần đuôi duration xấu đi rõ hơn P50. Có tác động đáng điều tra dù phần giữa tập request chỉ đổi nhẹ.

### Điều cần kiểm tra tiếp

1. Dữ liệu mới còn đủ nguồn và cùng ngữ nghĩa không?
2. Thay đổi tập trung ở route nào?
3. Nhóm version mới và cũ có traffic tương đương không?
4. Phụ thuộc nào có lỗi hoặc chờ tăng?
5. Traces chậm và lỗi có chỉ ra một cơ chế chung không?
6. Những thay đổi triển khai, cấu hình hoặc nguồn tải nào trùng thời gian?

Không thể từ bảng kết luận chắc chắn do CPU, database hoặc phiên bản mới. Bảng xác định mức thay đổi và ưu tiên điều tra.

### Sau hành động

Kiểm tra lại request, error và duration cùng độ bao phủ. Nếu error giảm vì request không còn tới, chưa thể gọi là phục hồi.

Nếu latency trở lại nhưng queue tồn đọng còn lớn, cần đánh giá hệ quả còn tiếp diễn. Phục hồi phải gắn với tác động cùng công việc đang xử lý.

## 17. Những lỗi diễn giải thường gặp

| Nhận định | Vấn đề | Cách đọc có căn cứ |
| --- | --- | --- |
| Service có traffic nên mọi route khỏe | Số tổng có thể che một thao tác lỗi | Phân tách resource quan trọng |
| Error count giảm nên tốt hơn | Mẫu số hoặc nguồn có thể giảm | Xem count, rate và request cùng nhau |
| P50 ổn nên không có người dùng chậm | Phần đuôi có thể xấu | Xem phân bố, phân vị và tác động |
| Duration giảm nên bản mới nhanh hơn | Có thể fail-fast hoặc traffic mix đổi | Đối chiếu error cùng tập công việc |
| CPU thấp nên ứng dụng không nghẽn | Có thể chờ tài nguyên hoặc phụ thuộc | Xem traces và tín hiệu chờ |
| Đếm trace trong danh sách là tổng request | Tập tìm kiếm có chính sách giữ | Xác nhận nguồn thống kê APM |
| Trung bình error rate/P95 của mọi nhóm là số toàn service | Phép tổng hợp không tương đương | Dùng số đếm hoặc phân bố phù hợp |
| Không có dữ liệu nghĩa zero | Missing khác giá trị đo bằng 0 | Kiểm tra nguồn, freshness và filter |

## 18. Mẫu ghi nhận một lần đọc trang dịch vụ

```text
Câu hỏi hoặc tác động đang kiểm tra:
Organization / site:
Service / env / operation:
Khoảng thời gian và múi giờ:
Filter và nhóm khác:

Request: count hay rate, đơn vị và giá trị:
Error: định nghĩa, count, rate và mẫu số:
Duration: ranh giới đo, đơn vị, avg/percentile:
Rollup và bucket cuối:
Độ bao phủ, missing hoặc dữ liệu muộn:

Resource / version / nhóm nguồn khác biệt:
Tín hiệu phụ thuộc và hạ tầng:
Trace hoặc log mẫu được phép:
Điều đã quan sát:
Giả thuyết còn mở:
Bước kiểm tra tiếp theo:
Kết quả sau hành động nếu có:
```

Không đưa API key, token hoặc payload nhạy cảm vào ghi chú. Dùng mã tham chiếu trace cùng quyền phù hợp, ghi đủ phạm vi để người khác tái hiện.

## 19. Bài tập thực hành tư duy

Một service có 10.000 request trong năm phút trước thay đổi và 1.000 request trong năm phút sau. Error count giảm từ 100 xuống 50. Duration trung bình cũng giảm. Một số người kết luận bản mới khỏe hơn.

Hãy trả lời:

1. Error rate trước và sau là bao nhiêu theo giả định cùng định nghĩa cùng độ bao phủ?
2. Request rate trung bình thay đổi thế nào?
3. Vì sao error count và duration giảm chưa đủ chứng minh cải thiện?
4. Có thể có lỗi trước service hoặc fail-fast nào cần kiểm tra?
5. Cần giữ những điều kiện nào khi xem theo resource cùng version?
6. Trace mẫu có thể giúp kiểm chứng điều gì và chưa đại diện được điều gì?
7. Cần bằng chứng nào để xác nhận đã phục hồi trải nghiệm?

Bài làm đạt yêu cầu khi đọc mẫu số, tập công việc và độ bao phủ, không chỉ chọn những con số giảm để kết luận.

## 20. Tự kiểm tra

1. Những chiều nào phải xác nhận trước khi đọc trang dịch vụ?
2. Một request, một attempt phụ thuộc và một span khác nhau ra sao?
3. Count và rate cần được đọc theo những đơn vị thời gian nào?
4. Error APM khác log severity và lỗi nghiệp vụ ở điều kiện nào?
5. Vì sao error rate cần tử số cùng mẫu số tương đương?
6. Duration của backend không tự bao phủ mọi thời gian người dùng chờ như thế nào?
7. Avg, P50, P95 và P99 có những giới hạn nào khi đọc riêng?
8. Traffic mix, missing cùng bucket chưa đầy có thể làm số liệu đổi ra sao?
9. Những bằng chứng nào nối được biểu đồ tổng quan với một giả thuyết có thể kiểm tra?

Hãy trả lời bằng một service, loại thao tác và khoảng thời gian cụ thể. Trang dịch vụ có giá trị khi request, error và duration được đọc cùng nhau, rồi được dùng để chọn đúng dữ liệu điều tra tiếp theo.
