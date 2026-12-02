# Histogram tại Agent và distribution tổng hợp trên hệ thống

Độ trễ request không được mô tả đầy đủ bằng một giá trị trung bình. Người dùng có thể gặp một nhóm request rất chậm dù phần lớn request vẫn nhanh. Các dữ liệu phân bố giúp quan sát tình huống này, nhưng cần biết phép tổng hợp diễn ra ở đâu và thông tin nào còn được giữ sau tổng hợp.

Trong Datadog, histogram qua DogStatsD được Agent tổng hợp tại nơi thu thập thành các số liệu thống kê. Distribution dùng cấu trúc biểu diễn phân bố có thể hợp nhất để hỗ trợ tổng hợp ở phía nền tảng trên nhiều nguồn. Khác biệt này quyết định cách đọc percentile toàn service, toàn region hoặc toàn hệ thống.

Điều cần nhớ ngay từ đầu: **trung bình các p95 cục bộ không tạo ra p95 toàn hệ thống**. Muốn có percentile của tập quan sát gộp, cần dữ liệu phân bố và cơ chế hợp nhất phù hợp.

## 1. Phân bố trả lời câu hỏi gì?

Giả sử có các độ trễ:

```text
100 ms, 100 ms, 100 ms, 100 ms, 1000 ms
```

Trung bình là 280 ms, nhưng không request nào trong tập có độ trễ 280 ms. Bốn request nhanh và một request chậm có thể tạo trải nghiệm rất khác với năm request đều mất 280 ms.

Các thống kê giúp nhìn những khía cạnh khác nhau:

| Thống kê | Câu hỏi |
| --- | --- |
| Count | Có bao nhiêu quan sát? |
| Sum | Tổng các giá trị quan sát là bao nhiêu? |
| Average | Trung bình mỗi quan sát bao nhiêu? |
| Min/Max | Biên nhỏ nhất/lớn nhất được quan sát? |
| Percentile | Một tỷ lệ quan sát nằm dưới ngưỡng nào theo quy tắc tính? |

Percentile như p95 hoặc p99 giúp nhìn phần đuôi phân bố. Chúng vẫn cần được đọc cùng số mẫu, phạm vi và thời gian. Với vài request, một percentile cao có thể rất dao động và không đủ để mô tả xu hướng bền vững.

## 2. Histogram qua DogStatsD: tổng hợp ở Agent

### 2.1. Luồng hoạt động

```mermaid
flowchart LR
    O[Các quan sát tại nguồn] --> H[DogStatsD histogram]
    H --> A[Agent gom theo ngữ cảnh và khoảng xử lý]
    A --> S[Thống kê cục bộ: avg, count, max, percentile được cấu hình]
    S --> D[Datadog lưu và truy vấn các metric thống kê]
```

Ứng dụng gửi từng giá trị đến Agent theo loại histogram. Agent gom các quan sát của ngữ cảnh tương ứng trong khoảng xử lý rồi tính các thống kê được cấu hình.

Ví dụ thông điệp:

```text
learning.request.duration.hist:120|h|#env:lab,service:learning-checkout-api
```

`120` là độ trễ theo đơn vị đã thống nhất trong hợp đồng, ở đây là mili giây. `h` chọn histogram. Tên metric không tự chứng minh đơn vị; ứng dụng và truy vấn phải dùng cùng quy ước.

### 2.2. Những metric thống kê có thể xuất hiện

Tùy cấu hình histogram của Agent, các kết quả thường có hậu tố như:

```text
learning.request.duration.hist.avg
learning.request.duration.hist.count
learning.request.duration.hist.max
learning.request.duration.hist.median
learning.request.duration.hist.95percentile
```

Không mặc định mọi hậu tố đều được bật trong mọi Agent. Cần xem cấu hình hiệu lực và dữ liệu thực tế.

Một phần cấu hình minh họa ở phạm vi Agent:

```yaml
histogram_aggregates:
  - max
  - median
  - avg
  - count

histogram_percentiles:
  - "0.95"
```

