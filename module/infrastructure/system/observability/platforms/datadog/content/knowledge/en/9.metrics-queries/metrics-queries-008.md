# Top list, xếp hạng và so sánh theo nhóm

Một hệ thống có thể có hàng trăm host, nhiều service và nhiều region. Hiển thị mọi chuỗi trên một biểu đồ khiến người xem khó nhận ra nhóm cần chú ý. Top list rút gọn kết quả thành một danh sách có thứ tự, giúp trả lời những câu hỏi như host nào dùng CPU cao nhất, service nào tạo nhiều lỗi nhất hoặc region nào có backlog lớn nhất.

Thứ tự đó phụ thuộc hoàn toàn vào tiêu chí xếp hạng. Nhóm có nhiều lỗi nhất chưa chắc có tỷ lệ lỗi cao nhất; nhóm có p95 lớn nhất chưa chắc ảnh hưởng nhiều request nhất. Một bảng xếp hạng chỉ hữu ích khi đại lượng, phạm vi, cửa sổ và cách rút gọn theo thời gian được xác định rõ.

Bài học hướng dẫn thiết kế Top list trong Datadog và dùng nó để so sánh các nhóm có ý nghĩa vận hành.

## 1. Top list thực hiện những bước nào?

Một mô hình đơn giản:

```text
Chọn metric và phạm vi
  → phân nhóm
  → tính giá trị đại diện của từng nhóm trong cửa sổ
  → sắp xếp
  → hiển thị N nhóm
```

| Thành phần | Câu hỏi |
| --- | --- |
| Metric/công thức | Xếp theo đại lượng gì? |
| Filter | Môi trường, service, region hoặc tài nguyên nào? |
| Group by | Mỗi dòng đại diện host, service hay tổ hợp nào? |
| Cửa sổ | Đang so sánh trong khoảng nào? |
| Giá trị đại diện | Trung bình, tổng, lớn nhất hay thống kê được hỗ trợ nào? |
| Chiều sắp xếp | Cao xuống thấp hay thấp lên cao? |
| N | Hiển thị bao nhiêu nhóm? |

Thay đổi một thành phần có thể đổi thứ tự dù hệ thống không có lỗi mới.

```mermaid
flowchart LR
    M[Metric hoặc công thức] --> F[Lọc đúng phạm vi]
    F --> G[Phân nhóm có nghĩa]
    G --> V[Rút gọn theo cửa sổ]
    V --> R[Xếp hạng]
    R --> N[Top N hoặc Bottom N]
    N --> D[Mở chi tiết nhóm cần điều tra]
```

## 2. Top list và timeseries bổ sung cho nhau

Top list giúp tìm ứng viên cần xem. Timeseries giúp biết ứng viên đó thay đổi ra sao theo thời gian.

Ví dụ, hai host cùng có CPU trung bình cao nhưng khác hành vi:

- Một host cao liên tục trong cả cửa sổ.
- Một host có đỉnh rất cao ngắn rồi trở lại bình thường.

Một giá trị đại diện không thể mô tả đầy đủ cả hai hình dạng. Sau khi chọn nhóm từ bảng, mở biểu đồ theo thời gian, giữ cùng phạm vi để điều tra.

Không coi bảng chỉ có năm dòng là toàn bộ hệ thống. Các nhóm không xuất hiện có thể vẫn có dữ liệu nhưng nằm ngoài giới hạn hiển thị.

## 3. Một bộ dữ liệu cho nhiều thứ tự khác nhau

Giả sử trong cùng một cửa sổ có năm nhóm được đo theo cùng hợp đồng:

| Nhóm | Request | Lỗi | Tỷ lệ lỗi | p95 độ trễ |
| --- | --- | --- | --- | --- |
| A | 10.000 | 50 | 0,5% | 800 ms |
| B | 100 | 20 | 20% | 1.400 ms |
| C | 100.000 | 100 | 0,1% | 250 ms |
| D | 10 | 5 | 50% | 3.000 ms |
| E | 1.000 | 0 | 0% | 500 ms |

