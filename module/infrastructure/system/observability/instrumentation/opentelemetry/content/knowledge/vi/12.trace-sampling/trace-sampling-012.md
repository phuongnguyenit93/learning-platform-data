# Thiên lệch mẫu và giới hạn suy luận tần suất hoặc phân bố

Lấy mẫu traces giúp giảm lượng telemetry phải truyền và lưu trữ, nhưng tập trace được giữ lại không mặc nhiên đại diện cho toàn bộ lưu lượng. Khi chính sách sampling ưu tiên request lỗi, request chậm hoặc một nhóm dịch vụ cụ thể, xác suất một trace được giữ lại phụ thuộc vào chính đặc điểm mà người vận hành muốn đo. Tỷ lệ lỗi hoặc phân bố latency tính trực tiếp trên tập trace đã lấy mẫu vì thế có thể khác đáng kể so với toàn bộ hệ thống.

Để đọc số liệu đúng, cần biết **đơn vị lấy mẫu**, **xác suất được chọn**, **quy tắc chọn** và **câu hỏi thống kê đang muốn trả lời**. Lấy mẫu ngẫu nhiên với xác suất đồng đều có thể hỗ trợ ước lượng tần suất và phân bố nếu xác suất được biết và việc chọn đủ độc lập. Tail sampling ưu tiên lỗi hoặc độ trễ cao rất hữu ích cho điều tra sự cố, nhưng tập dữ liệu của nó thường không phù hợp để tính trực tiếp tỷ lệ lỗi hay percentile latency của toàn bộ lưu lượng.

Bài học thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, tập trung vào thiên lệch mẫu và giới hạn suy luận khi lấy mẫu traces trong ứng dụng Java/Spring Boot và OpenTelemetry Collector. Mục tiêu là biết khi nào trace sample có thể đại diện cho tổng thể, khi nào cần trọng số hiệu chỉnh, và khi nào phải dùng metrics hoặc một thiết kế đo lường riêng.

## 1. Tổng thể, mẫu và đơn vị lấy mẫu

Trước khi tính toán, cần xác định ba khái niệm:

- **Tổng thể (population):** toàn bộ đối tượng mà câu hỏi muốn mô tả, ví dụ mọi request checkout trong một giờ.
- **Mẫu (sample):** các đối tượng được chính sách sampling giữ lại và có dữ liệu đủ để phân tích.
- **Đơn vị lấy mẫu (sampling unit):** đối tượng được chọn hoặc loại bỏ. Với trace sampling, đơn vị thường là trace, không phải từng span riêng lẻ.

Giả sử một dịch vụ nhận 100.000 request trong một giờ. Mỗi request tạo một trace có thể chứa nhiều span. Nếu SDK hoặc Collector giữ lại 10.000 trace, mẫu có 10.000 đơn vị trace. Không được coi mỗi span trong 10.000 trace là một quan sát độc lập về tỷ lệ request: một trace nhiều span vẫn đại diện cho một workflow/request, còn số span thay đổi theo độ phức tạp và số dịch vụ tham gia.

```mermaid
flowchart TD
    A["Tổng thể: 100.000 request / traces"] --> B["Chính sách sampling"]
    B --> C["Trace được giữ lại"]
    B --> D["Trace bị loại"]
    C --> E["Tập dữ liệu quan sát"]
    E --> F["Ước lượng / điều tra"]
    D --> G["Không có chi tiết trace để phân tích"]
```

Một mẫu chỉ có ý nghĩa khi biết nó được tạo ra từ tổng thể nào. Nếu chỉ một service bật instrumentation hoặc một số route được lấy mẫu, tập trace có thể không đại diện cho tất cả request của ứng dụng. Nếu một trace bị thiếu span ở một dịch vụ, đó là vấn đề tính đầy đủ của dữ liệu, khác với việc trace không được chọn.

### 1.1 Phân biệt câu hỏi điều tra và câu hỏi ước lượng

Hai mục tiêu thường bị trộn lẫn:

| Mục tiêu | Câu hỏi | Kiểu dữ liệu phù hợp |
|---|---|---|
| Điều tra (diagnostic) | Vì sao một request cụ thể bị lỗi hoặc chậm? | Trace chi tiết, có thể ưu tiên lỗi/chậm |
| Ước lượng tần suất | Bao nhiêu phần trăm request bị lỗi? | Metrics hoặc mẫu xác suất có xác suất chọn đã biết |
| Ước lượng phân bố | p50, p95, p99 latency của toàn bộ request là bao nhiêu? | Histogram/metrics hoặc mẫu đại diện có thể hiệu chỉnh |
| Tìm trường hợp hiếm | Có những kiểu lỗi hoặc đường đi bất thường nào? | Tail sampling, rule-based retention, log và cảnh báo |
| So sánh nhóm | Phiên bản mới có tăng lỗi so với phiên bản cũ không? | Metrics phân nhóm ổn định; mẫu trace cần có thiết kế và trọng số phù hợp |

