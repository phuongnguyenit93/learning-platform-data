# Phân biệt kiểu gửi dữ liệu và kiểu metrics trong giao diện

Bạn gửi một counter qua DogStatsD nhưng giao diện Datadog hiển thị kiểu `RATE`. Bạn gửi một histogram nhưng tìm thấy nhiều metric có hậu tố khác nhau. Một biểu đồ có chữ “count” trong tên lại đang biểu diễn số sự kiện mỗi giây. Những trường hợp này không nhất thiết là lỗi.

Cần tách **ngữ nghĩa dữ liệu nguồn**, **kiểu gửi dữ liệu**, **biến đổi trong pipeline**, **kiểu metric được lưu và nhận diện trong Datadog**, cùng **cách truy vấn đang hiển thị giá trị**. Chúng liên quan nhau nhưng không phải cùng một khái niệm.

Bài học tập trung vào việc đọc đúng các lớp đó để xây dashboard và cảnh báo có ý nghĩa. Ví dụ DogStatsD được dùng để minh họa; API metrics và Agent check có cơ chế gửi riêng, nên phải kiểm tra đúng luồng đang sử dụng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt kiểu gửi với kiểu metric trong giao diện.
- Giải thích counter DogStatsD có thể được chuẩn hóa thành rate như thế nào.
- Đọc quan hệ giữa histogram và các metric được sinh ra.
- Phân biệt rate, count, gauge và distribution theo dữ liệu đang quan sát.
- Giải thích tác dụng và giới hạn của các phép biểu diễn count hoặc rate trong truy vấn.
- Nhận diện cấu hình sai kiểu, sai đơn vị hoặc nhầm bộ đếm tích lũy.
- Kiểm tra một metric từ nguồn phát đến biểu đồ thay vì dựa vào tên.

Bạn nên biết metric có tên, giá trị, timestamp và tag. Các cửa sổ thời gian trong ví dụ được chọn để tính toán, không phải mặc định của mọi Agent.

## 2. Năm lớp cần đọc cùng nhau

```mermaid
flowchart LR
    A[Ngữ nghĩa nguồn] --> B[Kiểu gửi của client / check / API]
    B --> C[Tổng hợp hoặc chuyển đổi khi thu thập]
    C --> D[Kiểu metric tại Datadog]
    D --> E[Truy vấn và cách biểu diễn]
```

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Ngữ nghĩa nguồn | Con số đại diện cho điều gì? | Số sự kiện mới, số phần tử hiện tại, tổng từ khi tiến trình chạy |
| Kiểu gửi | Client đang gửi theo cách nào? | DogStatsD `c`, `g`, `h`, `d` hoặc kiểu của API |
| Pipeline | Dữ liệu được biến đổi gì? | Cộng trong cửa sổ, lấy giá trị cuối, chuẩn hóa theo thời gian |
| Kiểu trong Datadog | Nền tảng nhận diện dữ liệu như thế nào? | Gauge, rate, count hoặc distribution theo luồng |
| Truy vấn | Biểu đồ đang trả giá trị gì? | Sự kiện/giây, tổng trong cửa sổ, trung bình hoặc phân vị |

Tên metric không đủ để thay thế các câu hỏi trên. Tên có chữ `total` không tự làm dữ liệu thành count đúng ngữ nghĩa. Đơn vị ghi “request” không tự biến một rate thành tổng request trong toàn bộ khoảng đang xem.

## 3. Kiểu gửi được định nghĩa theo cơ chế thu thập

DogStatsD biểu diễn kiểu trong payload. Ví dụ:

```text
lab.requests:1|c|#env:lab,service:type-demo
lab.queue_depth:12|g|#env:lab,service:type-demo
lab.duration_ms:250|h|#env:lab,service:type-demo
```

Trong các dòng trên:

- `c` là counter gửi số sự kiện tăng thêm.
- `g` là gauge gửi một giá trị đo.
- `h` là histogram gửi một quan sát để tổng hợp theo cơ chế histogram.

Đây là cú pháp của luồng DogStatsD, không phải schema của mọi API metrics Datadog.