Dữ liệu là minh họa. Percentile cần được tính từ nguồn phân bố phù hợp, không phải trung bình các p95 cục bộ.

### 3.1. Xếp theo số lỗi

```text
C → A → B → D → E
```

C tạo nhiều lỗi nhất về số lượng. Nếu mục tiêu là tìm nơi có nhiều request bị ảnh hưởng, đây là một góc nhìn quan trọng.

### 3.2. Xếp theo tỷ lệ lỗi

```text
D → B → A → C → E
```

D có tỷ lệ cao nhất nhưng chỉ có 10 request. C có tỷ lệ thấp nhất trong các nhóm có lỗi nhưng số request lỗi cao nhất.

Không có sự mâu thuẫn: hai bảng đo hai khía cạnh khác nhau của ảnh hưởng.

### 3.3. Xếp theo p95 độ trễ

```text
D → B → A → E → C
```

Thứ tự lại khác. Cần xem số mẫu, loại thao tác và phân bố trước khi kết luận nhóm nào có vấn đề tương đương.

### 3.4. Thiết kế bảng theo quyết định

| Quyết định cần hỗ trợ | Tiêu chí có thể dùng | Thông tin nên đặt cạnh |
| --- | --- | --- |
| Tìm nơi nhiều request lỗi | Error count | Request count, tỷ lệ lỗi |
| Tìm nhóm có xác suất lỗi cao | Error ratio | Số lỗi, traffic, chất lượng dữ liệu |
| Tìm phần đuôi độ trễ xấu | Percentile phù hợp | Số mẫu, route, traffic và baseline |
| Tìm tài nguyên bận liên tục | Mức sử dụng trung bình phù hợp | Công suất, max, số nguồn và độ trễ ứng dụng |
| Tìm đỉnh bất thường | Giá trị lớn nhất theo cửa sổ | Thời lượng, thời điểm và diễn biến |

Một bảng có thể có nhiều cột nếu khả năng trực quan hóa hỗ trợ. Tiêu chí sắp xếp chính vẫn phải được ghi rõ.

## 4. Chọn group by đúng nghĩa

### 4.1. Host

Ví dụ metric CPU hạ tầng:

```text
avg:system.cpu.user{env:prod} by {host}
```

Truy vấn tạo các nhóm theo host khi dữ liệu có ngữ cảnh tương ứng. Prefix `avg:` là tổng hợp theo không gian theo quy tắc truy vấn, không tự là lựa chọn rút gọn toàn cửa sổ của bảng.

Cần kiểm tra định nghĩa CPU, cách chuẩn hóa và công suất. Host có cấu hình khác nhau không nên được so chỉ bằng một phần trăm nếu câu hỏi là tổng công suất đang dùng.

### 4.2. Service

Với metric ứng dụng có tag service đúng:

```text
sum:shop.http.requests{env:prod} by {service}.as_count()
```

Ví dụ giả định đây là metric đếm request theo hợp đồng phù hợp, không phải gauge. Dùng cú pháp mà giao diện thực tế chấp nhận và kiểm tra nhóm kết quả.

Không group theo service một metric host dùng chung rồi coi nó là tài nguyên ứng dụng nếu dữ liệu chưa có quan hệ đó. Một host chạy nhiều service không tự cho biết CPU của từng service.

### 4.3. Region

Region giúp so các miền triển khai:

```text
sum:shop.queue.depth{env:prod,service:checkout-worker} by {region}
```

Phép sum chỉ đúng nếu các chuỗi đo các queue độc lập hoặc nguồn có tính cộng phù hợp. Nếu nhiều worker cùng đo một queue chung, bảng xếp hạng có thể bị chi phối bởi số bản đo lặp.

### 4.4. Tổ hợp chiều

Namespace cùng tên có thể tồn tại ở nhiều cluster. Muốn mỗi dòng là một phạm vi triển khai cụ thể, có thể cần:

```text
... by {kube_cluster_name,kube_namespace}
```

Tên key phải có trên metric thực tế. Không suy rằng mọi metric Kubernetes đều có đầy đủ mọi tag cần dùng.

