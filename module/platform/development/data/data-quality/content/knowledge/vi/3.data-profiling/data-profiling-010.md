# Lấy mẫu dữ liệu và giới hạn của kết luận từ mẫu

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định **tổng thể, khung lấy mẫu, đơn vị lấy mẫu, đơn vị phân tích và khoảng thời gian** trước khi thực hiện data profiling.
2. Phân biệt **lấy mẫu ngẫu nhiên đơn, phân tầng, hệ thống, theo cụm, theo thời gian và lấy mẫu có chủ đích**, cùng rủi ro thiên lệch của từng cách.
3. Tính tỷ lệ lỗi quan sát được, ước lượng sơ bộ sai số lấy mẫu và hiểu ý nghĩa của khoảng tin cậy.
4. Giải thích vì sao mẫu không thể tự chứng minh sự đầy đủ từ nguồn, độ duy nhất toàn tập, độ chính xác so với thực tế hay tính kịp thời đầu cuối.
5. Thiết kế kiểm tra hai tầng: **profiling trên mẫu** để khám phá, **đo/đối soát trên toàn bộ dữ liệu trọng yếu** để vận hành.
6. Thực hành lấy mẫu và tính chỉ số bằng **PostgreSQL**, đồng thời lấy mẫu dòng sự kiện bằng **Java**.

## 1. Vị trí của lấy mẫu trong đánh giá chất lượng dữ liệu

Trong module **DATA_QUALITY**, đánh giá chất lượng bao gồm **đầy đủ (completeness), hợp lệ (validity), chính xác (accuracy), nhất quán (consistency), duy nhất (uniqueness) và kịp thời (timeliness)**. Lấy mẫu là kỹ thuật chọn một phần dữ liệu để khám phá nhanh đặc điểm, phát hiện kiểu lỗi, kiểm tra quy tắc mới hoặc ước lượng tỷ lệ lỗi. Nó đặc biệt hữu ích khi tổng thể lớn, truy vấn toàn bộ tốn tài nguyên hoặc bước xác minh đòi hỏi con người.

**Lấy mẫu trả lời các câu hỏi về những gì mẫu cho thấy, với một mức bất định nhất định.** Mẫu không tự động chứng minh mọi bản ghi đều đúng và càng không chứng minh các bản ghi chưa hề vào hệ thống đã được kiểm tra.

Ví dụ, kho dữ liệu nhận 1 triệu thanh toán mỗi ngày. Bạn chọn 400 thanh toán để xem trường `customer_id` bị thiếu bao nhiêu lần. Nếu thấy 24 hàng thiếu:

- **Tỷ lệ thiếu trong mẫu** là 24/400 = **6%**.
- Nếu mẫu là **ngẫu nhiên đơn thực sự**, khung lấy mẫu bao phủ đúng tổng thể và các giả định thống kê hợp lý, có thể ước lượng tỷ lệ thiếu trong tổng thể với độ bất định.
- Nếu chỉ chọn 400 thanh toán mới nhất, kết quả 6% phản ánh **nhóm mới nhất**; không có cơ sở nói cả ngày cũng 6%.
- Nếu nguồn đã phát 1.010.000 thanh toán nhưng đích chỉ có 1.000.000, lấy mẫu trong đích không thể phát hiện **10.000 thanh toán không đến** nếu không đối chiếu với nguồn.

Phân biệt ba công dụng:

| Mục đích | Ví dụ | Kết luận được phép |
|---|---|---|
| **Khám phá** | Xem 200 bản ghi để tìm định dạng lạ, mã trạng thái mới | Xác định **lỗi đã quan sát**, đề xuất quy tắc cần đo thêm |
| **Ước lượng** | Chọn ngẫu nhiên 1.000 bản ghi từ khung đầy đủ | Ước lượng tỷ lệ lỗi trong **tổng thể đã xác định**, kèm bất định |
| **Kiểm soát vận hành** | Chặn mọi `payment_id` trùng trước khi quyết toán | Cần kiểm tra **toàn bộ phạm vi liên quan** hoặc cơ chế kiểm soát đầy đủ, không chỉ mẫu |

## 2. Xác định chính xác mình đang lấy mẫu cái gì

Trước khi chạy `ORDER BY random()`, phải định nghĩa năm yếu tố.

### 2.1. Tổng thể mục tiêu (*target population*)

Tổng thể là **toàn bộ đối tượng mà bạn muốn phát biểu kết luận**. Ví dụ:

> Tất cả giao dịch thanh toán phát sinh trong ngày nghiệp vụ 09/12/2026 theo múi giờ Asia/Ho_Chi_Minh, bao gồm giao dịch thành công, thất bại và đến muộn.

Nếu yêu cầu chỉ kiểm tra giao dịch thành công đã ghi sổ, tổng thể sẽ **khác**. Cần ghi rõ trạng thái, ngày theo **event time** hay **ingest time**, hệ thống nguồn và các loại sự kiện bị loại trừ.

### 2.2. Khung lấy mẫu (*sampling frame*)

Khung lấy mẫu là **danh sách các đơn vị thực tế có cơ hội được chọn**. Nó có thể là bảng SQL, manifest sự kiện, tập `payment_id`, snapshot theo partition hoặc danh sách khách hàng.

Tổng thể mục tiêu và khung lấy mẫu có thể khác nhau:

- Tổng thể: mọi thanh toán do nguồn phát.
- Khung: thanh toán đã đi tới bảng `payments_current`.
- **Lỗ hổng bao phủ (coverage error):** thanh toán thất lạc chưa có trong bảng đích **không thể được chọn**, kể cả khi câu lệnh lấy mẫu hoàn toàn ngẫu nhiên.

Muốn đo độ đầy đủ nguồn–đích, phải lấy **danh sách kỳ vọng từ nguồn** hoặc manifest đáng tin rồi đối chiếu, không chỉ lấy mẫu bảng đích.

### 2.3. Đơn vị lấy mẫu và đơn vị phân tích

Hai đơn vị này không nhất thiết giống nhau:

