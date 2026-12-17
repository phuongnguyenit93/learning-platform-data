# Nhận diện biến rò rỉ nhãn hoặc chứa thông tin tương lai

## 1. Một mô hình rất chính xác vẫn có thể dự báo sai trong thực tế

Giả sử nhóm vận hành muốn dự báo đơn hàng nào có nguy cơ giao trễ vào lúc **10:00 sáng mỗi ngày**. Khi xây dựng tập dữ liệu, nhóm thấy cột `delivered_at` (thời điểm giao thành công) gần như phân biệt hoàn hảo đơn giao đúng hạn và giao trễ. Mô hình dùng cột này đạt điểm kiểm thử rất cao.

Nhưng tại 10:00, nhiều đơn vẫn chưa được giao. Giá trị `delivered_at` chỉ xuất hiện sau khi kết quả đã xảy ra. Mô hình đã được cung cấp câu trả lời của tương lai; khi chạy thật, hệ thống không thể có giá trị đó để dự đoán.

Đây là **rò rỉ nhãn** (*target/label leakage*) hoặc **rò rỉ thông tin tương lai** (*future information leakage*). Nó có thể khiến một mô hình trông xuất sắc trên tập dữ liệu nhưng thất bại khi triển khai.

Bài thuộc chương **Khám phá dữ liệu** trong mô-đun **AI_MACHINE_LEARNING**. Mô-đun hướng tới chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh các mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Nhận diện rò rỉ là một phần thiết yếu của EDA: trước khi tin vào phân phối, tương quan hay điểm số mô hình, phải xác minh mỗi biến có thực sự tồn tại tại thời điểm dự đoán hay không.

Sau bài học, bạn có thể:

1. Phân biệt rò rỉ nhãn, thông tin tương lai, rò rỉ giữa các tập và rò rỉ do tiền xử lý.
2. Xác định thời điểm dự đoán, thời điểm phát sinh sự kiện và thời điểm dữ liệu thực sự sẵn sàng.
3. Nhận diện biến có vẻ rất dự báo nhưng không thể dùng trong vận hành.
4. Thiết kế EDA để kiểm tra nguồn gốc, thời gian, giá trị, nhãn và các bản ghi trùng.
5. Chia train/validation/test và xây dựng pipeline sao cho không làm lộ thông tin từ tương lai hoặc tập đánh giá.
6. Ghi nhận quyết định giữ, loại hoặc cần xác minh từng biến bằng bằng chứng có thể truy vết.

## 2. Xác định chính xác thời điểm dự đoán và nhãn

Không thể xác định một biến có phải thông tin tương lai hay không nếu chưa biết mô hình **dự đoán tại thời điểm nào**.

### 2.1. Hợp đồng dự đoán

Dùng tình huống giao hàng xuyên suốt:

| Thành phần | Định nghĩa |
| --- | --- |
| Đơn vị dự đoán | Một đơn hàng tại một lần chụp dữ liệu |
| Thời điểm dự đoán \(t_0\) | 10:00 sáng mỗi ngày |
| Đối tượng đủ điều kiện | Đơn đang được xử lý và chưa có kết quả giao cuối cùng tại \(t_0\) |
| Kết quả cần dự đoán | Đơn có giao sau thời hạn cam kết hay không |
| Nhãn dương | Có bằng chứng giao sau thời hạn cam kết |
| Nhãn âm | Có bằng chứng giao không muộn hơn thời hạn cam kết |
| Nhãn chưa xác định | Chưa đủ thời gian hoặc bằng chứng để kết luận |
| Hành động | Ưu tiên nhân viên xem xét đơn có nguy cơ cao |

Giả sử \(d_i\) là thời hạn giao đã có hiệu lực và được biết tại \(t_0\). Có thể định nghĩa:

\[
y_i=
\begin{cases}
1,& \text{nếu thời điểm giao thực tế lớn hơn }d_i,\\
0,& \text{nếu có bằng chứng giao không muộn hơn }d_i.
\end{cases}
\]

Nếu đến thời điểm chốt dữ liệu mà đơn vẫn chưa giao hoặc sự kiện giao chưa được đồng bộ, **không tự động gán nhãn 0**. Nhãn cần có trạng thái chưa chín/chưa xác định cho đến khi đủ cửa sổ quan sát và đối soát theo quy tắc nghiệp vụ. Nếu tổ chức định nghĩa “chưa giao sau thời hạn cộng 7 ngày” là giao trễ, quy tắc đó phải được ghi rõ; nếu không, trường hợp chưa giao có thể là quan sát bị kiểm duyệt (*censored*), không thể tùy tiện gán nhãn.

### 2.2. Ba mốc thời gian thường bị nhầm

Một sự kiện dữ liệu có thể có nhiều timestamp:

- **event_time:** thời điểm sự kiện xảy ra trong thực tế hoặc hệ thống nguồn.
- **recorded_at:** thời điểm hệ thống nguồn ghi nhận sự kiện.
- **available_at / ingested_at:** thời điểm dữ liệu đã sẵn sàng cho hệ thống tạo dự đoán.

Ví dụ, xe giao hàng hoàn tất giao lúc 09:45 (`event_time`), thiết bị đồng bộ lúc 10:12 (`available_at`). Mô hình chạy lúc 10:00 **chưa thể biết sự kiện đó**. Dù sự kiện xảy ra trước \(t_0\), bản ghi chỉ được nhập sau \(t_0\), nên không thể dùng trong mô phỏng dự báo tại 10:00.

Điều kiện tối thiểu để một giá trị được dùng làm đặc trưng tại \(t_0\) là:

\[
\boxed{\text{available\_at}\le t_0}
\]

và sự kiện phải có ý nghĩa phù hợp với thời điểm đó. Trong nhiều hệ thống còn cần kiểm tra \(\text{event\_time}\le t_0\), hiệu lực của bản ghi, phiên bản và độ trễ cập nhật. Chỉ kiểm tra timestamp sự kiện là chưa đủ.

### 2.3. Mỗi hàng dữ liệu phải đại diện cho điều gì?