### 4.5. Mức chi tiết quá cao làm khó hành động

Một bảng theo service/region có thể dẫn tới nhóm chịu trách nhiệm rõ ràng. Một bảng hàng nghìn tổ hợp theo định danh ngắn hạn có thể khó đọc và khó theo dõi qua thời gian.

Chọn chiều theo mục tiêu, rồi mở sâu khi đã thu hẹp phạm vi. Không cần đưa mọi tag vào group by của bảng tổng quan.

## 5. Giá trị đại diện theo thời gian quyết định thứ tự

Một Top list cần rút gọn dữ liệu trong cửa sổ thành giá trị để sắp xếp theo khả năng widget/query hỗ trợ.

### 5.1. Trung bình

Thích hợp khi muốn tìm mức cao kéo dài hoặc mức trung bình của phạm vi. Nó có thể làm mờ đỉnh ngắn.

Không mặc định trung bình có trọng số đúng theo công suất hoặc traffic. Một average giữa host và average giữa request là hai đại lượng khác nhau.

### 5.2. Lớn nhất

Giúp tìm đỉnh. Một host có một điểm cực đoan có thể lên đầu dù phần lớn thời gian bình thường.

Đỉnh được nhìn thấy còn phụ thuộc độ phân giải và tổng hợp của dữ liệu. Max của các điểm đã được làm phẳng không tự khôi phục đỉnh nguồn chưa được giữ.

### 5.3. Tổng theo khoảng

Hữu ích cho số lượng sự kiện được biểu diễn đúng. Với metric count/rate, phải dùng phép chuyển và cửa sổ phù hợp trước khi gọi kết quả là tổng.

Cộng các snapshot CPU hoặc queue depth theo thời gian không tự cho số công việc đã xử lý. Nếu cần đại lượng tích phân theo thời gian, phải có hợp đồng và đơn vị tương ứng, không gọi đơn giản là count.

### 5.4. Giá trị gần nhất

Có thể phù hợp với trạng thái hiện tại nếu khả năng truy vấn hỗ trợ. Cần biết điểm đó mới đến đâu và xử lý dữ liệu cũ thế nào.

Một nhóm ngừng gửi có thể còn một giá trị cuối trong lịch sử. Không nên xếp nó như một nguồn đang khỏe hoặc đang bận mà không xem tuổi dữ liệu.

## 6. Cấu hình Top list trong Datadog theo từng bước

Các tên điều khiển có thể khác theo góc nhìn, nhưng quy trình có thể giữ như sau:

1. Chọn khả năng hiển thị Top list hoặc bảng xếp hạng phù hợp.
2. Chọn một metric/công thức đã hiểu ý nghĩa.
3. Lọc đúng môi trường và phạm vi quan tâm.
4. Chọn group by tạo danh tính mỗi dòng.
5. Chọn cách rút gọn trong cửa sổ được hỗ trợ.
6. Chọn sắp xếp tăng/giảm và số nhóm.
7. Đặt đơn vị, tên và mô tả thể hiện tiêu chí.
8. Đối chiếu một vài nhóm bằng query riêng hoặc tính tay.

Ví dụ tên widget rõ:

```text
Top 5 host theo CPU trung bình — production — cửa sổ đang chọn
```

Một tên như “Top CPU” chưa nói được đang xét avg, max, last hay khoảng nào.

### Hàm xếp hạng trong nơi hỗ trợ

Một số góc truy vấn hỗ trợ hàm ranking như `top`. Ví dụ minh họa:

```text
top(avg:system.cpu.user{env:prod} by {host}, 5, 'mean', 'desc')
```

Ý định là chọn năm chuỗi host đứng đầu theo thống kê mean trong phạm vi hỗ trợ của hàm, sắp giảm dần. Cần xác nhận cú pháp và những tiêu chí xếp hạng được editor/loại truy vấn thực tế cung cấp.