- **Lấy mẫu hàng:** mỗi hàng có một cơ hội được chọn. Thích hợp để xem lỗi định dạng ở mức hàng.
- **Lấy mẫu khóa giao dịch:** mỗi `payment_id` có một cơ hội được chọn; sau đó lấy **toàn bộ hàng** thuộc khóa để phát hiện bản ghi trùng.
- **Lấy mẫu khách hàng:** chọn `customer_id` rồi kiểm tra mọi giao dịch liên quan; phù hợp với bài toán chất lượng theo khách hàng.
- **Lấy mẫu ngày/batch:** chọn một ngày hoặc một batch, kiểm tra toàn bộ hàng trong ngày/batch. Các hàng trong cùng cụm có tương quan nên không được coi là hàng ngẫu nhiên độc lập.

**Grain** phải được định nghĩa trước. Một đơn hàng có thể có nhiều lần thanh toán hợp lệ, nên `order_id` không phải khóa duy nhất của mọi bảng thanh toán. Nếu bảng là sự kiện cập nhật trạng thái, một `payment_id` có thể xuất hiện nhiều lần một cách hợp lệ.

### 2.4. Phạm vi thời gian và phiên bản dữ liệu

Một batch chưa hoàn tất, các sự kiện đến trễ hoặc các bản ghi được cập nhật sau khi lấy mẫu có thể làm hai kết quả khác nhau dù cùng câu SQL. Cần lưu:

- Khoảng thời gian theo **event time**, múi giờ và cách đóng/mở biên.
- Snapshot hoặc phiên bản bảng tại thời điểm lấy mẫu.
- Watermark của nguồn/đích; cửa sổ chấp nhận dữ liệu đến muộn.
- Thời điểm lấy mẫu và thời điểm đánh giá.
- Chính sách với giao dịch xóa, hủy, sửa hoặc gửi lại.

Không nên so sánh hai báo cáo mẫu từ các snapshot khác nhau mà không ghi nhận biến động của dữ liệu.

### 2.5. Đích của phép kết luận

Một câu hỏi tốt là: **“Trong các giao dịch đã nhận và có `amount_vnd` vào ngày D, tỷ lệ giá trị âm là bao nhiêu?”** Một câu hỏi khó kiểm chứng từ mẫu đích là: **“Hệ thống đã nhận đủ tất cả giao dịch của ngày D chưa?”** Câu thứ hai cần danh sách kỳ vọng từ nguồn.

## 3. Các phương pháp lấy mẫu thường gặp

| Phương pháp | Cách chọn | Khi phù hợp | Hạn chế cần kiểm soát |
|---|---|---|---|
| **Ngẫu nhiên đơn (SRS)** | Mỗi đơn vị trong khung có xác suất chọn ngang nhau, không hoàn lại | Ước lượng tỷ lệ lỗi chung của một tổng thể đã xác định | Có thể bỏ sót nhóm nhỏ hoặc lỗi hiếm; chi phí lấy mẫu trên dữ liệu lớn |
| **Phân tầng (stratified)** | Chia thành nhóm loại trừ nhau, rồi chọn ngẫu nhiên trong từng nhóm | Cần thấy đủ kênh, vùng, trạng thái, đơn vị tiền, loại khách hàng | Phải dùng **trọng số** khi tỷ lệ lấy mẫu khác nhau giữa các tầng |
| **Hệ thống (systematic)** | Chọn điểm bắt đầu ngẫu nhiên, sau đó mỗi k đơn vị | Khung có thứ tự ổn định, cần triển khai đơn giản | Có thể lệch mạnh nếu thứ tự có chu kỳ, ví dụ batch lỗi lặp mỗi k bản ghi |
| **Theo cụm (cluster)** | Chọn ngẫu nhiên một số ngày, shard hoặc batch, rồi đo bên trong | Chi phí truy cập theo partition/cụm thấp | Các đơn vị trong cùng cụm tương quan; sai số thường lớn hơn SRS cùng số hàng |
| **Theo cửa sổ thời gian** | Chọn giờ, ngày hoặc giai đoạn cao điểm | Tìm lỗi phụ thuộc giờ, tải, lịch chạy pipeline | Không đại diện toàn kỳ nếu chỉ khảo sát giờ thuận tiện |
| **Có chủ đích / dựa vào rủi ro** | Chọn giao dịch giá trị lớn, hàng bị cảnh báo, bản ghi trễ | Điều tra lỗi hiếm hoặc nghiêm trọng, kiểm thử quy tắc | Không được dùng tỷ lệ lỗi trong nhóm chọn để ước lượng tỷ lệ toàn tổng thể |
| **Thuận tiện (convenience)** | Lấy 100/1.000 hàng đầu, cuối hoặc vừa truy cập được | Debug nhanh, xem cấu trúc | Rủi ro thiên lệch chọn mẫu cao; không có đảm bảo đại diện |

Một thiết kế tốt thường phối hợp **mẫu xác suất đại diện** để đo tỷ lệ chung và **mẫu có chủ đích** để tìm thêm lỗi nghiêm trọng. **Báo cáo hai nhóm riêng**: không trộn chúng rồi tính một tỷ lệ lỗi chung nếu không có xác suất lựa chọn/trọng số hợp lệ.

### 3.1. Vì sao `LIMIT 1000` không phải ngẫu nhiên?

~~~sql
SELECT *
FROM payments_current
LIMIT 1000;
~~~

Không có `ORDER BY`, PostgreSQL không bảo đảm thứ tự trả về. Với hệ thống mà dữ liệu được lưu theo thời gian, partition hoặc khóa, 1.000 hàng đầu có thể chỉ đến từ một kênh hay batch. Ngay cả `ORDER BY ingested_at DESC LIMIT 1000` cũng chỉ là **mẫu bản ghi mới nhất**, không phải mẫu đại diện cho cả ngày.

### 3.2. SRS đơn giản bằng PostgreSQL

~~~sql
SELECT payment_id, channel, customer_id, amount_vnd,
       event_at, ingested_at
FROM payments_current
WHERE business_date = DATE '2026-12-09'
ORDER BY random()
LIMIT 400;
~~~

Với snapshot cố định và mỗi hàng được biểu diễn đúng một lần trong khung, sắp xếp theo số ngẫu nhiên cho **mẫu ngẫu nhiên đơn không hoàn lại** của tối đa 400 hàng. Tuy nhiên, cách này có thể tốn tài nguyên vì phải sinh giá trị ngẫu nhiên và xử lý thứ tự trên nhiều hàng. Ngoài ra:

- Nếu bảng có hàng trùng, bạn đang lấy mẫu **hàng**, không phải **giao dịch phân biệt**.
- Nếu khung chưa nhận đủ sự kiện, mẫu chỉ đại diện dữ liệu **đã có trong khung**.
- Chạy lại `random()` có thể cho kết quả khác. Khi cần tái lập, hãy lưu **ID được chọn**, snapshot, tham số và mã quy tắc; chỉ ghi nhớ một seed không thể khôi phục dữ liệu đã thay đổi.

### 3.3. Lấy mẫu phân tầng

Giả sử có hai kênh thanh toán:

| Kênh | Tổng số giao dịch | Số được chọn ngẫu nhiên | Số thiếu `customer_id` trong mẫu | Tỷ lệ thiếu của tầng |
|---|---:|---:|---:|---:|
| A | 9.000 | 200 | 10 | **5%** |
| B | 1.000 | 200 | 30 | **15%** |
| **Tổng** | **10.000** | **400** | **40** | — |

Nếu cộng lỗi trong mẫu rồi chia 400, ta được **10%**. Nhưng đó là tỷ lệ của một mẫu đã cố ý cho kênh B chiếm **50% số mẫu**, trong khi B chỉ chiếm **10% tổng thể**.

Tỷ lệ thiếu **ước lượng cho tổng thể** phải có trọng số theo quy mô tầng:

\[
\hat p = \sum_{h=1}^{H} \frac{N_h}{N}\hat p_h
\]

Với \(N_A/N=0{,}9\), \(N_B/N=0{,}1\):

\[
\hat p = 0{,}9 \times 5\% + 0{,}1 \times 15\% = \mathbf{6\%}.
\]

**10% và 6% trả lời hai câu hỏi khác nhau.** Muốn ước lượng tỷ lệ toàn tổng thể trong thiết kế phân tầng không cân xứng, dùng **6%** theo trọng số, với giả định chọn ngẫu nhiên trong từng tầng và số lượng tổng thể từng tầng đúng. Không sử dụng sai số chuẩn của mẫu ngẫu nhiên đơn 400 hàng cho một mẫu phân tầng có trọng số nếu chưa điều chỉnh theo thiết kế.

Lấy mẫu phân tầng giúp nhận diện kênh nhỏ dễ bị bỏ sót trong SRS; nhưng nếu B không có trong khung dữ liệu do lỗi tích hợp, không thể “phân tầng” ra dữ liệu không tồn tại.

## 4. Hiểu mức độ chắc chắn của tỷ lệ lỗi trong mẫu

Giả sử chọn **400 hàng ngẫu nhiên đơn** từ một khung rất lớn và thấy **24 hàng thiếu** trường bắt buộc. Ước lượng tỷ lệ thiếu:

\[
\hat p = \frac{x}{n} = \frac{24}{400} = 0{,}06 = 6\%.
\]

Trong điều kiện gần đúng của SRS với các quan sát phù hợp, sai số chuẩn ước lượng tỷ lệ:

\[
SE(\hat p) \approx \sqrt{\frac{\hat p(1-\hat p)}{n}}.
\]

Với \(\hat p=0{,}06\), \(n=400\), ta có \(SE \approx 1{,}19\) **điểm phần trăm**. Khoảng 95% kiểu chuẩn xấp xỉ:

\[
\hat p \pm 1{,}96 \times SE
\approx 6\% \pm 2{,}3\%
\approx [3{,}7\%;\,8{,}3\%].
\]

Đây là **ví dụ xấp xỉ** để hiểu bất định, không phải chứng nhận rằng tỷ lệ lỗi thật nằm chắc chắn trong khoảng đó. Diễn giải đúng của *khoảng tin cậy 95%* theo tần suất là: nếu lặp lại quy trình lấy mẫu tương tự rất nhiều lần và xây khoảng theo cách đó, khoảng 95% các khoảng được tạo sẽ bao chứa tỷ lệ tổng thể thật, khi giả định thống kê thỏa mãn.

### 4.1. Các điều kiện để khoảng tin cậy có ý nghĩa

- Tổng thể và khung mẫu **được định nghĩa chính xác**, không thiếu nhóm trọng yếu.
- Mẫu có **cơ chế chọn xác suất đã biết**, không bị chọn lọc theo việc dễ kiểm tra.
- Số đơn vị được đếm đúng **grain**, không coi nhiều sự kiện từ một giao dịch là các giao dịch độc lập.
- Kết quả lỗi được gắn nhãn theo một **quy tắc nhất quán và đủ chính xác**.
- Phép tính sai số phù hợp với thiết kế: SRS, phân tầng, cụm, lấy mẫu không hoàn lại, v.v.
- Không diễn giải kết quả của **một ngày** thành kết luận cho **toàn bộ các ngày trong tương lai** khi dữ liệu có tính mùa vụ hoặc drift.

Nếu lấy mẫu **không hoàn lại** từ tổng thể hữu hạn và \(n\) là tỷ phần đáng kể của \(N\), có thể nhân sai số chuẩn gần đúng với hệ số hiệu chỉnh hữu hạn:

\[
FPC = \sqrt{\frac{N-n}{N-1}}.
\]

Nếu \(n\) rất nhỏ so với \(N\), hệ số gần 1 và thường không đáng kể. Nếu lấy mẫu theo cụm, cần tính sai số theo **cụm**, vì hàng trong cùng batch thường có lỗi chung.

### 4.2. Không thấy lỗi không có nghĩa là không có lỗi

Ví dụ bạn kiểm tra ngẫu nhiên 1.000 giao dịch và **không gặp lỗi**. Tỷ lệ lỗi quan sát là **0/1.000 = 0%**, nhưng không thể kết luận tỷ lệ lỗi của cả nguồn bằng 0%.

Với phép thử gần độc lập, mẫu xác suất đại diện và lỗi tương đối hiếm, **quy tắc gần đúng 3/n** cho giới hạn trên một phía khoảng 95% khi không phát hiện lỗi:

\[
p_{\text{upper}} \approx \frac{3}{n}.
\]

