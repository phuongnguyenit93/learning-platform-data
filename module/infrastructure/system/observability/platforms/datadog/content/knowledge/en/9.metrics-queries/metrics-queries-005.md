# Công thức nhiều truy vấn và tính tỷ lệ lỗi đúng mẫu số

Một metric cho biết số lỗi chưa đủ để mô tả mức độ ảnh hưởng. Mười lỗi trong một triệu request khác mười lỗi trong hai mươi request. Công thức kết hợp nhiều truy vấn giúp đặt các đại lượng vào cùng bối cảnh, nhưng kết quả chỉ có nghĩa khi tử số, mẫu số, đơn vị và phạm vi phù hợp.

Tỷ lệ lỗi là ví dụ quan trọng vì dễ sai theo nhiều cách: chia lỗi cho request thành công, trộn các môi trường, lấy trung bình các tỷ lệ của nhóm có traffic khác nhau hoặc xem dữ liệu thiếu như không có lỗi.

Bài học thiết kế công thức trong Datadog từ hợp đồng nguồn đến truy vấn, group by và cửa sổ đánh giá. Các metric ứng dụng là ví dụ; cần dùng tên cùng định nghĩa thực tế trong môi trường.

## 1. Công thức là một phép toán trên các tập dữ liệu

Trong dashboard hoặc khả năng truy vấn hỗ trợ formulas, có thể đặt các truy vấn như `a`, `b`, rồi dùng biểu thức:

```text
a + b
a / b
100 * b / a
```

Trước khi tính, cần biết mỗi biến là gì:

| Thuộc tính | Câu hỏi |
| --- | --- |
| Đại lượng | Request, lỗi, byte, thời gian hay công suất? |
| Kiểu/đơn vị | Count, rate, gauge, giây hay phần trăm? |
| Phạm vi | Service, môi trường, region, version nào? |
| Nhóm | Có những chiều group by nào? |
| Thời gian | Cửa sổ, rollup và độ trễ dữ liệu có phù hợp không? |
| Tập đầu vào | Có sampling, lọc hoặc nguồn không đầy đủ không? |

Cú pháp hợp lệ không tự bảo đảm phép toán có nghĩa. Chia lỗi của production cho traffic gồm cả test tạo ra một tỷ lệ số học nhưng không phải tỷ lệ lỗi production.

## 2. Định nghĩa tỷ lệ lỗi trước truy vấn

Một định nghĩa thông dụng:

```text
error_ratio = failed_requests / all_requests_in_the_same_population
error_percent = 100 × error_ratio
```

Trong bài, giả sử nguồn phát một counter tên `shop.http.requests` cho mỗi request kết thúc theo hợp đồng của service, với outcome hữu hạn:

```text
outcome:success
outcome:error
```

Request có kết thúc được ghi nhận là lỗi nằm trong cả tập tổng và tập lỗi. Việc phân loại lỗi, bao gồm những timeout hoặc trường hợp đặc biệt nào, phải do hợp đồng nguồn quy định.

### 2.1. Mẫu số phải bao gồm tử số

Với 90 request thành công và 10 request lỗi:

```text
Tỷ lệ lỗi = 10 / (90 + 10) = 10%
```

Nếu chia lỗi cho thành công:

```text
10 / 90 ≈ 11,11%
```

Đó là tỷ số lỗi trên thành công, không phải tỷ lệ lỗi trên mọi request. Khi lỗi nhiều hơn thành công, tỷ số này có thể vượt 100% mà phép toán vẫn thực hiện được.

Đừng sửa bằng cách giới hạn trục ở 100%. Cần sửa định nghĩa mẫu số nếu mục tiêu là error rate.

### 2.2. Đơn vị quan sát phải giống nhau

Một request có thể tạo nhiều lần gọi phụ thuộc hoặc nhiều log lỗi. Không lấy lỗi của mọi child span chia số request vào rồi gọi kết quả là tỷ lệ request thất bại.

Các cặp cần phân biệt:

- Request lỗi / request tổng.
- Attempt lỗi / attempt tổng.
- Job thất bại / job có kết quả theo hợp đồng.
- Log lỗi / mọi log trong tập được chọn.

Mỗi cặp có thể hữu ích nhưng trả lời câu hỏi khác nhau.