Các tùy chọn này thuộc cơ chế histogram được Agent hỗ trợ và có thể ảnh hưởng nhiều histogram trên Agent, không chỉ metric ví dụ. Cần kiểm tra phạm vi trước khi thay đổi.

### 2.3. Count cần đọc đúng cách biểu diễn

Histogram count mô tả số quan sát trong quá trình tổng hợp, nhưng metric `.count` của đường DogStatsD histogram có thể được chuẩn hóa dưới dạng rate trong Datadog. Không đọc một giá trị nhỏ trên biểu đồ thành tổng request nếu đang xem tốc độ.

Khi cần số lượng theo khoảng, dùng phép biểu diễn count/rate phù hợp với loại dữ liệu thực tế. Giữ cùng cửa sổ và phạm vi khi đối chiếu count với các thống kê khác.

### 2.4. Phần thông tin đã bị rút gọn

Sau khi chỉ còn avg, max và một số percentile cục bộ, không thể tái tạo đầy đủ mọi giá trị đầu vào. Nhiều tập quan sát khác nhau có thể có một số thống kê giống nhau.

Điều này không làm histogram vô dụng. Nó phù hợp khi cần các thống kê cục bộ theo nguồn hoặc ngữ cảnh đã biết. Giới hạn xuất hiện khi muốn tính một thống kê mới trên tập gộp từ các nguồn mà chỉ còn các kết quả rút gọn.

## 3. Distribution: giữ biểu diễn phân bố có thể hợp nhất

### 3.1. Luồng hoạt động

```mermaid
flowchart LR
    A[Quan sát từ nguồn A] --> SA[Biểu diễn phân bố]
    B[Quan sát từ nguồn B] --> SB[Biểu diễn phân bố]
    SA --> D[Datadog hợp nhất theo phạm vi truy vấn]
    SB --> D
    D --> P[Thống kê của tập gộp, gồm percentile được hỗ trợ]
```

Distribution sử dụng biểu diễn phân bố có thể hợp nhất, thay vì chỉ gửi một p95 đã tính xong ở từng Agent. Trong Datadog, cơ chế này dựa trên sketch như DDSketch để biểu diễn phân bố gọn và hỗ trợ các phép tổng hợp tương ứng.

Đây không phải lời hứa giữ từng request nguyên vẹn như một dòng log. Percentile là kết quả từ cấu trúc tổng hợp và có đặc điểm xấp xỉ của cơ chế được dùng.

Ví dụ thông điệp:

```text
learning.request.duration.dist:120|d|#env:lab,service:learning-checkout-api
```

`d` chọn distribution. Metric histogram và distribution trong bài dùng tên khác nhau để tránh phát các loại không tương thích dưới cùng một tên.

### 3.2. Câu hỏi distribution giúp trả lời

Có thể cần các câu hỏi như:

- p95 của mọi request thuộc checkout trong production là bao nhiêu?
- p99 của một region có khác các region còn lại không?
- Hai nhóm phiên bản có phân bố độ trễ khác nhau không?
- Mức trung bình và số quan sát của cùng phạm vi là bao nhiêu?

Những khả năng tổng hợp và percentile cần được bật/cấu hình theo metric và tính năng được hỗ trợ. Không mặc định mọi distribution mới đều đã có mọi percentile mong muốn trong truy vấn.

### 3.3. Tags quyết định tập được hợp nhất

Một truy vấn không group by host có thể cần phân bố gộp qua các nguồn phù hợp. Một truy vấn group by region tạo các tập riêng theo region.

Việc hợp nhất chỉ có ý nghĩa khi các quan sát có cùng hợp đồng: cùng đại lượng, đơn vị, mốc bắt đầu/kết thúc và ý nghĩa thao tác. Distribution không sửa được trường hợp một nguồn gửi giây còn nguồn khác gửi mili giây.

Các tag được giữ và có thể sử dụng để phân tích cũng phụ thuộc cấu hình dữ liệu. Cần xác nhận các chiều cần truy vấn có sẵn theo cách metric đang được quản lý.

## 4. Ví dụ hai nguồn: vì sao trung bình p95 sai?

Giả sử trong cùng một khoảng, có hai nguồn:

| Nguồn | Số request | Độ trễ của từng request | p95 cục bộ |
| --- | --- | --- | --- |
| A | 1.000 | Mỗi request 100 ms | 100 ms |
| B | 50 | Mỗi request 1.000 ms | 1.000 ms |

Tổng cộng có 1.050 request, trong đó 1.000 request nhanh và 50 request chậm.

### 4.1. Trung bình không trọng số

```text
(100 + 1000) / 2 = 550 ms
```

550 ms là trung bình của hai kết quả p95 cục bộ. Nó không phải p95 của 1.050 request.

### 4.2. Lấy giá trị lớn nhất

```text
max(100, 1000) = 1000 ms
```

Đây là p95 cục bộ lớn nhất trong hai nguồn. Nó có thể giúp phát hiện một nhóm xấu, nhưng không phải định nghĩa p95 toàn hệ thống.

### 4.3. Trung bình có trọng số của p95

```text
(1000 × 100 + 50 × 1000) / 1050 ≈ 142,86 ms
```

Kết quả vẫn không phải p95 toàn hệ thống. Gắn trọng số vào percentile không khôi phục được phân bố gốc.

Trong ví dụ đặc biệt này, các giá trị cục bộ đều đồng nhất nên con số trên cũng bằng trung bình độ trễ toàn bộ request. Trung bình và percentile vẫn là hai thống kê khác nhau.

### 4.4. Percentile của tập gộp

Nếu dùng quy ước nearest-rank để minh họa trên toàn bộ tập đã sắp xếp:

```text
Vị trí p95 = ceil(0,95 × 1050) = 998
Vị trí p99 = ceil(0,99 × 1050) = 1040
```

1.000 vị trí đầu có giá trị 100 ms. Vì vậy p95 minh họa là 100 ms, còn p99 là 1.000 ms.

Các thuật toán hoặc cấu trúc xấp xỉ có thể có cách ước lượng khác ở ranh giới, nhưng kết luận cốt lõi giữ nguyên: percentile của tập gộp không được tính bằng trung bình các percentile cục bộ.

Distribution giữ thông tin phân bố có khả năng hợp nhất để tính thống kê trên tập được chọn. Các metric p95 cục bộ đã rút gọn không cung cấp cùng khả năng đó.

## 5. Những thống kê nào có thể gộp?

| Dữ liệu cục bộ | Cách gộp có thể có ý nghĩa | Điều kiện cần nhớ |
| --- | --- | --- |
| Count | Cộng số lượng của các tập độc lập | Cùng phạm vi thời gian, không đếm lặp, hiểu count/rate |
| Sum | Cộng tổng giá trị | Cùng đơn vị và các tập không chồng lấn ngoài ý định |
| Min | Lấy min của các min | Bao phủ đúng tập quan sát |
| Max | Lấy max của các max | Bao phủ đúng tập quan sát |
| Average | Trung bình có trọng số theo số quan sát | Có count phù hợp, cùng cửa sổ và ngữ nghĩa |
| Percentile/median | Không có công thức trung bình đơn giản | Cần phân bố hoặc biểu diễn có khả năng hợp nhất phù hợp |

Ngay cả phép gộp hợp lệ về toán học cũng cần đúng nguồn dữ liệu. Nếu hai Agent cùng đo một tập request, cộng count sẽ đếm lặp. Nếu dùng các cửa sổ khác nhau, trọng số có thể không tương ứng.

Với metric `.count` đã được chuẩn hóa theo tốc độ, cần chuyển hoặc sử dụng nó nhất quán theo phạm vi thời gian. Không kết hợp một số đếm thô với một rate như thể chúng là cùng đơn vị.

## 6. So sánh histogram tại Agent và distribution