Không coi kết quả là “năm host cao nhất tại mọi thời điểm” nếu hàm đang chọn tập chuỗi theo thống kê của cả cửa sổ. Thứ tự theo một cửa sổ và top động tại từng bucket là hai câu hỏi khác nhau.

## 7. Xếp hạng công thức tỷ lệ đúng thứ tự

Giả sử cần top service theo tỷ lệ lỗi. Một thiết kế có thể dùng:

```text
a = sum:shop.http.requests{env:prod} by {service}.as_count()

b = sum:shop.http.requests{env:prod,outcome:error} by {service}.as_count()

error_percent = 100 * b / a
```

Hai query dùng cùng đơn vị request, cùng phạm vi và cùng group by. Tử số chỉ thêm điều kiện lỗi.

### 7.1. Tính giá trị cần xếp hạng trước khi cắt nhóm

Nếu chọn top 5 service theo request làm mẫu số và top 5 theo lỗi làm tử số, hai tập có thể không giống nhau. Công thức sau đó có thể thiếu nhóm hoặc không còn trả lời “top error rate toàn bộ service”.

Hãy thiết kế tập ứng viên cùng công thức trước, rồi áp giới hạn theo kết quả mong muốn trong khả năng sản phẩm hỗ trợ. Kiểm tra cách những nhóm được ghép và xử lý khi một vế thiếu dữ liệu.

### 7.2. Dùng tỷ lệ từ tổng phù hợp

Nếu mục tiêu là tỷ lệ lỗi cả cửa sổ, lấy tổng lỗi chia tổng request của cửa sổ theo ngữ nghĩa query/monitor tương ứng. Trung bình tỷ lệ từng phút hoặc từng host có thể cho kết quả khác khi traffic không đều.

Nếu bảng xếp theo trung bình các tỷ lệ từng bucket, phải đặt tên đúng đại lượng đó. Không dùng cùng nhãn để che hai phép tính khác nhau.

### 7.3. Traffic thấp cần có ngữ cảnh

Nhóm D trong bảng đầu có tỷ lệ lỗi 50% nhưng chỉ 10 request. Không nên bỏ qua tự động; mức độ quan trọng của workload có thể cao. Tuy nhiên, cần đặt số lỗi và traffic cạnh tỷ lệ để người xem hiểu quy mô cùng độ dao động.

Một quy tắc lưu lượng tối thiểu có thể hữu ích theo mục đích, nhưng phải được thiết kế có chủ đích. Tránh dùng nó chỉ để làm nhóm nhỏ biến mất khỏi quan sát.

## 8. Top N không phải toàn bộ quần thể

### 8.1. Không xuất hiện không có nghĩa là 0

Một service có thể nằm thứ 6 trong Top 5, thiếu dữ liệu, bị filter loại hoặc không có tag cần nhóm. Những tình huống này khác nhau.

Khi cần báo cáo tổng, dùng truy vấn tổng phù hợp. Không cộng các dòng đang hiển thị rồi gọi là tổng fleet nếu tập đã bị giới hạn.

### 8.2. Nhóm bằng nhau có thể đổi vị trí

Nếu hai nhóm có cùng hoặc gần cùng giá trị, thứ tự có thể thay đổi theo dữ liệu mới và cách xử lý tie của khả năng hiển thị. Không suy một thay đổi vị trí nhỏ là thay đổi sức khỏe đáng kể khi các con số gần như không đổi.

### 8.3. Auto-refresh và đổi cửa sổ làm thay tập ứng viên

Top theo 15 phút có thể khác top theo một ngày. Đổi cửa sổ còn có thể đổi mức tổng hợp thời gian và số mẫu.

Khi so sánh ảnh chụp hoặc báo cáo, ghi cửa sổ, filter, giá trị đại diện và N. Nếu không, hai bảng có thể không so sánh được.

### 8.4. Các nhóm biến mất do dữ liệu thiếu

Một host ngừng gửi có thể rời bảng xếp hạng. Điều này không tự chứng minh nó hết quá tải hoặc workload đã hồi phục.

Có thể cần góc nhìn sức khỏe thu thập hoặc nguồn im lặng bên cạnh bảng sử dụng tài nguyên.

