# Tổng hợp theo thực thể bằng count, sum, mean và độ biến động

Trong chương **Xây dựng đặc trưng** của học phần **AI_MACHINE_LEARNING**, một dòng dữ liệu thường chỉ mô tả một sự kiện, trong khi mô hình cần hiểu lịch sử của một **thực thể** như khách hàng, cửa hàng, tài khoản hoặc thiết bị. Ta có thể tổng hợp nhiều bản ghi thành những đặc trưng gọn hơn: số lần xuất hiện, tổng giá trị, giá trị trung bình và mức độ biến động.

Các phép tổng hợp **count, sum, mean và độ biến động** là nền tảng của *feature aggregation*. Chúng giúp chuyển dữ liệu sự kiện thành đặc trưng theo thực thể, nhưng cũng dễ tạo ra lỗi nếu nhóm nhầm khóa, tính trên sai khoảng thời gian, xử lý thiếu không nhất quán hoặc vô tình sử dụng thông tin tương lai.

Học phần **AI_MACHINE_LEARNING** hướng đến việc chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Bài học này tập trung vào cách tạo đặc trưng tổng hợp có thể giải thích, tái tạo và dùng an toàn trong quy trình huấn luyện lẫn dự đoán.

Sau bài học, bạn có thể:

1. Xác định thực thể, khóa nhóm, đơn vị quan sát và thời điểm dự đoán trước khi tổng hợp.
2. Tính và diễn giải count, sum, mean, variance và standard deviation.
3. Chọn cửa sổ thời gian và tập bản ghi đủ điều kiện cho từng phép tổng hợp.
4. Xử lý giá trị thiếu, nhóm ít quan sát, ngoại lệ và độ lệch phân phối.
5. Tránh rò rỉ dữ liệu bằng cách chỉ dùng thông tin có sẵn tại thời điểm dự đoán.
6. Tạo đặc trưng tổng hợp bằng pandas và SQL, kiểm tra kết quả và tích hợp vào pipeline.
7. Đánh giá đặc trưng mới bằng phép chia dữ liệu phù hợp và so sánh baseline.

## 1. Tại sao cần tổng hợp theo thực thể?

Giả sử ta dự đoán tại thời điểm xác nhận một đơn hàng xem đơn đó có giao trễ hay không. Bảng sự kiện có thể có nhiều dòng cho cùng một khách hàng:

| order_id | customer_id | created_at | order_value | delivery_minutes |
| --- | --- | --- | ---: | ---: |
| O101 | C01 | 02/10 | 180.000 | 32 |
| O102 | C02 | 03/10 | 95.000 | 48 |
| O103 | C01 | 05/10 | 220.000 | 41 |
| O104 | C01 | 12/10 | 150.000 | 29 |
| O105 | C02 | 14/10 | 110.000 | 55 |

Các số liệu và ngày tháng chỉ là **dữ liệu giả định để minh họa**. Nếu mỗi hàng là một đơn, mô hình có thể học từ thuộc tính của đơn hiện tại. Nhưng lịch sử của khách hàng cũng có thể mang thông tin:

- Khách đã đặt bao nhiêu đơn trong 30 ngày gần đây?
- Tổng giá trị các đơn trước đó là bao nhiêu?
- Thời gian giao trung bình các đơn trước đó là bao lâu?
- Thời gian giao có ổn định hay biến động mạnh?

Ta có thể chuyển nhiều dòng lịch sử thành một hàng đặc trưng cho mỗi đơn cần dự đoán:

| order_id | customer_id | orders_count_30d | spend_sum_30d | delivery_mean_90d | delivery_std_90d |
| --- | --- | ---: | ---: | ---: | ---: |
| O104 | C01 | 2 | 400.000 | 36,5 | 6,36 |
| O105 | C02 | 1 | 95.000 | 48 | Chưa đủ mẫu |

Bảng minh họa coi O104 được dự đoán sau khi O101 và O103 đã được ghi nhận; O105 chỉ có O102 trong lịch sử. **Không tính chính đơn đang dự đoán vào lịch sử của nó.** Đặc trưng tổng hợp bổ sung ngữ cảnh cho đơn hiện tại mà không biến các đơn trước thành những mẫu huấn luyện độc lập mới.

### 1.1. Xác định thực thể và đơn vị quan sát

Trước khi viết phép nhóm dữ liệu, cần trả lời:

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Thực thể (entity)** | Lịch sử thuộc về đối tượng nào? | Khách hàng customer_id. |
| **Khóa thực thể (entity key)** | Trường nào định danh đối tượng? | customer_id, không phải order_id. |
| **Đơn vị quan sát (observation)** | Một hàng đầu ra đại diện cho điều gì? | Một đơn hàng tại thời điểm T0. |
| **Thời điểm dự đoán (prediction time)** | Khi nào mô hình cần tạo kết quả? | Ngay khi đơn được xác nhận. |
| **Bản ghi lịch sử đủ điều kiện** | Sự kiện nào được phép tham gia phép tổng hợp? | Đơn trước đó đã được tạo; kết quả giao đã hoàn tất và được ghi nhận trước T0 nếu dùng thời gian giao. |

Nếu mục tiêu là dự đoán rủi ro cho **một đơn**, đầu ra phải giữ khóa của đơn đó. Nếu mục tiêu là dự đoán khách hàng có rời dịch vụ trong 30 ngày, một hàng đầu ra có thể đại diện cho khách hàng tại một mốc chốt. Chọn sai đơn vị quan sát sẽ làm sai cả cách tổng hợp và cách chia tập.

### 1.2. Tổng hợp là phép biến đổi, không phải một nhãn mới

Đặc trưng orders_count_30d mô tả số đơn trước T0 trong cửa sổ đã định. Nó không tự nói rằng khách hàng trung thành hay có nguy cơ cao; ý nghĩa dự đoán phải được kiểm chứng trên dữ liệu. Tương tự, delivery_mean_90d là thống kê lịch sử, không phải thời gian giao dự đoán chắc chắn cho đơn mới.

Một phép tổng hợp chỉ có ý nghĩa khi đi kèm:

- **Đối tượng được nhóm** và khóa nhóm.
- **Cột được tổng hợp** và đơn vị.
- **Bộ lọc bản ghi** đủ điều kiện.
- **Khoảng thời gian** hoặc phạm vi lịch sử.
- **Thời điểm dữ liệu sẵn có**.
- **Chính sách giá trị thiếu và số lượng quan sát tối thiểu**.

## 2. Bốn phép tổng hợp cơ bản

Giả sử một thực thể $e$ có các giá trị lịch sử:

$$
X_e=\{x_1,x_2,\ldots,x_n\}.
$$

### 2.1. Count — số lượng

**Count** đếm số bản ghi hoặc số giá trị hợp lệ trong nhóm:

$$
\operatorname{count}(e)=n.
$$

Ví dụ:

- orders_count_30d: số đơn của khách hàng trong 30 ngày trước T0.
- support_tickets_count_90d: số yêu cầu hỗ trợ trong 90 ngày trước T0.
- late_orders_count_90d: số đơn trước đó được xác định là trễ, với nhãn đã hoàn thiện tại T0.

Cần phân biệt:

- **Số dòng:** số bản ghi sau lọc.
- **Số giá trị không thiếu:** số dòng có giá trị hợp lệ ở cột được đếm.
- **Số thực thể duy nhất:** số khóa khác nhau, thường dùng nunique.

Ví dụ một khách hàng có ba dòng sự kiện nhưng hai order_id khác nhau do một đơn có hai cập nhật. Đếm dòng cho kết quả 3, còn đếm đơn duy nhất cho kết quả 2. Phải xác định điều gì thực sự có ý nghĩa với bài toán.

