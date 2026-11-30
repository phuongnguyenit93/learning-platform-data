# Cảnh báo tỷ lệ lỗi bằng as_count và đúng thứ tự tổng hợp

Khi muốn cảnh báo “hơn 5% request bị lỗi trong 5 phút”, đại lượng cần tính thường là **tổng request lỗi chia tổng request trong cùng cửa sổ và phạm vi**. Lấy trung bình tỷ lệ lỗi của từng phút có thể cho kết quả rất khác, đặc biệt khi lưu lượng biến động.

Trong Datadog, `as_count()` không chỉ là một nhãn hiển thị. Khi xuất hiện trong phép toán của monitor, nó liên quan tới đường đánh giá có thứ tự tổng hợp khác. Bài này giải thích cách dùng nó để tạo tỷ lệ theo số request, đọc truy vấn và kiểm chứng kết quả. Mọi metric, dịch vụ, ngưỡng và số liệu minh họa đều là giả định; bài không tạo monitor hoặc gửi thông báo thật.

## 1. Định nghĩa điều cần đo trước khi viết phép chia

Giả sử cần đo tỷ lệ request checkout thất bại trong một cửa sổ W:

```text
E_W = số request lỗi thuộc phạm vi trong W.
N_W = tổng số request thuộc cùng phạm vi trong W.

Tỷ lệ lỗi R_W = E_W / N_W, khi N_W > 0.
Phần trăm lỗi = 100 × R_W.
```

Với định nghĩa này, request lỗi là một tập con của tổng request. Tử số và mẫu số phải nói về cùng đơn vị: cùng loại request, môi trường, dịch vụ, resource nếu có, cách đếm và mốc thời gian sự kiện.

Những câu hỏi cần thống nhất:

- Đang đếm mỗi lần thử hay giao dịch nghiệp vụ sau mọi retry?
- Request lỗi được xác định bởi HTTP status, exception, timeout hay kết quả nghiệp vụ?
- Một request có thể được ghi nhận lỗi nhiều lần không?
- Tổng request được ghi lúc bắt đầu hay lúc hoàn tất?
- Những request nào bị loại khỏi cả tử số lẫn mẫu số, chẳng hạn health check?

Ví dụ, một checkout retry ba lần rồi thành công có thể có ba lần thử nhưng chỉ một kết quả nghiệp vụ cuối. Nếu tử số đếm lỗi từng lần thử còn mẫu số đếm giao dịch cuối, phép chia chưa có ý nghĩa tỷ lệ request lỗi như đã đặt ra.

Một hợp đồng thu thập dễ kiểm tra là: mỗi request hoàn tất tạo đúng một lần tăng tổng request; nếu request đó được phân loại lỗi, tăng thêm đúng một lần cho metric lỗi, với cùng tag cần thiết. Hệ thống thật có thể có thiết kế khác, nhưng phải giải thích được quan hệ giữa hai nguồn.

### 1.1. Mẫu số là tổng request, không chỉ request thành công

Nếu có metric thành công S và lỗi E, đồng thời chúng phân loại đầy đủ, không chồng lấp các request cần xét:

```text
Tổng request = S + E.
Tỷ lệ lỗi = E / (S + E).
```

`E / S` đo số lỗi tương đối với số thành công, không phải tỷ lệ lỗi trong tổng request. Khi S rất nhỏ, nó có thể vượt 100% dù mỗi request chỉ lỗi một lần. Trước khi chỉnh ngưỡng, kiểm tra mẫu số có đúng tổng thể cần bảo vệ không.

## 2. Vì sao trung bình tỷ lệ từng khoảng có thể sai mục tiêu?

Giả sử 5 phút có các **số đếm theo từng phút**, cùng một dịch vụ và cùng cách phân loại:

| Phút | Request lỗi E | Tổng request N | Tỷ lệ lỗi của phút |
|---|---:|---:|---:|
| 1 | 1 | 10 | 10% |
| 2 | 1 | 10 | 10% |
| 3 | 1 | 10 | 10% |
| 4 | 1 | 10 | 10% |
| 5 | 1 | 1.000 | 0,1% |

Đây là bảng minh họa đã quy đổi về số request trong từng khoảng, không phải giá trị RATE thô được gửi lên Datadog.

### 2.1. Tổng lỗi chia tổng request

```text
Tổng lỗi = 1 + 1 + 1 + 1 + 1 = 5.
Tổng request = 10 + 10 + 10 + 10 + 1.000 = 1.040.

R = 5 / 1.040 ≈ 0,00480769 ≈ 0,4808%.
```

Kết quả trả lời: trong 1.040 request của toàn cửa sổ, có 5 request lỗi.

### 2.2. Trung bình năm tỷ lệ

```text
(10% + 10% + 10% + 10% + 0,1%) / 5 = 8,02%.
```