## 9. So sánh với baseline và thay đổi thứ hạng

Thứ hạng là một vị trí tương đối. Một nhóm có thể xuống hạng vì nhóm khác xấu hơn, trong khi chính nó không cải thiện.

Cần xem giá trị tuyệt đối và mức thay đổi:

```text
absolute_change = current_value - baseline_value

relative_change_percent =
    100 × (current_value - baseline_value) / baseline_value
```

Công thức phần trăm cần chính sách khi baseline bằng 0 hoặc thiếu dữ liệu.

### 9.1. So điều kiện tương đương

- Cùng loại request hoặc workload.
- Cùng phạm vi service/môi trường.
- Traffic và công suất đủ tương đương để diễn giải.
- Cùng đơn vị và kiểu metric.
- Tag/danh tính nhóm không đổi ngoài kế hoạch.
- Cùng phương pháp rút gọn theo thời gian.

Một region có lỗi count tăng sau khi nhận gấp đôi traffic cần được xem cùng error rate. Một host có CPU thấp hơn sau scale out không tự chứng minh mỗi request xử lý hiệu quả hơn.

### 9.2. Phiên bản và nhóm triển khai

So version mới với cũ có thể có ích, nhưng nhóm mới ít traffic hoặc chưa warm-up có tính chất khác. Không chọn top version theo latency rồi kết luận ngay code mới có vấn đề mà chưa xem số mẫu và điều kiện.

Sự kiện deploy, thay đổi cấu hình hoặc autoscaling giúp giải thích vì sao thành phần nhóm đổi.

## 10. So sánh các nhóm có cùng nghĩa

### 10.1. Đơn vị và loại metric

Không đặt nhiều đại lượng khác đơn vị vào một thứ hạng duy nhất nếu chưa có một tiêu chí chung có nghĩa. 800 ms, 20% và 100 request không thể được so chỉ bằng giá trị số.

Có thể xây các cột riêng để hỗ trợ quyết định. Một điểm tổng hợp tùy ý cần được định nghĩa và kiểm chứng nếu thật sự sử dụng.

### 10.2. Phân bố và số mẫu

p95 của một route nặng không nhất thiết nên được so trực tiếp với route nhẹ. Một service xử lý batch và một service trả kết quả tức thời có mục tiêu khác nhau.

Để tìm vi phạm mức phục vụ, có thể cần so theo mục tiêu riêng thay vì xếp raw latency. Cách chuẩn hóa phải được ghi rõ, tránh tạo một con số khó giải thích.

### 10.3. Nguồn quan sát có đại diện không?

Một bảng dựa trên metric từ spans/logs được lựa chọn có thể xếp hạng tập tiếp nhận thay vì toàn bộ traffic. Sampling ưu tiên lỗi hoặc chậm có thể thay thứ tự.

Xác nhận nguồn metric và giới hạn của nó trước khi dùng bảng làm bằng chứng tổng thể.

## 11. Cardinality và hiệu quả truy vấn

Group by nhiều chiều có thể tạo rất nhiều nhóm ứng viên dù chỉ hiển thị Top 10. Giới hạn hiển thị không tự giảm số chuỗi đã được phát hoặc cách sử dụng được ghi nhận.

Chọn các chiều ổn định và có giá trị hành động. Request ID, full URL có mã riêng hoặc giá trị ngẫu nhiên không phù hợp cho phần lớn bảng tổng quan metrics.

Nếu muốn giảm độ phức tạp:

- Lọc đúng service/môi trường trước khi nhóm sâu.
- Dùng region hoặc cluster để thu hẹp.
- Chỉ group các chiều cần cho câu hỏi.
- Kiểm tra số nhóm thực tế và giới hạn truy vấn/hiển thị.
- Quản lý cardinality ở nguồn hoặc pipeline phù hợp khi đó là nhu cầu dữ liệu.

Không xóa tag nguồn chỉ để bảng ít dòng hơn nếu tag đó cần cho điều tra khác. Có thể thay cách hiển thị mà giữ ngữ cảnh nguồn.