Với \(n=1.000\), giới hạn trên xấp xỉ **0,3%**. Điều này chỉ nói rằng dữ liệu tương thích với một số tỷ lệ lỗi khác 0; nó **không chứng minh đạt** chuẩn “0 lỗi”, không xác nhận nguồn dữ liệu đã đầy đủ và không đúng nguyên dạng khi mẫu bị phân tầng, tương quan hoặc có thiên lệch.

### 4.3. Vì sao mẫu nhỏ dễ bỏ sót lỗi hiếm?

Nếu một lỗi xuất hiện ở khoảng **0,1%** đơn vị và mỗi lần chọn gần độc lập, xác suất **không thấy lỗi** trong mẫu \(n\) được xấp xỉ bởi:

\[
P(\text{không thấy lỗi}) \approx (1-0{,}001)^n.
\]

| Cỡ mẫu n | Xác suất phát hiện ít nhất một lỗi 0,1% (xấp xỉ) |
|---:|---:|
| 100 | 9,5% |
| 400 | 33,0% |
| 1.000 | 63,2% |
| 3.000 | 95,0% |

Các tỷ lệ chỉ là minh họa theo mô hình gần độc lập, với tỷ lệ lỗi cố định và mẫu đại diện. Trong tổng thể hữu hạn, phép tính chính xác phải xét lấy mẫu không hoàn lại; khi lỗi tập trung vào một vài batch thì cần mô hình theo **cụm**.

Vì vậy, một mẫu 400 hàng nhìn thấy mọi trạng thái phổ biến **không loại trừ** rủi ro về trường hợp hiếm như chuyển tiền sai người nhận, trùng event ID ở một partition hoặc sự kiện đến muộn đúng thời điểm chốt sổ.

### 4.4. Chọn cỡ mẫu phù hợp với mục tiêu

Với ước lượng tỷ lệ theo SRS ở quy mô lớn, công thức lập kế hoạch sơ bộ:

\[
n_0 \approx \frac{z^2 p(1-p)}{e^2}
\]

Trong đó \(z\) là hệ số tin cậy (khoảng 1,96 cho 95%), \(p\) là tỷ lệ lỗi kỳ vọng, còn \(e\) là **biên sai số tuyệt đối** (ví dụ 0,05 tương đương 5 điểm phần trăm).

Nếu chưa biết \(p\), dùng \(p=0{,}5\) để ước tính cỡ mẫu bảo thủ. Với 95% và \(e=0{,}05\):

\[
n_0 \approx \frac{1{,}96^2 \times 0{,}5 \times 0{,}5}{0{,}05^2}
= 384{,}16,
\]

nên lấy tối thiểu **385 đơn vị** theo xấp xỉ này. Đó là cỡ mẫu để ước lượng **một tỷ lệ chung**, không phải đảm bảo phát hiện mọi loại lỗi hay kiểm chứng mọi chiều chất lượng. Nếu cần độ chính xác riêng cho từng kênh nhỏ, cỡ mẫu trong **mỗi tầng** cũng phải đủ.

Nên tăng cỡ mẫu hoặc điều chỉnh phương pháp khi có lấy mẫu cụm, dữ liệu liên quan nhau, dự kiến không thể kiểm chứng một số bản ghi, nhiều subgroup cần báo cáo hoặc tỷ lệ lỗi rất thấp. Với lỗi cực hiếm, đôi khi **kiểm tra trực tiếp toàn bộ giao dịch rủi ro cao** hữu hiệu hơn tăng cỡ mẫu ngẫu nhiên đơn.

## 5. Những thiên lệch mẫu thường làm kết luận sai

### 5.1. Thiên lệch bao phủ (*coverage bias*)

Bảng đích chỉ chứa dữ liệu **đã đi qua pipeline**. Nếu nguồn A lỗi mạng khiến 20% sự kiện mất trước khi ghi vào đích, mẫu ngẫu nhiên 1.000 hàng trong đích có thể **không chứa một lỗi schema nào**, trong khi độ đầy đủ đầu cuối rất kém.

**Khắc phục:** đối soát số lượng và khóa sự kiện từ **manifest nguồn**, theo ngày, nguồn, partition, loại sự kiện và watermark.

### 5.2. Thiên lệch chọn mẫu (*selection bias*)

Chỉ kiểm tra bản ghi:

- Có trạng thái `SUCCESS` vì dễ đối soát.
- Có `customer_id` vì cần join với bảng khách hàng.
- Đã vượt qua kiểm tra schema đầu vào.
- Xuất hiện trong giờ hành chính.

Các thao tác đó loại bỏ chính các tình huống có thể nhiều lỗi nhất. Khi điều kiện chọn phụ thuộc vào kết quả cần đo, tỷ lệ quan sát có thể lệch có hệ thống. Hãy giữ mọi nhóm liên quan trong khung và phân loại các trường hợp không xác minh được.

### 5.3. Thiên lệch thời gian và lỗi theo cụm

Một pipeline có thể phát sinh lỗi chỉ từ 02:00–02:10 vì lịch nạp định kỳ. Mẫu cuối ngày lấy đều các giờ có thể không gặp lỗi; mẫu một giờ cao điểm có thể khiến tỷ lệ lỗi bị phóng đại. Việc chọn 5.000 hàng từ **một batch** không cho 5.000 quan sát độc lập nếu nguyên nhân lỗi nằm ở batch.

**Khắc phục:** phân tầng hoặc giám sát theo cửa sổ thời gian, batch, mã nguồn, vùng và loại nghiệp vụ; giữ nhãn cụm khi ước lượng sai số.

### 5.4. Thiên lệch sống sót (*survivorship bias*)

Nếu chỉ còn dữ liệu của khách hàng đang hoạt động, lỗi trong các bản ghi đã xóa, hết hạn, lưu trữ hoặc không thể join sẽ không xuất hiện. Tỷ lệ lỗi trên các bản ghi “sống sót” không thể áp dụng cho toàn bộ lịch sử.

### 5.5. Dữ liệu sai nhãn và nguồn chuẩn không đáng tin

Một địa chỉ đúng định dạng không đồng nghĩa **đúng thực tế**. Nếu người kiểm chứng chỉ nhìn dữ liệu trong cùng một hệ thống, họ có thể xác nhận sai vì nguồn tham chiếu cũng sai. Khi đo **chính xác**, cần nguồn có thẩm quyền, xác minh độc lập hoặc quy trình đánh giá thủ công có hướng dẫn và mức đồng thuận.

