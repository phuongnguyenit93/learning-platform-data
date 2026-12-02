# Tổng hợp theo không gian và nhóm theo host, service, region

Một metric có thể có nhiều chuỗi thời gian vì được phát từ nhiều host, service, region hoặc các tổ hợp tag khác nhau. Khi truy vấn, Datadog cần xác định tập chuỗi được chọn, cách chia chúng thành nhóm và phép toán để gộp trong mỗi nhóm.

Đó là tổng hợp theo không gian: “không gian” ở đây là các nguồn và chiều dữ liệu, không chỉ vị trí địa lý. Nó khác với việc gom nhiều điểm qua thời gian. Hiểu hai trục này giúp tránh gọi trung bình toàn fleet là giá trị của một host hoặc gọi tổng phần trăm CPU là mức sử dụng toàn hệ thống.

Bài học tập trung vào các phép tổng hợp giữa chuỗi và group by theo host, service, region. Những tên metric ứng dụng dùng trong ví dụ là dữ liệu minh họa; cần thay bằng metric cùng tag thực sự có trong môi trường.

## 1. Ba bước của một truy vấn theo không gian

Có thể đọc truy vấn theo ba câu hỏi:

1. **Lọc:** chọn những chuỗi nào?
2. **Nhóm:** chia tập được chọn theo những tag nào?
3. **Tổng hợp:** gộp các giá trị trong mỗi nhóm bằng phép nào?

Ví dụ:

```text
sum:shop.worker.queue_depth{env:lab} by {region}
```

| Phần | Ý nghĩa |
| --- | --- |
| `shop.worker.queue_depth` | Đại lượng cần truy vấn |
| `{env:lab}` | Phạm vi chuỗi được chọn |
| `by {region}` | Chia theo region |
| `sum:` | Cộng các giá trị trong từng nhóm theo ngữ nghĩa truy vấn |

Trước khi thực hiện phép sum, phải biết mỗi chuỗi đo tài nguyên riêng hay đang đo lặp cùng tài nguyên.

## 2. Một bộ dữ liệu để tính bằng tay

Giả sử tại cùng một mốc thời gian có bốn chuỗi gauge. Mỗi chuỗi đo số công việc trong một hàng đợi độc lập của worker tương ứng.

| Chuỗi | Host | Service | Region | Env | Queue depth |
| --- | --- | --- | --- | --- | --- |
| S1 | `worker-a` | `checkout-worker` | `region-1` | `lab` | 10 |
| S2 | `worker-b` | `checkout-worker` | `region-1` | `lab` | 30 |
| S3 | `worker-c` | `checkout-worker` | `region-2` | `lab` | 20 |
| S4 | `worker-d` | `catalog-worker` | `region-2` | `lab` | 40 |

Ở đây, tính độc lập của các hàng đợi là một phần của hợp đồng dữ liệu. Nếu bốn worker cùng đọc một queue chung, tổng bốn giá trị không có cùng ý nghĩa.

### 2.1. Không group by

Với cả bốn chuỗi:

| Phép tổng hợp | Kết quả tại mốc minh họa | Câu hỏi trả lời |
| --- | --- | --- |
| Sum | 100 | Tổng công việc chờ trên các hàng đợi độc lập được chọn |
| Average | 25 | Trung bình queue depth trên bốn chuỗi |
| Min | 10 | Giá trị nhỏ nhất trong các chuỗi |
| Max | 40 | Giá trị lớn nhất trong các chuỗi |

Ví dụ truy vấn:

```text
sum:shop.worker.queue_depth{env:lab}
avg:shop.worker.queue_depth{env:lab}
min:shop.worker.queue_depth{env:lab}
max:shop.worker.queue_depth{env:lab}
```

Cùng dữ liệu nhưng mỗi truy vấn trả lời một câu hỏi khác. Không có phép nào đúng cho mọi mục đích.

### 2.2. Lọc service trước khi gộp

```text
sum:shop.worker.queue_depth{env:lab,service:checkout-worker}
```

Chọn S1, S2, S3 và cho tổng 60 trong ví dụ. S4 không còn nằm trong phạm vi.

Điều kiện lọc thay tập đầu vào. Nó không chỉ đổi nhãn hiển thị của cùng một tổng.

## 3. Group by tạo những tập con

### 3.1. Nhóm theo host

```text
sum:shop.worker.queue_depth{env:lab} by {host}
```

Trong bộ dữ liệu này, mỗi host có một chuỗi, nên kết quả là 10, 30, 20 và 40 theo từng host.