| Tiêu chí | Histogram qua DogStatsD tại Agent | Distribution |
| --- | --- | --- |
| Nơi rút gọn chính | Agent tính các thống kê cục bộ theo cấu hình | Dùng biểu diễn phân bố có thể hợp nhất và tổng hợp phía nền tảng |
| Dữ liệu người dùng thường thấy | Các metric hậu tố avg/count/max/percentile được bật | Metric distribution với các phép tổng hợp được hỗ trợ |
| Percentile qua nhiều nguồn | Không suy ra bằng trung bình percentile cục bộ | Có thể tính trên tập gộp theo khả năng và cấu hình |
| Câu hỏi cục bộ | Phù hợp để xem thống kê của nguồn/ngữ cảnh | Có thể phân nhóm theo các chiều khả dụng |
| Thông tin từng request | Không giữ đầy đủ như logs/traces | Cũng không phải bản ghi đầy đủ từng request |
| Tác động của tag | Tạo các ngữ cảnh thống kê riêng | Tạo các ngữ cảnh và chiều phân tích của phân bố |
| Lựa chọn percentile | Liên quan cấu hình histogram tại Agent | Liên quan cấu hình và khả năng percentile của distribution |

Việc chọn không chỉ dựa trên tên gọi. Cần biết có phải tính percentile toàn service, cần phân nhóm gì, có dữ liệu sẵn ở đâu và cách sử dụng được quản lý trong tài khoản.

## 7. Không nhầm với histogram của Prometheus

Từ histogram xuất hiện trong nhiều hệ thống nhưng không luôn có cùng cách biểu diễn.

- DogStatsD histogram trong bài tổng hợp thành các thống kê tại Agent.
- Histogram cổ điển của Prometheus thường xuất các bucket cùng sum/count.
- Một integration OpenMetrics có thể chuyển hoặc thu các thành phần theo cấu hình được hỗ trợ.
- Distribution Datadog sử dụng cơ chế phân bố có thể hợp nhất để phục vụ các phép tổng hợp tương ứng.

Nếu đọc dữ liệu từ exporter, cần kiểm tra integration chuyển loại và tên ra sao. Không coi việc nguồn có từ histogram là bằng chứng Datadog đã có distribution toàn hệ thống hoặc percentile gộp.

Tương tự, một gauge tên `p95_latency` chỉ là giá trị percentile đã tính ở nguồn nếu được gửi như gauge. Nó không biến thành phân bố gốc.

## 8. Truy vấn và cách đặt tên rõ ràng

### 8.1. Với histogram cục bộ

Một truy vấn dạng:

```text
avg:learning.request.duration.hist.95percentile{env:lab,service:learning-checkout-api}
```

đang lấy trung bình các chuỗi percentile cục bộ khớp phạm vi theo cách truy vấn xử lý. Không đặt tiêu đề kết quả là “p95 toàn service” nếu đó là điều không được tính.

Có thể dùng phân nhóm theo nguồn hoặc tag phù hợp để quan sát nguồn nào có p95 cục bộ xấu. Đặt tên widget nói rõ thống kê đang xem, chẳng hạn “p95 cục bộ theo nguồn”.

### 8.2. Với distribution

Nếu percentile tương ứng đã được bật và có thể truy vấn, ví dụ:

```text
p95:learning.request.duration.dist{env:lab,service:learning-checkout-api}
```

Với các tag region khả dụng, có thể phân nhóm:

```text
p95:learning.request.duration.dist{env:prod,service:checkout-api} by {region}
```

Các tên là minh họa, phải dùng metric thực sự tồn tại. Xác nhận phạm vi, chiều tag và cửa sổ đang được chọn trong dữ liệu.

### 8.3. Không lấy trung bình các điểm p95 theo phút để tính p95 cả giờ

Vấn đề không chỉ xảy ra giữa các host. Mỗi phút có số request và phân bố khác nhau. Trung bình các p95 từng phút không tạo p95 của mọi request trong cả giờ.

Cần dùng khả năng tổng hợp phân bố với cửa sổ phù hợp và hiểu truy vấn/rollup thực tế. Một đường p95 hiển thị theo thời gian không tự cho phép dùng trung bình các điểm trên đường làm percentile của toàn khoảng.

### 8.4. Kiểm tra số mẫu cùng percentile

p99 từ vài quan sát có thể chủ yếu phản ánh một trường hợp hiếm và thay đổi mạnh giữa các khoảng. Xem count hoặc lưu lượng tương ứng để biết quy mô.