Một chính sách giữ lại nhiều trace lỗi có thể rất tốt cho điều tra, nhưng không biến phần trăm lỗi trong trace được giữ thành tỷ lệ lỗi của toàn bộ request. Trước khi đọc dashboard, hãy hỏi dashboard đang mô tả mẫu đã chọn hay đang ước lượng tổng thể.

## 2. Sampling đồng đều và xác suất được chọn

Giả sử mỗi trace trong tổng thể có xác suất được giữ lại như nhau là `p`, và quyết định chọn không phụ thuộc vào kết quả của request. Đây là mô hình lấy mẫu Bernoulli đồng đều ở cấp trace.

Ví dụ, `p = 0,10` nghĩa là mỗi trace có xác suất 10% được giữ. Nếu tổng thể có 100.000 trace và lấy mẫu đủ lớn, số trace quan sát được kỳ vọng khoảng 10.000. Số thực tế có thể cao hoặc thấp hơn vì sampling là ngẫu nhiên.

Với mẫu đồng đều, các đặc điểm của trace không bị ưu tiên chỉ vì chúng lỗi hoặc chậm. Điều này giúp mẫu có khả năng phản ánh phân bố của tổng thể tốt hơn so với chính sách chọn theo kết quả.

### 2.1 Ước lượng số lượng tổng thể

Nếu quan sát `n` trace được chọn với xác suất độc lập, đồng đều `p`, ước lượng đơn giản cho tổng số trace là:

~~~text
N_hat = n / p
~~~

Ví dụ: quan sát 9.800 trace, sampling probability được cấu hình là 0,10:

~~~text
N_hat = 9.800 / 0,10 = 98.000
~~~

Con số 98.000 là ước lượng, không phải số đếm chính xác. Nếu cần số request thực tế hoặc tỷ lệ lỗi chính xác theo cửa sổ thời gian, hãy dùng request counter/metrics từ một đường đo lường không bị cùng trace sampling loại bỏ.

### 2.2 Ước lượng tỷ lệ lỗi

Nếu mọi trace có cùng xác suất được chọn độc lập, tỷ lệ trace lỗi trong mẫu có thể dùng để ước lượng tỷ lệ trace lỗi của tổng thể. Ví dụ trong 10.000 trace được chọn ngẫu nhiên, 120 trace có trạng thái lỗi:

~~~text
r_hat = 120 / 10.000 = 1,2%
~~~

Ước lượng này chỉ hợp lý nếu:

- Mỗi trace trong tổng thể có cùng xác suất được chọn.
- Sampling không phụ thuộc vào status, latency hoặc thuộc tính liên quan đến lỗi.
- Mẫu có đủ kích thước cho độ chính xác mong muốn.
- Trace được phân loại lỗi nhất quán và dữ liệu không bị thiếu có hệ thống.

Nếu trace lỗi có xác suất được giữ 100% còn trace thành công chỉ 5%, tỷ lệ lỗi trong tập trace được giữ sẽ cao hơn tỷ lệ lỗi thực. Không thể áp dụng công thức tỷ lệ mẫu đơn giản cho chính sách này.

### 2.3 Sai số ngẫu nhiên và kích thước mẫu

Ngay cả mẫu ngẫu nhiên đồng đều cũng có sai số. Với tỷ lệ sự kiện `r_hat` được ước lượng từ `n` quan sát độc lập, sai số chuẩn xấp xỉ là:

~~~text
SE(r_hat) ~= sqrt(r_hat * (1 - r_hat) / n)
~~~

Công thức này là xấp xỉ cho mẫu đủ lớn và mô hình Bernoulli đơn giản; khi lấy mẫu không hoàn lại từ tổng thể hữu hạn hoặc dùng thiết kế phức tạp, cần điều chỉnh phù hợp.

Ví dụ, tỷ lệ lỗi mẫu là 1% với 1.000 trace thì sai số chuẩn xấp xỉ 0,315 điểm phần trăm. Với 100.000 trace, sai số chuẩn xấp xỉ 0,031 điểm phần trăm. Mẫu lớn hơn thường làm giảm nhiễu ngẫu nhiên, nhưng không sửa được thiên lệch do chính sách chọn sai.