Nếu một host có nhiều queue hoặc nhiều chuỗi cùng tên khác tag, sum theo host sẽ gộp chúng trong host đó. Vì vậy, “group by host” không luôn có nghĩa mỗi đường là một phép đo gốc duy nhất.

### 3.2. Nhóm theo service

```text
sum:shop.worker.queue_depth{env:lab} by {service}
```

Kết quả:

| Service | Các chuỗi | Sum |
| --- | --- | --- |
| `checkout-worker` | S1, S2, S3 | 60 |
| `catalog-worker` | S4 | 40 |

Đây là góc nhìn tổng backlog theo service trong bộ dữ liệu độc lập đã định nghĩa.

Nếu đổi prefix thành `avg:`, kết quả là 20 cho checkout và 40 cho catalog. Trung bình theo service mô tả mức trung bình trên các chuỗi của từng nhóm, không phải tổng công việc đang chờ của service đó.

### 3.3. Nhóm theo region

```text
sum:shop.worker.queue_depth{env:lab} by {region}
```

| Region | Các chuỗi | Sum | Average | Max |
| --- | --- | --- | --- | --- |
| `region-1` | S1, S2 | 40 | 20 | 30 |
| `region-2` | S3, S4 | 60 | 30 | 40 |

Nhóm theo region bao gồm mọi service khớp filter. Nếu muốn chỉ checkout, cần lọc service trước khi group by region.

### 3.4. Nhóm theo nhiều chiều

```text
sum:shop.worker.queue_depth{env:lab} by {service,region}
```

Kết quả có ba tổ hợp thực sự tồn tại:

| Service | Region | Sum |
| --- | --- | --- |
| `checkout-worker` | `region-1` | 40 |
| `checkout-worker` | `region-2` | 20 |
| `catalog-worker` | `region-2` | 40 |

Không có dữ liệu `catalog-worker` ở `region-1` trong ví dụ. Không nên tự diễn giải việc không có nhóm thành một phép đo queue depth bằng 0 nếu nguồn chưa đo và gửi giá trị đó.

## 4. Mô hình phân nhóm

```mermaid
flowchart TD
    A[Tất cả chuỗi của metric] --> F[Lọc theo env và phạm vi cần xem]
    F --> G1[Nhóm service checkout]
    F --> G2[Nhóm service catalog]
    G1 --> R1[Checkout, region-1]
    G1 --> R2[Checkout, region-2]
    G2 --> R3[Catalog, region-2]
    R1 --> V1[Áp dụng sum/avg/min/max]
    R2 --> V2[Áp dụng sum/avg/min/max]
    R3 --> V3[Áp dụng sum/avg/min/max]
```

Sơ đồ mô tả logic lựa chọn và phân loại. Nó không khẳng định mọi phép toán bên trong engine luôn chạy theo cùng một thứ tự vật lý.

Những chiều không nằm trong group by có thể bị gộp trong cùng nhóm nếu vẫn khớp filter. Do đó, trước khi bỏ một chiều như host hoặc version, hãy biết các chuỗi bị gộp có cùng ý nghĩa và có thể tổng hợp không.

## 5. Chọn sum, avg, min hay max theo câu hỏi

### 5.1. Sum: tổng quy mô trên các nguồn độc lập

Sum phù hợp với những đại lượng có thể cộng giữa các nguồn, chẳng hạn số công việc của các queue độc lập hoặc throughput của các instance không đếm lặp.

Không tự sum:

- Các nguồn cùng báo một queue chung.
- Các giá trị phần trăm không cùng mẫu số.
- Percentile cục bộ.
- Dữ liệu cùng sự kiện được thu qua hai tuyến trùng nhau.

Sum là phép toán, không phải bảo đảm dữ liệu đầu vào có tính cộng được.

### 5.2. Average: mức trung bình trên tập nguồn

Average trả lời mức điển hình theo trọng số của truy vấn và dữ liệu được chọn. Nó có thể làm mờ một nguồn xấu hoặc bị thay đổi khi số nguồn thay đổi.

Trong ví dụ, checkout có ba chuỗi còn catalog có một. Trung bình toàn bộ bốn chuỗi là 25, nhưng trung bình của hai kết quả service là:

```text
(20 + 40) / 2 = 30
```

Hai giá trị khác nhau vì service được đặt trọng số bằng nhau ở phép thứ hai, dù số chuỗi khác nhau.

Không gộp các trung bình theo trực giác khi các nhóm có quy mô khác nhau.

### 5.3. Max: nguồn lớn nhất trong phạm vi