## 3. Thiết kế hai truy vấn từ cùng nguồn

Nếu `shop.http.requests` là metric đếm có ngữ nghĩa count/rate phù hợp, có thể định nghĩa:

```text
a = sum:shop.http.requests{env:prod,service:checkout-api}.as_count()

b = sum:shop.http.requests{env:prod,service:checkout-api,outcome:error}.as_count()
```

Công thức phần trăm:

```text
100 * b / a
```

`a` là tập tổng; `b` chỉ thêm điều kiện lỗi. Service, môi trường và các điều kiện còn lại giữ cùng nghĩa.

Tên metric phải tồn tại và mọi outcome cần nằm trong tập tổng theo định nghĩa. Không áp `.as_count()` máy móc cho một gauge snapshot hoặc một tổng tích lũy chưa được chuyển đúng.

### 3.1. Vì sao cùng một nguồn có lợi?

Một counter theo outcome có thể giúp giữ cùng điểm đo, đơn vị, nhịp và pipeline. Tử số là một tập con của mẫu số theo một chiều rõ ràng.

Vẫn cần kiểm tra nguồn không phát trùng hoặc bỏ outcome. Dùng cùng tên metric không tự chứng minh logic ứng dụng đúng, nhưng giúp giảm một số khác biệt giữa hai đường độc lập.

### 3.2. Nếu dùng hai metric khác tên

Có thể có `shop.http.errors` và `shop.http.requests`. Khi đó cần xác nhận chúng có cùng:

- Ranh giới request.
- Mốc hoàn tất hoặc thời điểm đếm.
- Định nghĩa scope, bao gồm health checks hoặc traffic nội bộ.
- Cơ chế sampling và tính đầy đủ.
- Tags và định danh nguồn.
- Đơn vị count/rate cùng khả năng xử lý reset.

Một metric lỗi từ logs và tổng request từ một integration khác không nên được ghép chỉ vì chúng cùng nhắc tới service.

## 4. Scope phải khớp ở mọi chiều cần thiết

Một bảng đối chiếu đơn giản:

| Chiều | Truy vấn tổng | Truy vấn lỗi | Yêu cầu |
| --- | --- | --- | --- |
| Service | `checkout-api` | `checkout-api` | Cùng đơn vị dịch vụ |
| Env | `prod` | `prod` | Cùng môi trường |
| Region | Cùng phạm vi | Cùng phạm vi | Không trộn một phần với toàn bộ |
| Version | Cùng nhóm nếu đang phân tích version | Cùng nhóm | Không lấy lỗi bản mới chia traffic mọi bản |
| Source/type | Theo hợp đồng | Theo hợp đồng | Cùng quần thể và đơn vị |
| Thời gian | Cùng khoảng phù hợp | Cùng khoảng phù hợp | Không chia hai kỳ khác nhau ngoài chủ đích |

### Ví dụ một version bị che khuất

Phiên bản mới có 10 request, trong đó 5 lỗi. Toàn service có 1.000 request trong cùng khoảng.

```text
Lỗi version mới / traffic toàn service = 5 / 1000 = 0,5%

Lỗi version mới / traffic version mới = 5 / 10 = 50%
```

Hai tỷ lệ có mục đích khác nhau. Nếu câu hỏi là sức khỏe của version mới, mẫu số toàn service làm giảm mức lỗi mà nhóm đó thực sự gặp.

## 5. Group by: ghép những nhóm tương ứng

Nếu muốn tỷ lệ theo region, cả hai truy vấn nên cùng chia nhóm phù hợp:

```text
a = sum:shop.http.requests{env:prod,service:checkout-api} by {region}.as_count()

b = sum:shop.http.requests{env:prod,service:checkout-api,outcome:error} by {region}.as_count()

formula = 100 * b / a
```

Cần xác nhận cách engine kết hợp các series theo nhóm trong khả năng đang dùng. Không mặc định đây là một SQL join có mọi kiểu ghép tùy ý.

### 5.1. Tránh numerator theo region, denominator toàn bộ

Nếu `b` có nhiều region còn `a` chỉ có một tổng toàn service, việc kết hợp có thể được xử lý hoặc hiển thị theo cách khác tùy khả năng công thức. Nó chưa phải tỷ lệ lỗi của từng region theo ý định.