Kết quả này cho mỗi phút cùng trọng số, dù phút cuối có nhiều request hơn một trăm lần so với mỗi phút đầu. Nó trả lời câu hỏi khác: trung bình các tỷ lệ theo phút là bao nhiêu?

Nếu ngưỡng là 5%, hai cách tính có thể dẫn tới quyết định cảnh báo khác nhau. Cả hai phép toán đều có thể hợp lệ cho một mục tiêu được định nghĩa rõ, nhưng không thể thay thế cho nhau khi yêu cầu là tỷ lệ theo tổng request của cửa sổ.

### 2.3. Tổng các tỷ lệ còn khác nữa

```text
10% + 10% + 10% + 10% + 0,1% = 40,1%.
```

Đây không phải tỷ lệ lỗi toàn cửa sổ. Tổng phần trăm của nhiều khoảng phụ thuộc số khoảng và cách chia dữ liệu. Đổi rollup có thể thay số thành phần trong phép tổng này mà không thay số request thật.

Một cách viết tương đương cho tỷ lệ toàn cửa sổ là trung bình có trọng số theo lưu lượng:

```text
R_W = Σ [(N_i / ΣN_i) × (E_i / N_i)]
    = ΣE_i / ΣN_i.
```

Công thức trên chỉ áp dụng với những khoảng và mẫu số hợp lệ trong tập đang xét. Nó giúp thấy trọng số cần đến từ request, không chỉ từ số điểm hiển thị trên đồ thị.

## 3. Hai đường đánh giá của Datadog