Max theo không gian giúp thấy nguồn xấu nhất theo đại lượng đang xem. Ví dụ max CPU theo region cho biết mức lớn nhất giữa các chuỗi khớp trong region tại các mốc truy vấn tương ứng.

Nó không tự cho biết bao nhiêu nguồn cùng xấu, nguồn đó kéo dài bao lâu hoặc tổng tải lớn đến đâu. Có thể cần thêm góc nhìn theo host hoặc phân bố nhóm.

### 5.4. Min: nguồn nhỏ nhất trong phạm vi

Min có thể hữu ích khi tìm một nguồn tụt thấp, một công suất còn lại nhỏ nhất hoặc tình huống đại lượng thấp là xấu. Ý nghĩa phụ thuộc metric.

Min queue depth thấp không chứng minh cả service không có backlog. Nó chỉ nói nguồn nhỏ nhất thấp.

## 6. Tổng hợp không gian khác tổng hợp thời gian

Một truy vấn có thể vừa gộp giữa host, vừa gộp nhiều điểm theo thời gian. Hai trục trả lời hai câu hỏi khác nhau.

| Trục | Ví dụ |
| --- | --- |
| Không gian | Lấy max CPU giữa các host trong một region |
| Thời gian | Lấy max của một chuỗi CPU trong các khoảng một phút |

Prefix như `max:` trong truy vấn metric thể hiện phép tổng hợp không gian tương ứng. Nó không tự có nghĩa “max trong 5 phút gần nhất”.

Một ví dụ gauge có thể kết hợp:

```text
avg:system.cpu.user{env:prod} by {host}.rollup(avg,60)
```

Truy vấn minh họa phân nhóm host và sử dụng rollup trung bình theo khoảng 60 giây theo khả năng cùng quy tắc truy vấn. Cần xem cửa sổ, mức rollup thực tế và kiểu metric trước khi đọc kết quả.

Không suy thứ tự tính hoặc khả năng đổi chỗ mọi phép toán từ một trường hợp đều dữ liệu. Khi có điểm thiếu, các nguồn cập nhật khác nhịp hoặc trọng số khác nhau, các cách gộp có thể cho kết quả khác.

### Ví dụ về một đỉnh ngắn

Một host tăng cao trong vài giây có thể vẫn nhìn thấy ở góc nhìn max phù hợp nhưng bị làm phẳng trong rollup average rộng. Nếu dashboard và monitor dùng các cửa sổ/phép tổng hợp khác nhau, chúng có thể khác kết quả dù đọc cùng metric.

## 7. CPU theo host và CPU toàn fleet

Ví dụ một metric hạ tầng có thể được truy vấn:

```text
avg:system.cpu.user{env:prod} by {host}
```

Cần biết metric có tag/env phù hợp và đơn vị/cách chuẩn hóa của nguồn. Không mặc định metric host có tag service hoặc toàn bộ CPU host chỉ thuộc một ứng dụng.

### 7.1. Group by service cần dữ liệu có nghĩa ở cấp service

Nếu host chạy nhiều service, gán một tên service chung vào toàn bộ metric host có thể làm sai ngữ cảnh. Muốn đo tài nguyên service, có thể cần dữ liệu tiến trình, container hoặc nguồn ứng dụng tương ứng.

Một truy vấn có `by {service}` không tự tạo ra phân bổ CPU đúng theo từng ứng dụng nếu dữ liệu nguồn chưa có quan hệ đó.

### 7.2. Trung bình phần trăm của các host khác công suất

Giả sử theo mô hình công suất đã chuẩn hóa:

| Host | Công suất CPU | Mức sử dụng | Công suất đang dùng |
| --- | --- | --- | --- |
| A | 2 lõi | 100% | 2 lõi |
| B | 8 lõi | 25% | 2 lõi |

Trung bình không trọng số phần trăm là:

```text
(100% + 25%) / 2 = 62,5%
```

Tỷ lệ sử dụng trên tổng công suất trong mô hình là:

```text
(2 + 2) / (2 + 8) = 40%
```

Hai thống kê có ý nghĩa khác nhau. Một metric CPU cụ thể có thể dùng quy tắc chuẩn hóa riêng, nên cần xem định nghĩa trước khi áp phép tính này vào dữ liệu thật.

## 8. Tỷ lệ lỗi và percentile không gộp như gauge thông thường

### 8.1. Tỷ lệ lỗi cần mẫu số

Giả sử:

| Nguồn | Request | Lỗi | Tỷ lệ lỗi |
| --- | --- | --- | --- |
| A | 1.000 | 10 | 1% |
| B | 10 | 5 | 50% |

Trung bình hai tỷ lệ là 25,5%. Tỷ lệ của tập request gộp là:

```text
(10 + 5) / (1000 + 10) ≈ 1,49%
```

Nếu câu hỏi là lỗi trên toàn bộ request, cần gộp tử số và mẫu số phù hợp. Nếu câu hỏi là trung bình tỷ lệ giữa hai nguồn có trọng số bằng nhau, con số đầu trả lời một câu khác.

Trong Datadog, có thể thiết kế các truy vấn count tương ứng rồi dùng công thức phù hợp, giữ cùng filter, group by và cửa sổ. Không lấy một tử số theo region chia mẫu số toàn hệ thống.

### 8.2. Percentile cục bộ không thể lấy trung bình thành percentile tổng

Một histogram đã tính p95 tại từng Agent không cung cấp đầy đủ phân bố để tính p95 toàn service bằng `avg` các hậu tố percentile.

Nếu cần percentile của tập quan sát gộp, dùng cơ chế phân bố có khả năng hợp nhất phù hợp, như distribution được cấu hình đúng. Với distribution có percentile khả dụng, truy vấn percentile theo phạm vi/group có nghĩa khác với trung bình những gauge p95 đã tính ở nguồn.

Group by giúp chia phạm vi, nhưng không sửa một phép tổng hợp percentile sai.

## 9. Dữ liệu thiếu và thành phần nhóm thay đổi

### 9.1. Không có nguồn khác với nguồn gửi 0

Nếu worker dừng gửi, nhóm trung bình có thể được tính trên tập nguồn còn dữ liệu theo quy tắc truy vấn. Không được tự kết luận workload ở worker đó đã trở về 0.

Cần có chính sách dữ liệu thiếu và tín hiệu sức khỏe thu thập. Một đường trung bình giảm có thể do nguồn xấu biến mất khỏi dữ liệu thay vì hệ thống cải thiện.

### 9.2. Nhóm thay đổi khi autoscaling

Khi thêm instance, tổng throughput có thể tăng trong khi throughput trung bình mỗi instance giảm. Điều đó không mâu thuẫn nếu tải được chia cho nhiều nguồn.

Queue depth trung bình thay đổi cũng có thể phản ánh số worker hoặc cách chia queue thay đổi. Xem số nguồn, công suất và tổng quy mô khi đánh giá hiệu quả.

### 9.3. Thiếu tag cần được kiểm tra

Một phần metric có region, phần khác thiếu region sẽ làm góc nhìn phân nhóm không còn bao phủ theo cách người dùng có thể đang giả định. Hành vi thể hiện nhóm thiếu phụ thuộc truy vấn và sản phẩm.

Kiểm tra tag của dữ liệu thực tế. Không tự coi các nguồn thiếu là thuộc một region mặc định.

### 9.4. Đổi tag làm thay thành phần nhóm

Đổi tên service hoặc region có thể tạo nhóm mới trong lịch sử. Dữ liệu trước đó có thể còn theo tên cũ.

Khi so sánh trước/sau, xem cả mốc triển khai và thay đổi metadata. Một đường biến mất không luôn có nghĩa tài nguyên bị tắt.

## 10. Chọn mức nhóm theo cuộc điều tra

Một luồng thường hữu ích:

```text
Toàn service
  → theo region
  → theo cluster hoặc host
  → theo nguồn cụ thể
```

Thứ tự có thể khác theo kiến trúc. Mục tiêu là giảm phạm vi bằng bằng chứng, không mở mọi tổ hợp ngay từ đầu.

### Góc nhìn tổng quan

Ít nhóm giúp nhận biết xu hướng và mức ảnh hưởng. Cần biết nó có thể che một nhóm nhỏ nhưng quan trọng.

### Góc nhìn so sánh

Group by region hoặc service giúp thấy khác biệt giữa các miền triển khai. Đối chiếu traffic/công suất để tránh so các nhóm không tương đương.

### Góc nhìn chẩn đoán

Group by host hoặc tổ hợp chi tiết giúp tìm nguồn bất thường. Số nhóm lớn có thể làm biểu đồ khó đọc; có thể lọc vào phạm vi nhỏ sau bước trước.

Nếu có giới hạn truy vấn hoặc hiển thị, cần xem chúng trước khi lấy tổng những đường đang nhìn thấy làm tổng toàn hệ thống.

## 11. Group by và cardinality

Thêm nhiều chiều có thể làm số nhóm kết quả tăng. Chỉ những tổ hợp thực sự xuất hiện mới tạo nhóm dữ liệu tương ứng; không phải mọi tích số lý thuyết đều tồn tại.