Một bảng có thể có một dòng mỗi đơn, hoặc nhiều dòng mỗi đơn theo từng lần dự đoán. Hai thiết kế này không tương đương.

- **Một dòng mỗi đơn:** chỉ phù hợp nếu thời điểm dự đoán được cố định và đặc trưng phản ánh đúng snapshot đó.
- **Một dòng mỗi đơn mỗi ngày:** một đơn có thể xuất hiện nhiều lần, mỗi dòng có \(t_0\), tập đặc trưng và nhãn được định nghĩa riêng.
- **Một dòng mỗi sự kiện:** đây có thể là bảng log, chưa phải bảng huấn luyện; cần chuyển thành snapshot theo đơn vị dự đoán.

Hãy ghi rõ khóa như `(order_id, prediction_time)`. Nếu chỉ dùng `order_id` mà không lưu thời điểm snapshot, rất khó phát hiện các dòng của cùng một đơn đang chứa thông tin từ những thời điểm khác nhau.

## 3. Các dạng rò rỉ thường gặp

### 3.1. Rò rỉ trực tiếp từ nhãn

Một cột chứa chính nhãn hoặc phép biến đổi trực tiếp của nhãn. Ví dụ:

- `is_late` được tạo từ cùng quy tắc với cột mục tiêu `late_label`.
- `delay_minutes` được tính từ thời điểm giao thực tế trừ thời hạn cam kết, trong khi mô hình dự đoán giao trễ.
- `final_outcome_code` mã hóa trực tiếp kết quả giao đúng hạn/giao trễ.

Nếu đưa các cột này vào đặc trưng, mô hình chỉ học lại cách đọc đáp án đã có. Chúng có thể xuất hiện trong bảng phân tích sau khi kết quả đã xảy ra, nhưng không được dùng làm đầu vào cho dự đoán trước kết quả.

### 3.2. Rò rỉ do thông tin tương lai

Một biến không nhất thiết chứa nhãn, nhưng chỉ được tạo hoặc biết **sau thời điểm dự đoán**:

- `delivered_at`, `delivery_completed`, `final_status`.
- Số lần khiếu nại được tạo sau khi khách đã nhận hàng trễ.
- Mã hoàn tiền hoặc bồi thường phát sinh sau sự cố.
- Trạng thái xử lý cuối cùng được nhân viên cập nhật vào cuối ngày.
- Tổng số lần quét vận đơn tính bằng toàn bộ hành trình, gồm cả các sự kiện sau \(t_0\).

Một biến như `current_status` đặc biệt nguy hiểm vì tên không cho biết nó là trạng thái **tại snapshot** hay trạng thái mới nhất của toàn bộ lịch sử. Phải xem cách tạo và thời điểm dữ liệu được lấy.

### 3.3. Rò rỉ qua proxy hoặc dấu vết của kết quả

Một biến có thể không trực tiếp bằng nhãn nhưng tiết lộ gần như toàn bộ kết quả:

- Mã quy trình chỉ được cấp sau khi đơn bị xác nhận giao trễ.
- Nhóm xử lý “bồi thường” chỉ tồn tại với đơn đã có sự cố.
- Tên tệp hoặc thư mục chứa chuỗi `late` / `on_time` được tạo sau đối soát.
- Cờ “đã liên hệ xin lỗi” xuất hiện sau khi khách phản ánh giao trễ.

Đây là **proxy của nhãn**. Việc biến có tương quan mạnh không tự chứng minh rò rỉ; cần xác minh nguồn gốc, thời điểm tạo và quy trình nghiệp vụ. Một tín hiệu mạnh có thể hợp lệ nếu nó thực sự đã biết trước \(t_0\), nhưng nếu chỉ phát sinh sau kết quả thì phải loại.

### 3.4. Rò rỉ giữa train và test

Rò rỉ có thể xuất hiện dù mọi cột đều hợp lệ tại thời điểm dự đoán:

- Các bản sao hoặc bản ghi gần trùng của cùng một đối tượng xuất hiện ở cả train và test.
- Nhiều snapshot của cùng đơn nằm ở hai tập, với nhãn/cửa sổ quan sát chồng lấn.
- Dữ liệu của cùng bệnh nhân, khách hàng hoặc thiết bị xuất hiện ở cả hai tập khi mục tiêu đánh giá là đối tượng hoàn toàn mới.
- Các mẫu thời gian gần nhau bị chia ngẫu nhiên, khiến tập train chứa thông tin gần như cùng giai đoạn với test trong khi triển khai phải dự báo sang tương lai.

Đây là **contamination do cách chia dữ liệu**. Cách chia phải mô phỏng đúng mục tiêu: dự báo tương lai cho đối tượng hiện hữu hay khái quát hóa sang đối tượng mới.

### 3.5. Rò rỉ do tiền xử lý và lựa chọn mô hình

Một số phép biến đổi học tham số từ dữ liệu. Nếu fit trên toàn bộ dataset trước khi chia tập, thông tin từ validation/test có thể ảnh hưởng pipeline:

- Điền giá trị thiếu bằng median tính từ cả train và test.
- Chuẩn hóa bằng trung bình/độ lệch chuẩn toàn bộ dữ liệu.
- Chọn đặc trưng dựa trên tương quan với nhãn trên cả dataset.
- Chọn ngưỡng, siêu tham số hoặc số vòng lặp bằng cách liên tục xem kết quả test.
- Target encoding tính trung bình nhãn trên toàn bộ dữ liệu trước khi chia fold.

Cách khắc phục là chia tập trước, sau đó fit mọi bước học từ dữ liệu **chỉ trên train** (hoặc trên fold train tương ứng), dùng pipeline thống nhất khi biến đổi validation/test. Tập test chỉ dùng đánh giá cuối sau khi đã chốt quy trình.

## 4. Bảng nhận diện biến trong tình huống giao hàng

Giả sử dự đoán lúc 10:00. Bảng sau minh họa cách phân loại ban đầu; trạng thái cuối cùng vẫn phải dựa trên timestamp và lineage thực tế.