## 12. Ví dụ dùng Top list trong điều tra

Giả sử tỷ lệ lỗi toàn service tăng.

1. Mở bảng theo region với error count, traffic và tỷ lệ đúng mẫu số.
2. Xác định region có quy mô ảnh hưởng hoặc tỷ lệ đáng chú ý.
3. Giữ filter region rồi xem các nhóm triển khai hoặc service liên quan.
4. Tìm nhóm đứng đầu theo tiêu chí phù hợp, mở timeseries để xem bắt đầu từ lúc nào.
5. Kiểm tra dữ liệu thiếu, số nguồn và thay đổi deploy/scale.
6. Chuyển sang traces và logs của đúng phạm vi để tìm cơ chế lỗi.

Top list giúp chọn nơi điều tra, không tự là bằng chứng nguyên nhân. Một nhóm ở đầu có thể là nơi chịu tác động từ phụ thuộc dùng chung.

Sau hành động khắc phục, so cùng tiêu chí và cửa sổ phù hợp. Một nhóm xuống hạng nhưng lỗi count vẫn như cũ chưa đủ để xác nhận phục hồi.

## 13. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Không ghi tiêu chí thời gian | Người xem hiểu avg như max hoặc ngược lại | Tên và mô tả widget rõ |
| Chỉ xem tỷ lệ lỗi | Bỏ qua quy mô hoặc traffic thấp | Đặt count và traffic cạnh tỷ lệ |
| Chỉ xem số lỗi | Không thấy nhóm nhỏ có tỷ lệ rất xấu | Dùng thêm góc nhìn tỷ lệ theo mục tiêu |
| Top numerator và denominator riêng trước công thức | Tập nhóm không tương ứng | Tính công thức đúng phạm vi rồi xếp |
| Coi không ở Top N là giá trị 0 | Bỏ sót nhóm hoặc dữ liệu thiếu | Kiểm tra tập đầy đủ và tình trạng nguồn |
| Dùng thứ hạng để xác nhận phục hồi | Thứ tự tương đối che giá trị tuyệt đối | So giá trị, baseline và traffic |
| So các metric khác đơn vị | Thứ tự không có nghĩa | Tách tiêu chí hoặc chuẩn hóa có hợp đồng |
| Group theo tag không đúng với nguồn | Bảng rỗng hoặc phân bổ sai | Xác nhận metadata và phạm vi đo |
| Tăng N để chữa mọi vấn đề | Bảng khó đọc mà chưa rõ câu hỏi | Thu hẹp và chọn mức nhóm có thể hành động |

## 14. Bài thực hành xây ba bảng xếp hạng

Dùng bộ dữ liệu minh họa hoặc một nguồn lab được phép:

1. Tạo bảng theo số lỗi, tỷ lệ lỗi và p95 với cùng nhóm/phạm vi.
2. Ghi thứ tự và giải thích vì sao ba bảng khác nhau.
3. Chọn một tiêu chí chính theo quyết định muốn hỗ trợ.
4. Thêm ngữ cảnh count/traffic hoặc công suất phù hợp.
5. Kiểm tra phép rút gọn thời gian và đơn vị hiển thị.
6. Thay cửa sổ rồi giải thích thứ hạng có thể đổi thế nào.
7. Mở timeseries của một nhóm và nêu thông tin bảng không thể hiện.
8. Kiểm tra nhóm thiếu dữ liệu hoặc nằm ngoài giới hạn.
9. Nếu dùng công thức, xác nhận hai vế có cùng scope/group.
10. Nêu một tình huống thay thứ hạng nhưng chưa có cải thiện tuyệt đối.

Bài học đạt yêu cầu khi mỗi dòng trong Top list có danh tính rõ và vị trí của nó được giải thích bằng tiêu chí cụ thể. Khi bảng xếp hạng được dùng cùng traffic, thời gian và dữ liệu chi tiết, Datadog giúp tập trung điều tra đúng nơi mà vẫn giữ được bối cảnh của toàn hệ thống.