Không so sánh hai version chỉ bằng p95 khi một nhóm có vài request còn nhóm kia có hàng nghìn request với loại công việc khác nhau.

## 9. Thiết kế nguồn quan sát thống nhất

Trước khi gửi histogram hoặc distribution, xác định:

| Câu hỏi | Ví dụ quyết định |
| --- | --- |
| Bắt đầu đo ở đâu? | Khi nhận request hay khi bắt đầu xử lý sau queue? |
| Kết thúc ở đâu? | Trước khi gửi response hay sau một mốc khác? |
| Đơn vị gì? | Mili giây, giữ nhất quán ở mọi nguồn |
| Một quan sát là gì? | Mỗi request người dùng hay mỗi lần gọi phụ thuộc? |
| Retry được tính thế nào? | Mỗi lần thử riêng hoặc thời lượng tổng, tùy đại lượng |
| Tag nào cần? | Service, môi trường, route chuẩn hóa, region nếu đúng nguồn |
| Mẫu nào bị bỏ? | Có chính sách lựa chọn trước khi gửi hay mất gói không? |

Hai bộ phân bố khác hợp đồng không nên được gộp chỉ vì cùng có đơn vị thời gian. Thời lượng từng lần gọi dependency khác với tổng thời gian request bao gồm retry.

Không mặc định mọi loại metric hỗ trợ cùng cơ chế sample rate của thư viện hoặc giao thức. Khi giảm quan sát trước khi gửi, cần hiểu loại dữ liệu, tính đại diện và ảnh hưởng lên count/percentile theo khả năng được hỗ trợ.

## 10. Cardinality và chi phí

Histogram có thể tạo nhiều metric thống kê từ một tên đầu vào, nhân theo các ngữ cảnh. Distribution có một tên đầu vào nhưng vẫn có các phép tổng hợp, percentile và chiều tag ảnh hưởng cách sử dụng được ghi nhận.

Không kết luận “một tên distribution luôn chỉ tính như một metric” hoặc “histogram luôn rẻ hơn” mà chưa xem cấu hình và báo cáo sử dụng thực tế.

Các điểm cần quản lý:

- Chỉ bật những thống kê/percentile cần dùng.
- Giữ tập tag có mục đích và tránh định danh từng request.
- Chuẩn hóa route thay vì dùng URL chứa mã riêng.
- Kiểm tra dữ liệu cùng một quan sát có bị gửi trùng nhiều tuyến không.
- Theo dõi thay đổi số chuỗi hoặc khối lượng khi mở rộng.
- Ghi chủ sở hữu và lý do tồn tại của metric.

Sketch giúp biểu diễn phân bố gọn hơn danh sách raw observations, nhưng không làm cardinality của tag biến mất. Một request ID mới ở mỗi quan sát vẫn là một thiết kế khó quản lý cho metric.

## 11. Bài thực hành đối chiếu hai cách thu thập

Trong môi trường lab được phép, có thể gửi cùng một tập quan sát vào hai metric khác tên để so sánh cơ chế. Đây là phép thử có thời hạn, cần hiểu nó tạo dữ liệu ở cả hai tuyến.

Mô tả logic bằng mã giả:

```text
for each synthetic_duration_ms:
    send histogram(
        name = learning.request.duration.hist,
        value = synthetic_duration_ms,
        tags = [env:lab, service:learning-checkout-api, source_group:a]
    )

    send distribution(
        name = learning.request.duration.dist,
        value = synthetic_duration_ms,
        tags = [env:lab, service:learning-checkout-api, source_group:a]
    )
```

Đây là mã giả, không phải API của một thư viện cụ thể. Chọn thư viện hoặc cách gửi DogStatsD tương thích với môi trường.

### Bước 1: kiểm tra một nhóm nhỏ

Gửi một số giá trị hữu hạn, giữ đơn vị và tag thống nhất. Xác nhận Agent nhận, metric histogram hậu tố xuất hiện và distribution có dữ liệu.

Nếu không thấy percentile distribution, kiểm tra cấu hình khả năng percentile thay vì đổi loại metric tùy ý.

### Bước 2: tạo hai nhóm có lưu lượng khác nhau