| Biến | Thông tin chứa | Đánh giá tại \(t_0\) | Lý do |
| --- | --- | --- | --- |
| `order_created_at` | Thời điểm tạo đơn | Có thể dùng | Đã biết trước 10:00 |
| `promised_delivery_at` | Hạn giao cam kết | Có thể dùng nếu snapshot đã có hiệu lực | Là thông tin cần thiết để định nghĩa rủi ro |
| `service_type` | Loại dịch vụ vận chuyển | Có thể dùng nếu đã chọn trước 10:00 | Cần kiểm tra timestamp và thay đổi sau đó |
| `route_assigned_at_1000` | Tuyến được phân trước 10:00 | Có thể dùng | Phải là phiên bản tuyến đã có tại \(t_0\) |
| `last_scan_available_at_1000` | Mốc quét gần nhất đã nhận trước 10:00 | Có thể dùng | Cần dựng từ sự kiện sẵn có tại snapshot |
| `delivered_at` | Thời điểm giao thực tế | Loại khỏi đặc trưng | Kết quả xảy ra sau quyết định |
| `final_delivery_status` | Trạng thái cuối | Loại khỏi đặc trưng | Là dấu vết của kết quả |
| `delay_minutes` | Số phút trễ thực tế | Loại khỏi đặc trưng | Được tính từ kết quả |
| `compensation_amount` | Khoản bồi thường | Thường loại | Thường chỉ phát sinh sau sự cố; cần xác minh nếu quy trình khác |
| `event_time` | Thời điểm sự kiện | Chưa đủ để quyết định | Cần thêm available_at và hiệu lực |
| `available_at` | Thời điểm dữ liệu sẵn sàng | Dùng để kiểm toán tính hợp lệ | Thường là metadata kiểm tra, không nhất thiết là feature |

**Không quyết định chỉ dựa trên tên cột.** `route_assigned_at_1000` chỉ hợp lệ nếu nó là snapshot được lưu thật sự vào 10:00, không phải một cột được tính lại bằng tuyến cuối cùng sau khi đơn đã giao.

## 5. Point-in-time correctness: tái tạo đúng những gì mô hình có thể biết

### 5.1. Khái niệm

Một feature đạt **point-in-time correctness** khi giá trị của nó trong mỗi mẫu được tính từ đúng những bản ghi mà hệ thống đã có thể truy cập tại thời điểm dự đoán của mẫu đó.

Với mẫu \(i\), tập đặc trưng:

\[
X_i(t_0)=\phi\left(
\{r:\ r.\mathrm{available\_at}\le t_0\}
\right),
\]

trong đó \(\phi\) là phép tổng hợp/biến đổi đặc trưng. Tập bản ghi đầu vào cần tuân thủ thêm phạm vi đối tượng, trạng thái hiệu lực và định nghĩa sự kiện.

Ví dụ `scan_count_24h` phải được tính từ các sự kiện quét có thời điểm phù hợp trong cửa sổ 24 giờ kết thúc tại \(t_0\), và đã sẵn sàng trước \(t_0\). Nếu truy vấn dữ liệu hiện tại rồi lọc theo event_time nhưng bỏ qua available_at, một sự kiện đồng bộ muộn có thể lọt vào lịch sử giả lập.

### 5.2. Ví dụ về dữ liệu đến muộn

| Đơn | Sự kiện | event_time | available_at | Có dùng cho dự đoán 10:00? |
| --- | --- | --- | --- | --- |
| O1 | Xe đến trung tâm phân loại | 09:20 | 09:25 | Có thể dùng |
| O2 | Đã rời trung tâm | 09:40 | 10:08 | Không |
| O3 | Đã giao cho khách | 09:50 | 09:55 | Nếu đối tượng còn đủ điều kiện và sự kiện này không làm kết thúc bài toán |
| O4 | Đã giao cho khách | 10:05 | 10:06 | Không |

O3 cần một điểm kiểm tra quan trọng: nếu mục tiêu là dự báo **đơn còn đang vận chuyển** và đơn đã giao lúc 09:50, đơn đó có thể phải bị loại khỏi tập đối tượng đủ điều kiện tại \(t_0\), chứ không chỉ dùng trạng thái giao làm feature. Định nghĩa **ai còn thuộc population cần dự báo** cũng phải point-in-time correct.

### 5.3. As-of join thay vì join trạng thái mới nhất

Khi bảng sự kiện có nhiều phiên bản, join theo `order_id` đơn thuần có thể lấy nhầm bản ghi mới nhất. Cần truy vấn bản ghi gần nhất **không vượt quá thời điểm dự đoán** theo available_at (và kiểm tra event_time/validity nếu nghiệp vụ yêu cầu).

Mô tả logic:

~~~sql
SELECT
    p.order_id,
    p.prediction_time,
    e.status,
    e.event_time,
    e.available_at
FROM prediction_snapshots AS p
LEFT JOIN LATERAL (
    SELECT status, event_time, available_at
    FROM shipment_events AS e
    WHERE e.order_id = p.order_id
      AND e.available_at <= p.prediction_time
    ORDER BY e.available_at DESC
    LIMIT 1
) AS e ON TRUE;
~~~

Cú pháp `LATERAL` tùy hệ quản trị cơ sở dữ liệu. Mục tiêu ở đây là thể hiện nguyên tắc **as-of join**; hệ thống thật cần xác định cách xử lý nhiều sự kiện cùng timestamp, bản ghi bị sửa, sự kiện hủy và mốc hiệu lực.

### 5.4. Snapshot và feature store

Có thể lưu snapshot đặc trưng tại từng \(t_0\), hoặc dùng feature store hỗ trợ truy xuất lịch sử theo thời điểm. Dù chọn cách nào, cần giữ:

- Khóa đối tượng và timestamp dự đoán.
- Timestamp sự kiện, timestamp sẵn sàng, timestamp hiệu lực nếu có.
- Phiên bản schema, nguồn, logic biến đổi và mã pipeline.
- Chính sách xử lý dữ liệu đến muộn hoặc bị sửa.
- Quy tắc đồng bộ giữa feature lúc huấn luyện và feature lúc suy luận.