Agent check có các phương thức thu thập riêng. API có thể cho phép gửi kiểu count, rate hoặc các kiểu khác theo endpoint cùng schema tương ứng. Một tùy chọn cùng tên chưa chắc có cùng quá trình chuẩn hóa ở mọi nguồn.

### Đừng áp quy tắc của một kênh cho mọi kênh

Nếu metric đến từ một integration, trước hết xác định integration phát dữ liệu thế nào. Nếu do ứng dụng gửi trực tiếp, kiểm tra client và payload thực tế.

Việc giao diện hiển thị `RATE` có thể đúng với một counter DogStatsD. Điều đó không có nghĩa mọi API gửi count đều phải được người dùng tự đổi thành rate.

## 4. Counter DogStatsD và rate trong giao diện

Counter DogStatsD ghi số sự kiện tăng thêm. Agent tổng hợp theo cửa sổ và chuẩn hóa theo thời gian trong luồng tương ứng, nên metric có thể được biểu diễn trong Datadog dưới dạng rate mỗi giây.

Giả sử một cửa sổ thu thập dài 10 giây nhận:

```text
lab.requests:2|c
lab.requests:3|c
lab.requests:5|c
```

Tổng sự kiện của cửa sổ là:

```text
2 + 3 + 5 = 10 sự kiện
```

Rate tương ứng trong mô hình đơn giản:

```text
10 sự kiện / 10 giây = 1 sự kiện/giây
```

Nếu biểu đồ hiển thị 1 theo đơn vị mỗi giây, không nên kết luận chỉ có một sự kiện. Cần đọc đúng đơn vị và khoảng tổng hợp.

### Vì sao chuẩn hóa theo thời gian hữu ích?

Rate giúp so mức hoạt động giữa các khoảng có độ dài khác nhau theo một đơn vị thời gian chung. Tuy nhiên, khi cần biết tổng số trong một khoảng, phải dùng cách truy vấn phù hợp với kiểu dữ liệu và mức tổng hợp.

Không cộng tùy ý các giá trị rate rồi gọi đó là số sự kiện nếu chưa tính đến thời gian mà mỗi giá trị đại diện.

## 5. Gauge: giá trị đo không phải số sự kiện tăng thêm

Gauge thường mô tả một giá trị tại thời điểm đo, như độ sâu hàng đợi, bộ nhớ đang dùng hoặc số kết nối hiện tại.

Ví dụ trong cùng một cửa sổ DogStatsD:

```text
lab.queue_depth:2|g
lab.queue_depth:3|g
lab.queue_depth:5|g
```

Trong luồng gauge thông thường của DogStatsD, giá trị cuối cùng của ngữ cảnh trong cửa sổ được dùng theo cơ chế thu thập. Không hiểu ba giá trị trên là 10 phần tử được tạo mới.

### Gửi gauge bằng counter làm thay đổi ý nghĩa

Nếu hàng đợi có độ sâu 12 trong ba lần đọc, gửi mỗi lần thành một increment 12 có thể tạo số đếm 36. Con số đó không chứng minh đã có 36 công việc đến hoặc hoàn tất.

Ngược lại, nếu chỉ gửi số sự kiện mới nhất bằng gauge, dữ liệu có thể không giữ được tổng sự kiện trong cửa sổ. Chọn kiểu theo ngữ nghĩa nguồn trước khi đặt tên hoặc thiết kế biểu đồ.

### Gauge thời lượng cuối không phải phân bố

Một gauge ghi thời gian request gần nhất không đủ để tính P95 của mọi request. Các quan sát trước có thể đã không được giữ trong dữ liệu gauge được gửi lên.

Muốn phân tích phân bố độ trễ, cần cơ chế thu thập phù hợp cho các quan sát và cách tổng hợp cần dùng.

## 6. Một histogram có thể sinh nhiều metric

Histogram DogStatsD nhận các quan sát và tổng hợp tại nơi thu thập theo ngữ cảnh cùng cửa sổ.

Ví dụ:

```text
lab.duration_ms:2|h
lab.duration_ms:3|h
lab.duration_ms:5|h
```

Đây là ba quan sát độ trễ, không phải 10 request. Số 2 là một giá trị độ trễ, không phải increment hai sự kiện theo nghĩa counter.