Xấp xỉ trên giả định các quan sát độc lập. Nếu nhiều trace đến từ cùng tenant, khách hàng, pod hoặc một đợt sự cố chung, kết quả có thể tương quan theo nhóm. Khi đó, sai số chuẩn tính như các trace độc lập có thể quá nhỏ; cần phân tích theo nhóm hoặc dùng phương pháp ước lượng sai số phù hợp với cấu trúc dữ liệu.

## 3. Thiên lệch mẫu xuất hiện như thế nào?

Thiên lệch mẫu xảy ra khi cơ chế chọn làm một số loại trace có xác suất được quan sát cao hơn loại khác. Tập được giữ không còn đại diện theo cách cần thiết cho câu hỏi đang phân tích.

### 3.1 Chọn theo kết quả lỗi

Nếu chính sách giữ tất cả trace lỗi và chỉ giữ một phần trace thành công, tỷ lệ lỗi quan sát được sẽ bị đẩy lên.

Ví dụ tổng thể:

| Nhóm | Tổng số request | Xác suất giữ | Trace được giữ kỳ vọng |
|---|---:|---:|---:|
| Lỗi | 100 | 100% | 100 |
| Thành công | 9.900 | 5% | 495 |
| Tổng | 10.000 | — | 595 |

Tỷ lệ lỗi thực trong tổng thể là:

~~~text
100 / 10.000 = 1%
~~~

Tỷ lệ lỗi trong tập trace được giữ kỳ vọng là:

~~~text
100 / (100 + 495) ~= 16,8%
~~~

Con số 16,8% rất hữu ích để thấy lỗi trong tập dữ liệu điều tra, nhưng nó không phải tỷ lệ lỗi của toàn bộ request. Nếu dashboard dùng mẫu tail-sampled này để báo tỷ lệ lỗi mà không hiệu chỉnh, người vận hành có thể đánh giá sai mức độ ảnh hưởng.

### 3.2 Chọn theo latency

Nếu giữ mọi trace có latency trên ngưỡng và chỉ lấy một phần trace nhanh, phân bố latency trong mẫu bị lệch về phía chậm. Trung bình, p95 và p99 tính trực tiếp trên mẫu sẽ không đại diện cho tổng thể.

Ngược lại, nếu hệ thống chỉ giữ trace nhanh để giảm tải hoặc vì lỗi cấu hình, mẫu có thể làm hệ thống trông nhanh hơn thực tế. Hướng thiên lệch phụ thuộc vào quy tắc chọn; điều quan trọng là xác suất được giữ liên quan trực tiếp đến biến đang phân tích.

### 3.3 Chọn theo service, route, tenant hoặc thời gian

Nếu một số service hoặc route được lấy mẫu với tỷ lệ cao hơn, so sánh số trace thô giữa các nhóm sẽ không công bằng. Một service có nhiều trace hơn có thể chỉ vì sampling probability cao hơn. Một tenant có ít trace hơn có thể bị lấy mẫu thấp hơn chứ không phải ít lưu lượng.

Tương tự, thay đổi tỷ lệ sampling giữa giờ cao điểm và thấp điểm làm chuỗi thời gian trace count không còn so sánh trực tiếp được. Cần lưu sampling probability/effective policy theo từng nhóm và thời điểm, hoặc dùng metrics không bị cùng cơ chế lấy mẫu.

## 4. Head sampling và tail sampling có thiên lệch khác nhau

### 4.1 Head sampling

Head sampling ra quyết định khi span gốc bắt đầu, trước khi biết request sẽ kết thúc thành công hay lỗi. Ví dụ sampler theo Trace ID có thể giữ một tỷ lệ trace nhất định. Nếu ID được phân bố phù hợp và quyết định thực sự ngẫu nhiên hoặc giả ngẫu nhiên đồng đều, head sampling có thể tạo mẫu gần đồng đều ở cấp trace.

Ưu điểm:

- Giảm dữ liệu ngay tại SDK trước khi export.
- Chi phí mạng và Collector giảm.
- Sampling decision có thể được truyền sang các service downstream qua trace flags.
- Chính sách theo tỷ lệ dễ vận hành nếu xác suất chọn rõ ràng.

Giới hạn:

- Không biết trước trace sẽ chậm hoặc lỗi.
- Tập được giữ có thể bỏ lỡ các trường hợp hiếm.
- Nếu quyết định sampling không đồng đều theo trace ID, tenant hoặc route, có thể xuất hiện thiên lệch.
- Các service phải tôn trọng parent sampling decision để trace không bị chia thành những phần có chính sách khác nhau.

Head sampling theo tỷ lệ không đảm bảo mọi cửa sổ thời gian nhỏ đều có đúng tỷ lệ sample; số quan sát trong cửa sổ ít có thể dao động mạnh.