Một feature store có hỗ trợ point-in-time join giúp giảm lỗi nhưng **không tự chứng minh** logic nguồn đúng. Nếu metadata timestamp sai hoặc quy tắc hiệu lực không được mô hình hóa, kết quả vẫn có thể rò rỉ.

## 6. EDA để phát hiện dấu hiệu rò rỉ

EDA không chỉ là vẽ histogram và ma trận tương quan. Với nguy cơ leakage, cần khám phá **nguồn gốc, thời gian và quy trình tạo từng biến**.

### 6.1. Bắt đầu bằng data dictionary và lineage

Với mỗi feature ứng viên, ghi:

| Thuộc tính | Câu hỏi |
| --- | --- |
| Tên và định nghĩa | Biến thực sự đo điều gì? |
| Nguồn | Hệ thống nào tạo, ai quản lý? |
| Logic tạo | Truy vấn, phép tổng hợp hoặc quy tắc nào sinh biến? |
| Event time | Sự kiện diễn ra khi nào? |
| Available time | Hệ thống dự đoán biết giá trị từ khi nào? |
| Tính cập nhật | Giá trị có bị sửa hoặc ghi đè về sau không? |
| Quan hệ với nhãn | Biến có trực tiếp dùng nhãn hoặc kết quả sau sự kiện không? |
| Điều kiện sử dụng | Có thể dùng trong train và inference theo cùng phạm vi không? |

Một biến không có định nghĩa hoặc không truy ra nguồn cần được đánh dấu **NEEDS_REVIEW**, không tự động đưa vào mô hình chỉ vì nó tương quan cao.

### 6.2. Kiểm tra timestamp và tính sẵn có

Với từng feature, so sánh thời điểm sẵn sàng với \(t_0\):

- Có bao nhiêu bản ghi có `available_at > prediction_time`?
- Có bao nhiêu bản ghi thiếu available_at?
- Độ trễ phân phối thế nào theo nguồn, ngày, loại đơn và nhãn?
- Timestamp có timezone thống nhất không?
- Có sự kiện được ghi đè bằng trạng thái cuối mà mất lịch sử không?

Nếu tỷ lệ bản ghi đến sau \(t_0\) đáng kể, cần xác định feature đó có thể dựng lại đúng snapshot không. Không được thay giá trị thiếu bằng giá trị mới nhất hiện tại rồi coi đó là dữ liệu lịch sử.

### 6.3. Khám phá phân phối theo nhãn

So sánh phân phối feature giữa lớp dương và âm có thể phát hiện biến đáng ngờ:

- Một biến gần như chỉ có giá trị khác NULL sau khi nhãn đã xảy ra.
- Một mã trạng thái xuất hiện duy nhất ở nhóm dương và được tạo ở bước xử lý cuối.
- Một biến liên tục tách lớp gần như hoàn hảo nhưng định nghĩa lại phụ thuộc vào thời điểm giao thực tế.
- Một cột có tên chung chung nhưng tương quan cực cao với nhãn.

Có thể xem bảng chéo, histogram, boxplot, mutual information hoặc correlation. Tuy nhiên **tương quan cao không phải bằng chứng đủ để kết luận leakage**. Một feature dự báo mạnh vẫn có thể hợp lệ nếu nó được biết trước \(t_0\), được phép sử dụng và giữ được chất lượng trên dữ liệu tương lai.

Ngược lại, tương quan thấp cũng không chứng minh feature an toàn; biến đó vẫn có thể chứa thông tin sau kết quả nhưng không hữu ích trên mẫu hiện tại.

### 6.4. Kiểm tra định danh, bản sao và đặc trưng “nhớ” đối tượng

Các cột như `order_id`, `customer_id`, `tracking_code`, `file_name` có thể mã hóa thông tin về nguồn, thời gian hoặc kết quả. Không phải mọi ID đều tự động phải loại: đôi khi ID là khóa nối, không được dùng làm feature; trong một số bài toán có đặc trưng lịch sử theo khách hàng được phép. Cần kiểm tra:

- ID có chứa tiền tố theo trạng thái hoặc kết quả không?
- Cùng một đối tượng có nhiều dòng ở các tập khác nhau không?
- Có bản ghi trùng hoàn toàn hoặc gần trùng?
- Mô hình có đang ghi nhớ đối tượng thay vì học quy luật tổng quát không?
- Mục tiêu triển khai là đối tượng mới hay đối tượng cũ theo thời gian?

### 6.5. Kiểm tra pipeline tạo nhãn

Nhãn cũng có thể bị rò rỉ hoặc sai:

- Cột nhãn có được dùng nhầm trong feature join?
- Nhãn được tính từ trạng thái cuối nhưng trạng thái cuối cũng nằm trong X?
- Nhãn 0 có được gán trước khi hết cửa sổ quan sát?
- Nhãn có bị cập nhật sau khi train/test split mà không giữ phiên bản?
- Một đối tượng có nhiều nhãn khác nhau do cửa sổ hoặc định nghĩa không thống nhất?

Nhãn phải có **định nghĩa, nguồn, cửa sổ, thời điểm chín và phiên bản**. Nếu nhãn chưa đáng tin, việc cải thiện thuật toán không sửa được vấn đề gốc.

## 7. Chia dữ liệu để phản ánh triển khai

### 7.1. Vì sao random split có thể quá lạc quan?

Nếu mục tiêu là dự báo tương lai, chia ngẫu nhiên có thể đặt snapshot ngày 20/06 vào train và snapshot ngày 21/06 của cùng đơn vào test. Hai dòng có thể gần như giống nhau, chia sẻ lịch sử và cửa sổ nhãn. Điểm test khi đó không mô phỏng đúng việc dự báo ở giai đoạn sau.

Một cách tiếp cận thường phù hợp là **chia theo thời gian**:

| Tập | prediction_time ví dụ | Vai trò |
| --- | --- | --- |
| Train | Trước 01/07 | Học tham số và pipeline |
| Validation | 01/07 đến trước 01/08 | Chọn mô hình và siêu tham số |
| Test | 01/08 đến trước 01/09 | Đánh giá cuối trên giai đoạn sau |

Các mốc chỉ là ví dụ. Cần bảo đảm nhãn của từng tập đã đủ chín theo cửa sổ kết quả và độ trễ nguồn trước khi dùng để đánh giá.

### 7.2. Purge khoảng thời gian nhãn chồng lấn

Nếu nhãn của mẫu được xác định trong cửa sổ 7 ngày sau \(t_0\), một mẫu gần ranh giới train/validation có thể dùng sự kiện kết quả xảy ra trong giai đoạn validation. Khi đó các cửa sổ nhãn chồng lấn có thể làm nhiễm thông tin giữa các tập.

Cần **purge/embargo** các mẫu có cửa sổ nhãn giao nhau với ranh giới tập, hoặc thiết kế các khoảng thời gian sao cho nhãn của tập trước đã hoàn tất trước khi tập sau bắt đầu. Độ dài khoảng purge phải căn cứ cửa sổ nhãn và độ trễ thực tế, không chọn tùy ý.

### 7.3. Khi nào cần chia theo nhóm?

Nếu mục tiêu là dự báo cho **khách hàng/thiết bị/đơn hoàn toàn mới**, các mẫu thuộc cùng nhóm cần được giữ trong cùng một tập hoặc dùng chiến lược group split thích hợp. Nếu triển khai chủ yếu dự báo các đơn mới của khách hàng cũ, chia nhóm hoàn toàn có thể mô phỏng sai bài toán. Hãy mô tả rõ population mục tiêu trước khi chọn splitter.

Với nhiều snapshot mỗi đơn, cần đặc biệt tránh một snapshot của đơn ở train và snapshot khác của cùng đơn ở test khi chúng chia sẻ nhãn hoặc thông tin tương lai. Có thể gom toàn bộ snapshot của cùng đơn vào một tập, hoặc dùng chiến lược thời gian có purge và mô phỏng đúng cách sử dụng thực tế.

### 7.4. Tiền xử lý phải fit trên train

Quy trình đúng:

1. Xác định population, \(t_0\), nhãn và kiểm tra point-in-time.
2. Tạo các tập train/validation/test theo chiến lược đã định.
3. Fit imputer, scaler, encoder, feature selector và các phép học tham số **trên train**.
4. Áp dụng các phép biến đổi đã fit lên validation/test.
5. Chọn mô hình bằng validation; chỉ mở test khi đã chốt phương án.

Các phép biến đổi xác định độc lập theo từng dòng và không học thống kê từ tập dữ liệu vẫn cần được kiểm tra logic, nhưng bất kỳ bước nào sử dụng phân phối hoặc nhãn để học tham số phải nằm trong quy trình fit đúng tập.

## 8. Ví dụ kiểm tra leakage bằng pandas

Đoạn mã dưới đây minh họa cách rà soát một bảng snapshot. Nó giả định mỗi dòng là một đơn tại một lần dự đoán, với các cột thời gian đã được tạo đúng theo hợp đồng dữ liệu. Tên cột cần điều chỉnh theo dataset thực tế.

~~~python
import pandas as pd

df = pd.read_csv(
    "order_snapshots.csv",
    parse_dates=[
        "prediction_time",
        "label_available_at",
        "route_available_at",
        "last_scan_available_at",
        "delivered_at",
    ],
)

# Chuẩn hóa timestamp về UTC. Giả định chuỗi nguồn có timezone hoặc đã là UTC;
# nếu nguồn dùng giờ địa phương, cần localize theo timezone nguồn trước khi convert.
timestamp_columns = [
    "prediction_time",
    "label_available_at",
    "route_available_at",
    "last_scan_available_at",
    "delivered_at",
]
for column in timestamp_columns:
    df[column] = pd.to_datetime(df[column], utc=True)

# 1. Các trường có quan hệ trực tiếp với kết quả không được đưa vào X.
forbidden_features = {
    "late_label",
    "delivered_at",
    "final_delivery_status",
    "delay_minutes",
    "compensation_amount",
}

candidate_features = [
    "order_age_minutes",
    "promised_window_minutes",
    "service_type",
    "route_code",
    "scan_count_24h",
]

leaked_columns = forbidden_features.intersection(candidate_features)
if leaked_columns:
    raise ValueError(f"Target/post-outcome columns in X: {leaked_columns}")

# 2. Kiểm tra thời điểm sẵn sàng của các feature có timestamp riêng.
availability_map = {
    "route_code": "route_available_at",
    "scan_count_24h": "last_scan_available_at",
}

for feature, available_col in availability_map.items():
    missing_time = df[available_col].isna()
    late_value = (
        df[available_col].notna()
        & (df[available_col] > df["prediction_time"])
    )
    print(
        feature,
        "missing availability:", int(missing_time.sum()),
        "available after prediction:", int(late_value.sum()),
    )

    # Chỉ giữ feature khi nguồn chứng minh giá trị có sẵn đúng lúc.
    # Các dòng cần xử lý phải được điều tra theo chính sách dữ liệu.

# 3. Chỉ giữ nhãn đã đủ thời gian/bằng chứng để đối soát.
label_cutoff = pd.Timestamp("2025-09-15 00:00:00", tz="UTC")
mature_label = (
    df["label_available_at"].notna()
    & (df["label_available_at"] <= label_cutoff)
)
labeled = df.loc[mature_label].copy()

# 4. Chia theo thời điểm dự đoán, ví dụ minh họa.
train = labeled[
    labeled["prediction_time"] < pd.Timestamp("2025-07-01", tz="UTC")
].copy()
valid = labeled[
    (labeled["prediction_time"] >= pd.Timestamp("2025-07-01", tz="UTC"))
    & (labeled["prediction_time"] < pd.Timestamp("2025-08-01", tz="UTC"))
].copy()
test = labeled[
    (labeled["prediction_time"] >= pd.Timestamp("2025-08-01", tz="UTC"))
    & (labeled["prediction_time"] < pd.Timestamp("2025-09-01", tz="UTC"))
].copy()