Bản ghi không thể đối chiếu phải được báo là **không xác minh được**, không tự tính là đúng.

### 5.6. Bẫy chọn mẫu theo kết quả rồi gán cho tổng thể

Nếu bạn cố ý lấy nhiều bản ghi có cảnh báo `amount_vnd < 0`, bạn sẽ tìm được nhiều lỗi để điều tra. Nhưng tỷ lệ lỗi của mẫu đó không phải tỷ lệ lỗi của **mọi giao dịch**. Mẫu dựa vào rủi ro hữu ích để tìm nguyên nhân, nhưng phải giữ riêng kết quả khỏi mẫu xác suất dùng để ước lượng.

## 6. Giới hạn suy luận đối với sáu chiều chất lượng

| Chiều | Mẫu có thể làm được | Điều mẫu **chưa đủ để khẳng định** | Kiểm tra bổ sung phù hợp |
|---|---|---|---|
| **Đầy đủ** | Ước lượng tỷ lệ trường bắt buộc bị NULL/rỗng trong các hàng **đã đến** | Nguồn đã phát đủ sự kiện tới đích | Anti-join theo manifest/source ID, kiểm soát count theo partition và watermark |
| **Hợp lệ** | Ước lượng tỷ lệ giá trị sai miền, sai kiểu, vi phạm điều kiện | Mọi bản ghi trong cả pipeline đều hợp lệ | Kiểm tra tự động trên toàn batch, đặc biệt các trường CDE |
| **Chính xác** | Xác minh một mẫu so với nguồn có thẩm quyền | Mọi giá trị còn lại đều chính xác; nguồn tham chiếu chắc chắn đúng | Đối soát nguồn chuẩn trên toàn bộ giao dịch trọng yếu, kiểm chứng độc lập |
| **Nhất quán** | Kiểm tra quan hệ liên trường trên mẫu và một phần join | Toàn bộ ràng buộc giữa bảng/hệ thống đều được giữ | Kiểm tra join, aggregate, business invariants trên phạm vi dữ liệu |
| **Duy nhất** | Đếm trùng trong **mẫu khóa** khi kéo đủ hàng theo từng khóa | Không còn khóa trùng ngoài mẫu; không có duplicate xuyên partition | Unique constraint, kiểm tra nhóm toàn bộ khóa, idempotency |
| **Kịp thời** | Ước lượng độ trễ của hàng đã nhận có timestamp | Dữ liệu bị thất lạc/treo chưa tới không bị trễ; pipeline luôn đáp ứng SLA | Source heartbeat, event-time watermark, end-to-end latency, phân vị p95/p99 |

### Trường hợp quan trọng: kiểm tra trùng bằng mẫu hàng

Giả sử một giao dịch `P-007` xuất hiện hai lần giữa **1 triệu hàng**. Bạn lấy ngẫu nhiên **400 hàng**. Khả năng cả hai bản sao cùng vào mẫu là rất nhỏ. Nếu hai bản sao không cùng vào mẫu, lệnh `GROUP BY payment_id HAVING COUNT(*) > 1` chạy **chỉ trên mẫu 400 hàng** sẽ bỏ sót lỗi trùng.

Có hai cách đúng tùy mục đích:

1. **Đo toàn bộ:** nhóm/kiểm soát khóa trên **toàn tập bảng hiện hành** để xác định mọi `payment_id` trùng.
2. **Khảo sát theo khóa:** chọn ngẫu nhiên các **ID phân biệt**, sau đó kéo **mọi hàng trong tập gốc** ứng với mỗi ID; đo tỷ lệ ID có nhiều hàng. Kết quả là **tỷ lệ khóa bị trùng**, không phải trực tiếp tỷ lệ hàng dư trên tổng hàng.

Tương tự, nếu có 100 khách hàng nhưng mỗi khách hàng có 10.000 sự kiện, lấy mẫu theo hàng sẽ ưu tiên khách hàng có nhiều sự kiện. Muốn suy luận “tỷ lệ khách hàng bị ảnh hưởng”, phải lấy mẫu theo **khách hàng** hoặc dùng trọng số xác suất phù hợp.

## 7. Quy trình lấy mẫu và ước lượng bằng PostgreSQL

Giả sử bảng `payments_current` có các trường:

~~~text
payment_id, channel, customer_id, amount_vnd, status,
business_date, event_at, ingested_at
~~~

`business_date` là ngày nghiệp vụ đã chuẩn hóa theo quy ước; `event_at` và `ingested_at` là `timestamptz`. Để minh họa, bảng có thể chứa nhiều hàng cùng `payment_id` do lỗi; không mặc định bản ghi trùng đã được loại.

### 7.1. Chọn ngẫu nhiên tối đa 200 hàng trong mỗi kênh

~~~sql
WITH population AS (
    SELECT payment_id, channel, customer_id, amount_vnd,
           status, business_date, event_at, ingested_at
    FROM payments_current
    WHERE business_date = DATE '2026-12-09'
),
ranked AS (
    SELECT p.*,
           COUNT(*) OVER (PARTITION BY channel) AS population_n,
           ROW_NUMBER() OVER (
               PARTITION BY channel
               ORDER BY random()
           ) AS sample_rank
    FROM population AS p
),
sampled AS (
    SELECT *
    FROM ranked
    WHERE sample_rank <= 200
),
strata AS (
    SELECT
        channel,
        MAX(population_n) AS population_n,
        COUNT(*) AS sample_n,
        COUNT(*) FILTER (
            WHERE customer_id IS NULL
               OR BTRIM(customer_id) = ''
        ) AS missing_customer_n,
        COUNT(*) FILTER (
            WHERE amount_vnd IS NOT NULL
              AND amount_vnd < 0
        ) AS negative_amount_n
    FROM sampled
    GROUP BY channel
)
SELECT
    channel,
    population_n,
    sample_n,
    missing_customer_n,
    negative_amount_n,
    ROUND(100.0 * missing_customer_n
          / NULLIF(sample_n, 0), 2) AS missing_customer_sample_pct,
    ROUND(
        100.0 * SUM(
            population_n::numeric
            * missing_customer_n / NULLIF(sample_n, 0)
        ) OVER ()
        / NULLIF(SUM(population_n) OVER (), 0), 2
    ) AS estimated_global_missing_pct