Group by không tự giảm số chuỗi đã thu. Bỏ host khỏi biểu đồ làm kết quả ít đường hơn nhưng dữ liệu nguồn vẫn có thể mang danh tính host.

Phân biệt:

| Việc làm | Tác động chính |
| --- | --- |
| Thu hẹp filter | Thay tập dữ liệu của truy vấn |
| Thêm/bớt group by | Thay cách chia tập thành kết quả |
| Đổi sum/avg/min/max | Thay phép gộp giữa các chuỗi |
| Đổi tags ở nguồn | Thay danh tính/ngữ cảnh dữ liệu được phát |
| Thay quản lý thu thập hoặc chiều dữ liệu | Tác động ở pipeline theo khả năng được hỗ trợ |

Một dashboard chỉ có một đường không chứng minh metric có cardinality thấp.

## 12. Ví dụ điều tra một service tăng backlog

Giả sử tổng queue depth của checkout tăng.

1. Lọc đúng service và môi trường.
2. Xem tổng và trung bình để phân biệt quy mô với mức trên mỗi nguồn.
3. Group by region để tìm nơi tăng.
4. Trong region đó, group by host hoặc chiều triển khai phù hợp.
5. Kiểm tra source count, autoscaling và dữ liệu thiếu.
6. Đối chiếu throughput, lỗi, độ trễ, logs và traces của cùng phạm vi.

Nếu chỉ một worker có backlog lớn, max hoặc góc nhìn host sẽ làm rõ hơn trung bình toàn service. Nếu mọi worker cùng tăng khi traffic đến cao, đó là một câu chuyện khác.

Sau thay đổi, xác nhận phục hồi bằng cùng phạm vi và phép tổng hợp. Không so tổng trước với trung bình sau rồi kết luận queue đã giảm.

## 13. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Gọi max không gian là max trong khoảng thời gian | Hiểu sai trục tổng hợp | Tách prefix không gian với cửa sổ/rollup thời gian |
| Dùng avg khi cần tổng quy mô | Bỏ mất ảnh hưởng số nguồn | Xác định đơn vị câu hỏi và tính cộng được |
| Sum phần trăm mọi host | Tạo số khó diễn giải | Xem mẫu số/công suất và nguồn metric |
| Group by service trên metric host không có quan hệ service | Phân bổ tài nguyên sai | Dùng nguồn tiến trình/container hoặc ngữ cảnh đúng |
| Trung bình các tỷ lệ hoặc p95 tùy ý | Kết luận tổng thể sai | Giữ mẫu số hoặc phân bố phù hợp |
| Không xem source count khi autoscaling | Nhầm thay đổi nhóm với cải thiện hiệu năng | Đối chiếu số nguồn và công suất |
| Thiếu tag được coi là không có tài nguyên | Bỏ sót nguồn | Kiểm tra mức bao phủ metadata |
| Chỉ cộng những đường đang hiển thị | Có thể bỏ nhóm do filter/giới hạn | Kiểm tra tập kết quả thực tế |
| Bỏ group by để kỳ vọng giảm chi phí thu thập | Nhầm truy vấn với nguồn | Quản lý cardinality ở đúng chặng |

## 14. Bài thực hành tính và kiểm chứng

Dùng bảng bốn chuỗi ở đầu bài hoặc một tập lab có hợp đồng tương đương:

1. Tính sum, avg, min, max của toàn tập.
2. Tính các kết quả theo service, region và tổ hợp service/region.
3. Viết truy vấn Datadog tương ứng với metric thật.
4. Đối chiếu những tag thực sự có trên từng nguồn.
5. Giải thích vì sao trung bình các service average khác trung bình toàn bộ chuỗi trong ví dụ.
6. Chọn một đại lượng có thể sum và một đại lượng không nên sum theo cách đơn giản.
7. Phân biệt một phép gộp theo không gian với một phép gộp theo thời gian.
8. Mô tả tác động khi một nguồn ngừng gửi hoặc một instance mới xuất hiện.
9. Viết cách tính tỷ lệ lỗi toàn tập từ tử số/mẫu số phù hợp.
10. Đề xuất thứ tự thu hẹp phạm vi khi một region có dấu hiệu xấu.

Người học hoàn thành bài khi có thể nhìn một truy vấn và giải thích tập chuỗi được chọn, các nhóm tạo ra và ý nghĩa phép tổng hợp. Khi phạm vi nguồn, đơn vị cùng hai trục không gian/thời gian được hiểu rõ, biểu đồ Datadog trở thành bằng chứng có thể kiểm tra thay vì một con số tổng hợp khó diễn giải.