print("rows:", len(train), len(valid), len(test))
print("label rates:", train["late_label"].mean(),
      valid["late_label"].mean(), test["late_label"].mean())
~~~

**Lưu ý khi áp dụng mã:**

- Các cột `forbidden_features` là ví dụ rõ ràng của tình huống dự báo giao trễ; danh sách thật phải được xây từ định nghĩa nhãn và data lineage, không sao chép máy móc.
- `label_cutoff` là thời điểm giả định mà nhãn đã được đối soát; phải thay bằng cutoff thực tế và dùng timezone thống nhất.
- Việc in số timestamp thiếu hoặc đến muộn chỉ là **báo cáo kiểm tra**. Không được mặc định bỏ các dòng đó hoặc thay bằng timestamp hiện tại mà không điều tra nguyên nhân.
- Mã chưa tự thực hiện purge cửa sổ nhãn, kiểm tra group overlap hay fit pipeline; đây là các bước phải thêm theo thiết kế dữ liệu thực tế.
- Nếu `prediction_time` đang là chuỗi còn các mốc khác là timezone-aware datetime, cần chuẩn hóa tất cả về cùng kiểu và timezone trước khi so sánh.

### 8.1. Fit preprocessing bên trong pipeline

Ví dụ rút gọn với scikit-learn cho thấy imputer, scaler và encoder được fit cùng mô hình trên train. Khi gọi `fit` chỉ truyền train; validation/test chỉ gọi `predict` hoặc `transform` qua pipeline đã fit.

~~~python
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

numeric_features = [
    "order_age_minutes",
    "promised_window_minutes",
    "scan_count_24h",
]
categorical_features = ["service_type", "route_code"]

preprocess = ColumnTransformer([
    ("numeric", Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
    ]), numeric_features),
    ("categorical", Pipeline([
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("encoder", OneHotEncoder(handle_unknown="ignore")),
    ]), categorical_features),
])

model = Pipeline([
    ("preprocess", preprocess),
    ("classifier", LogisticRegression(max_iter=1000)),
])

X_train = train[numeric_features + categorical_features]
y_train = train["late_label"]

X_valid = valid[numeric_features + categorical_features]
y_valid = valid["late_label"]

model.fit(X_train, y_train)  # Học tham số chỉ từ train.
valid_scores = model.predict_proba(X_valid)[:, 1]
~~~

Nếu dùng target encoding, feature selection theo nhãn hoặc resampling mất cân bằng, các bước đó cũng phải được thực hiện bên trong cross-validation/pipeline theo đúng fold. Không tính trước trên toàn bộ dữ liệu rồi mới chia.

## 9. Dấu hiệu cảnh báo và cách điều tra

| Dấu hiệu trong EDA/thí nghiệm | Nguyên nhân có thể | Cách kiểm tra tiếp |
| --- | --- | --- |
| AUC hoặc accuracy gần 1 một cách bất ngờ | Feature trực tiếp mã hóa nhãn, trạng thái cuối lọt vào X | Kiểm tra định nghĩa, thời điểm và lineage của các feature đứng đầu |
| Một biến chỉ có giá trị sau khi sự kiện kết thúc | Dữ liệu tương lai hoặc cập nhật sau kết quả | So available_at với prediction_time |
| Điểm random split rất cao, temporal split giảm mạnh | Drift, mẫu trùng, cùng đối tượng ở hai tập hoặc leakage thời gian | Kiểm tra snapshot, entity overlap, cửa sổ nhãn và phân phối theo thời gian |
| Mô hình tốt trên notebook nhưng không có giá trị đầu vào khi production | Feature được tạo bằng dữ liệu chỉ có sau \(t_0\) | Đối chiếu feature contract giữa train và inference |
| ID hoặc mã trạng thái có sức dự báo bất thường | Mã chứa thông tin nhóm, thời điểm hoặc kết quả | Giải mã quy tắc tạo mã; kiểm tra theo nguồn và phiên bản |
| Hiệu suất giảm sau khi loại một feature | Feature đó có thể là tín hiệu mạnh hợp lệ hoặc leakage | Điều tra timestamp và nghiệp vụ; không kết luận chỉ từ ablation |
| Train/test có tỷ lệ nhãn hoặc null khác biệt lớn | Drift, sampling bias hoặc khác quy trình ghi nhận | Phân tích theo thời gian, nguồn và nhóm |
| Nhãn âm xuất hiện trước khi cửa sổ quan sát kết thúc | Gán nhãn sớm, nhãn chưa chín | Kiểm tra label_available_at và quy tắc censoring |

### 9.1. Dùng ablation đúng cách

Một phép thử hữu ích là huấn luyện:

- Mô hình baseline với feature được xác minh hợp lệ.
- Mô hình bổ sung một nhóm feature đáng ngờ.
- Mô hình loại bỏ từng nhóm feature để xem ảnh hưởng.

Nếu một cột làm điểm số tăng vọt, hãy kiểm tra nó. Nhưng **ablation không phải phép chứng minh leakage**: một feature hợp lệ có sức dự báo mạnh cũng có thể làm hiệu suất giảm rõ khi bị loại. Bằng chứng chính vẫn là thời điểm sẵn có, quy trình tạo, quyền sử dụng và khả năng tái tạo trong production.

### 9.2. Kiểm tra mô hình trong điều kiện vận hành

Một đánh giá đáng tin cần dùng cùng quy tắc feature và thời điểm như hệ thống thật:

1. Chọn snapshot lịch sử tại \(t_0\).
2. Chỉ truy xuất dữ liệu có sẵn tại \(t_0\).
3. Chạy pipeline đã fit trước đó.
4. Tạo dự đoán.
5. Chờ nhãn đủ chín, rồi đối soát kết quả.
6. Tính metric trên giai đoạn tương lai và phân tích sai số theo nhóm.