FROM strata
ORDER BY channel;
~~~

**Ý nghĩa của truy vấn:**

- Phần `ranked` chọn hàng ngẫu nhiên **bên trong mỗi kênh**, nên mỗi hàng trong một kênh có cơ hội ngang nhau.
- Tầng có dưới 200 hàng được lấy toàn bộ. Tầng lớn hơn lấy 200. Các tầng có kích thước khác nhau được **gán trọng số theo `population_n`** khi ước lượng tỷ lệ chung.
- Kênh NULL hình thành một tầng riêng theo `PARTITION BY channel`/ `GROUP BY channel`; cần kiểm tra liệu đó có phải lỗi chất lượng của chính `channel` hay không.
- Truy vấn đo **đầy đủ customer_id** và **hợp lệ số tiền không âm** trên dữ liệu đến đích. Mỗi chỉ số có mẫu số, ý nghĩa nghiệp vụ và quy tắc riêng.
- Đây là ước lượng từ mẫu; không thể kết luận 100% dữ liệu hoặc cả ngày đã nhận đủ mọi giao dịch từ nguồn.

Khi áp dụng thật, nên lưu danh sách hàng được chọn, snapshot của tổng thể và kích thước của từng tầng để **người kiểm tra có thể lặp lại đánh giá**. Nếu business rule cho phép số tiền âm ở giao dịch hoàn trả, cần phân tầng/đặt quy tắc theo loại giao dịch thay vì đánh dấu mọi số âm là lỗi.

### 7.2. Lấy mẫu khóa rồi tìm **mọi bản sao** trong bảng gốc

~~~sql
WITH distinct_keys AS (
    SELECT DISTINCT payment_id
    FROM payments_current
    WHERE business_date = DATE '2026-12-09'
      AND payment_id IS NOT NULL
      AND BTRIM(payment_id) <> ''
),
sampled_keys AS (
    SELECT payment_id
    FROM distinct_keys
    ORDER BY random()
    LIMIT 400
),
all_rows_for_sampled_keys AS (
    SELECT p.payment_id, COUNT(*) AS copies
    FROM payments_current AS p
    JOIN sampled_keys AS s USING (payment_id)
    WHERE p.business_date = DATE '2026-12-09'
    GROUP BY p.payment_id
)
SELECT
    COUNT(*) AS sampled_distinct_keys,
    COUNT(*) FILTER (WHERE copies > 1) AS duplicated_key_count,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE copies > 1)
        / NULLIF(COUNT(*), 0), 2
    ) AS duplicated_keys_sample_pct
FROM all_rows_for_sampled_keys;
~~~

Phép đo này phù hợp **nếu mô hình nghiệp vụ quy định mỗi `payment_id` có đúng một bản ghi trong `payments_current` cho ngày đó**. Nếu bảng chứa các phiên bản lịch sử, `copies > 1` có thể hoàn toàn hợp lệ. Câu truy vấn cũng **không kiểm tra khóa NULL/rỗng** vì đã loại chúng khỏi khung; hãy đếm chúng trong phép kiểm tra đầy đủ/hợp lệ riêng.

Kết quả cho biết **tỷ lệ ID được lấy mẫu có hơn một hàng trong ngày**, với mọi hàng liên quan được đọc từ dữ liệu gốc. Nó không trực tiếp cho biết **tổng số hàng dư** hay danh sách mọi ID bị trùng trên toàn bộ tập.

### 7.3. Đầy đủ nguồn–đích phải được kiểm tra từ nguồn

Giả sử nguồn có manifest đáng tin `source_manifest(event_id, business_date)`, còn đích có `payment_events(event_id, business_date)`. Truy vấn dưới đây kiểm tra **tất cả** ID kỳ vọng cho một ngày:

~~~sql
WITH expected AS (
    SELECT DISTINCT event_id
    FROM source_manifest
    WHERE business_date = DATE '2026-12-09'
      AND event_id IS NOT NULL
),
coverage AS (
    SELECT
        e.event_id,
        EXISTS (
            SELECT 1
            FROM payment_events AS t
            WHERE t.event_id = e.event_id
              AND t.business_date = DATE '2026-12-09'
        ) AS arrived
    FROM expected AS e
)
SELECT
    COUNT(*) AS expected_event_ids,
    COUNT(*) FILTER (WHERE arrived) AS arrived_event_ids,
    COUNT(*) FILTER (WHERE NOT arrived) AS missing_event_ids,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE arrived)
        / NULLIF(COUNT(*), 0), 2
    ) AS source_to_target_coverage_pct
FROM coverage;
~~~

Đây là **kiểm tra bao phủ**, không phải phép ước lượng từ mẫu. Nó chỉ chính xác khi manifest phản ánh đủ các sự kiện cần có, `event_id` là khóa đúng, phép ghép ngày đúng và cửa sổ chờ sự kiện đến muộn đã đóng. Nếu chưa đến thời điểm hoàn tất đồng bộ, hãy báo **chưa đầy đủ theo watermark hiện tại** thay vì kết luận mọi sự kiện chưa tới đều mất.

### 7.4. Ghi kết quả kèm thiết kế mẫu

Tối thiểu nên lưu metadata của mỗi lần đo:

~~~text
profile_run_id, dataset, snapshot_id, business_date,
population_definition, frame_definition, grain, sample_unit,
sampling_method, sampling_seed_or_id_list,
stratum, population_n, sample_n, measured_rule,
error_count, estimate, uncertainty_method,
source_watermark, measured_at, reviewer
~~~

Nếu thiếu `frame_definition`, `grain` hoặc `sampling_method`, một con số như “tỷ lệ hợp lệ 99,8%” gần như không thể thẩm định. Nếu kiểm tra chính xác bằng con người, lưu thêm phương pháp xác minh, tỷ lệ không thể xác minh và nguồn chuẩn.

## 8. Lấy mẫu luồng dữ liệu bằng Java: reservoir sampling

Trong pipeline streaming, không phải lúc nào cũng biết tổng số sự kiện trước khi bắt đầu. **Reservoir sampling** cho phép giữ một mẫu có kích thước cố định trong khi lần lượt duyệt qua các sự kiện. Với thuật toán chuẩn và bộ sinh số ngẫu nhiên phù hợp, mỗi sự kiện **đã đi qua thuật toán** có cùng xác suất nằm trong reservoir sau khi xử lý xong luồng.