Thiết kế nhóm của hai vế cùng cấp, rồi kiểm tra kết quả với dữ liệu có thể tính bằng tay.

### 5.2. Không group mẫu số theo outcome nếu muốn tổng mọi outcome

Nếu mẫu số cũng bị chia riêng thành nhóm success/error, nó không còn là tổng request của region/service theo câu hỏi ban đầu.

Một kết quả lỗi chia chính tập lỗi có thể tiến tới 100% dù tỷ lệ lỗi thực tế thấp. Cần xem nhóm đầu ra của từng query, không chỉ chuỗi tên metric.

### 5.3. Nhóm thiếu có thể làm kết quả thiếu

Một region có traffic nhưng không phát một series outcome:error trong khoảng có thể khác với region có một count lỗi bằng 0 theo cách nguồn/query biểu diễn.

Cần kiểm tra cách dữ liệu count, phép căn chỉnh và thiếu series được xử lý. Không tự gán 0 cho mọi trường hợp thiếu nếu chưa chứng minh đường thu lỗi vẫn hoạt động.

## 6. Trung bình các tỷ lệ không bằng tỷ lệ của tập gộp

Giả sử hai nguồn:

| Nguồn | Request | Lỗi | Tỷ lệ lỗi |
| --- | --- | --- | --- |
| A | 1.000 | 10 | 1% |
| B | 10 | 5 | 50% |

Trung bình không trọng số:

```text
(1% + 50%) / 2 = 25,5%
```

Tỷ lệ trên toàn bộ request:

```text
(10 + 5) / (1000 + 10) ≈ 1,49%
```

Câu hỏi “một request trong tập gộp có khả năng lỗi đến đâu?” cần số thứ hai. Câu hỏi “trung bình tỷ lệ lỗi của hai nguồn với trọng số bằng nhau?” là một câu khác.

### Quy tắc thực hành

Nếu muốn tỷ lệ lỗi toàn service, gộp các số lỗi và các số request theo cùng phạm vi trước khi chia theo ngữ nghĩa phù hợp. Không lấy trung bình một metric phần trăm đã tính sẵn trên từng instance nếu chưa có trọng số đúng.

Có thể dùng trọng số theo request để gộp tỷ lệ trong điều kiện biết đầy đủ dữ liệu, nhưng giữ tử số/mẫu số thường dễ kiểm chứng hơn.

## 7. Cửa sổ thời gian cũng tạo bài toán trọng số

Không chỉ các host có traffic khác nhau. Các phút trong cùng cửa sổ cũng có thể khác lưu lượng.

| Khoảng | Request | Lỗi | Tỷ lệ |
| --- | --- | --- | --- |
| Phút 1 | 10 | 1 | 10% |
| Phút 2 | 990 | 9 | Khoảng 0,91% |

Trung bình hai tỷ lệ khoảng 5,45%. Tỷ lệ cả hai phút là:

```text
(1 + 9) / (10 + 990) = 1%
```

Do đó, “trung bình đường error rate trong cửa sổ” và “tổng lỗi chia tổng request của cửa sổ” không phải cùng phép tính.

### 7.1. Xác định đại lượng của widget

Một timeseries có thể tính tỷ lệ theo từng bucket. Một query value hoặc monitor có thể tổng hợp trên toàn cửa sổ theo quy tắc riêng.

Cần biết kết quả đang là:

- Tỷ lệ từng điểm thời gian.
- Trung bình các tỷ lệ.
- Tỷ lệ từ tổng số đếm trong cả cửa sổ.
- Giá trị lớn nhất của các tỷ lệ theo bucket.

Đặt tên và ngưỡng theo đúng đại lượng, tránh dùng một tên “error rate 5 phút” cho nhiều phép tính khác nhau mà không giải thích.

### 7.2. Đường đánh giá as_count trong metric monitor

Datadog có đường đánh giá cho công thức monitor sử dụng `.as_count()` theo ngữ nghĩa được hỗ trợ, trong đó tổng hợp theo thời gian được thực hiện trước phép số học tương ứng. Điều này phù hợp với ý định tổng lỗi chia tổng request trong cửa sổ khi dùng các số đếm và tổng hợp sum đúng.