Không dùng dữ liệu cập nhật sau \(t_0\) để “làm đẹp” lịch sử. Một backtest phải tái tạo được thông tin mà hệ thống thực sự có thể nhìn thấy vào thời điểm đó.

## 10. Feature có tương quan mạnh chưa chắc là leakage

Cần tránh hai cực đoan:

- **Giữ feature chỉ vì tương quan cao:** có thể đang dùng dữ liệu sau kết quả.
- **Loại feature chỉ vì tương quan cao:** có thể loại bỏ tín hiệu hợp lệ và hữu ích.

Hãy đặt bốn câu hỏi cho từng biến:

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Biến được tạo từ đâu? | Tài liệu nguồn, truy vấn, code tạo feature |
| Biến có sẵn tại \(t_0\) không? | available_at, snapshot, log đồng bộ |
| Biến có phụ thuộc trực tiếp vào nhãn/kết quả sau \(t_0\) không? | Định nghĩa nhãn, quy trình nghiệp vụ, lineage |
| Khi chạy thật có tạo cùng cách không? | Feature contract và kiểm thử train-serving parity |

Một feature như **số lần quét vận đơn trong 24 giờ trước \(t_0\)** có thể tương quan mạnh với giao trễ và vẫn hợp lệ. Nhưng nếu số lần quét được tính từ **toàn bộ hành trình đến khi giao**, nó đã chứa thông tin tương lai. Khác biệt nằm ở **cửa sổ và thời điểm truy xuất**, không nằm ở tên feature.

## 11. Danh mục kiểm soát feature

Một **feature audit table** giúp nhóm quyết định có thể kiểm tra và cập nhật:

| Feature | Định nghĩa | Thời điểm sẵn có | Quan hệ nhãn | Trạng thái | Lý do/việc tiếp theo |
| --- | --- | --- | --- | --- | --- |
| `order_age_minutes` | Tuổi đơn tại \(t_0\) | Tính từ dữ liệu tạo đơn trước \(t_0\) | Không phụ thuộc kết quả | **KEEP nếu xác minh nguồn** | Kiểm tra timezone và snapshot |
| `scan_count_24h` | Số lần quét trong 24h trước \(t_0\) | Phụ thuộc available_at từng sự kiện | Tín hiệu gián tiếp | **REVIEW** | Dựng lại as-of join |
| `delivered_at` | Thời điểm giao thực tế | Sau kết quả | Trực tiếp liên quan nhãn | **DROP** | Chỉ dùng để tạo nhãn/đối soát |
| `final_status` | Trạng thái cuối | Sau khi xử lý xong | Proxy của nhãn | **DROP** | Không đưa vào X |
| `route_code` | Tuyến được phân cho đơn | Có thể trước hoặc sau \(t_0\) | Có thể hợp lệ | **REVIEW** | Cần version tuyến tại \(t_0\) |
| `customer_id` | Khóa khách hàng | Có sẵn nhưng không nhất thiết là feature | Có thể ghi nhớ đối tượng | **ID ONLY / REVIEW** | Dùng join/group audit; đánh giá khả năng tổng quát hóa |

Trạng thái **KEEP** chỉ có nghĩa đã có bằng chứng đủ cho thiết kế đang xét; khi nguồn, mục đích, thời điểm hoặc pipeline thay đổi, cần kiểm tra lại. **REVIEW** có nghĩa chưa đưa vào tập feature cho đến khi hoàn tất điều tra.

## 12. Checklist trước khi chốt tập feature

1. Mục tiêu, đối tượng và thời điểm \(t_0\) đã được định nghĩa cụ thể chưa?
2. Nhãn có quy tắc tạo, cửa sổ quan sát, thời điểm chín và xử lý chưa xác định không?
3. Mỗi feature có định nghĩa, nguồn, owner và logic biến đổi không?
4. Có cả event_time và available_at/ingested_at khi nguồn cập nhật trễ không?
5. Feature có thật sự sẵn sàng tại \(t_0\) trong mọi giai đoạn đánh giá không?
6. Có biến trực tiếp bằng nhãn, tính từ nhãn hoặc được tạo sau kết quả không?
7. Có ID, mã trạng thái, tên tệp hoặc proxy có thể tiết lộ nhãn không?
8. Có bản ghi trùng, snapshot lặp hoặc cùng nhóm đối tượng nằm ở nhiều tập không?
9. Các cửa sổ nhãn có chồng lấn qua ranh giới train/validation/test không?
10. Imputer, scaler, encoder, feature selection và target encoding có fit chỉ trên train/fold train không?
11. Quy trình train và inference có dùng cùng logic feature và phiên bản không?
12. Kết quả có được xác minh trên giai đoạn tương lai và sau khi nhãn chín không?

Nếu một feature chưa rõ thời điểm sẵn có, hãy để **REVIEW** thay vì tự giả định là hợp lệ.

## 13. Bài tập tự luyện

### Bài 1 — Phân loại feature theo thời điểm

Một mô hình dự báo đơn có giao trễ tại 10:00. Phân loại từng biến thành **có thể dùng**, **không được dùng**, hoặc **cần xác minh thêm**:

| Biến | Mô tả |
| --- | --- |
| A | Thời gian tạo đơn, ghi nhận lúc 08:00 |
| B | Thời hạn giao đã cam kết, phiên bản được lưu lúc 08:15 |
| C | Số lần quét đã đồng bộ đến 09:50 |
| D | Sự kiện xe đến kho lúc 09:40 nhưng đồng bộ lúc 10:20 |
| E | Thời điểm giao thực tế lúc 14:00 |
| F | Tuyến vận chuyển được gán lúc 11:00 |
| G | Khu vực giao lấy từ địa chỉ đã xác minh trước 10:00 |
| H | Mã khiếu nại được tạo lúc 16:00 sau phản ánh của khách |

Giải thích ngắn vì sao mỗi biến được phân loại như vậy.

### Bài 2 — Tìm lỗi trong cách chia tập

Một dataset có 10 snapshot mỗi đơn, mỗi snapshot cách nhau một ngày. Nhóm chia ngẫu nhiên theo dòng; 8 snapshot của một đơn vào train, 2 snapshot còn lại vào test. Nhãn của mỗi snapshot được xác định bằng việc đơn có giao trễ trong 7 ngày tiếp theo.