Ví dụ Java 17 sử dụng thuật toán R:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.SplittableRandom;
import java.util.random.RandomGenerator;

public final class ReservoirSampler<T> {
    private final int capacity;
    private final RandomGenerator random;
    private final List<T> reservoir = new ArrayList<>();
    private long seen = 0;

    public ReservoirSampler(int capacity, RandomGenerator random) {
        if (capacity <= 0) {
            throw new IllegalArgumentException("capacity must be positive");
        }
        if (random == null) {
            throw new IllegalArgumentException("random generator required");
        }
        this.capacity = capacity;
        this.random = random;
    }

    public void accept(T item) {
        if (seen == Long.MAX_VALUE) {
            throw new IllegalStateException("event counter overflow");
        }
        seen++;
        if (reservoir.size() < capacity) {
            reservoir.add(item);
            return;
        }

        long selected = random.nextLong(seen); // 0..seen-1
        if (selected < capacity) {
            reservoir.set((int) selected, item);
        }
    }

    public List<T> snapshot() {
        return List.copyOf(reservoir);
    }

    public long seenCount() {
        return seen;
    }

    public static void main(String[] args) {
        var sampler = new ReservoirSampler<String>(
                3, new SplittableRandom(2026L));

        List.of("P-01", "P-02", "P-03", "P-04", "P-05", "P-06")
            .forEach(sampler::accept);

        System.out.println("Seen: " + sampler.seenCount());
        System.out.println("Sample: " + sampler.snapshot());
    }
}
~~~

**Giới hạn của reservoir sampling:**

- Đây là mẫu của **những sự kiện thực sự được đưa vào `accept`**, không phải các sự kiện chưa đến, đã rơi khỏi queue hoặc bị lọc trước đó.
- Nếu một giao dịch được gửi nhiều lần, từng **lần gửi** có cơ hội được chọn; không tương đương với lấy mẫu theo `payment_id` phân biệt.
- Cửa sổ thời gian, restart và checkpoint quyết định tổng thể của mẫu; nếu một worker khởi động lại giữa chừng mà không phục hồi state, mẫu mới không còn đại diện toàn bộ cửa sổ.
- Luồng gồm nhiều shard cần cách lấy mẫu hợp nhất có xác suất đúng hoặc thiết kế phân tầng phù hợp; không được đơn giản nối các reservoir có quy mô nguồn rất khác nhau rồi coi như SRS.
- Khi lỗi đến theo cụm, khoảng tin cậy dựa trên giả định các sự kiện độc lập có thể quá lạc quan.

Nếu dùng kết quả để giám sát sản xuất, cần lưu checkpoint, số sự kiện đã thấy, định nghĩa cửa sổ, timestamp, nguồn/shard và các ID đã lấy mẫu. Không dùng reservoir làm biện pháp duy nhất cho quy tắc cần **kiểm soát toàn bộ** như khóa duy nhất của thanh toán trước khi chi trả.

## 9. Kết hợp mẫu, quy tắc đầy đủ và giám sát bất thường

Một chương trình data profiling có thể dùng quy trình sau:

1. **Chọn nhu cầu sử dụng:** báo cáo tài chính cần chính xác và đối soát; dashboard thời gian gần thực cần timeliness.
2. **Lập danh sách CDE và luồng dữ liệu:** xác định bảng nguồn, đích, grain, các join và quyết định phụ thuộc.
3. **Xác định tổng thể/khung:** thời điểm và trạng thái dữ liệu; kiểm tra sự kiện đã nhận, chưa nhận, đến muộn.
4. **Khám phá bằng mẫu:** chọn ngẫu nhiên đơn hoặc phân tầng; bổ sung mẫu có chủ đích cho các loại lỗi hiếm.
5. **Đặt quy tắc:** chuyển lỗi phát hiện thành điều kiện SQL/Java theo đúng chiều chất lượng.
6. **Đo đầy đủ trên tập quan trọng:** kiểm tra khóa, tính bao phủ từ nguồn, ràng buộc CDE, đối soát và SLA theo từng batch.
7. **Giám sát xu hướng:** mẫu có thể cảnh báo sự thay đổi phân bố; theo dõi tỷ lệ lỗi cùng `sample_n`, từng kênh, giờ, owner và độ bất định.
8. **Xử lý lỗi:** cách ly hoặc gắn cờ; điều tra nguyên nhân, nạp bù/idempotent, xác minh lại cả tập ảnh hưởng.
9. **Tái đánh giá:** khi schema, phân bố, lưu lượng, lịch nạp hoặc hệ thống nguồn thay đổi, xem lại thiết kế mẫu và ngưỡng.

### 9.1. Mẫu có thể báo động, nhưng cần điều tra phạm vi thật

Giả sử mẫu hôm nay cho thấy tỷ lệ `customer_id` thiếu tăng từ khoảng 1% lên 8%. Đây là **tín hiệu cần điều tra**, chưa xác định nguyên nhân. Cần hỏi:

- Kênh hay batch nào đóng góp thay đổi?
- Số lượng mỗi tầng có thay đổi khiến tỷ lệ toàn cục thay đổi dù tỷ lệ từng tầng ổn định không?
- Điều kiện join, thời gian xử lý hoặc schema có thay đổi?
- Mẫu các ngày có cùng thiết kế và cùng snapshot/watermark không?
- Có thay đổi cách xác định giá trị thiếu (NULL, chuỗi rỗng, UNKNOWN) không?

Khi phát hiện vấn đề, dùng truy vấn xác định **toàn bộ phạm vi chịu ảnh hưởng** trước khi xử lý hoặc báo cáo thiệt hại.

### 9.2. Không biến “100% đạt trong mẫu” thành “100% đạt SLA”

Nếu cả 400 hàng trong mẫu đều đến trước 15 phút, bạn biết tỷ lệ đúng hạn **quan sát trong mẫu** là 100%. Nhưng các hàng **chưa đến** không thể được chọn; độ trễ của chúng có thể nghiêm trọng hơn. Để đo SLA đầu cuối, nên kết hợp **manifest nguồn, watermark, heartbeat, độ trễ theo event time và thời điểm công bố dữ liệu**.