Một biểu thức monitor minh họa cho tỷ lệ, chưa nhân 100:

```text
sum(last_5m):sum:shop.http.requests{env:prod,service:checkout-api,outcome:error}.as_count() / sum:shop.http.requests{env:prod,service:checkout-api}.as_count() > 0.05
```

Ngưỡng `0.05` tương ứng 5% cho công thức tỷ lệ này. Ví dụ không phải ngưỡng nên dùng cho mọi service.

Cần xác nhận query được loại monitor thực tế hỗ trợ và xem giá trị được đánh giá bằng dữ liệu thử. Không suy từ một đường dashboard có cấu hình khác rằng monitor chắc chắn tính cùng đại lượng.

### 7.3. Đừng đổi as_count/as_rate chỉ để biểu đồ khớp kỳ vọng

Các phép biến đổi này liên quan kiểu dữ liệu, biểu diễn theo thời gian và cách đánh giá. Chọn theo hợp đồng metric cùng câu hỏi, rồi kiểm chứng bằng một tập số biết trước.

Không dùng một hàm để che việc nguồn gửi sai loại hoặc tử số/mẫu số khác tập.

## 8. Đơn vị của công thức và ngưỡng

Nếu `b` và `a` cùng là request count hoặc rate tương thích, `b/a` không có đơn vị và nằm ở dạng tỷ lệ theo mô hình đúng.

```text
b/a = 0,02
100*b/a = 2%
```

Ngưỡng phải tương ứng:

| Công thức | Ngưỡng biểu diễn 5% |
| --- | --- |
| `b/a` | `0.05` |
| `100*b/a` | `5` |

Một nhãn phần trăm trong giao diện không nên được coi là tự nhân/chia giá trị theo mọi cách. Kiểm tra định dạng hiển thị và con số tính thật.

Cũng cần giữ đơn vị ở những công thức khác. Chia byte cho request cho ra byte/request; chia tổng thời lượng cho số request có thể cho ra thời lượng trung bình nếu hai vế cùng tập và cùng cửa sổ. Cộng mili giây với phần trăm không có ý nghĩa vận hành.

## 9. Mẫu số bằng 0, traffic thấp và dữ liệu thiếu

### 9.1. Không có request khác với request không lỗi

Với 100 request và 0 lỗi, tỷ lệ đúng theo tập là 0%. Với 0 request, phép chia 0/0 không có cùng ý nghĩa.

Chọn cách xử lý rõ: không đủ dữ liệu, một trạng thái không có traffic, hoặc chính sách khác phù hợp. Không âm thầm biến mọi mẫu số 0 thành tỷ lệ khỏe.

### 9.2. Dữ liệu thiếu cần kiểm tra đường thu

Nếu metric tổng mất dữ liệu nhưng lỗi vẫn có điểm, công thức có thể rỗng hoặc bất thường. Nếu lỗi mất dữ liệu, một phép điền 0 tùy ý có thể che sự cố thu thập.

Chỉ dùng cơ chế điền/căn chỉnh dữ liệu khi đã hiểu loại metric, nguồn và hành vi của hàm trong sản phẩm đang dùng. Một hàm điền không tự tái tạo toàn bộ một series chưa từng tồn tại hoặc xác nhận nguồn còn hoạt động.

Có thể cần tín hiệu riêng về traffic, heartbeat hoặc sức khỏe pipeline để phân biệt “không có lỗi” với “không có dữ liệu”.

### 9.3. Traffic thấp làm tỷ lệ dao động

Một lỗi trên một request là 100%. Điều đó có thể quan trọng nhưng cũng có tính thống kê khác một nghìn lỗi trên một nghìn request.

Monitor có thể cần xem đồng thời tỷ lệ, số lượng lỗi và lưu lượng tối thiểu theo mức ảnh hưởng thực tế. Cơ chế kết hợp điều kiện phụ thuộc khả năng monitor được dùng.

Đừng đặt điều kiện traffic tối thiểu quá cao để làm mọi cảnh báo biến mất. Một service ít request nhưng rất quan trọng vẫn có thể cần hành động khi có lỗi hiếm.

## 10. Tập đầu vào có đại diện cùng một quần thể không?

### 10.1. Logs và spans có thể không đầy đủ