Một histogram có thể sinh các metric tổng hợp với những hậu tố như `.avg`, `.count`, `.max` hoặc phân vị theo cấu hình hỗ trợ. Danh sách cụ thể phụ thuộc cấu hình và triển khai.

| Kết quả tổng hợp minh họa | Ý nghĩa | Điểm cần nhớ |
| --- | --- | --- |
| `.avg` | Trung bình các quan sát trong ngữ cảnh tổng hợp | Là một giá trị tổng hợp, không giữ mọi quan sát gốc |
| `.max` | Giá trị lớn nhất trong ngữ cảnh tổng hợp | Không phải thời lượng của mọi request |
| `.count` | Số quan sát theo cơ chế histogram, có thể được chuẩn hóa thành rate | Chữ `count` trong tên không đảm bảo biểu đồ đang hiện tổng nguyên bản |
| Phân vị được cấu hình | Phân vị của tập quan sát ở nơi tổng hợp | Không cộng hoặc trung bình tùy ý qua các nguồn |

Các kết quả như trung bình hoặc cực đại thường được biểu diễn bằng gauge, còn phần số lượng có ngữ nghĩa khác. Vì vậy, cùng một kiểu gửi histogram có thể dẫn tới nhiều metric với các kiểu và đơn vị đọc khác nhau.

### Phân vị cục bộ không tự trở thành phân vị toàn dịch vụ

Nếu hai Agent đã tính P95 riêng, trung bình hai P95 không phải P95 của toàn bộ request. Cần một cách thu thập và tổng hợp hỗ trợ câu hỏi toàn cục.

Không đổi nhãn một metric phân vị thành distribution rồi kỳ vọng khôi phục những quan sát đã mất. Kiểu thu thập quyết định thông tin có thể còn lại.

## 7. Distribution có đường tổng hợp riêng

Distribution được thiết kế để xử lý các quan sát phân bố theo khả năng của Datadog, hỗ trợ các câu hỏi tổng hợp qua nhiều nguồn phù hợp với cơ chế đó.

Ví dụ kiểu gửi DogStatsD:

```text
lab.request_duration_ms:250|d|#env:lab,service:type-demo
```

Con số 250 là một quan sát độ trễ. Nó không có nghĩa 250 sự kiện và không phải chỉ riêng giá trị cuối cùng của cửa sổ như một gauge thời lượng.

Khi cần phân vị toàn dịch vụ, hãy kiểm tra distribution cùng các tùy chọn phân vị, tag và phạm vi tổng hợp được hỗ trợ. Không suy ra rằng mọi metric kiểu gauge hoặc mọi histogram đã có khả năng tổng hợp đó.

Distribution cũng có mức sử dụng và cơ chế tính chi phí riêng. Nó không loại bỏ vấn đề cardinality nếu bạn tiếp tục gắn `request_id` vào mọi quan sát.

## 8. Một bảng ánh xạ để định hướng, không thay thế kiểm tra nguồn

| Kiểu gửi DogStatsD | Kết quả điển hình cần tìm hiểu tại Datadog |
| --- | --- |
| Gauge `g` | Giá trị gauge theo cơ chế cửa sổ thu thập |
| Counter `c` | Rate được chuẩn hóa theo thời gian trong luồng tương ứng |
| Histogram `h` hoặc timer theo cơ chế hỗ trợ | Nhiều kết quả tổng hợp, có thể gồm gauge và phần số lượng dạng rate |
| Set `s` | Số giá trị khác nhau trong ngữ cảnh và cửa sổ thu thập, thường biểu diễn như gauge |
| Distribution `d` | Dữ liệu phân bố và các phép tổng hợp được hỗ trợ |

Với set, số distinct cục bộ trong một cửa sổ không tự bằng số người dùng duy nhất toàn hệ thống hoặc trong cả ngày. Cần hiểu phạm vi tổng hợp và tránh truyền định danh nhạy cảm không cần thiết.

Bảng tập trung DogStatsD. Với Agent check hoặc API, kiểm tra cơ chế và kiểu gửi của nguồn đó. Đừng dùng bảng để suy đoán loại metric của một integration chỉ từ hậu tố tên.