Dùng hai giá trị `source_group` hữu hạn, chẳng hạn A có nhiều quan sát nhanh, B có ít quan sát chậm. Giữ thời gian thử có thể so sánh và tránh gửi quá dồn làm mất gói UDP ngoài dự kiến.

`source_group` chỉ phục vụ bài học và có tập giá trị nhỏ. Không tạo một tag mới cho mỗi quan sát.

### Bước 3: xem kết quả cục bộ và gộp

- Xem percentile histogram theo nhóm.
- Tính thử trung bình các percentile và nêu chính xác nó là thống kê gì.
- Xem percentile distribution với cùng phạm vi, có và không phân nhóm.
- Đối chiếu count/lưu lượng phù hợp.

Nếu các khoảng flush hoặc cửa sổ không đồng nhất, ghi rõ giới hạn của so sánh. Một thí nghiệm chia dữ liệu sang nhiều khoảng không tương đương với một tập tĩnh duy nhất trên giấy.

### Bước 4: kiểm tra tổng hợp theo thời gian

Đổi khoảng xem và quan sát cách kết quả được hiển thị. Giải thích vì sao trung bình các điểm p95 không tự trở thành p95 cả khoảng.

### Bước 5: kết thúc phép so sánh

Dừng nguồn thử và ghi metric nào sẽ tiếp tục được dùng cho mục tiêu thật. Tránh duy trì hai tuyến trùng nhau lâu dài nếu chỉ cần một để trả lời câu hỏi vận hành.

## 12. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Lấy trung bình p95 cục bộ rồi đặt tên p95 toàn hệ thống | Đọc sai trải nghiệm của tập request | Dùng phân bố hợp nhất hoặc đặt tên đúng thống kê đang xem |
| Lấy max p95 làm p95 toàn service | Nhầm nhóm xấu nhất với percentile toàn bộ | Tách hai câu hỏi và hai widget |
| Quên count hoặc rate của histogram | Hiểu sai số quan sát | Kiểm tra kiểu và phép biểu diễn theo khoảng |
| Gửi giây và mili giây cùng tên | Phân bố không còn cùng đơn vị | Chuẩn hóa hợp đồng nguồn |
| Gộp request duration với từng retry attempt | Trộn hai đại lượng | Tên và điểm đo tách rõ |
| Có từ histogram nên mặc định là distribution | Kỳ vọng sai về khả năng gộp | Kiểm tra kiểu nguồn, integration và dữ liệu đích |
| Percentile không thấy nên đổi metric thành gauge | Mất nghĩa phân bố | Kiểm tra cấu hình, tên và khả năng percentile |
| Dùng trace ID làm tag của từng quan sát | Cardinality tăng mạnh | Giữ định danh ở logs/traces theo mục đích |
| So hai nhóm có số mẫu rất khác nhưng bỏ qua lưu lượng | Kết luận thiếu bối cảnh | Xem count, loại request và độ ổn định theo thời gian |

## 13. Tự kiểm tra kiến thức

1. Agent đã giữ lại những gì sau khi xử lý histogram theo cấu hình?
2. Vì sao hai p95 không đủ để tính p95 của tập gộp?
3. Khi nào trung bình các average cục bộ có thể gộp đúng và cần thông tin gì?
4. Distribution giúp giữ khả năng tổng hợp nào, và vì sao nó vẫn không phải log từng request?
5. Có cần hiểu cửa sổ thời gian ngay cả khi dùng distribution không?
6. Vì sao count, tỷ lệ traffic và đơn vị phải được xem cùng percentile?
7. Histogram DogStatsD khác histogram bucket của Prometheus ở điểm nào?
8. Một tên metric distribution có làm mọi ảnh hưởng của cardinality biến mất không?

Người học hoàn thành bài khi chọn được cách thu thập theo câu hỏi cần trả lời và đặt tên thống kê đúng với phép tính thực tế. Histogram tại Agent và distribution đều có giá trị, nhưng chỉ dữ liệu phân bố cùng cơ chế hợp nhất phù hợp mới hỗ trợ percentile của tập quan sát trên toàn phạm vi hệ thống đã chọn.