Một số sampler thực hiện tỷ lệ bằng cách băm Trace ID và so sánh với ngưỡng. Đây là quyết định xác định theo ID, không phải một lần tung đồng xu mới mỗi khi request chạy. Nếu Trace ID được tạo đủ ngẫu nhiên và hàm băm phân bố đều, cơ chế này có thể xấp xỉ mẫu xác suất đồng đều trên tổng thể; cần giữ nguyên Trace ID khi propagation và không diễn giải tỷ lệ kỳ vọng thành tỷ lệ chính xác trong từng cửa sổ nhỏ.

### 4.2 Tail sampling

Tail sampling đợi Collector nhận dữ liệu của trace rồi mới quyết định giữ hay loại. Chính sách có thể ưu tiên trace có status lỗi, thời lượng dài, thuộc tính cụ thể hoặc một số loại operation.

Ưu điểm:

- Có thể chọn dựa trên kết quả cuối cùng.
- Giữ lại trace lỗi và trace chậm có giá trị điều tra.
- Kết hợp nhiều điều kiện sau khi đã thấy thêm span của trace.

Giới hạn thống kê:

- Xác suất giữ thường phụ thuộc vào status, latency và thuộc tính của trace.
- Tỷ lệ lỗi và phân bố latency trong mẫu được giữ thường bị lệch.
- Chính sách deterministic có thể cho xác suất giữ 0 đối với một số nhóm, khiến không thể suy luận về các nhóm đó từ mẫu.
- Muốn hiệu chỉnh cần biết xác suất chọn của từng nhóm/trace và bảo đảm mọi nhóm cần ước lượng có xác suất chọn khác 0.

Tail sampling nên được xem là chính sách chọn trace phục vụ chẩn đoán trừ khi có thiết kế thống kê và xác suất chọn được ghi nhận rõ ràng.

### 4.3 Kết hợp head và tail sampling

Có thể dùng head sampling để giới hạn lượng trace rời khỏi ứng dụng, rồi tail sampling trên phần trace đã đến Collector để ưu tiên một số trường hợp. Tuy nhiên, tail sampler không thể khôi phục trace đã bị head sampler loại bỏ.

Ví dụ: head sampling chỉ gửi 10% trace đến Collector; tail sampling giữ toàn bộ trace lỗi trong 10% đó. Trace lỗi thuộc 90% đã bị loại ở đầu nguồn không thể được tail sampler nhìn thấy. Vì vậy, không thể diễn giải kết quả là “đã giữ toàn bộ lỗi của hệ thống”.

## 5. Xác suất chọn khác nhau và trọng số hiệu chỉnh

Khi xác suất chọn của mỗi nhóm khác nhau nhưng được biết, có thể dùng trọng số nghịch đảo xác suất chọn để ước lượng tổng thể. Đây là cách tiếp cận thường được gọi là inverse-probability weighting hoặc Horvitz–Thompson weighting.

Với trace `i`, đặt:

- `I_i = 1` nếu trace được chọn, ngược lại bằng 0.
- `pi_i` là xác suất trace đó được chọn.
- `y_i` là đại lượng cần ước lượng, ví dụ chỉ báo trace lỗi bằng 1 hoặc thành công bằng 0.

Ước lượng tổng của đại lượng trong tổng thể theo Horvitz–Thompson là:

~~~text
Y_hat = sum(y_i / pi_i) for i in sample
~~~

Nếu cần ước lượng tỷ lệ lỗi, có thể chia tổng ước lượng số trace lỗi cho tổng ước lượng số trace:

~~~text
r_hat = sum(y_i / pi_i) / sum(1 / pi_i), for i in sample
~~~

Đây là dạng tỷ lệ có trọng số (ratio estimator). Nó thường hữu ích khi xác suất chọn khác nhau theo nhóm, nhưng độ chính xác và sai số phải được đánh giá theo thiết kế lấy mẫu thực tế.

### 5.1 Ví dụ hiệu chỉnh tỷ lệ lỗi

Giả sử hệ thống có hai nhóm với xác suất giữ đã biết:

| Nhóm | Xác suất giữ (pi) | Trace quan sát | Trace lỗi quan sát |
|---|---:|---:|---:|
| Nhóm A | 10% | 100 | 10 |
| Nhóm B | 50% | 100 | 5 |

Trọng số của A là `1 / 0,10 = 10`, của B là `1 / 0,50 = 2`.

Tổng trace ước lượng:

~~~text
N_hat = 100 * 10 + 100 * 2 = 1.200
~~~

Số trace lỗi ước lượng:

~~~text
E_hat = 10 * 10 + 5 * 2 = 110
~~~

Tỷ lệ lỗi ước lượng:

~~~text
r_hat = 110 / 1.200 ~= 9,17%
~~~

Nếu bỏ qua xác suất chọn, tỷ lệ lỗi thô trong mẫu là `15 / 200 = 7,5%`. Chênh lệch xuất hiện vì nhóm A được lấy mẫu ít hơn và có tỷ lệ lỗi cao hơn. Trọng số hiệu chỉnh đưa xác suất chọn vào phép tính.

### 5.2 Điều kiện và giới hạn của weighting

Trọng số chỉ hữu ích khi:

- Xác suất chọn `pi_i` hoặc xác suất theo nhóm được biết đủ chính xác.
- Mọi nhóm cần suy luận có xác suất chọn dương.
- Định nghĩa tổng thể và đơn vị lấy mẫu rõ ràng.
- Sampling metadata được lưu lại cùng dữ liệu hoặc có thể tái dựng.
- Mẫu đủ lớn để trọng số không làm phương sai tăng quá mạnh.

Nếu một nhóm có xác suất chọn rất nhỏ, trọng số nghịch đảo sẽ rất lớn. Một vài quan sát có thể chi phối kết quả, làm ước lượng biến động mạnh. Nếu `pi_i = 0`, trọng số không xác định; dữ liệu không chứa thông tin về nhóm đó và không thể khôi phục chỉ bằng phép tính.

Nếu tail policy chỉ giữ lỗi và trace chậm hơn ngưỡng, còn loại toàn bộ trace bình thường, các trace bình thường có xác suất chọn bằng 0. Không thể ước lượng tỷ lệ lỗi hoặc latency tổng thể từ mẫu này mà không có nguồn dữ liệu khác hoặc thay đổi thiết kế sampling.

## 6. Suy luận phân bố và percentile latency

### 6.1 Phân bố trong mẫu đồng đều

Nếu trace được lấy mẫu ngẫu nhiên đồng đều, phân bố latency của trace được giữ có thể dùng để ước lượng phân bố latency của tổng thể, với sai số lấy mẫu. Cần bảo đảm mỗi trace là một đơn vị quan sát tương đương với câu hỏi. Nếu muốn phân bố latency theo request, mỗi trace phải đại diện cho đúng một request/workflow theo định nghĩa đang dùng.

Các percentile như p50, p95 và p99 được tính trên mẫu có thể dao động đáng kể khi mẫu nhỏ, đặc biệt ở phần đuôi. Một mẫu ngẫu nhiên nhỏ có thể không chứa đủ request cực chậm dù tổng thể có những request như vậy.

### 6.2 Phân bố trong tail sample

Nếu chính sách giữ trace khi latency vượt 2 giây, p95 của mẫu tail có thể lớn hơn nhiều p95 của toàn bộ request. Đây không phải lỗi của công cụ tính percentile; đó là kết quả đúng trên một tập dữ liệu đã được chọn có chủ đích.

Tương tự, nếu giữ tất cả trace lỗi và chậm, trung bình latency trong trace sample không còn là trung bình của toàn bộ request. Không nên đặt nhãn dashboard là “p95 latency hệ thống” nếu query đang tính percentile từ tail-sampled traces.

### 6.3 Ước lượng phân bố có trọng số

Nếu biết xác suất chọn `pi_i` cho từng trace và tất cả nhóm có `pi_i > 0`, có thể ước lượng phân bố tích lũy có trọng số:

~~~text
F_hat(t) = sum((1 / pi_i) * I(L_i <= t)) / sum(1 / pi_i)
           for i in sample
~~~

Trong đó `L_i` là latency của trace và `I(L_i <= t)` bằng 1 nếu latency không vượt ngưỡng `t`, ngược lại bằng 0. Từ phân bố ước lượng này có thể tìm percentile tương ứng.

Cách làm này đòi hỏi xác suất chọn thực tế phải được ghi nhận. Một policy tail sampling dựa trên nhiều điều kiện tương tác, giới hạn buffer hoặc quyết định phụ thuộc tải có thể khiến `pi_i` khó tính. Không được gán một sampling rate chung cho mọi trace nếu policy thực tế có nhiều xác suất giữ khác nhau.

## 7. Vì sao trace sample không thay thế metrics?

Metrics được thiết kế để đo lường tần suất và phân bố trên lượng lớn sự kiện. Traces cung cấp ngữ cảnh chi tiết của một số workflow cụ thể. Hai loại dữ liệu giải quyết hai câu hỏi khác nhau.