## 9. Count và rate trong truy vấn không phải đổi dữ liệu nguồn

Datadog có các khả năng truy vấn để biểu diễn dữ liệu count hoặc rate theo kiểu metric. Bạn có thể gặp các modifier như:

```text
.as_count()
.as_rate()
```

Chúng tác động đến cách dữ liệu được tổng hợp và biểu diễn theo ngữ nghĩa kiểu phù hợp. Chúng không tạo lại các sự kiện gốc hoặc biến một gauge bất kỳ thành bộ đếm nghiệp vụ chính xác.

### Ví dụ cùng dữ liệu, hai câu hỏi

Giả sử có đầy đủ dữ liệu với rate đều 12 request/giây trong 60 giây:

```text
Câu hỏi về cường độ:
Dịch vụ xử lý khoảng 12 request/giây.

Câu hỏi về số lượng:
Trong 60 giây đó có khoảng 720 request,
theo giả định đầy đủ và cách tổng hợp của ví dụ.
```

Khi dùng truy vấn thực tế, cần để ý rollup, độ phân giải, khoảng thời gian, dữ liệu thiếu và các phép tổng hợp. Không lấy mọi điểm trên biểu đồ rồi tự nhân cùng một số giây nếu các điểm không có cùng ý nghĩa.

### as_rate không tự giải quyết một cumulative gauge

Một giá trị tổng từ khi tiến trình khởi động cần được diễn giải theo chênh lệch và thời gian, đồng thời xử lý reset. Chỉ thêm `.as_rate()` vào một gauge không tự bảo đảm mọi bước đó đúng.

Cần dùng cơ chế thu thập hoặc chuyển đổi phù hợp cho nguồn tích lũy. Phân biệt modifier count/rate với một phép tính đạo hàm hoặc xử lý bộ đếm nguồn.

## 10. Bộ đếm tích lũy khác increment trong cửa sổ

Một endpoint nguồn có thể trả tổng số request từ khi tiến trình bắt đầu:

| Thời điểm | Giá trị nguồn |
| --- | --- |
| 10:00:00 | 1.000 |
| 10:00:15 | 1.050 |
| 10:00:30 | 1.100 |

Trong 30 giây giữa mốc đầu và cuối, số tăng là 100. Theo ví dụ, rate trung bình là khoảng 3,33 request/giây.

Nếu gửi cả 1.000, 1.050 và 1.100 như ba increment DogStatsD, bạn đang nói đã có các lượng sự kiện mới tương ứng. Đó là ngữ nghĩa khác với snapshot của bộ đếm tích lũy.

Integration hoặc collector cần biết cách xử lý nguồn monotonic, bao gồm việc giá trị giảm do restart hoặc reset. Cách gửi và loại metric tạo ra phải được kiểm tra theo đúng integration.

Không dùng hậu tố `_total` như bằng chứng duy nhất rằng pipeline đã thực hiện chuyển đổi này.

## 11. Kiểu metric khác đơn vị và khác cách vẽ

Một gauge có thể biểu diễn byte, phần trăm, số thread hoặc mili giây. Kiểu gauge không cho biết đơn vị.

Một rate có thể biểu diễn request/giây hoặc byte/giây. Tên metric và metadata đơn vị cần phù hợp với giá trị thực sự được gửi.

### Đổi nhãn không tự đổi số

Nếu giá trị nguồn là 2 giây nhưng bạn đặt tên metric có hậu tố `_ms` và đọc như 2 ms, kết luận sẽ sai. Cần chuyển giá trị sang 2.000 ms hoặc dùng đơn vị tương ứng đúng ngữ nghĩa.

Tương tự, đặt chữ `count` trong tên không biến một giá trị mỗi giây thành tổng số của cả khoảng.

### Cách vẽ cũng không phải kiểu dữ liệu

Biểu đồ đường, cột hoặc một giá trị đơn chỉ là cách trình bày. Cùng một metric có thể được vẽ nhiều cách.

Các phép tổng hợp theo thời gian và giữa nguồn còn quyết định câu hỏi được trả lời. Tổng độ sâu của các hàng đợi khác nhau có thể có ích, còn cộng các giá trị vốn mô tả cùng một nguồn bị thu trùng có thể gây hiểu nhầm.