### 2.2. Sum — tổng

**Sum** cộng các giá trị trong nhóm:

$$
\operatorname{sum}(e)=\sum_{i=1}^{n}x_i.
$$

Ví dụ:

- spend_sum_30d: tổng số tiền của các đơn trước đó trong 30 ngày.
- items_sum_30d: tổng số món hàng.
- refund_amount_sum_90d: tổng tiền hoàn đã được ghi nhận trước T0.

Tổng thường tăng theo số lượng quan sát. Vì thế cần cân nhắc kết hợp với count hoặc mean để phân biệt **thực thể có nhiều hoạt động** với **thực thể có giá trị mỗi lần hoạt động cao**.

Với nhóm không có bản ghi, tổng toán học của tập rỗng thường được quy ước là 0. Nhưng trong dữ liệu thực tế, **không có lịch sử** khác với **có lịch sử nhưng tất cả giá trị đều thiếu**. Cần lưu thêm số lượng bản ghi và số giá trị hợp lệ để phân biệt hai tình huống.

### 2.3. Mean — trung bình cộng

Trung bình của $n$ giá trị hợp lệ:

$$
\bar{x}_e=\frac{1}{n}\sum_{i=1}^{n}x_i,\qquad n>0.
$$

Ví dụ:

- delivery_mean_90d: thời gian giao trung bình các đơn đã hoàn tất trong 90 ngày trước T0.
- basket_value_mean_30d: giá trị đơn trung bình trong 30 ngày.
- support_response_mean_30d: thời gian phản hồi trung bình của các yêu cầu đã kết thúc.

Mean dễ hiểu và hữu ích khi muốn mô tả mức điển hình, nhưng **nhạy với ngoại lệ**. Một đơn giao mất 300 phút có thể kéo trung bình lên đáng kể dù phần lớn đơn giao nhanh.

Nếu chỉ có một quan sát, mean bằng đúng giá trị đó; nó không cho biết mức ổn định. Vì vậy, khi dùng mean, thường nên lưu thêm count để mô hình biết trung bình được tính từ bao nhiêu bản ghi.

### 2.4. Variance và standard deviation — độ biến động

**Phương sai mẫu** của nhóm có $n>1$ quan sát:

$$
s_e^2=\frac{1}{n-1}\sum_{i=1}^{n}(x_i-\bar{x}_e)^2.
$$

**Độ lệch chuẩn mẫu** là căn bậc hai của phương sai:

$$
s_e=\sqrt{s_e^2}.
$$

Độ lệch chuẩn có **cùng đơn vị với biến ban đầu**. Nếu thời gian giao tính bằng phút, standard deviation cũng tính bằng phút. Phương sai có đơn vị bình phương (phút bình phương), nên thường khó diễn giải trực tiếp hơn.

Ví dụ:

- delivery_std_90d: thời gian giao có ổn định giữa các đơn trước hay không.
- basket_value_std_90d: giá trị đơn biến động ở mức nào.
- daily_orders_std_30d: số đơn mỗi ngày dao động ra sao.

Nếu mọi quan sát bằng nhau, độ lệch chuẩn bằng 0. Nếu chỉ có một quan sát, phương sai mẫu không xác định; thư viện thường trả về NaN. Nếu không có quan sát, mean và standard deviation cũng không có giá trị xác định. Không nên tự động thay mọi trường hợp đó bằng 0 vì sẽ đánh đồng **không có lịch sử** với **lịch sử hoàn toàn ổn định**.

### 2.5. Phân biệt độ lệch chuẩn mẫu và tổng thể

Khi các bản ghi là một mẫu dùng để ước lượng biến động của quá trình lớn hơn, thường dùng phương sai mẫu với mẫu số $n-1$ (ddof=1). Nếu các giá trị là toàn bộ tập hữu hạn mà ta chỉ muốn mô tả, có thể dùng phương sai tổng thể với mẫu số $n$ (ddof=0):

$$
\sigma_e^2=\frac{1}{n}\sum_{i=1}^{n}(x_i-\bar{x}_e)^2.
$$

Hai giá trị khác nhau. Cần ghi rõ định nghĩa và tham số ddof trong code hoặc data contract để những lần chạy khác nhau không âm thầm đổi ý nghĩa đặc trưng.

### 2.6. Ví dụ tính tay

Giả sử thời gian giao lịch sử của một khách hàng là $[30,40,50]$ phút:

$$
\operatorname{count}=3,\qquad
\operatorname{sum}=120,
\qquad
\operatorname{mean}=40.
$$

Phương sai mẫu:

$$
s^2=\frac{(30-40)^2+(40-40)^2+(50-40)^2}{3-1}
=\frac{200}{2}=100.
$$

Độ lệch chuẩn mẫu:

$$
s=\sqrt{100}=10\text{ phút}.
$$

Nếu chỉ có $[30]$, count bằng 1, sum bằng 30 và mean bằng 30, nhưng sample standard deviation chưa xác định. Đây là lý do nên đưa count vào cùng nhóm đặc trưng.

## 3. Chọn cửa sổ và điều kiện thời gian

Tổng hợp theo thực thể không có nghĩa là gom tất cả lịch sử từ trước đến nay. Một thống kê trọn đời (*lifetime*) có thể phản ánh hành vi dài hạn, trong khi thống kê trong 7, 30 hoặc 90 ngày gần nhất phản ánh hoạt động gần đây. Cửa sổ phải phù hợp với câu hỏi dự đoán.

### 3.1. Các kiểu cửa sổ thường dùng

| Kiểu cửa sổ | Định nghĩa | Ví dụ |
| --- | --- | --- |
| **Lifetime** | Tất cả bản ghi hợp lệ trước T0. | Tổng số đơn khách từng đặt. |
| **Rolling window** | Khoảng thời gian trượt trước T0. | Số đơn trong 30 ngày trước T0. |
| **Fixed calendar window** | Khoảng lịch đã định. | Số đơn trong tháng trước. |
| **Session/window theo nghiệp vụ** | Phạm vi được xác định bởi chu kỳ hoặc phiên. | Số giao dịch trong phiên đăng nhập hiện tại. |

Với rolling window 30 ngày, quy tắc minh họa là:

$$
T_0-30\text{ ngày}\le t_{\text{event}}<T_0.
$$

Mốc cuối **không bao gồm T0** để tránh tính sự kiện đang được dự đoán. Nếu nghiệp vụ định nghĩa cửa sổ theo ngày lịch, cần quy định múi giờ và ranh giới ngày rõ ràng thay vì mặc định 30 lần 24 giờ tương đương một tháng lịch.

### 3.2. Event time và availability time

Một sự kiện có thể xảy ra trước T0 nhưng được ghi vào hệ thống sau T0. Để tái hiện dự đoán lịch sử, chỉ lọc theo thời điểm xảy ra là chưa đủ.

| Trường thời gian | Ý nghĩa |
| --- | --- |
| **Event time** | Sự kiện thực tế xảy ra lúc nào? |
| **Availability/ingestion time** | Hệ thống dự đoán biết giá trị đó từ lúc nào? |
| **Prediction time T0** | Mốc mà đặc trưng phải sẵn sàng. |

Một bản ghi chỉ được dùng nếu thỏa điều kiện về event time **và** đã sẵn có tại T0. Ví dụ đơn cũ được giao lúc 09:00 nhưng hệ thống chỉ nhận sự kiện hoàn tất lúc 09:20; nếu T0 là 09:10 thì không thể dùng thời gian giao đó để tính mean hoặc standard deviation tại T0.