| Câu hỏi | Metrics | Traces |
|---|---|---|
| Tổng số request | Counter | Đếm trace chỉ khi biết sampling probability và có thiết kế phù hợp |
| Tỷ lệ lỗi | Error counter / request counter | Tỷ lệ lỗi trong sample có thể lệch nếu sampling phụ thuộc lỗi |
| p50/p95/p99 latency | Histogram/aggregation | Percentile của trace sample chỉ đại diện nếu mẫu và weighting phù hợp |
| Vì sao một request chậm | Khó chỉ ra từng bước | Trace cho thấy span và dependency |
| Service nào tăng lỗi | Metric phân nhóm theo service/status | Trace hỗ trợ xem ví dụ cụ thể và đường đi lỗi |
| Lỗi hiếm cần điều tra | Alert/metric phát hiện, trace sample cung cấp chi tiết | Tail sampling ưu tiên giữ trace liên quan |

Một mô hình thực tế là dùng metrics để đo request rate, error rate và latency distribution; dùng traces để giải thích nguyên nhân của một số request đại diện hoặc request bất thường. Khi backend hỗ trợ exemplars, metric observation có thể liên kết đến trace mẫu mà không dùng trace sample để tính lại toàn bộ thống kê.

### 7.1 Cẩn thận với metric attributes

Metrics cũng có thể bị sai nếu thuộc tính phân nhóm không nhất quán hoặc cardinality quá cao. Chọn nhãn hữu hạn như service, route template, status class và environment. Không dùng request ID, user ID hoặc order ID làm chiều metric đại trà.

Sampling traces không tự động lấy mẫu metrics theo cùng tỷ lệ. SDK metrics pipeline thường có reader và aggregation riêng; Collector cũng có processor riêng cho metrics. Phải kiểm tra chính sách từng tín hiệu, không suy ra metric count đã bị giảm chỉ vì trace sampling được bật.

## 8. Sampling probability và metadata cần lưu

Muốn giải thích hoặc hiệu chỉnh kết quả, nhóm vận hành cần biết dữ liệu đã được chọn như thế nào. Tùy hệ thống, có thể lưu sampling probability hoặc policy version dưới dạng thuộc tính/metadata có kiểm soát.

Các thông tin cần quản lý:

- Tên hoặc phiên bản sampling policy.
- Sampling stage: SDK/head, Collector/tail hay một bước sau đó.
- Xác suất giữ áp dụng cho nhóm trace tương ứng.
- Nhóm điều kiện: service, route, environment, status, latency band.
- Thời điểm policy bắt đầu và kết thúc hiệu lực.
- Trạng thái trace có đủ span cần thiết hay bị thiếu do pipeline.
- Các giới hạn vận hành như decision wait, buffer pressure hoặc dropped telemetry.

Không phải mọi SDK hoặc Collector đều tự gắn một thuộc tính xác suất theo cách thống nhất cho từng trace. Nếu cần weighting, nhóm phải thiết kế cách lưu xác suất/policy rõ ràng, kiểm tra nó có còn đúng sau các bước lọc hoặc sampling tiếp theo hay không. Không suy ra xác suất chỉ từ một biến môi trường chung khi Collector còn áp dụng nhiều rule khác.

### 8.1 Thay đổi policy theo thời gian

Giả sử trong giờ đầu service giữ 20% trace, giờ sau giảm xuống 5%. Trace count thô giữa hai giờ không thể so sánh như lưu lượng thực. Nếu xác suất mỗi trace được chọn được biết và sampling đồng đều, có thể dùng trọng số tương ứng; nếu policy thay đổi theo nhóm hoặc outcome, cần giữ đủ metadata để hiệu chỉnh.

Dashboard nên thể hiện sampling policy/rate theo thời gian hoặc lấy request count từ metrics. Khi rollout policy mới, ghi nhận mốc thay đổi để phân tích xu hướng không nhầm thay đổi sampling với thay đổi lưu lượng.

## 9. Tail sampling trong OpenTelemetry Collector

OpenTelemetry Collector có thể dùng tail sampling processor để quyết định giữ trace sau khi nhận span. Một pipeline thường có receiver, processor và exporter. Tail sampling cần có khả năng gom các span thuộc cùng trace để đưa ra quyết định dựa trên trace.

Ví dụ cấu hình minh họa:

~~~yaml
processors:
  tail_sampling:
    decision_wait: 10s
    num_traces: 50000
    expected_new_traces_per_sec: 1000
    policies:
      - name: retain-errors
        type: status_code
        status_code:
          status_codes: [ERROR]
      - name: retain-slow
        type: latency
        latency:
          threshold_ms: 2000
      - name: baseline-probabilistic
        type: probabilistic
        probabilistic:
          sampling_percentage: 5

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [tail_sampling, batch]
      exporters: [otlp]