Tài liệu Datadog phân biệt đường đánh giá thông thường với đường có `as_count()`. Trong ví dụ phép chia, đường thông thường tính tỷ lệ rồi tổng hợp; đường `as_count` tổng hợp các thành phần trước rồi chia. Monitor có ít nhất một modifier `as_count()` sử dụng đường đánh giá riêng này. [as_count() trong Monitor Evaluations](https://docs.datadoghq.com/monitors/guide/as-count-in-monitor-evaluations/)

Mô hình để đọc ý nghĩa:

```text
Đường thông thường, ví dụ với sum theo thời gian:
Σ (E_i / N_i)

Đường as_count cho tỷ lệ theo cửa sổ:
(Σ E_i) / (Σ N_i)
```

Nếu đổi phép tổng hợp thời gian sang average ở đường thông thường, kết quả tương ứng là trung bình các tỷ lệ được tính, không tự trở thành tỷ lệ theo số request. Vì thế, chỉ đổi `sum` thành `avg` trên một biểu thức chia chưa chắc sửa đúng mục tiêu.

Với `as_count()`, tài liệu Datadog hướng dẫn dùng tổng hợp thời gian `sum` cho trường hợp này; các phương thức khác không được dùng thay tùy ý. [Tổng hợp phù hợp với as_count](https://docs.datadoghq.com/monitors/guide/as-count-in-monitor-evaluations/)

Có thể hình dung thứ tự mong muốn:

```mermaid
flowchart LR
    E[Metric số request lỗi] --> ES[Tổng lỗi trong W và phạm vi]
    N[Metric tổng request] --> NS[Tổng request trong cùng W và phạm vi]
    ES --> D[Chia tổng lỗi cho tổng request]
    NS --> D
    D --> R[Tỷ lệ dạng 0 đến 1 khi định nghĩa hợp lệ]
    R --> A[So sánh với ngưỡng cùng thang số]
```

Sơ đồ thể hiện mục tiêu tính toán, không thay thế việc kiểm tra kiểu metric, bucket, dữ liệu thiếu hoặc các modifier trong truy vấn thật.

## 4. COUNT, RATE và as_count không có nghĩa giống một counter tích lũy

Trong Datadog, COUNT biểu diễn số lần xảy ra trong một khoảng; RATE biểu diễn số lần đã chuẩn hóa theo giây. Một số phương thức gửi có ánh xạ kiểu gửi và kiểu trong ứng dụng khác nhau, nên cần kiểm tra metadata của metric thực tế. [Metric Types](https://docs.datadoghq.com/metrics/types/)

Ví dụ, đừng chỉ thấy tên kết thúc bằng `.count` hoặc `.total` rồi kết luận có thể cộng mọi giá trị hiển thị. Một metric có thể là:

- Số sự kiện trong từng khoảng.
- Tốc độ sự kiện mỗi giây.
- Một gauge chụp số hiện tại.
- Một counter tích lũy mà đường thu thập cần xử lý delta và reset.

Cộng các ảnh chụp của counter tích lũy sẽ đếm lại cùng sự kiện nhiều lần. `as_count()` không sửa được hợp đồng nguồn đã gửi sai hoặc không xử lý reset đúng.

Với COUNT/RATE phù hợp, `as_count()` biểu diễn số lượng theo rollup interval và ảnh hưởng tổng hợp; `as_rate()` biểu diễn tốc độ theo giây. Các modifier này cũng vô hiệu hóa nội suy đối với các kiểu liên quan. [Metric Type Modifiers](https://docs.datadoghq.com/metrics/custom_metrics/type_modifiers/)

### 4.1. Dùng cùng cách biểu diễn cho tử và mẫu

Nếu tử số là số lỗi trong khoảng nhưng mẫu số là request/giây, đơn vị của phép chia không còn là tỷ lệ request lỗi. Một kết quả số trông nhỏ hoặc lớn chưa chứng minh đơn vị đúng.

Trong bài, cả hai metric đều được truy vấn bằng `.as_count()` và có cùng ý nghĩa đếm theo khoảng. Không trộn một bên count và một bên rate chỉ vì hai đường có hình dạng gần giống trên dashboard.

Cũng không tự nhân thêm số giây khi `.as_count()` đã thực hiện cách biểu diễn số đếm cần thiết cho nguồn phù hợp. Muốn quy đổi đơn vị, phải biết rõ kiểu và sampling interval, không áp một hệ số thời gian hai lần.

### 4.2. Gauge không trở thành bộ đếm request chỉ vì thêm modifier

Một gauge “số worker đang chạy” không phải tổng request; gauge “tỷ lệ lỗi hiện tại” cũng không tự chứa được số request dùng làm trọng số. Thêm `.as_count()` không khôi phục các số đếm gốc đã mất.

Nếu chỉ có tỷ lệ đã tổng hợp, muốn tính tỷ lệ toàn cửa sổ theo request cần tìm thêm tổng request tương ứng hoặc thu thập dữ liệu đúng ngay từ nguồn. Không giả định tổng các tỷ lệ gauge là tổng số lỗi.
## 5. Đọc một truy vấn tỷ lệ lỗi hoàn chỉnh

Giả sử môi trường học đã có hai metric đếm phù hợp:

```text
learning.checkout.errors   — số request checkout được phân loại lỗi.
learning.checkout.requests — tổng request checkout hoàn tất.
```

Cả hai dùng cùng định nghĩa request, cùng thời điểm ghi nhận và cùng bộ tag cần thiết. Mỗi request đóng góp một lần vào tổng, tối đa một lần vào lỗi. Các nguồn instance đếm những request không trùng nhau.

Một truy vấn monitor minh họa cho toàn bộ phạm vi:

```text
sum(last_5m):sum:learning.checkout.errors{env:prod,service:checkout-api}.as_count() / sum:learning.checkout.requests{env:prod,service:checkout-api}.as_count() > 0.05
```

Cách đọc từng phần:

| Thành phần | Ý nghĩa trong ví dụ |
|---|---|
| `env:prod,service:checkout-api` | Chọn cùng phạm vi ở cả hai metric |
| `sum:` trước tên metric | Cộng các series nguồn phù hợp trong phạm vi |
| `.as_count()` ở mỗi nhánh | Dùng cách biểu diễn count phù hợp cho các thành phần |
| `sum(last_5m)` | Tổng hợp thời gian trong 5 phút theo đường as_count |
| Phép `/` | Chia tổng lỗi cho tổng request đã được tổng hợp |
| `> 0.05` | So sánh tỷ lệ dạng phân số với 5% |

Đây là truy vấn minh họa, không phải một payload API đầy đủ. Hai tên metric do bài học đặt và không tự tồn tại trong tài khoản.

### 5.1. Không nhầm hai phép sum

Phép `sum:` gộp nhiều series, chẳng hạn nhiều instance. Phép `sum(last_5m)` tổng hợp theo thời gian. Cần cả hai đúng ý nghĩa dữ liệu.

Ví dụ, nếu hai collector cùng đọc tổng request của một nguồn chung, cộng chúng sẽ đếm hai lần. Ngược lại, nếu mỗi instance báo phần request riêng, phép cộng mới tạo tổng của dịch vụ.

`as_count()` không phát hiện việc hai nguồn đang đếm trùng. Nếu tử và mẫu cùng bị nhân đôi, tỷ lệ có thể vẫn trông đúng trong một số cửa sổ, nhưng số request dùng làm điều kiện lưu lượng sẽ sai. Nếu chỉ một nhánh bị trùng, ngay tỷ lệ cũng sai.

### 5.2. Thang số 0–1 và 0–100 phải nhất quán

Phép E/N trực tiếp cho một phân số. Ví dụ 20 lỗi trên 1.000 request là 0,02, tương ứng 2%.

| Biểu diễn công thức | Giá trị của ví dụ | Ngưỡng 5% cần nhập theo cùng thang |
|---|---:|---:|
| E/N | 0,02 | 0,05 |
| 100 × E/N | 2 | 5 |

Nếu chọn công thức có nhân 100 trong editor, ngưỡng cũng phải đổi tương ứng. Không chỉ đổi nhãn đơn vị hiển thị rồi mặc định phép tính số đã được nhân 100. Đọc kết quả số thực tế và cấu hình threshold đã lưu.

Ngưỡng 0,05 trong ví dụ không phải khuyến nghị cho mọi dịch vụ. Mức cần cảnh báo phải dựa trên ảnh hưởng, mục tiêu phục vụ và độ tin cậy của nguồn đo.

### 5.3. Dùng errors và total có sẵn hoặc errors và success

Nếu nguồn cung cấp `errors` và `requests` đã bao gồm lỗi, dùng E/N. Không cộng thêm E vào một mẫu số N vốn đã là tổng, vì như vậy request lỗi bị cộng hai lần ở mẫu.

Nếu chỉ có `failed` và `success`, công thức E/(E+S) phù hợp khi hai loại bao phủ đúng tập request cần xét và không trùng nhau. Datadog có ví dụ monitor theo region dùng các nhánh `as_count()` trong cấu trúc này. [Tỷ lệ lỗi từ failed và success](https://docs.datadoghq.com/monitors/guide/non_static_thresholds/)

Đặt ngoặc rõ ràng:

```text
E / (E + S)
```

Không viết `E / E + S` rồi mong phép toán có cùng nghĩa. Đồng thời kiểm tra những kết quả như cancelled hoặc rejected có được phân loại vào đâu; nếu bỏ khỏi tổng thể, phải ghi rõ yêu cầu nghiệp vụ.

## 6. Tổng hợp theo nhóm: cộng số đếm trước, đừng cộng tỷ lệ

Nếu muốn cảnh báo riêng mỗi region, giữ cùng group by ở cả tử và mẫu:

```text
sum(last_5m):sum:learning.checkout.errors{env:prod,service:checkout-api} by {region}.as_count() / sum:learning.checkout.requests{env:prod,service:checkout-api} by {region}.as_count() > 0.05
```

Modifier đặt sau phần `by {region}` theo cú pháp nhóm của query. [Grouped queries và as_count](https://docs.datadoghq.com/dashboards/guide/query-to-the-graph/)

Ý nghĩa là mỗi region có một tỷ lệ theo số request của chính region đó. Nó khác tỷ lệ toàn dịch vụ nếu gộp mọi region lại.

### 6.1. Ví dụ gộp qua host

Trong cùng cửa sổ:

| Host | Lỗi | Tổng request | Tỷ lệ |
|---|---:|---:|---:|
| host-a | 2 | 10 | 20% |
| host-b | 0 | 990 | 0% |

Tỷ lệ toàn bộ request là:

```text
(2 + 0) / (10 + 990) = 0,002 = 0,2%.
```

Trung bình hai tỷ lệ host là 10%. Tổng hai tỷ lệ là 20%. Cả hai khác mục tiêu tỷ lệ theo toàn bộ request.

Nếu mục tiêu là phát hiện một host có tỷ lệ lỗi cao, giữ nhóm host và thiết kế điều kiện phù hợp với lưu lượng host. Nếu mục tiêu là tác động trên toàn dịch vụ, gộp số đếm trước khi chia. Không chọn cách cho con số lớn hơn chỉ để monitor dễ kích hoạt.

### 6.2. Giữ cùng tập request ở tử và mẫu

Một số lỗi scope thường gặp:

- Tử số chỉ production nhưng mẫu số gồm cả staging.
- Tử số chỉ một route nhưng mẫu số gồm mọi route.
- Tử số theo region, mẫu số không giữ region tương ứng.
- Tử số loại health check nhưng mẫu số vẫn tính chúng.
- Metric lỗi có tag phiên bản còn metric tổng không có tag đó.

Mỗi lỗi có thể làm tỷ lệ bị pha loãng, bị phóng đại hoặc không đánh giá được nhóm. Copy cùng một bộ lọc là bước đầu, nhưng còn phải xác minh các tag thực sự tồn tại và cùng nghĩa ở hai nguồn.

Với metric monitor, nhóm thiếu tag bắt buộc có thể không được đưa vào đánh giá như cách bạn thấy trên dashboard. Khi thêm group by, đối chiếu cả số nhóm và những đối tượng quan trọng có bị mất khỏi phạm vi hay không. [Thiếu tag trong monitor](https://docs.datadoghq.com/monitors/guide/troubleshooting-no-data/#tags-contain-na-values)

### 6.3. Không dùng giá trị tổng để che khuất sự cố cục bộ

Tỷ lệ toàn dịch vụ có thể thấp trong khi một region nhỏ bị lỗi nặng. Điều đó không làm phép tính toàn cục sai; nó cho thấy câu hỏi bảo vệ từng region khác câu hỏi tác động tổng thể.

Có thể cần hai góc nhìn với vai trò khác nhau: một tỷ lệ toàn cục và những tỷ lệ theo nhóm quan trọng. Không nhất thiết mọi góc nhìn đều gửi cùng một mức thông báo. Người nhận và hành động quyết định mức chi tiết cảnh báo cần thiết.

## 7. Chọn nguồn request đúng khi dùng APM

Datadog trace metrics có các metric hits/errors theo operation, với kiểu đếm tương ứng. Cần chọn cùng operation và phạm vi khi tạo tỷ lệ; tên operation tùy ngôn ngữ hoặc integration. [Trace Metrics](https://docs.datadoghq.com/tracing/metrics/metrics_namespace/)

Ví dụ, đếm error của span truy vấn database rồi chia cho request HTTP không mặc nhiên là tỷ lệ request HTTP lỗi. Một request có thể gọi database nhiều lần, retry hoặc xử lý lỗi phụ thuộc thành công.

Cần xác định một cặp metric thực sự đại diện cho tập request ở biên cần bảo vệ. Nếu dùng chỉ số có sẵn từ APM, kiểm tra cách đánh dấu error có khớp với mục tiêu nghiệp vụ không. HTTP thành công nhưng payload chứa kết quả nghiệp vụ thất bại có thể cần một tín hiệu khác.

Đừng lấy số trace đang tìm được trong Explorer thay cho mẫu số metric request. Traces được giữ để tìm kiếm và trace metrics là những nguồn có vai trò khác nhau. Với sampling trước điểm tạo metrics, chẳng hạn sampling ở OpenTelemetry SDK, độ bao phủ metrics cũng cần được xác minh. [Độ bao phủ và sampling của trace metrics](https://docs.datadoghq.com/tracing/metrics/metrics_namespace/)

Cùng logic này áp dụng cho metric sinh từ logs: metric có thể là số dòng log, không phải số request. `as_count()` giữ đúng thứ tự tổng hợp số đếm, nhưng không biến đơn vị log thành đơn vị request.

## 8. Số 0, dữ liệu thiếu và mẫu số không hợp lệ

Các trường hợp cần được phân biệt:

| Quan sát | Diễn giải theo hợp đồng dữ liệu |
|---|---|
| E = 0, N > 0 | Có request và không có request lỗi trong tập quan sát: tỷ lệ 0 |
| E > 0, N > 0 | Có thể tính E/N nếu cùng tập, đơn vị và cửa sổ |
| E = 0, N = 0 | Không có request; tỷ lệ 0/0 không được coi là một tỷ lệ thành công đã đo |
| E > N | Cần kiểm tra đếm trùng, scope, thời điểm hoặc định nghĩa lỗi |
| Một nhánh thiếu dữ liệu | Chưa đủ để kết luận tỷ lệ hợp lệ hoặc hệ thống khỏe |

Với COUNT/RATE truy vấn qua `as_count()` hoặc `as_rate()`, Datadog có cách căn chỉnh bucket rỗng về 0; tài liệu `default_zero()` khuyến nghị tránh thêm hàm này vào error rate monitor với query `as_count()`. [Default zero và count/rate](https://docs.datadoghq.com/dashboards/functions/interpolation/#default-zero)

Điều đó không chứng minh mọi trường hợp mất series hoặc mất thu thập đều có cùng nghĩa với “không có lỗi”. Một nguồn không gửi vì không có sự kiện và một collector bị hỏng cần được phân biệt bằng hợp đồng dữ liệu cùng tín hiệu thu thập.

Không thêm `default_zero()` theo thói quen để mọi khoảng trống biến thành đường 0. Cũng không thay mẫu số bằng 1 hoặc một số rất nhỏ chỉ để tránh phép chia không hợp lệ mà chưa xét ý nghĩa. Những phép thay thế đó có thể tạo tỷ lệ mới không còn là E/N của request thật.

Tài liệu monitor arithmetic lưu ý dữ liệu thưa hoặc mẫu số 0 có thể làm một số kết quả không hợp lệ và đánh giá bị bỏ qua. Cần kiểm tra cả hai nhánh thay vì chỉ nhìn công thức cuối. [Monitor Arithmetic and Sparse Metrics](https://docs.datadoghq.com/monitors/guide/monitor-arithmetic-and-sparse-metrics/)
## 9. Cửa sổ, độ trễ và độ phủ dữ liệu vẫn cần cấu hình đúng

Đúng thứ tự tổng hợp chưa bảo đảm dữ liệu đã đủ để đánh giá. Nếu metric lỗi tới trước metric tổng, phần cuối cửa sổ có thể tạm thời lệch. Nếu một nhánh bị mất vĩnh viễn, chờ thêm không sửa được dữ liệu.

Datadog lưu ý các phép chia với cửa sổ rất ngắn nhạy với việc tử và mẫu chưa cùng khả dụng; có thể cần evaluation delay hoặc cửa sổ phù hợp hơn sau khi xác minh nguồn. [Phép chia và cửa sổ ngắn](https://docs.datadoghq.com/monitors/guide/monitor-arithmetic-and-sparse-metrics/#short-evaluation-windows)

Ví dụ minh họa lúc đánh giá 14:30, window 5 phút và delay 1 phút: khoảng dữ liệu được xem lùi về khoảng 14:24–14:29. Cả tử và mẫu phải được đối chiếu trong cùng khoảng đó. Không lấy tổng lỗi 14:24–14:29 chia tổng request 14:25–14:30 chỉ vì đang mở hai biểu đồ khác nhau.

Cần quyết định riêng:

| Tùy chọn hoặc yếu tố | Câu hỏi |
|---|---|
| Window | Cửa sổ nào đủ lưu lượng và phù hợp thời gian phát hiện? |
| Evaluation delay | Nguồn có tới trễ hoặc lệch giữa hai nhánh không? |
| Require full window | Dữ liệu vốn thưa có làm các lần đánh giá bị bỏ qua không? |
| Missing data | Mất điểm là không có request, không có lỗi hay mất telemetry? |
| Recovery | Kết quả nào cho thấy tỷ lệ không còn vi phạm theo chính sách? |

Với sparse metrics, yêu cầu full window có thể làm bỏ qua những lần đánh giá. Cần xem tần suất, khoảng trống và độ trễ của từng nhánh trước khi chọn, thay vì bật điều kiện đầy đủ như một cách sửa mọi cảnh báo sai. [Độ phủ và No Data của monitor](https://docs.datadoghq.com/monitors/guide/troubleshooting-no-data/)

Không nhầm full window với “mọi điểm đều dưới ngưỡng” hoặc “đã có đủ request về mặt thống kê”. Đó là những yêu cầu khác. Một cửa sổ có điểm dữ liệu đều vẫn có thể chỉ chứa vài request nếu nguồn đã tổng hợp chúng.

## 10. Tỷ lệ đúng vẫn cần xét lưu lượng và ảnh hưởng

Một lỗi trên hai request là 50%. Đây là tỷ lệ đúng của tập hai request, không phải lỗi tính toán. Tuy nhiên, cách phản ứng có thể khác một nghìn lỗi trên hai nghìn request dù cùng tỷ lệ 50%.

Nếu không muốn gửi thông báo theo một tỷ lệ dựa trên quá ít request, cần thiết kế điều kiện lưu lượng tối thiểu rõ ràng. Datadog có hướng dẫn thêm minimum request threshold cho error rate alerts. [Minimum request threshold](https://docs.datadoghq.com/monitors/guide/add-a-minimum-request-threshold-for-error-rate-alerts/)

Điều cần kiểm tra là điều kiện đó áp dụng vào **tổng request của đúng cửa sổ và nhóm**. Không lấy số điểm metric làm số request, và không lấy RPS so trực tiếp với ngưỡng “100 request trong 5 phút” mà không có quy đổi phù hợp.

Một thiết kế cũng có thể dùng hai monitor: một monitor tỷ lệ lỗi và một monitor đủ request, rồi kết hợp khi cả hai điều kiện thỏa. Đây là một chính sách bổ sung ngoài phép E/N, cần kiểm thử cách ghép nhóm và trạng thái của từng thành phần. [Ví dụ kết hợp tỷ lệ và số hits](https://docs.datadoghq.com/monitors/guide/non_static_thresholds/)

Điều kiện đủ lưu lượng có thể chặn cảnh báo khi request mất hoàn toàn. Vì vậy, xác định cách phát hiện mất lưu lượng hoặc mất telemetry nếu đó là một sự cố cần hành động. Một monitor tỷ lệ lỗi không tự trả lời mọi câu hỏi về khả năng phục vụ.

Với luồng ít request nhưng quan trọng, đừng mặc định loại khỏi cảnh báo. Có thể cần một chính sách khác theo loại sự kiện, mức quan trọng hoặc phép thử chủ động. Mục tiêu là làm thông báo có ích, không đơn giản là làm số thông báo giảm.

## 11. Kiểm chứng một lần đánh giá bằng số đếm gốc

Chọn một lần đánh giá cụ thể và dựng lại đúng các thành phần. Không chỉ đối chiếu một đường ratio trên dashboard với một trạng thái monitor.

### Bước 1: Ghi rõ cấu hình được kiểm tra

```text
Thời điểm đánh giá và múi giờ:
Window cùng evaluation delay:
Metric lỗi, kiểu và đơn vị:
Metric tổng, kiểu và đơn vị:
Bộ lọc ở từng nhánh:
Group by:
Modifier và rollup:
Ngưỡng, toán tử, thang 0–1 hoặc 0–100:
```

Lấy cấu hình thật đã lưu, không chỉ dựa vào tên monitor. Nếu vừa sửa metric type hoặc modifier, ghi rõ đang xác minh trước hay sau thay đổi.

### Bước 2: Xem riêng tử và mẫu

Dựng hai query nền trong Notebook hoặc màn hình phù hợp:

```text
A = sum:learning.checkout.errors{env:prod,service:checkout-api} by {region}.as_count()
B = sum:learning.checkout.requests{env:prod,service:checkout-api} by {region}.as_count()
```

Các dòng có `A =` và `B =` là cách đặt tên thành phần để giải thích; trong giao diện, dùng alias và cơ chế query thực tế được hỗ trợ.

Chọn đúng region và cửa sổ. Kiểm tra tổng số đếm theo cùng cách biểu diễn, giữ các bucket hợp lệ và không cộng lại một giá trị đã là tổng toàn cửa sổ.

Nếu tử số hoặc mẫu số không xuất hiện, điều tra nhánh đó trước. Chỉ vẽ công thức A/B có thể làm khoảng trống của nguồn bị che trong một kết quả trống khó hiểu.

### Bước 3: Tính tổng rồi chia

Ghi:

```text
Tổng E trong cửa sổ:
Tổng N trong cùng cửa sổ:
E/N, nếu N > 0:
100 × E/N:
```

Với dữ liệu minh họa phần 2, kết quả cần tái lập là 5/1.040, khoảng 0,00480769. Nếu một biểu đồ cho 8,02%, kiểm tra có đang lấy trung bình tỷ lệ từng phút không. Nếu cho 40,1%, kiểm tra có đang cộng các tỷ lệ không.

Đừng chỉ đổi tên widget thành “tỷ lệ toàn cửa sổ” mà giữ nguyên phép tính pointwise. Chọn một cách kiểm chứng thực sự giữ được tổng E và tổng N trước khi chia.

### Bước 4: Đối chiếu Evaluated Data

Datadog phân biệt dữ liệu nguồn với kết quả đã được đánh giá theo cửa sổ và phép tổng hợp. Đường `as_count` có thể làm số trên history graph khác kết quả đánh giá, vì việc tổng hợp các nhánh diễn ra trước công thức. [History và Evaluation Graphs](https://docs.datadoghq.com/monitors/guide/history_and_evaluation_graphs/)

Dùng đúng nhóm, thời gian và delay khi đối chiếu. Sau đó so kết quả số với ngưỡng. Với ngưỡng dạng phân số 0,05, kết quả 0,00480769 thấp hơn 5%; không so trực tiếp số phần trăm 0,4808 với 0,05.

Preview trong editor giúp xem cấu hình hiện tại sẽ đánh giá dữ liệu như thế nào. Khi cần tái hiện một sự kiện trước đây, nhớ rằng dữ liệu backfill hoặc cấu hình đã đổi có thể làm lịch sử đang nhìn khác dữ liệu khả dụng tại thời điểm gốc. [Preview khi cấu hình monitor](https://docs.datadoghq.com/monitors/configuration/#preview-graphs)

### Bước 5: Kiểm tra chuyển trạng thái và thông báo riêng

Nếu kết quả số đúng nhưng không có thông báo, xem ngưỡng warning/alert, recovery, trạng thái trước đó, missing data, mute/downtime và người nhận. Không sửa công thức E/N để xử lý một lỗi ở đường gửi thông báo.

Nếu thông điệp chứa giá trị ratio, ghi rõ thang số. Ví dụ `0,06` là 6%, không phải 0,06%. Trong nội dung cấu hình thật, hãy kiểm tra giá trị được render thay vì chỉ thêm ký tự `%` sau biến số một cách máy móc.

## 12. Bài thực hành: chứng minh thứ tự tổng hợp

Dùng môi trường học hoặc dữ liệu mô phỏng, không cần phát sinh lỗi trên production. Mục tiêu là giải thích được số mà monitor dùng để quyết định.

### 12.1. Chuẩn bị hai metric hoặc một bảng số đếm

Nếu có nguồn thật, xác minh metadata và hợp đồng đếm. Nếu dùng bảng, ghi rõ các giá trị là số request trong từng bucket, không phải RATE thô.

Chuẩn bị ít nhất hai tập:

- Tập có mẫu số gần bằng nhau qua các bucket.
- Tập có mẫu số chênh lệch lớn như phần 2.

Tập đồng đều giúp kiểm tra cách dựng query, nhưng có thể che việc tính sai trung bình. Tập không đều mới làm lộ rõ sự khác nhau về trọng số.

### 12.2. Tính ba kết quả khác nhau

Với từng tập, tính:

```text
A. ΣE / ΣN.
B. avg(E_i / N_i), trên các bucket hợp lệ.
C. Σ(E_i / N_i).
```

Ghi câu hỏi mà mỗi đại lượng trả lời. Không chỉ đánh dấu một số là “đúng” và các số còn lại là “sai”; vấn đề là chúng có khớp mục tiêu cảnh báo theo tổng request hay không.

### 12.3. Dựng query as_count

Tạo metric monitor thử nghiệm hoặc mô tả cấu hình nếu chưa có dữ liệu thật. Dùng `sum` theo thời gian, modifier phù hợp ở hai nhánh và cùng scope/group by.

Nếu dùng công thức có nhân 100, xác nhận cả ngưỡng và thông điệp theo thang 0–100. Nếu không nhân, giữ thang phân số 0–1 và kiểm tra các giá trị ranh giới.

### 12.4. Kiểm tra các tình huống có ý nghĩa

| Tình huống | Điều cần xác minh |
|---|---|
| E = 0, N = 100 | Tỷ lệ bằng 0 nếu dữ liệu đúng và đủ |
| E = 5, N = 100 | Đúng 5%; phân biệt điều kiện lớn hơn với lớn hơn hoặc bằng |
| E = 6, N = 100 | 6%, lớn hơn ngưỡng minh họa 5% |
| E = 1, N = 2 | 50%; cần xem chính sách lưu lượng thấp |
| E = 0, N = 0 | Không được coi đây là một tỷ lệ khỏe đã đo |
| E/N theo bucket dao động cùng lưu lượng | Tỷ lệ toàn cửa sổ khớp tổng E chia tổng N |
| Một region lỗi, region khác bình thường | Nhóm và phép gộp phản ánh đúng câu hỏi bảo vệ |
| Một nhánh tới trễ hoặc thiếu | Hành vi đánh giá, thiếu dữ liệu và thông báo được giải thích |

Nếu không thể tạo tình huống thật trong môi trường học, tính dự đoán trên giấy và ghi chưa kiểm chứng. Không coi một test notification gửi thành công là xác nhận toàn bộ các trường hợp dữ liệu.

### 12.5. Lưu một hồ sơ ngắn

```text
Định nghĩa request và lỗi:
Quan hệ tập con giữa E và N:
Metric type, đơn vị và nguồn:
Query đã lưu:
Scope/group by và lý do:
Window, delay và missing data:
Thang tỷ lệ cùng threshold:
Tổng E, tổng N và kết quả dựng lại:
Kết quả Evaluated Data:
Chính sách với lưu lượng thấp hoặc bằng 0:
Giới hạn và trường hợp chưa thử:
```

## 13. Những dấu hiệu thường cho thấy cần xem lại phép tính

| Dấu hiệu | Điểm cần kiểm tra |
|---|---|
| Tỷ lệ đổi nhiều khi zoom hoặc đổi rollup | Có đang trung bình/cộng tỷ lệ theo bucket thay vì giữ tổng đếm? |
| Tỷ lệ trên 100% trong định nghĩa lỗi là tập con request | Tử/mẫu có trùng, sai scope, lệch thời điểm hoặc khác đơn vị không? |
| Thêm nhiều host làm tỷ lệ tăng dù hành vi tương tự | Có đang cộng các tỷ lệ host? |
| Monitor và dashboard ra số khác nhau | Cùng cửa sổ, nhóm, đơn vị và đường đánh giá chưa? |
| Dùng as_count nhưng đặt average theo thời gian | Kiểm tra cấu hình hỗ trợ và yêu cầu sum của đường đánh giá |
| Mọi dữ liệu trống đều hiện 0% | Có phép điền 0 che mất nguồn không gửi hoặc mẫu số không hợp lệ? |
| Tỷ lệ đúng nhưng nhiều cảnh báo ít hành động | Xem lưu lượng, ảnh hưởng, phạm vi và chính sách thông báo |
| Không có cảnh báo khi request biến mất | Error rate chưa bảo vệ việc mất lưu lượng hoặc mất telemetry |

Với mục tiêu tỷ lệ lỗi theo tổng request, giữ chuỗi suy luận rõ ràng: đếm đúng cùng một tập, tổng hợp số lỗi và tổng request trong cùng cửa sổ, rồi mới chia. `as_count()` hỗ trợ thứ tự đánh giá phù hợp trong Datadog; chất lượng cảnh báo còn phụ thuộc nguồn, đơn vị, phạm vi, dữ liệu thiếu và cách người nhận hành động.