### 3.3. Mỗi phép tổng hợp có thể có tập đủ điều kiện khác nhau

Đối với một đơn mới:

- **Count đơn trong 30 ngày:** đơn lịch sử đã được tạo trước T0 và bản ghi tạo đơn đã có trong hệ thống tại T0.
- **Sum giá trị đơn trong 30 ngày:** ngoài điều kiện tạo đơn, giá trị đơn phải đã được xác định và có sẵn tại T0.
- **Mean thời gian giao trong 90 ngày:** chỉ các đơn lịch sử đã giao và thời điểm giao đã được ghi nhận trước T0.
- **Standard deviation thời gian giao trong 90 ngày:** dùng cùng định nghĩa tập đủ điều kiện như mean, đồng thời cần đủ số quan sát theo quy ước.

Không nên dùng một tập lọc chung rồi giả định mọi cột đều có cùng thời điểm sẵn có. Giá trị tiền có thể biết ngay khi xác nhận đơn, còn thời gian giao chỉ biết sau khi hoàn tất.

### 3.4. Không để đơn hiện tại lọt vào lịch sử

Nếu đặc trưng được tính cho đơn O104 tại T0, dữ liệu lịch sử chỉ được gồm các đơn của cùng khách hàng **đã xảy ra và có sẵn trước T0**. Nếu đưa O104 vào chính nhóm lịch sử của O104:

- Count có thể tăng thêm 1.
- Sum có thể chứa giá trị của đơn hiện tại.
- Mean có thể chứa thông tin đơn đang dự đoán.
- Các thống kê dựa trên kết quả giao có thể trực tiếp rò rỉ nhãn tương lai.

Đây là một dạng **target leakage / temporal leakage**. Cần dùng điều kiện thời gian nghiêm ngặt và kiểm thử rằng mọi bản ghi tham gia đều có thời điểm sớm hơn T0.

## 4. Xử lý thiếu, ngoại lệ và nhóm ít dữ liệu

### 4.1. Phân biệt không có lịch sử và lịch sử thiếu giá trị

Xét ba trường hợp:

1. Khách hàng chưa có đơn nào trong cửa sổ: count bằng 0; sum có thể quy ước bằng 0 theo ý nghĩa nghiệp vụ.
2. Có đơn nhưng tất cả giá trị order_value bị thiếu: count đơn lớn hơn 0, nhưng tổng giá trị chưa xác định.
3. Có đơn và có giá trị hợp lệ: sum tính trên các giá trị hợp lệ, đồng thời ghi số giá trị được dùng.

Nếu gộp cả ba thành sum = 0, mô hình không phân biệt được **không phát sinh hoạt động** với **dữ liệu không thu thập được**. Một nhóm đặc trưng thường hữu ích gồm:

- orders_count_30d: số đơn.
- order_value_valid_count_30d: số giá trị tiền hợp lệ.
- spend_sum_30d: tổng tiền của giá trị hợp lệ.
- spend_missing_count_30d: số đơn có giá trị tiền thiếu.

### 4.2. Quy ước sum trong pandas

Pandas có thể trả về 0 khi tổng một nhóm toàn giá trị thiếu nếu dùng hành vi mặc định. Tham số min_count=1 yêu cầu ít nhất một giá trị hợp lệ mới trả về tổng số; nếu không, kết quả là NaN:

~~~python
total = values.sum(min_count=1)
~~~

Không nên điền 0 hàng loạt trước khi hiểu ý nghĩa thiếu. Nếu cần quy ước sum bằng 0 khi **không có bản ghi**, nhưng giữ NaN khi **có bản ghi mà mọi giá trị đều thiếu**, hãy kiểm tra số dòng và số giá trị hợp lệ riêng.

### 4.3. Nhóm ít quan sát

Mean của một đơn vẫn có thể tính, nhưng không đại diện tốt cho hành vi ổn định. Standard deviation mẫu cần ít nhất hai giá trị. Một số lựa chọn:

- Lưu count để mô hình biết mức độ tin cậy của thống kê.
- Để NaN khi số mẫu chưa đủ, sau đó dùng imputer được fit trên train.
- Thêm cờ has_history hoặc has_enough_history.
- Dùng thống kê tổng thể nếu mục tiêu thực sự là mô tả toàn bộ các sự kiện trong cửa sổ, nhưng ghi rõ định nghĩa.
- Cân nhắc làm trơn (*smoothing*) nếu ước lượng tỷ lệ từ số mẫu ít.

Ví dụ, tỷ lệ đơn trễ $r=k/n$ với $n$ rất nhỏ có thể bằng 0 hoặc 1 chỉ do một vài sự kiện. Có thể dùng ước lượng làm trơn:

$$
\tilde r=\frac{k+\alpha}{n+\alpha+\beta},
$$

trong đó $\alpha,\beta>0$ là tham số prior hoặc pseudo-count. Cách này phù hợp cho tỷ lệ; **không tự động áp dụng công thức này cho mean hay sum**. Tham số phải được chọn bằng kiến thức nghiệp vụ hoặc quy trình phát triển trên train, không dựa vào test.

### 4.4. Ngoại lệ và phân phối lệch

Sum và mean nhạy với ngoại lệ. Một khách có một đơn hoàn tiền rất lớn hoặc thời gian giao bất thường có thể làm thống kê tăng mạnh. Trước khi loại bỏ hoặc cắt ngọn, hãy phân biệt:

- **Lỗi dữ liệu:** đơn vị sai, timestamp lỗi, bản ghi trùng, giá trị không thể có.
- **Sự kiện hiếm nhưng hợp lệ:** đơn giao rất lâu do sự cố thực tế.
- **Giá trị cực đoan cần giữ:** thông tin có ý nghĩa dự báo.

Có thể cân nhắc median, quantile, winsorization hoặc biến đổi log như đặc trưng bổ sung. Các ngưỡng cắt, thống kê chuẩn hóa hoặc tham số biến đổi học từ dữ liệu phải được **fit trên train** và áp dụng nguyên vẹn cho validation/test/production.

### 4.5. Tương thích đơn vị và cách tổng hợp

Không cộng trực tiếp giá trị có đơn vị khác nhau. Ví dụ tổng thời gian giao tính bằng phút không thể cộng với khoảng cách tính bằng km. Nếu một thực thể có nhiều loại tiền tệ, phải quy đổi theo tỷ giá và thời điểm được định nghĩa trước, hoặc tổng hợp riêng theo từng loại.

Đối với mean, phải ghi rõ mean của **các sự kiện** hay mean của **các nhóm đã tổng hợp**. Hai phép tính có thể khác nhau nếu số quan sát trong mỗi nhóm khác nhau:

$$
\frac{\sum_{i=1}^{n}x_i}{n}
\ne
\frac{1}{m}\sum_{j=1}^{m}\bar x_j
\quad\text{nói chung}.
$$

Ví dụ, mean của tất cả đơn là trung bình có trọng số theo số đơn mỗi khách; mean của mean từng khách cho mỗi khách trọng số ngang nhau. Phải chọn theo đúng câu hỏi nghiệp vụ.

## 5. Tạo đặc trưng bằng pandas

Ví dụ dưới đây giả định bảng sự kiện có **một dòng cho mỗi đơn** sau bước xử lý bản ghi cập nhật. Mỗi dòng chứa:

| Cột | Ý nghĩa |
| --- | --- |
| order_id | Khóa đơn, duy nhất trong bảng đã chuẩn hóa. |
| customer_id | Khóa thực thể khách hàng. |
| created_at | Thời điểm đơn được tạo theo event time. |
| created_available_at | Thời điểm bản ghi tạo đơn có sẵn trong hệ thống. |
| order_value | Giá trị đơn tại thời điểm xác nhận. |
| amount_available_at | Thời điểm giá trị đơn được ghi nhận. |
| delivered_at | Thời điểm giao thực tế, có thể thiếu nếu chưa hoàn tất. |
| delivered_at_available_at | Thời điểm sự kiện giao hoàn tất có sẵn trong hệ thống. |

Đối với mỗi đơn mục tiêu, ta tạo đặc trưng:

- Số đơn và tổng giá trị trong 30 ngày trước T0.
- Số đơn được tạo trong 90 ngày trước T0 và đã giao hợp lệ trước T0, cùng mean và sample standard deviation thời gian giao.

Để dễ hiểu, ví dụ dùng vòng lặp qua từng đơn mục tiêu. Trong hệ thống lớn, nên cân nhắc truy vấn theo cửa sổ, xử lý theo lô, bảng tổng hợp hoặc feature store; không nên mặc định vòng lặp Python là cách triển khai hiệu quả nhất.

~~~python
import numpy as np
import pandas as pd


def build_customer_history_features(events, target_orders):
    events = events.copy()
    targets = target_orders.copy()

    if not events["order_id"].is_unique:
        raise ValueError("events must contain one row per order_id")
    if not targets["order_id"].is_unique:
        raise ValueError("target_orders must contain one row per order_id")
    if events["order_id"].isna().any() or events["customer_id"].isna().any():
        raise ValueError("events must have non-null order_id and customer_id")
    if targets["order_id"].isna().any() or targets["customer_id"].isna().any():
        raise ValueError("target_orders must have non-null keys")

    required_time_columns = ["created_at", "created_available_at"]
    for column in required_time_columns:
        events[column] = pd.to_datetime(
            events[column], utc=True, errors="raise"
        )
        if events[column].isna().any():
            raise ValueError(f"{column} must not be missing")

    optional_time_columns = [
        "amount_available_at",
        "delivered_at",
        "delivered_at_available_at",
    ]
    for column in optional_time_columns:
        raw_values = events[column]
        parsed = pd.to_datetime(raw_values, utc=True, errors="coerce")
        invalid = raw_values.notna() & parsed.isna()
        if invalid.any():
            raise ValueError(f"{column} contains invalid timestamps")
        events[column] = parsed
    targets["prediction_time"] = pd.to_datetime(
        targets["prediction_time"], utc=True, errors="raise"
    )
    if targets["prediction_time"].isna().any():
        raise ValueError("prediction_time must not be missing")
    raw_amounts = events["order_value"]
    numeric_amounts = pd.to_numeric(raw_amounts, errors="coerce")
    invalid_amounts = raw_amounts.notna() & numeric_amounts.isna()
    if invalid_amounts.any():
        raise ValueError("order_value contains non-numeric values")
    events["order_value"] = numeric_amounts

    # Thoi gian giao chi tinh duoc khi co ca hai moc hop le.
    events["delivery_minutes"] = (
        events["delivered_at"] - events["created_at"]
    ).dt.total_seconds() / 60

    rows = []
    for target in targets.itertuples(index=False):
        t0 = target.prediction_time
        customer_history = events.loc[
            events["customer_id"].eq(target.customer_id)
        ]

        # Don da tao trong 30 ngay truoc T0 va ban ghi da co san tai T0.
        created_30d = customer_history.loc[
            customer_history["order_id"].ne(target.order_id)
            & customer_history["created_at"].ge(t0 - pd.Timedelta(days=30))
            & customer_history["created_at"].lt(t0)
            & customer_history["created_available_at"].le(t0)
        ]

        orders_count_30d = int(created_30d["order_id"].nunique())
        amount_known = created_30d.loc[
            created_30d["amount_available_at"].notna()
            & created_30d["amount_available_at"].le(t0)
        ]
        if created_30d.empty:
            spend_sum_30d = 0.0
        else:
            # Neu co don nhung tat ca amount deu thieu, ket qua van la NaN.
            spend_sum_30d = amount_known["order_value"].sum(min_count=1)

        # Chi dung don da giao trong cua so va su kien giao da duoc ghi nhan.
        delivered_90d = customer_history.loc[
            customer_history["order_id"].ne(target.order_id)
            & customer_history["created_at"].ge(t0 - pd.Timedelta(days=90))
            & customer_history["created_at"].lt(t0)
            & customer_history["created_available_at"].le(t0)
            & customer_history["delivered_at"].notna()
            & customer_history["delivered_at"].lt(t0)
            & customer_history["delivered_at_available_at"].notna()
            & customer_history["delivered_at_available_at"].le(t0)
            & customer_history["delivery_minutes"].ge(0)
        ]
        durations = delivered_90d["delivery_minutes"].dropna()
        delivery_count_90d = int(durations.count())
        delivery_mean_90d = (
            float(durations.mean()) if delivery_count_90d >= 1 else np.nan
        )
        delivery_std_90d = (
            float(durations.std(ddof=1)) if delivery_count_90d >= 2 else np.nan
        )

        rows.append({
            "order_id": target.order_id,
            "customer_id": target.customer_id,
            "orders_count_30d": orders_count_30d,
            "spend_sum_30d": spend_sum_30d,
            "delivery_count_90d": delivery_count_90d,
            "delivery_mean_90d": delivery_mean_90d,
            "delivery_std_90d": delivery_std_90d,
        })

    return pd.DataFrame(rows)
~~~

Đoạn mã có một số lựa chọn được ghi rõ:

1. **Một dòng mỗi đơn:** bảng đã được khử trùng theo order_id trước khi gọi hàm. Nếu nguồn là event log có nhiều sự kiện cho một đơn, phải dựng trạng thái đơn tại T0 theo quy tắc riêng.
2. **Count:** đếm order_id duy nhất đã tạo trong cửa sổ và có bản ghi sẵn sàng tại T0.
3. **Sum:** chỉ dùng order_value đã có tại T0. Nếu không có đơn lịch sử, tổng được quy ước là 0; nếu có đơn nhưng mọi giá trị tiền thiếu, kết quả là NaN.
4. **Delivery history:** chỉ dùng các đơn đã giao trước T0, trong cửa sổ 90 ngày và sự kiện giao đã được hệ thống ghi nhận tại T0.
5. **Mean và std:** mean cần ít nhất một thời lượng; sample standard deviation cần ít nhất hai. Khi không đủ mẫu, trả NaN thay vì giả vờ rằng biến động bằng 0.
6. **Không dùng nhãn tương lai:** không có trường late_over_15m trong phép tổng hợp này. Thời gian giao lịch sử chỉ được dùng khi đã hoàn tất và có sẵn trước T0.

Mã loại trừ tường minh order_id của đơn mục tiêu. Điều này quan trọng vì T0 có thể muộn hơn created_at vài giây do độ trễ ghi nhận; chỉ dùng điều kiện created_at < T0 chưa chắc đã loại được chính đơn đang dự đoán.

Trong hệ thống thật, cần xác định rõ việc đơn đã tạo nhưng sau đó bị hủy có được tính trong orders_count hay không. Ví dụ hiện tại đếm mọi đơn đã tạo, còn delivery statistics chỉ xét đơn đã giao; đó là hai tập đủ điều kiện khác nhau có chủ ý.

### 5.1. Dữ liệu minh họa và cách gọi

Một số dòng giả định:

~~~python
events = pd.DataFrame([
    {
        "order_id": "O101", "customer_id": "C01",
        "created_at": "2026-10-02T08:00:00+07:00",
        "created_available_at": "2026-10-02T08:00:05+07:00",
        "order_value": 180000,
        "amount_available_at": "2026-10-02T08:00:05+07:00",
        "delivered_at": "2026-10-02T08:32:00+07:00",
        "delivered_at_available_at": "2026-10-02T08:33:00+07:00",
    },
    {
        "order_id": "O103", "customer_id": "C01",
        "created_at": "2026-10-05T09:00:00+07:00",
        "created_available_at": "2026-10-05T09:00:04+07:00",
        "order_value": 220000,
        "amount_available_at": "2026-10-05T09:00:04+07:00",
        "delivered_at": "2026-10-05T09:41:00+07:00",
        "delivered_at_available_at": "2026-10-05T09:42:00+07:00",
    },
    {
        "order_id": "O104", "customer_id": "C01",
        "created_at": "2026-10-12T08:00:00+07:00",
        "created_available_at": "2026-10-12T08:00:03+07:00",
        "order_value": 150000,
        "amount_available_at": "2026-10-12T08:00:03+07:00",
        "delivered_at": "2026-10-12T08:29:00+07:00",
        "delivered_at_available_at": "2026-10-12T08:30:00+07:00",
    },
])

target_orders = pd.DataFrame([
    {
        "order_id": "O104",
        "customer_id": "C01",
        "prediction_time": "2026-10-12T08:00:03+07:00",
    }
])

# Trong vi du day du, O102 va O105 cua C02 cung duoc them vao events.
# O104 la don muc tieu, khong duoc tinh vao lich su cua chinh no.
features = build_customer_history_features(events, target_orders)
print(features)
~~~

Với các dòng trên, O104 có hai đơn lịch sử C01 trong cửa sổ 30 ngày, tổng giá trị 400.000; hai đơn đã giao trước đó có thời gian 32 và 41 phút, mean 36,5 phút và sample standard deviation xấp xỉ 6,36 phút. Đơn O104 không tham gia các phép tổng hợp của chính nó, dù bảng lịch sử có chứa bản ghi O104.

Đây là **mã minh họa rút gọn**, chưa bao gồm mọi cột/đơn của bảng ở phần đầu. Trong ví dụ đầy đủ, cần thêm các dòng lịch sử và đơn mục tiêu còn lại để tạo đầu ra tương ứng.

## 6. Tổng hợp trong SQL

Với dữ liệu lưu trong cơ sở dữ liệu quan hệ, có thể tổng hợp bằng **GROUP BY** khi chỉ cần một mốc chốt chung. Khi mỗi đơn có T0 riêng, cần phép nối có điều kiện thời gian (*point-in-time join*), chẳng hạn truy vấn con tương quan hoặc lateral join.

Ví dụ SQL dưới đây theo cú pháp gần PostgreSQL. Giả định:

- target_orders có một dòng cho mỗi đơn cần tạo feature và có prediction_time.
- orders_history có một dòng cho mỗi đơn lịch sử sau khi chuẩn hóa.
- created_available_at, amount_available_at và delivered_at_available_at ghi thời điểm thông tin sẵn có.
- Các timestamp đã được chuẩn hóa múi giờ thống nhất.

~~~sql
SELECT
    t.order_id,
    t.customer_id,
    COUNT(DISTINCT h.order_id) FILTER (
        WHERE h.order_id <> t.order_id
          AND h.created_at >= t.prediction_time - INTERVAL '30 days'
          AND h.created_at < t.prediction_time
          AND h.created_available_at <= t.prediction_time
    ) AS orders_count_30d,
    CASE
        WHEN COUNT(DISTINCT h.order_id) FILTER (
            WHERE h.order_id <> t.order_id
              AND h.created_at >= t.prediction_time - INTERVAL '30 days'
              AND h.created_at < t.prediction_time
              AND h.created_available_at <= t.prediction_time
        ) = 0 THEN 0
        ELSE SUM(h.order_value) FILTER (
            WHERE h.order_id <> t.order_id
              AND h.created_at >= t.prediction_time - INTERVAL '30 days'
              AND h.created_at < t.prediction_time
              AND h.created_available_at <= t.prediction_time
              AND h.amount_available_at <= t.prediction_time
        )
    END AS spend_sum_30d,
    COUNT(h.delivery_minutes) FILTER (
        WHERE h.order_id <> t.order_id
          AND h.created_at >= t.prediction_time - INTERVAL '90 days'
          AND h.created_at < t.prediction_time
          AND h.created_available_at <= t.prediction_time
          AND h.delivered_at < t.prediction_time
          AND h.delivered_at_available_at <= t.prediction_time
          AND h.delivery_minutes >= 0
    ) AS delivery_count_90d,
    AVG(h.delivery_minutes) FILTER (
        WHERE h.order_id <> t.order_id
          AND h.created_at >= t.prediction_time - INTERVAL '90 days'
          AND h.created_at < t.prediction_time
          AND h.created_available_at <= t.prediction_time
          AND h.delivered_at < t.prediction_time
          AND h.delivered_at_available_at <= t.prediction_time
          AND h.delivery_minutes >= 0
    ) AS delivery_mean_90d,
    STDDEV_SAMP(h.delivery_minutes) FILTER (
        WHERE h.order_id <> t.order_id
          AND h.created_at >= t.prediction_time - INTERVAL '90 days'
          AND h.created_at < t.prediction_time
          AND h.created_available_at <= t.prediction_time
          AND h.delivered_at < t.prediction_time
          AND h.delivered_at_available_at <= t.prediction_time
          AND h.delivery_minutes >= 0
    ) AS delivery_std_90d
FROM target_orders AS t
LEFT JOIN orders_history AS h
    ON h.customer_id = t.customer_id
   AND h.created_at < t.prediction_time
GROUP BY t.order_id, t.customer_id, t.prediction_time;
~~~

Truy vấn dùng **LEFT JOIN** để vẫn giữ đơn mục tiêu không có lịch sử. Một số lưu ý:

- SQL trên giả định một dòng mỗi order_id; nếu bảng lịch sử chứa nhiều dòng sự kiện, phép join có thể nhân bản số liệu sum/mean. Cần chuẩn hóa hoặc tổng hợp sự kiện về một bản ghi theo đơn trước.
- Điều kiện created_at < prediction_time loại đơn hiện tại và các đơn tạo sau T0.
- Điều kiện order_id <> t.order_id loại tường minh đơn mục tiêu, kể cả khi thời điểm xử lý T0 muộn hơn event time của đơn đó.
- Điều kiện availability bảo đảm bản ghi đã có trong hệ thống khi dự đoán.
- STDDEV_SAMP có thể trả NULL khi số giá trị hợp lệ ít hơn hai.
- SUM trả NULL nếu không có giá trị hợp lệ; CASE chỉ chuyển thành 0 khi không có đơn lịch sử trong cửa sổ, không biến nhóm toàn giá trị thiếu thành 0.
- Cần thống nhất việc lọc order_status, đơn hủy và thời điểm hoàn tất nhãn theo contract thực tế.

Tên hàm độ lệch chuẩn và cú pháp FILTER khác nhau giữa các hệ quản trị cơ sở dữ liệu. Hãy kiểm tra tài liệu hệ thống đang dùng và xác nhận kết quả trên bộ dữ liệu mẫu.

## 7. Mở rộng phép tổng hợp theo thời gian và theo nhóm

Count, sum, mean và standard deviation có thể được tính trên những phạm vi khác nhau. Không phải lúc nào một phép tổng hợp đơn cũng đủ diễn tả hành vi của thực thể.