Tử số từ log error có thể có nhiều dòng cho mỗi request. Mẫu số từ spans được giữ có thể chịu sampling khác. Ghép hai nguồn như vậy có thể tạo tỷ lệ không đại diện traffic thật.

Nếu tạo metrics từ logs/spans, xác định vị trí lấy dữ liệu, điểm sampling và quy tắc chọn. Tập tiếp nhận, tập được lập chỉ mục và toàn bộ traffic không phải lúc nào cũng giống nhau.

### 10.2. Sampling ưu tiên lỗi có thể làm tỷ lệ cao hơn

Nếu thành công chỉ được giữ một phần còn lỗi được giữ đầy đủ, tỷ lệ trong tập được giữ sẽ cao hơn tỷ lệ toàn traffic nếu tính từ số thô.

Không nhân ngược bằng một hệ số chung khi cơ chế chọn khác nhau giữa các nhóm. Cần nguồn thống kê hoặc cơ chế trọng số phù hợp với câu hỏi.

### 10.3. Retry cần đúng đơn vị

Nếu một request có hai attempt lỗi rồi thành công, tỷ lệ attempt lỗi khác tỷ lệ request cuối cùng lỗi. Khi xây metric, ghi rõ mốc và phân loại kết quả.

Không dùng công thức để giải quyết một hợp đồng nguồn mơ hồ. Cần sửa cách định nghĩa hoặc tách metrics.

## 11. Kiểm tra các bất biến trước khi tin kết quả

Với một tỷ lệ lỗi trên tập có mẫu số phù hợp, có thể kiểm tra:

```text
error_count >= 0
request_count >= 0
error_count <= request_count
```

Khi có traffic và dữ liệu đầy đủ theo hợp đồng:

```text
0 <= error_ratio <= 1
```

Nếu vượt 100%, không tự cắt về 100%. Hãy tìm:

- Lỗi bị đếm nhiều lần.
- Tử số và mẫu số khác scope hoặc thời gian.
- Một bên là rate, bên kia là count.
- Reset hoặc loại metric bị xử lý sai.
- Group by không tương ứng.
- Sampling hoặc dữ liệu thiếu không đồng nhất.

Các bất biến giúp phát hiện dữ liệu sai nghĩa, nhưng không thay cho kiểm chứng nguồn. Một tỷ lệ nằm trong 0–100% vẫn có thể sai nếu cả hai vế cùng bị lệch.

## 12. Quy trình xây công thức có thể kiểm chứng

```mermaid
flowchart LR
    Q[Câu hỏi và đơn vị quan sát] --> P[Tử số là tập con nào của mẫu số?]
    P --> S[Đồng nhất scope, thời gian và đầu vào]
    S --> G[Đồng nhất group by]
    G --> F[Chọn công thức cùng đơn vị]
    F --> Z[Thiết kế zero/no-data/traffic thấp]
    Z --> T[Kiểm chứng bằng số biết trước]
    T --> M[Dashboard hoặc monitor]
```

### Bước 1: viết câu hỏi

Ví dụ: “Tỷ lệ request kết thúc lỗi của checkout trong production, tính theo mọi request có kết quả trong cửa sổ.”

### Bước 2: kiểm tra hợp đồng nguồn

Metric đếm tại đâu, mỗi request có thể phát bao nhiêu lần và outcome có bao phủ tập tổng không?

### Bước 3: viết từng query riêng

Mở `a` và `b` trước khi thêm công thức. Kiểm tra giá trị, nhóm và cửa sổ. Nếu từng query chưa hiểu rõ, công thức sẽ làm khó chẩn đoán hơn.

### Bước 4: thêm phép chia và đơn vị hiển thị

Xác nhận ratio hay percent. Đặt tên widget và ngưỡng tương ứng.

### Bước 5: kiểm tra thời gian và nhóm

Dùng dữ liệu lệch traffic giữa hai nhóm hoặc hai khoảng để phân biệt ratio of sums với average of ratios.

### Bước 6: kiểm tra thiếu/không có traffic

Xác nhận cách công thức và monitor phản ứng, đồng thời biết tín hiệu nào giúp xác định pipeline còn khỏe.

### Bước 7: xác nhận đường thông báo nếu có