Mẫu cũng không thay thế các kiểm soát mạnh như unique constraint, idempotent upsert, foreign key ở nơi phù hợp, số lượng kỳ vọng và đối soát toàn phần các giao dịch quan trọng.

## 10. Bài tập tình huống có lời giải

**Bối cảnh:** Nhóm dữ liệu nhận thanh toán từ hai kênh A và B. Trong một ngày, bảng đích có 9.000 hàng kênh A và 1.000 hàng kênh B. Nhóm khảo sát chọn ngẫu nhiên **200 hàng mỗi kênh**, phát hiện 10 hàng A và 30 hàng B thiếu `customer_id`. Một truy vấn riêng cho biết nguồn kỳ vọng 10.200 giao dịch nhưng đích chỉ có 10.000 giao dịch phân biệt, giả sử đối chiếu ID chính xác và đã hết cửa sổ đến muộn.

**Câu hỏi:**

1. Tính tỷ lệ thiếu `customer_id` trong từng tầng và tỷ lệ của mẫu gộp 400 hàng.
2. Ước lượng tỷ lệ thiếu `customer_id` cho 10.000 hàng đích theo trọng số tầng. Vì sao con số này khác tỷ lệ của mẫu gộp?
3. Có được dùng kết quả ước lượng ở câu 2 để khẳng định 10.200 giao dịch nguồn đều đầy đủ `customer_id` không?
4. Tỷ lệ bao phủ nguồn–đích là bao nhiêu? Đây có phải là tỷ lệ **đầy đủ trường `customer_id`** không?
5. Nếu trong 400 hàng mẫu không thấy `payment_id` trùng, có thể công bố “không trùng trong 10.000 hàng” không?
6. Đề xuất một kiểm soát nên **chạy toàn bộ** và một bài toán nên **lấy mẫu phân tầng**.

### Gợi ý lời giải

1. Kênh A: **10/200 = 5%**. Kênh B: **30/200 = 15%**. Mẫu gộp: **40/400 = 10%**.
2. Tỷ trọng tổng thể A = 9.000/10.000 = 90%, B = 10%. Tỷ lệ ước lượng = **0,9 × 5% + 0,1 × 15% = 6%**. Mẫu gộp cho B trọng số 50%, không phản ánh tỷ trọng B trong khung thực.
3. **Không.** Chỉ ước lượng trên dữ liệu ở đích. 200 giao dịch chưa có ở đích không được chọn, chưa thể biết chất lượng trường của chúng.
4. Bao phủ = **10.000/10.200 ≈ 98,04%**, theo giả định manifest đúng và các khóa phân biệt. Đây là **đầy đủ cấp tập sự kiện**, không phải đầy đủ `customer_id`.
5. **Không.** Lấy mẫu hàng có thể bỏ sót cả bản sao hoặc chỉ thấy một bản sao của khóa trùng. Cần đo toàn bộ hoặc lấy mẫu **khóa** rồi kéo đủ hàng cho từng khóa; ngay cả phép lấy mẫu khóa vẫn còn sai số.
6. **Toàn bộ:** đối soát ID nguồn–đích hoặc kiểm tra uniqueness của `payment_id` trước báo cáo quyết toán. **Phân tầng:** ước lượng tỷ lệ thiếu `customer_id` cho từng kênh và toàn bộ dữ liệu đã nhận, kèm trọng số, cỡ mẫu và bất định.

## 11. Checklist trước khi công bố kết quả từ mẫu

- [ ] Đã ghi rõ **câu hỏi, tổng thể mục tiêu, khung lấy mẫu và grain**.
- [ ] Đã xác định snapshot, event time, ingest time, watermark và cửa sổ đến muộn.
- [ ] Đơn vị lấy mẫu trùng với đơn vị muốn suy luận, hoặc đã dùng trọng số thích hợp.
- [ ] Có cơ chế chọn xác suất nếu mục tiêu là **ước lượng tỷ lệ tổng thể**.
- [ ] Mẫu có bao phủ nhóm nhỏ, trạng thái lỗi, mùa vụ và nguồn dữ liệu rủi ro cao không?
- [ ] Có ghi đầy đủ quy mô \(N\), cỡ mẫu \(n\), số lỗi \(x\), mẫu số và quy tắc lỗi.
- [ ] Khi lấy mẫu phân tầng/cụm đã tính/diễn giải sai số theo **thiết kế tương ứng**.
- [ ] Khi mẫu không có lỗi, không dùng kết quả 0% để khẳng định tổng thể sạch hoàn toàn.
- [ ] Không nhầm **hợp lệ** với **chính xác** hoặc **đầy đủ trường** với **đầy đủ sự kiện**.
- [ ] Các kiểm soát bắt buộc ở phạm vi toàn bộ đã được thiết lập riêng (uniqueness, đối soát, SLA).
- [ ] Mẫu rủi ro hoặc mẫu thuận tiện được báo cáo **riêng**, không trộn với mẫu xác suất.
- [ ] Kết luận có nêu giới hạn, nguồn đối chiếu, chủ sở hữu và bước hành động tiếp theo.

## Ghi nhớ

- **Mẫu là công cụ quan sát và ước lượng**, còn chất lượng của toàn bộ pipeline đòi hỏi xác định đúng tổng thể, nguồn kỳ vọng và quy tắc vận hành.
- **Tổng thể, khung, grain, thời gian và cách chọn mẫu** quyết định phạm vi kết luận; câu SQL ngẫu nhiên không thể sửa một khung bị thiếu dữ liệu.
- **Tỷ lệ lỗi trong mẫu** có bất định. Không phát hiện lỗi trong mẫu không chứng minh tỷ lệ lỗi thật bằng 0.
- **Lấy mẫu phân tầng** giúp quan sát nhóm nhỏ; khi số lượng mẫu mỗi tầng khác tỷ trọng tổng thể, phải **gán trọng số**.
- Đo **đầy đủ cấp nguồn–đích, duy nhất trên toàn tập và SLA đầu cuối** thường cần đối soát hoặc kiểm soát đầy đủ; SQL/Java phục vụ cả hai lớp **khám phá bằng mẫu** và **giám sát toàn phần đối với dữ liệu trọng yếu**.