## 12. Quy trình kiểm tra một metric từ nguồn tới giao diện

### Bước 1: viết ngữ nghĩa nguồn

Ví dụ: “mỗi lần checkout hoàn tất, tăng số sự kiện thêm một”, hoặc “đọc số phần tử đang chờ tại thời điểm hiện tại”.

### Bước 2: xác định nơi và kiểu gửi

Kiểm tra client, check hoặc API. Với DogStatsD, đọc ký hiệu kiểu; với integration, đối chiếu phương thức và cấu hình thu thập.

### Bước 3: xác định biến đổi

Có cộng trong cửa sổ, lấy giá trị cuối, chuẩn hóa theo giây, tính chênh lệch hay sinh nhiều metric không? Có reset, sampling hoặc bộ lọc nào ảnh hưởng không?

### Bước 4: xem metadata và dữ liệu thực tế

Kiểm tra kiểu metric, đơn vị, tag và timestamp tại Datadog. Nếu tên và kiểu khác dự kiến, quay lại cơ chế pipeline thay vì sửa nhãn ngay.

### Bước 5: đọc truy vấn

Kiểm tra bộ lọc, nhóm, rollup, phép tổng hợp và modifier. Viết thành câu: “biểu đồ này đang hiển thị cái gì, trên tập nguồn nào, trong khoảng nào?”.

### Bước 6: đối chiếu bằng một phép thử nhỏ

Tạo dữ liệu lab có số lượng và thời điểm biết trước, dùng tên metric riêng cùng tập tag ổn định. Chờ qua cửa sổ phù hợp rồi kiểm tra kết quả.

Không thử thay kiểu của một metric production đang được nhiều dashboard hoặc monitor sử dụng chỉ để xem biểu đồ thay đổi ra sao.

## 13. Phép thử cùng số đầu vào, khác ý nghĩa

Giả sử trong một cửa sổ 10 giây, cùng ngữ cảnh tag nhận ba số 2, 3 và 5.

| Cách gửi | Cách hiểu | Kết quả khái niệm |
| --- | --- | --- |
| Counter | Ba lượng sự kiện tăng thêm | Tổng 10, rate 1 sự kiện/giây trong ví dụ |
| Gauge | Ba phép đo cùng một giá trị trạng thái | Giá trị cuối 5 theo cơ chế gauge đang xét |
| Histogram | Ba quan sát của một đại lượng | Có 3 quan sát, trung bình khoảng 3,33 và các kết quả khác theo cấu hình |
| Distribution | Ba quan sát của một phân bố | Dữ liệu phục vụ các phép tổng hợp phân bố theo cơ chế hỗ trợ |

Bảng cho thấy chỉ nhìn ba con số không đủ để biết nên cộng, lấy giá trị cuối hay xem chúng là phân bố.

Với histogram, `.count` liên quan 3 quan sát, không phải tổng giá trị 10. Đây là khác biệt quan trọng khi phân biệt số request với tổng thời lượng.

Trong một phép thử thực tế, ranh giới flush có thể khiến dữ liệu rơi vào nhiều cửa sổ. Ghi thời gian và đối chiếu phạm vi thay vì giả định tất cả gói luôn nằm trong một cửa sổ bạn chọn.

## 14. Những lỗi diễn giải thường gặp

| Nhận định | Vấn đề | Cách sửa lập luận |
| --- | --- | --- |
| Gửi counter nên UI phải ghi COUNT | Bỏ qua chuẩn hóa của kênh gửi | Xem ánh xạ của đúng pipeline |
| Metric có `.count` nên giá trị là tổng nguyên bản | Tên không quyết định đơn vị truy vấn | Đọc kiểu và modifier |
| Gauge độ trễ có thể dùng tính P95 mọi request | Dữ liệu có thể chỉ giữ giá trị cuối | Thu thập phân bố phù hợp |
| Cộng các snapshot `_total` là tổng sự kiện | Nhầm tích lũy với increment | Xử lý delta, thời gian và reset đúng |
| Đổi metadata là sửa được nguồn gửi sai | Chưa sửa ngữ nghĩa và dữ liệu đã mất | Sửa pipeline và kiểm chứng dữ liệu mới |
| Không group theo ID thì không có cardinality cao | Tag vẫn có thể đã được thu thập | Kiểm tra tập chiều tại nguồn |
| as_count khôi phục mọi request gốc | Chỉ có dữ liệu đã được thu thập và tổng hợp | Xác định giới hạn và dữ liệu thiếu |