### 7.1. Đếm theo ngày rồi đo độ biến động giữa các ngày

Hai đặc trưng sau khác nhau:

- **Standard deviation thời gian giao theo từng đơn:** đo độ phân tán của các thời lượng giao.
- **Standard deviation số đơn theo ngày:** đo mức độ đều đặn của hoạt động qua các ngày.

Ví dụ số đơn mỗi ngày của một khách là $[1,3,2]$:

$$
\operatorname{mean\_daily\_count}=\frac{1+3+2}{3}=2,
$$

và độ lệch chuẩn mẫu:

$$
s=\sqrt{\frac{(1-2)^2+(3-2)^2+(2-2)^2}{3-1}}=1.
$$

Để tạo đặc trưng này, phải **tổng hợp hai tầng**:

1. Đếm đơn theo customer và ngày.
2. Với mỗi customer tại T0, tính mean/std của các số đếm ngày trong cửa sổ.

Phải quyết định ngày không có đơn được biểu diễn bằng 0 hay bị bỏ khỏi chuỗi. Nếu bỏ ngày không hoạt động, mean/std sẽ đo cường độ trên ngày hoạt động; nếu thêm ngày 0, chúng đo cường độ trên toàn bộ lịch. Hai cách trả lời câu hỏi khác nhau.

### 7.2. Tỷ lệ từ count và denominator

Count thường có ý nghĩa hơn khi kết hợp với mẫu số:

$$
\text{late\_rate}=
\frac{\text{late orders}}{\text{eligible completed orders}}.
$$

Ví dụ một khách có 2 đơn trễ trong 4 đơn đủ điều kiện và khách khác có 20 đơn trễ trong 40 đơn đủ điều kiện; cả hai có tỷ lệ 50% nhưng độ tin cậy thống kê khác nhau. Vì thế nên giữ cả **late_count**, **eligible_count** và **late_rate**.

Chỉ đưa vào tử số và mẫu số các đơn có nhãn đã hoàn thiện và có sẵn trước T0. Nếu nhãn của đơn mới chưa thể biết, không được dùng nhãn đó để cập nhật tỷ lệ lịch sử.

### 7.3. Tạo đặc trưng ở nhiều cấp thực thể

Một đơn có thể có lịch sử ở nhiều cấp:

| Cấp | Ví dụ feature | Câu hỏi |
| --- | --- | --- |
| **Khách hàng** | orders_count_30d, spend_sum_30d | Khách thường đặt bao nhiêu và chi tiêu thế nào? |
| **Cửa hàng** | store_orders_count_7d, store_delivery_mean_30d | Cửa hàng đang có khối lượng và thời gian xử lý ra sao? |
| **Khu vực** | area_late_rate_30d, area_orders_count_7d | Khu vực có biến động nhu cầu hoặc tỷ lệ trễ thế nào? |
| **Tài xế** | courier_completed_count_30d, courier_delivery_std_30d | Lịch sử hoạt động của tài xế ra sao? |

Đặc trưng ở cấp cửa hàng hoặc khu vực có thể hữu ích khi khách hàng mới chưa có lịch sử. Nhưng cần kiểm soát **độ sẵn có tại T0**, quyền sử dụng dữ liệu, thay đổi nhóm và quy mô mẫu. Một khu vực chỉ có hai đơn không nên được diễn giải như khu vực có hàng nghìn đơn mà không kèm count hoặc cơ chế làm trơn phù hợp.

### 7.4. Chọn cửa sổ theo giả thuyết nghiệp vụ

Không nên tạo mọi tổ hợp cửa sổ và phép tổng hợp rồi giữ những feature tình cờ có điểm cao nhất trên test. Hãy gắn mỗi đặc trưng với một câu hỏi:

| Đặc trưng | Ý nghĩa giả thuyết |
| --- | --- |
| orders_count_7d | Mức hoạt động rất gần đây có liên quan tới rủi ro hiện tại không? |
| orders_count_90d | Mức hoạt động dài hơn có ổn định hơn cửa sổ ngắn không? |
| spend_sum_30d | Tổng giá trị giao dịch gần đây có bổ sung tín hiệu không? |
| delivery_mean_90d | Thời gian giao trung bình trong lịch sử có hữu ích không? |
| delivery_std_90d | Mức thiếu ổn định trong lịch sử có liên quan tới kết quả mới không? |
| daily_orders_std_30d | Nhịp hoạt động theo ngày có biến động không? |

Các cửa sổ 7/30/90 ngày là **lựa chọn minh họa**. Có thể chọn cửa sổ dựa trên chu kỳ mua hàng, độ dài mùa vụ, tốc độ thay đổi hành vi và thời gian nhãn hoàn thiện.

## 8. Đưa đặc trưng tổng hợp vào pipeline học máy

### 8.1. Tạo feature theo từng mốc dự đoán

Trong bảng huấn luyện, mỗi hàng cần có:

| Trường | Vai trò |
| --- | --- |
| order_id | Khóa quan sát, dùng ghép kết quả và truy vết; không nhất thiết là feature. |
| prediction_time | Mốc chốt để dựng các đặc trưng lịch sử. |
| customer_id | Khóa nhóm; thường không đưa trực tiếp vào model nếu chỉ dùng để join. |
| orders_count_30d | Đặc trưng count. |
| spend_sum_30d | Đặc trưng sum. |
| delivery_mean_90d | Đặc trưng mean. |
| delivery_std_90d | Đặc trưng biến động. |
| target | Nhãn của đơn hiện tại, chỉ dùng làm mục tiêu huấn luyện. |

Tạo feature **as-of từng prediction_time**, không tính một bảng aggregate toàn bộ lịch sử rồi ghép ngược vào các dòng cũ. Cách tổng hợp toàn bộ dữ liệu có thể vô tình đưa thông tin từ những sự kiện xảy ra sau T0 vào mẫu quá khứ.

### 8.2. Chia tập theo thời gian và tính lịch sử

Ví dụ:

~~~text
Thoi gian ---------------------------------------------------->
  TRAIN                  VALIDATION                TEST
  |--------------------|-------------------------|-------------|
  T0 cu                T0 moi hon                T0 tuong lai

Moi dong co feature duoc tinh tu su kien:
  event_time < prediction_time
  availability_time <= prediction_time
  order_id != target_order_id
~~~

Với mỗi dòng validation/test, có thể dùng các sự kiện lịch sử trước T0 nếu chúng **thực sự có sẵn trong hệ thống tại T0**. Đây là điều hệ thống thật cũng có thể làm khi dự đoán. Tuy nhiên, không dùng nhãn tương lai của các đơn trong validation/test trước khi nhãn ấy hoàn thiện; không dùng sự kiện đến muộn hoặc thông tin cập nhật sau T0.

Nếu mục tiêu là đánh giá khả năng khái quát hóa sang **thực thể hoàn toàn mới**, cần thêm phép chia theo entity (ví dụ customer không xuất hiện trong train). Chia theo thời gian và chia theo entity trả lời hai câu hỏi khác nhau; có thể phải đánh giá cả hai nếu triển khai có cả khách cũ lẫn khách mới.

### 8.3. Fit các phép biến đổi học từ dữ liệu chỉ trên train

Các phép tổng hợp theo quy tắc xác định như count/sum/mean/std theo cửa sổ không nhất thiết cần fit tham số toàn cục. Nhưng các bước sau có thể học tham số từ dữ liệu:

- Impute NaN bằng trung bình/trung vị.
- Chuẩn hóa bằng mean và standard deviation của feature.
- Cắt ngọn ngoại lệ theo quantile.
- Chọn feature hoặc giảm chiều.
- Làm trơn có tham số được chọn từ dữ liệu.

Những bước này cần **fit trên train**, rồi transform validation/test bằng cùng tham số đã fit. Không dùng toàn bộ dữ liệu trước khi chia để tính median, ngưỡng winsorization hoặc scale.

Ví dụ pipeline tối giản sau khi đã có bảng feature:

~~~python
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

numeric_features = [
    "orders_count_30d",
    "spend_sum_30d",
    "delivery_mean_90d",
    "delivery_std_90d",
]

numeric_pipeline = Pipeline([
    ("impute", SimpleImputer(strategy="median")),
    ("scale", StandardScaler()),
])

preprocess = ColumnTransformer([
    ("numeric", numeric_pipeline, numeric_features),
])

model = Pipeline([
    ("preprocess", preprocess),
    ("classifier", LogisticRegression(max_iter=1000)),
])

# X_train, y_train, X_valid, y_valid duoc tao tu split da co phien ban.
model.fit(X_train[numeric_features], y_train)
valid_probability = model.predict_proba(X_valid[numeric_features])[:, 1]
~~~

Pipeline trên chỉ minh họa tiền xử lý số và hồi quy logistic. Nó giả định bảng feature đã được tạo theo point-in-time đúng cách. Pipeline sklearn **không tự ngăn temporal leakage** nếu bảng đầu vào đã chứa các giá trị tương lai.

### 8.4. Đánh giá feature mới có thật sự hữu ích không?

Để kiểm tra giá trị của nhóm feature tổng hợp:

1. Xác định baseline, ví dụ chỉ dùng thông tin của đơn hiện tại.
2. Tạo candidate bằng cách thêm count/sum/mean/std lịch sử theo thực thể.
3. Giữ nguyên định nghĩa nhãn, snapshot, split và cách đánh giá.
4. So sánh trên cùng tập validation; nếu cần điều chỉnh, chỉ thực hiện trên train/validation.
5. Sau khi chốt mô hình, đánh giá một lần trên test độc lập.
6. Phân tích theo nhóm có/không có lịch sử, nhóm count nhỏ/lớn và giai đoạn thời gian.

Với bài toán phân loại mất cân bằng, có thể theo dõi Average Precision, precision/recall tại ngưỡng vận hành, log loss và số cảnh báo. Một feature làm tăng AP nhưng tạo thêm quá nhiều cảnh báo hoặc không ổn định với khách hàng mới có thể chưa phù hợp.

Không chỉ nhìn feature importance để kết luận đặc trưng gây ra kết quả. Tầm quan trọng của feature phụ thuộc mô hình, tương quan giữa các feature và phân phối dữ liệu.

## 9. Kiểm tra chất lượng đặc trưng tổng hợp

Một phép tổng hợp có thể chạy mà không báo lỗi nhưng vẫn sai do nhầm khóa, nhân bản bản ghi hoặc sai mốc thời gian. Nên có những kiểm tra độc lập với mô hình.

### 9.1. Kiểm tra khóa và số lượng

- Một dòng đầu ra ứng với đúng một khóa quan sát (ví dụ order_id).
- Mỗi order_id mục tiêu chỉ xuất hiện một lần.
- Count không âm và không vượt số bản ghi đủ điều kiện.
- Count distinct không lớn hơn count dòng.
- Sum của giá trị không âm không được âm, trừ khi nghiệp vụ có khoản điều chỉnh/hoàn tiền được định nghĩa riêng.
- Mean phải nằm trong miền hợp lý của biến gốc; standard deviation phải không âm.
- Nhóm chỉ có một giá trị hợp lệ có sample std là NaN, không phải 0.

### 9.2. Kiểm tra thời gian

Với mỗi feature của một đơn mục tiêu, kiểm tra:

$$
t_{\mathrm{event}}<T_0,\qquad
t_{\mathrm{available}}\le T_0,\qquad
\mathrm{history\_order\_id}\ne\mathrm{target\_order\_id}.
$$

Điều kiện này cần được điều chỉnh nếu nghiệp vụ định nghĩa chính xác cùng thời điểm T0 là đã sẵn sàng trước khi model chạy; khi đó phải có quy tắc thứ tự sự kiện hoặc sequence number rõ ràng. Không dùng so sánh thời gian mơ hồ ở ranh giới.

Nên tạo một vài ca kiểm thử thủ công:

1. Bản ghi xảy ra trước T0 và có sẵn trước T0: được tính.
2. Bản ghi xảy ra sau T0: bị loại.
3. Bản ghi xảy ra trước T0 nhưng đến hệ thống sau T0: bị loại.
4. Đơn mục tiêu có created_at sớm hơn prediction_time vài giây: vẫn bị loại bằng khóa.
5. Đơn giao trước T0 nhưng sự kiện giao được ghi nhận sau T0: không được tính vào delivery mean/std.

### 9.3. Kiểm tra phép tính bằng một nhóm nhỏ

Với một khách hàng có ba thời lượng giao hợp lệ $[30,40,50]$ phút, kiểm tra:

- Count = 3.
- Sum = 120 phút.
- Mean = 40 phút.
- Sample variance = 100 phút bình phương.
- Sample standard deviation = 10 phút.

Kiểm tra này giúp phát hiện sai khác do dùng ddof, đơn vị hoặc bản ghi trùng. Nếu hệ thống trả std bằng khoảng 8,16, có thể nó đang dùng độ lệch chuẩn tổng thể (ddof=0), chứ không nhất thiết code sai; cần đối chiếu định nghĩa đã chốt.

### 9.4. Kiểm tra khả năng tái tạo

Với một lần tạo feature, nên lưu:

| Metadata | Lý do |
| --- | --- |
| Dataset snapshot ID | Xác định dữ liệu nguồn. |
| Feature definition/version | Xác định cửa sổ, bộ lọc và công thức. |
| Prediction-time policy | Xác định T0 và availability semantics. |
| Entity key và observation key | Xác định nhóm và hàng đầu ra. |
| Window size | 7/30/90 ngày hoặc lifetime. |
| Aggregation parameters | ddof, min_count, quy tắc thiếu và làm trơn. |
| Code commit/environment | Tái tạo cách xử lý và thư viện. |
| Row counts and checks | Kiểm tra số mẫu, khóa trùng và miền giá trị. |

Nếu thay đổi cửa sổ 30 ngày thành 60 ngày, đó là thay đổi **định nghĩa feature** và nên có phiên bản mới hoặc metadata mới; không nên âm thầm ghi đè cột có cùng ý nghĩa cũ.