~~~

Cấu hình chỉ minh họa ý tưởng và cần đối chiếu component, thứ tự processor, phiên bản Collector và schema đang triển khai. Các policy tail sampling thường được kết hợp theo logic của processor; phải hiểu cách các policy phối hợp để biết xác suất giữ thực tế của từng nhóm. Nếu trace thỏa điều kiện lỗi hoặc latency, xác suất giữ của nó khác trace chỉ đi qua baseline probabilistic policy.

### 9.1 Tail sampler cần đủ dữ liệu của trace

Collector cần đợi một khoảng thời gian để nhận các span liên quan trước khi quyết định. Nếu span đến muộn hơn decision wait hoặc bị định tuyến sang Collector khác, sampler có thể nhìn thấy trace chưa hoàn chỉnh. Điều này ảnh hưởng cả quyết định giữ/loại và tính đầy đủ của trace.

Trong triển khai phân tán:

- Định tuyến các span cùng Trace ID đến cùng tail-sampling instance hoặc một cơ chế có trạng thái chung phù hợp.
- Chọn decision wait dựa trên độ trễ và đặc điểm truyền span.
- Cấp đủ bộ nhớ cho số trace đang chờ quyết định.
- Theo dõi dropped spans, late spans, queue pressure và lỗi export.
- Kiểm tra policy khi tải tăng, vì giới hạn bộ nhớ có thể làm dữ liệu bị loại trước khi quyết định.

Nếu Collector không nhận đủ span, việc tail sampling không còn dựa trên toàn bộ trace như mong đợi. Đây là vấn đề pipeline completeness, không chỉ là vấn đề tỷ lệ sampling.

### 9.2 Xác suất thực tế khi có nhiều policy

Nếu trace lỗi được giữ theo policy status, trace chậm được giữ theo policy latency, còn trace bình thường đi qua policy xác suất, thì xác suất chọn phụ thuộc vào nhóm điều kiện. Không thể gọi toàn bộ tập đầu ra là “mẫu 5%” chỉ vì có một policy probabilistic 5%.

Cần phân tích logic kết hợp policy. Ví dụ, trace thỏa policy lỗi có thể được giữ với xác suất 100%, còn trace bình thường chỉ được giữ 5%. Tỷ lệ trace tổng thể được giữ còn phụ thuộc tỷ trọng trace lỗi trong tổng thể và các rule khác. Vì vậy, con số sample percentage của một rule không nhất thiết là xác suất chọn cuối cùng cho toàn bộ trace.

## 10. Ví dụ đọc dashboard mà không suy luận sai

Giả sử dashboard trace explorer hiển thị:

- 500 trace được giữ trong một cửa sổ.
- 100 trace có status ERROR.
- 150 trace vượt 2 giây.
- Phần còn lại là trace được giữ theo baseline policy.

Không thể kết luận tỷ lệ lỗi hệ thống là 20% chỉ bằng `100 / 500`, vì policy đã ưu tiên giữ trace lỗi. Cũng không thể kết luận 30% request chậm hơn 2 giây nếu policy đã giữ mọi trace vượt ngưỡng.

Cách diễn giải đúng:

- “Trong tập trace được giữ, có 100 trace lỗi” là thống kê mô tả mẫu.
- “Tỷ lệ lỗi toàn bộ request là 20%” là suy luận về tổng thể và cần sampling design phù hợp.
- “Tail policy giữ trace lỗi và chậm để điều tra” là mô tả mục tiêu của chính sách.
- “Error rate từ metric counter là 1,4%” có thể là chỉ số tổng thể phù hợp hơn nếu counter được thu thập đầy đủ và không bị cùng sampling policy loại bỏ.

Khi viết dashboard hoặc báo cáo, ghi rõ nguồn dữ liệu và mẫu số. Phân biệt “số trace được giữ”, “số request đo bởi metric” và “ước lượng tổng thể sau weighting”.

## 11. Checklist chọn sampling policy theo mục tiêu

| Mục tiêu | Cách tiếp cận | Có thể suy luận trực tiếp tần suất/phân bố? |
|---|---|---|
| Giảm chi phí nhưng vẫn có mẫu đại diện | Head sampling đồng đều, xác suất đã biết | Có thể ước lượng với sai số lấy mẫu và giả định phù hợp |
| Giữ trace lỗi để điều tra | Tail sampling theo status | Không dùng tỷ lệ lỗi mẫu trực tiếp làm error rate tổng thể |
| Giữ trace chậm | Tail sampling theo latency | Không dùng percentile mẫu trực tiếp làm latency percentile tổng thể |
| So sánh service có tỷ lệ sample khác nhau | Lưu xác suất theo nhóm và weighting | Có thể nếu xác suất dương, được biết và dữ liệu đủ |
| Đo request rate và error rate vận hành | Metrics counter/histogram | Thường phù hợp hơn trace sample |
| Điều tra một request cụ thể | Trace chi tiết được giữ | Có, cho request đó; không đại diện tổng thể |