Một metric cùng tên bị nhiều nguồn gửi với kiểu hoặc ngữ nghĩa khác nhau sẽ rất khó diễn giải. Quy ước tên và hợp đồng dữ liệu cần được quản lý cùng với instrumentation.

## 15. Kiểm soát thay đổi kiểu và chi phí

Trước khi đổi cách gửi, kiểm kê các dashboard, monitor và truy vấn phụ thuộc. Một thay đổi từ gauge sang cơ chế phân bố hoặc đổi histogram có thể làm xuất hiện bộ metric và cách tổng hợp khác.

Dữ liệu lịch sử không tự có lại các quan sát đã không được lưu. Không so một metric trước thay đổi và sau thay đổi như thể chúng có cùng hợp đồng dữ liệu nếu ngữ nghĩa đã khác.

Đánh giá mức sử dụng dựa trên loại dữ liệu, số tổ hợp tag, các metric được sinh và cấu hình sản phẩm. Một histogram gửi từ một tên ban đầu có thể tạo nhiều kết quả; một distribution có cơ chế khác. Không chỉ đếm số tên trong mã nguồn để suy ra chi phí.

Khi thử, dùng phạm vi nhỏ, không gắn user ID hoặc request ID vào mọi metric và ghi mốc chuyển đổi rõ ràng.

## 16. Bài tập thực hành tư duy

Bạn nhận ba biểu đồ:

1. Metric `checkout.requests` được gửi bằng DogStatsD counter, UI ghi RATE và giá trị khoảng 20.
2. Metric `checkout.duration_ms.count` có chữ count nhưng biểu đồ dùng đơn vị mỗi giây.
3. Metric `queue_depth` được ứng dụng gửi bằng counter sau mỗi lần đọc số phần tử hiện tại.

Hãy trả lời:

- Với mỗi trường hợp, cần hỏi thêm gì về kiểu gửi, cửa sổ và truy vấn?
- Khi nào giá trị 20 có nghĩa khoảng 20 request/giây thay vì 20 request cả khoảng?
- Vì sao `.count` của histogram không phải tổng các giá trị độ trễ?
- Metric thứ ba sai ở ngữ nghĩa nào và nên được thiết kế lại ra sao?
- Bạn sẽ tạo phép thử nhỏ nào để xác nhận mà không sửa metric production?

Bài làm đạt yêu cầu khi tách được tên, kiểu nguồn, biến đổi và cách biểu diễn; không đổi nhãn giao diện như cách sửa duy nhất.

## 17. Tự kiểm tra

1. Năm lớp cần đọc để hiểu một metric là gì?
2. Vì sao kiểu gửi DogStatsD counter có thể thành RATE trong Datadog?
3. Gauge, counter và histogram hiểu ba số 2, 3, 5 khác nhau thế nào?
4. Vì sao một histogram có thể sinh nhiều metric với ngữ nghĩa khác nhau?
5. Phân vị cục bộ khác phân vị của toàn bộ tập request ra sao?
6. Count/rate modifier có giới hạn gì khi dữ liệu nguồn là cumulative gauge?
7. Kiểu metric, đơn vị và hình thức biểu đồ khác nhau như thế nào?
8. Vì sao cần kiểm tra ranh giới cửa sổ khi đối chiếu số liệu lab?
9. Đổi cách gửi có thể ảnh hưởng lịch sử, monitor và mức sử dụng ra sao?

Hãy viết câu trả lời dưới dạng “nguồn có nghĩa gì, gửi thế nào, biến đổi gì và truy vấn đang trả gì”. Khi bốn phần đó rõ ràng, bạn có thể đọc dữ liệu metrics trong Datadog mà không bị tên gọi hoặc nhãn hiển thị dẫn đến kết luận sai.