## 10. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Group theo nhầm khóa | Lịch sử của nhiều thực thể bị trộn hoặc một thực thể bị chia nhỏ. | Xác định entity key và kiểm tra quan hệ khóa trước khi tổng hợp. |
| Đếm số dòng thay vì số sự kiện duy nhất | Bản ghi cập nhật làm count tăng giả. | Khử trùng theo khóa sự kiện hoặc dùng count distinct đúng mục tiêu. |
| Tính trên toàn bộ lịch sử mà không có T0 | Feature chứa thông tin tương lai. | Tạo point-in-time aggregate cho từng observation. |
| Không lọc availability time | Dùng dữ liệu đến hệ thống sau thời điểm dự đoán. | Kiểm tra cả event time và ingestion/availability time. |
| Đưa đơn mục tiêu vào lịch sử | Count/sum bị cộng thêm, outcome có thể rò rỉ. | Loại tường minh target ID và kiểm tra bất biến thời gian. |
| Gộp nhóm không có bản ghi với nhóm toàn giá trị thiếu | Mô hình hiểu dữ liệu thiếu thành giá trị 0. | Lưu count, valid_count và missing_count riêng. |
| Đặt std bằng 0 khi chỉ có một quan sát | Giả định sai rằng biến động đã được quan sát và bằng 0. | Để NaN hoặc dùng quy tắc khác có giải thích; kèm count. |
| Nhầm std của từng giao dịch với std số giao dịch mỗi ngày | Feature trả lời câu hỏi khác. | Ghi rõ đơn vị quan sát trước khi tổng hợp. |
| Cộng giá trị khác đơn vị/tiền tệ | Sum không có ý nghĩa. | Chuẩn hóa đơn vị hoặc nhóm riêng theo đơn vị. |
| Fit ngưỡng/chuẩn hóa trên toàn bộ dữ liệu | Rò rỉ thống kê từ validation/test. | Fit tham số học được trên train. |
| Chỉ đánh giá trung bình, bỏ qua nhóm ít lịch sử | Feature có thể kém ổn định với khách mới. | Phân tích theo count/history bucket và nhóm cold-start. |
| So sánh model trên các split khác nhau | Không tách được tác động của feature khỏi biến động phép chia. | Giữ cùng split, nhãn và metric khi so sánh. |

## 11. Bài tập tự luyện

### Bài 1 — Tính bốn phép tổng hợp

Một khách hàng có thời gian giao của ba đơn trước T0 là **[24, 36, 30] phút**. Hãy tính:

a. Count và sum.

b. Mean.

c. Sample variance và sample standard deviation.

d. Nếu chỉ có một đơn hợp lệ, std mẫu được xử lý thế nào?

### Bài 2 — Chọn khóa và cửa sổ

Một bảng có nhiều dòng sự kiện cho mỗi đơn, mỗi đơn thuộc về một khách hàng. Mục tiêu là dự đoán giao trễ cho đơn mới tại T0. Bạn muốn tạo số đơn và tổng giá trị của khách trong 30 ngày gần đây.

Hãy nêu entity key, observation key, điều kiện thời gian và cách tránh đếm trùng một đơn có nhiều sự kiện.

### Bài 3 — Phát hiện rò rỉ thời gian

Đơn lịch sử H1 được giao lúc 09:00, nhưng sự kiện giao chỉ được hệ thống ghi nhận lúc 09:20. Một đơn mục tiêu cần dự đoán lúc 09:10.

H1 có được dùng để tính delivery_mean_90d tại T0 không? Giải thích.

### Bài 4 — Phân biệt thiếu và không có lịch sử

Ba khách hàng có dữ liệu trong cửa sổ:

| Khách | Số đơn | Giá trị hợp lệ | Giá trị tiền |
| --- | ---: | ---: | --- |
| C01 | 0 | 0 | Không có bản ghi |
| C02 | 2 | 0 | Cả hai đều thiếu |
| C03 | 2 | 1 | 100.000 và thiếu |

Hãy đề xuất orders_count, spend_sum, valid_count và missing_count phù hợp cho từng khách. Vì sao không nên cho cả ba spend_sum bằng 0?

### Bài 5 — Độ biến động đang đo điều gì?

Khách hàng A có thời gian giao các đơn [30, 40, 50] phút. Khách hàng B có số đơn theo ba ngày [1, 3, 2].

Nếu muốn đo sự ổn định thời gian giao của A và mức đều đặn đặt hàng của B, hãy xác định hai phép tổng hợp và đơn vị quan sát của từng phép.

### Bài 6 — Kiểm tra SQL

Một truy vấn nối bảng target_orders với orders_history theo customer_id rồi tính SUM(order_value). Trong orders_history, mỗi order_id có ba dòng cập nhật trạng thái. Vì sao tổng có thể bị nhân ba? Hãy nêu hai cách khắc phục.

### Bài 7 — Đánh giá feature mới

Baseline dùng thuộc tính của đơn hiện tại. Candidate bổ sung orders_count_30d, spend_sum_30d và delivery_std_90d. Hãy nêu cách thiết kế so sánh để kết luận nhóm feature có cải thiện dự đoán hay không.

### Gợi ý tự đối chiếu

1. (a) Count = 3, sum = 90 phút. (b) Mean = 30 phút. (c) Độ lệch so với mean là [-6, 6, 0], tổng bình phương = 72; sample variance = 72/2 = 36; sample std = 6 phút. (d) Với một giá trị, sample std chưa xác định; giữ NaN hoặc áp dụng chính sách đã định và cung cấp count.
2. Entity key là customer_id; observation key là order_id của đơn mục tiêu. Lọc event time trong [T0 - 30 ngày, T0), availability time không muộn hơn T0, loại target order_id; chuẩn hóa mỗi order_id về một bản ghi trước khi sum/count distinct.
3. **Không.** Dù event xảy ra lúc 09:00, hệ thống chưa biết sự kiện cho tới 09:20, sau T0 = 09:10. Dùng H1 sẽ tạo temporal leakage.
4. C01: orders_count = 0, valid_count = 0, missing_count = 0, spend_sum quy ước 0 do không có đơn. C02: orders_count = 2, valid_count = 0, missing_count = 2, spend_sum = NaN. C03: orders_count = 2, valid_count = 1, missing_count = 1, spend_sum = 100.000. Nếu cả ba bằng 0, C02 bị hiểu nhầm là không phát sinh chi tiêu.
5. A: std mẫu của thời gian giao theo từng đơn, đơn vị phút. B: trước tiên đếm số đơn theo từng ngày, sau đó tính std mẫu của các số đếm ngày; đơn vị là đơn/ngày. Hai đặc trưng mô tả hai kiểu biến động khác nhau.
6. Join nhân mỗi đơn thành ba dòng nên mỗi giá trị bị cộng ba lần. Có thể chọn bản ghi trạng thái đúng tại T0 bằng quy tắc as-of/deduplicate trước khi join; hoặc tổng hợp event log về một dòng theo order_id trước khi tính feature. COUNT DISTINCT không tự sửa được SUM bị nhân bản.
7. Giữ cùng snapshot, định nghĩa nhãn, split theo thời gian, quy tắc tiền xử lý và tập đánh giá; chỉ thay nhóm feature. Đánh giá trên validation, theo dõi metric chính và guardrail; phân tích nhóm có/không có lịch sử; khóa mô hình rồi đánh giá test độc lập.

## 12. Ghi nhớ

**Count** cho biết số lượng sự kiện, **sum** đo tổng giá trị, **mean** mô tả mức trung bình và **variance/standard deviation** mô tả độ biến động. Khi tổng hợp theo thực thể, các con số chỉ có ý nghĩa khi ta xác định đúng **entity key, observation key, cửa sổ, bộ lọc, đơn vị và thời điểm dữ liệu sẵn có**.

Một feature lịch sử phải được tạo theo từng mốc dự đoán, loại trừ đơn mục tiêu và không sử dụng sự kiện đến sau T0. Cần phân biệt không có lịch sử với giá trị thiếu, lưu count bên cạnh mean/std, kiểm tra bản ghi trùng và giữ định nghĩa tổng hợp nhất quán giữa train, validation, test và production.

Các phép tổng hợp đơn giản có thể tạo ra feature hữu ích cho mô hình học máy cổ điển, nhưng **chỉ phép đánh giá trên dữ liệu chưa thấy, theo cùng mục tiêu và quy trình có thể tái tạo, mới cho biết chúng thực sự cải thiện khả năng dự đoán hay không**.