Hãy nêu ít nhất ba nguy cơ và đề xuất cách chia phù hợp hơn cho mục tiêu dự báo tương lai.

### Bài 3 — Điều tra điểm số bất thường

Một mô hình logistic regression đạt ROC-AUC 0,999. Ba feature có hệ số lớn nhất là `final_status_code`, `compensation_flag` và `scan_count_total`. Hãy lập thứ tự kiểm tra các feature này, chỉ ra bằng chứng cần thu thập và giải thích vì sao không nên chỉ xóa cả ba mà không điều tra.

### Bài 4 — Nhãn chưa chín

Tại thời điểm tạo dataset, một số đơn chưa có bản ghi giao hàng. Một thành viên gán tất cả các đơn đó thành nhãn 0 vì “chưa thấy giao trễ”. Giải thích sai ở đâu và đề xuất quy tắc tạo nhãn cùng thời điểm đối soát.

### Đáp án tự đối chiếu

**Bài 1:**

- A — **Có thể dùng**: đã được ghi nhận trước \(t_0\).
- B — **Có thể dùng**: phiên bản cam kết đã có lúc 08:15; cần đảm bảo không bị thay đổi sau đó trong snapshot.
- C — **Có thể dùng**: sự kiện đã đồng bộ trước 10:00, nếu thuộc cửa sổ và population hợp lệ.
- D — **Không được dùng**: dù event_time trước 10:00 nhưng available_at sau 10:00.
- E — **Không được dùng**: kết quả tương lai, chỉ dùng tạo/đối soát nhãn.
- F — **Không được dùng** cho dự đoán 10:00: tuyến chỉ được gán lúc 11:00.
- G — **Có thể dùng** nếu dữ liệu địa chỉ đã sẵn có và được phép dùng cho mục tiêu.
- H — **Không được dùng**: mã khiếu nại xuất hiện sau sự kiện và có thể là proxy của nhãn.

**Bài 2:** Các snapshot cùng đơn bị phân tán giữa train/test; cửa sổ nhãn 7 ngày có thể chồng lấn; train có thể chứa thông tin rất gần hoặc sau thời điểm dự đoán của snapshot test; số mẫu độc lập bị phóng đại. Nên dùng chia theo thời gian với purge/embargo ít nhất phù hợp cửa sổ nhãn và độ trễ, đồng thời giữ các snapshot cùng đơn theo chiến lược nhất quán. Nếu mục tiêu là dự báo cho đơn mới, cần group split theo đơn; nếu dự báo tiếp các đơn hiện hữu, mô phỏng tương lai theo thời gian nhưng không để nhãn tương lai rò sang train.

**Bài 3:** Ưu tiên kiểm tra `final_status_code` và `compensation_flag` vì tên và quy trình thường gắn với kết quả cuối/sự cố; xác minh nguồn, timestamp và quy tắc tạo. Tiếp theo kiểm tra `scan_count_total`: tổng có thể bao gồm cả sự kiện sau 10:00, nên dựng lại số lần quét as-of. Không xóa mù quáng vì một feature có thể có phiên bản hợp lệ tại \(t_0\); cần xác minh có thể tái tạo trong production hay không. Sau đó chạy lại đánh giá thời gian với feature hợp lệ.

**Bài 4:** “Chưa thấy sự kiện” có thể là chưa đủ thời gian quan sát hoặc dữ liệu đồng bộ trễ, không phải bằng chứng đơn giao đúng hạn. Chỉ gán 0 khi có bằng chứng giao không muộn hơn hạn cam kết; gán 1 khi có bằng chứng giao trễ theo định nghĩa; các trường hợp chưa đủ quan sát/đối soát giữ trạng thái chưa xác định hoặc censored. Chỉ đưa vào đánh giá khi nhãn đã chín theo cửa sổ và độ trễ đã quy định.

## 14. Bảng ghi nhớ

| Khái niệm | Ý chính |
| --- | --- |
| **Target leakage** | Đặc trưng chứa trực tiếp hoặc gián tiếp thông tin của nhãn/kết quả. |
| **Future information leakage** | Dùng dữ liệu chưa sẵn có tại thời điểm dự đoán. |
| **Point-in-time correctness** | Tái tạo đúng các giá trị hệ thống có thể truy cập tại từng \(t_0\). |
| **event_time** | Khi sự kiện xảy ra. |
| **available_at** | Khi dữ liệu thực sự sẵn sàng cho hệ thống dự đoán. |
| **Train/test contamination** | Thông tin hoặc đối tượng liên quan rò qua ranh giới các tập. |
| **Preprocessing leakage** | Fit biến đổi hoặc chọn feature trên cả validation/test. |
| **Label maturity** | Thời điểm nhãn đã đủ bằng chứng và cửa sổ quan sát. |
| **Temporal split** | Chia theo thời gian để mô phỏng dự báo tương lai. |
| **Purge/embargo** | Loại khoảng mẫu có cửa sổ nhãn chồng lấn hoặc quá gần ranh giới. |
| **Feature audit** | Hồ sơ định nghĩa, nguồn, thời điểm, quyền và quyết định giữ/loại. |
| **Ablation** | Thử bỏ một nhóm feature để đo ảnh hưởng; không tự chứng minh leakage. |

**Kết luận:** Một biến chỉ hữu ích cho dự báo khi nó **thực sự có thể được biết và được sử dụng tại thời điểm ra quyết định**. EDA cần kiểm tra không chỉ giá trị và tương quan mà còn nguồn gốc, thời gian sẵn có, cách tạo nhãn, sự trùng lặp giữa các tập và các bước tiền xử lý. Khi tái tạo đúng thông tin tại \(t_0\), chia tập theo kịch bản triển khai và giữ mọi phép học tham số bên trong train, nhóm mới có thể tin rằng điểm đánh giá phản ánh năng lực dự báo thay vì khả năng đọc trộm đáp án.