Một giá trị monitor đúng chưa chứng minh người chịu trách nhiệm đã nhận thông báo. Dùng nơi nhận thử theo quy trình được phép.

## 13. Bộ tình huống thử tối thiểu

| Tình huống | Kỳ vọng hoặc điều cần xác nhận |
| --- | --- |
| 100 request, 2 lỗi | 2% trên tập có nghĩa tương ứng |
| 100 request, 0 lỗi | 0% khi nguồn đã chứng minh đủ dữ liệu và cách biểu diễn zero phù hợp |
| 0 request | Hành vi không có traffic được thiết kế, không mặc định như 0 lỗi trên traffic |
| Hai nguồn 1.000/10 request | Tỷ lệ gộp theo tổng, không trung bình không trọng số |
| Lỗi version mới, tổng mọi version | Phát hiện mẫu số sai cho câu hỏi version mới |
| Numerator thiếu một region | Kiểm tra nhóm và dữ liệu thiếu thay vì im lặng coi bằng 0 |
| Nhiều log lỗi cho một request | Không dùng count log thô làm request lỗi khi hợp đồng không cho phép |
| Dữ liệu đến muộn | Xem cửa sổ/độ trễ đánh giá có phù hợp không |

Kỳ vọng phải được đối chiếu với hợp đồng nguồn và pipeline. Một tập thử logic biết trước vẫn có thể mất dữ liệu ở đường vận chuyển; cần ghi ranh giới đã xác nhận.

## 14. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Lỗi chia thành công | Mẫu số không phải tập tổng | Dùng lỗi/tổng theo cùng đơn vị |
| Khác filter giữa hai query | Tỷ lệ không cùng quần thể | So sánh scope ngoài điều kiện lỗi |
| Group by khác cấp | Các nhóm không còn đối ứng theo ý định | Đồng nhất nhóm và kiểm thử kết quả |
| Mẫu số group thêm outcome | Có thể chia lỗi cho chính nhóm lỗi | Giữ tổng mọi outcome cần thiết |
| Trung bình các tỷ lệ | Bỏ qua traffic khác nhau | Tổng tử số/tổng mẫu số khi đó là câu hỏi |
| Nhầm ratio với percent | Ngưỡng lệch hệ số 100 | Kiểm tra giá trị và định dạng |
| Điền 0 cho mọi dữ liệu thiếu | Tạo tín hiệu khỏe giả | Thiết kế no-data dựa trên nguồn |
| Dùng công thức trên dữ liệu sampled không hiểu | Tỷ lệ lệch | Xác định tập đầu vào và cơ chế thống kê |
| Dashboard và monitor được coi là cùng phép tính | Cảnh báo khác mong đợi | Kiểm tra cửa sổ, rollup và đường đánh giá |
| Giới hạn trục để che giá trị >100% | Dữ liệu sai vẫn tồn tại | Kiểm tra bất biến và nguồn |

## 15. Bài thực hành xây công thức tỷ lệ lỗi

Trong môi trường lab hoặc với dữ liệu được phép:

1. Viết câu hỏi và định nghĩa request lỗi.
2. Chọn tử số và mẫu số có cùng hợp đồng.
3. Mở từng query riêng, xác nhận scope và đơn vị.
4. Tạo công thức ratio rồi percent, kiểm tra hệ số 100.
5. Chia theo region hoặc service với group by tương ứng ở hai vế.
6. Dùng một tình huống lệch traffic để chứng minh cách gộp.
7. So sánh tỷ lệ từng bucket với tỷ lệ từ tổng của cả cửa sổ.
8. Nếu tạo monitor, xác nhận đường đánh giá cùng ngưỡng và hành vi traffic thấp/no-data.
9. Kiểm tra bất biến lỗi không lớn hơn tổng theo hợp đồng.
10. Ghi dữ liệu nguồn, query, công thức, giới hạn và chủ sở hữu.

Bài học hoàn tất khi người học có thể giải thích từng thành phần của mẫu số và vì sao nó đúng với câu hỏi. Công thức nhiều truy vấn trong Datadog trở nên đáng tin khi các tập dữ liệu cùng đơn vị, cùng phạm vi, cùng cách hiểu thời gian và được kiểm chứng bằng những trường hợp có thể tính bằng tay.