Trước khi triển khai, hãy trả lời:

1. Đơn vị sampling là trace, span hay một loại event khác?
2. Tổng thể mục tiêu gồm những request nào và trong khoảng thời gian nào?
3. Mỗi trace có xác suất được giữ là bao nhiêu?
4. Xác suất có phụ thuộc status, latency, service, route hoặc tenant không?
5. Có nhóm nào có xác suất chọn bằng 0 không?
6. Policy có thay đổi theo thời gian hoặc tải hệ thống không?
7. Dashboard đang mô tả sample hay ước lượng population?
8. Chỉ số nào nên lấy từ metrics thay vì trace sample?

## 12. Các lỗi diễn giải thường gặp

| Kết luận sai | Vì sao sai | Cách diễn giải đúng |
|---|---|---|
| “20% trace được giữ bị lỗi nên error rate là 20%” | Policy có thể ưu tiên giữ trace lỗi | Đây là tỷ lệ lỗi trong mẫu; dùng metrics hoặc weighting hợp lệ để ước lượng tổng thể |
| “p95 của trace sample là p95 hệ thống” | Tail policy có thể ưu tiên trace chậm | Ghi rõ percentile thuộc sample; dùng histogram hoặc mẫu đại diện |
| “Sampling 5% nghĩa là mọi nhóm đều có xác suất 5%” | Nhiều policy có thể giữ một số nhóm 100% | Tính xác suất cuối theo từng nhóm và rule |
| “Tail sampling đã thấy mọi lỗi” | Head sampling hoặc pipeline loss có thể loại trace trước Collector | Chỉ kết luận về trace Collector thực sự nhận được |
| “Số trace tăng nghĩa là lưu lượng tăng” | Sampling rate hoặc policy có thể thay đổi | Đối chiếu request metrics và policy version |
| “Có thể weighting mọi tail sample” | Nhóm có xác suất chọn bằng 0 không thể hiệu chỉnh | Bảo đảm xác suất dương cho mọi nhóm cần suy luận hoặc dùng nguồn dữ liệu khác |
| “Nhiều span hơn nghĩa là nhiều request hơn” | Một trace có thể chứa số span rất khác trace khác | Dùng trace/request unit phù hợp, không đếm span thay request |

## 13. Quy trình đánh giá khả năng suy luận từ trace sample

Khi nhận một con số từ trace backend, thực hiện lần lượt:

1. Xác định đơn vị quan sát là trace hay span.
2. Xác định tổng thể mà con số muốn đại diện.
3. Đọc head/tail sampling policy đang có hiệu lực ở thời điểm đó.
4. Xác định xác suất chọn theo nhóm và kiểm tra có nhóm nào xác suất bằng 0 không.
5. Kiểm tra trace có đầy đủ span hay bị mất ở SDK, Collector hoặc exporter.
6. Nếu sampling đồng đều, dùng ước lượng phù hợp và báo cáo sai số.
7. Nếu xác suất khác nhau nhưng đã biết, cân nhắc inverse-probability weighting và đánh giá phương sai.
8. Nếu policy chọn theo outcome hoặc xác suất không biết, chỉ mô tả mẫu và không suy luận tỷ lệ/phân bố tổng thể.
9. Đối chiếu error rate, request rate và latency distribution với metrics.
10. Ghi rõ nguồn, sampling policy, cửa sổ thời gian và giả định trong báo cáo.

Trace sampling là công cụ kiểm soát chi phí và giữ lại chi tiết có giá trị điều tra. Nó chỉ hỗ trợ suy luận tần suất hoặc phân bố khi thiết kế lấy mẫu, xác suất chọn và đơn vị quan sát phù hợp với câu hỏi. Head sampling đồng đều với xác suất biết trước có thể tạo mẫu đại diện; tail sampling ưu tiên lỗi hoặc latency thường tạo mẫu thiên lệch có chủ đích. Hãy dùng trace để giải thích những request cụ thể, dùng metrics để đo lường tổng thể, và chỉ hiệu chỉnh trace sample khi xác suất chọn được biết, dương cho mọi nhóm cần phân tích và được ghi nhận đáng tin cậy.
