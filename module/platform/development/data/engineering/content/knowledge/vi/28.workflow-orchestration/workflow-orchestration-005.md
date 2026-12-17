# Quản lý sensor, điều kiện chờ và tài nguyên bị chiếm giữ

## 1. Vì sao một workflow “đang chờ” vẫn có thể làm nghẽn hệ thống?

Một sensor thường làm rất ít việc: kiểm tra điều kiện, nhận câu trả lời “chưa sẵn sàng”, rồi đợi. Nếu quá trình đợi vẫn giữ worker, kết nối cơ sở dữ liệu hoặc quyền sử dụng một pool khan hiếm, hệ thống có thể hết khả năng chạy tác vụ tạo ra chính dữ liệu mà sensor đang chờ.

Trong Data Engineering, điều này xuất hiện khi chờ tệp đầu vào, phân vùng đã chốt, tác vụ Spark hoàn tất, bảng trong kho dữ liệu được cập nhật hoặc kết quả kiểm tra chất lượng từ một workflow khác. Thiết kế đúng phải kiểm soát cả **ý nghĩa của điều kiện chờ** lẫn **vòng đời tài nguyên trong lúc chờ**.

Sau bài học, người học có thể:

- Phân biệt giữ worker để chờ, kiểm tra rồi trả worker và chuyển việc theo dõi sang thành phần chuyên dụng.
- Xác định tài nguyên nào vẫn bị giữ dù CPU gần như không làm việc.
- Đặt ngân sách thời gian cho một lần kiểm tra, toàn bộ lần chờ và hạn nghiệp vụ.
- Tránh bế tắc do sensor chiếm tài nguyên mà producer cần.
- Giảm tải polling và xử lý đợt đánh thức đồng loạt.
- Theo dõi công việc bên ngoài mà không vô tình tạo lại hoặc bỏ quên nó.

Bài sử dụng mô hình chung và ánh xạ một số khái niệm sang Airflow. Mã Python mô phỏng không cần orchestrator; các đoạn cấu hình Airflow được ghi rõ phạm vi và điều kiện sử dụng.

## 2. Tài nguyên nào có thể bị giữ?

“Tác vụ không chạy CPU” không đồng nghĩa “không tốn tài nguyên”.

| Tài nguyên | Có thể bị giữ như thế nào? | Hệ quả |
|---|---|---|
| Worker/executor slot | Một tiến trình tác vụ ngủ giữa các lần kiểm tra | Tác vụ khác không được thực thi |
| Pool slot hoặc semaphore | Sensor giữ quyền đồng thời của một nhóm tác vụ | Producer hoặc phép biến đổi bị chặn |
| Kết nối dữ liệu | Mở session trước vòng chờ, đóng sau khi đủ dữ liệu | Hết connection pool |
| Transaction/lock | Giữ transaction qua các lần polling | Khóa ghi, giữ snapshot lâu, tăng tranh chấp |
| Bộ nhớ tiến trình | Giữ context, payload hoặc cache lớn | Giới hạn số tác vụ đồng thời |
| Pod/container | Container chỉ làm vòng lặp đợi | Tốn tài nguyên đã cấp và kéo dài vòng đời hạ tầng |
| Trigger/subscription | Một đối tượng chờ trên thành phần chuyên dụng | Tốn bộ nhớ, socket và năng lực theo dõi |
| Metadata scheduler | Nhiều lần reschedule, cập nhật trạng thái | Tăng tải cơ sở dữ liệu điều phối |
| Tài nguyên xử lý ngoài | Spark application hoặc query warehouse vẫn chạy | Tốn compute dù sensor đã dừng |
| Giấy phép/quota ngoài | Giữ lease hoặc quota trong lúc chưa thực sự dùng | Giảm năng lực của hệ thống khác |

Cần phân biệt **slot lập lịch** với **tài nguyên vật lý**. Trả một slot không nhất thiết làm hạ tầng lập tức thu nhỏ. Một worker đang rảnh vẫn có thể tồn tại trong cluster; khả năng giảm chi phí phụ thuộc cơ chế cấp phát của môi trường.

Pool cũng không phải kết nối cơ sở dữ liệu thật. Pool có thể giới hạn số tác vụ được cấp quyền, nhưng nếu một tác vụ mở nhiều kết nối hoặc giữ chúng sau khi trả quyền, giới hạn thực tế có thể khác.

Một bản thiết kế nên ghi rõ:

```text
Trong khi chờ:
  giữ:        trạng thái nghĩa vụ, định danh điều kiện, deadline
  giải phóng: worker dài hạn, transaction, lock không cần thiết
  giới hạn:   probe đang chạy, socket, request API, trigger, metadata
```

Đây là nguyên tắc thiết kế, không phải mô tả mặc định của mọi sensor.

## 3. Định nghĩa điều kiện chờ trước khi chọn cơ chế chờ

Sensor chỉ nên thành công khi quan sát được điều kiện có ý nghĩa đối với downstream. Một điều kiện cần xác định:

| Thành phần | Ví dụ |
|---|---|
| Đối tượng đích | `payments` |
| Phạm vi | Partition `2025-02-03`, không phải “bản mới nhất” |
| Bằng chứng hoàn tất | Manifest đã chốt hoặc snapshot đã commit |
| Kiểm tra đi kèm | Schema hợp lệ, chất lượng PASS |
| Phiên bản | Snapshot `p31` hoặc một phiên bản được hợp đồng cho phép |
| Thời gian | Chờ đến deadline nào? |
| Khi không thể kiểm tra | Lỗi tạm thời hay lỗi cấu hình? |
| Kết quả trả về | Snapshot/manifest cụ thể cho downstream |

Ví dụ, `exists(path)` và `partition_ready(dataset, partition)` là hai điều kiện khác nhau. Một tệp tồn tại có thể chỉ là một phần của phân vùng. Một bảng có dữ liệu có thể là dữ liệu của kỳ khác.

Một điều kiện minh họa:

```text
ready =
    đúng_dataset
    AND đúng_partition
    AND snapshot_đã_commit
    AND đầy_đủ_theo_hợp_đồng
    AND kiểm_tra_của_snapshot = PASS
```

Nên trả về tham chiếu snapshot đã xác nhận, thay vì chỉ một boolean rồi để downstream đọc lại “latest”. Nếu dữ liệu thay đổi trong lúc chờ được cấp worker, đọc latest có thể làm kết quả không còn khớp bằng chứng sensor đã kiểm tra.

Không dùng số hàng lớn hơn 0 làm tiêu chuẩn đầy đủ mặc định. Một phân vùng không phát sinh giao dịch có thể hợp lệ với 0 hàng. Ngược lại, một phân vùng nhiều hàng vẫn có thể thiếu một shard.

Sensor nên quan sát bằng chứng nhỏ và có chỉ mục: một hàng trạng thái, một manifest hoặc một metadata endpoint. Không nên quét toàn bộ bảng dữ liệu trong mỗi lần kiểm tra nếu hợp đồng có thể cung cấp bằng chứng hoàn tất rẻ hơn.

## 4. “Chưa sẵn sàng” khác với “không kiểm tra được”

Một hàm chỉ trả `True/False` rất dễ làm mất nguyên nhân. Thiết kế nội bộ nên phân biệt ít nhất bốn kết quả:

| Kết quả | Ý nghĩa | Hành động |
|---|---|---|
| `READY` | Có bằng chứng thỏa điều kiện | Kết thúc chờ và chuyển tham chiếu đầu vào |
| `NOT_READY` | Kiểm tra thành công, điều kiện chưa đúng | Hẹn lần đánh giá tiếp theo |
| `TRANSIENT_ERROR` | Chưa xác định được do lỗi có khả năng phục hồi | Retry có giới hạn và backoff |
| `PERMANENT_ERROR` | Hợp đồng/cấu hình không thể thực hiện như hiện tại | Dừng và báo lỗi có nguyên nhân |

Một số ví dụ:

- Catalog trả “partition chưa được công bố”: thường là `NOT_READY`.
- Kết nối tới catalog tạm thời timeout: có thể là `TRANSIENT_ERROR`.
- Consumer không có quyền đọc dataset được cấu hình: thường cần xử lý như lỗi cấu hình/quyền, không im lặng chờ mãi.
- Manifest ghi partition khác với đường dẫn đích: lỗi hợp đồng cần làm rõ.
- API trả trạng thái job đã thất bại: điều kiện “job thành công” không còn là việc chờ bình thường.

Phân loại phụ thuộc hợp đồng API. Chẳng hạn HTTP 404 có thể là “chưa có phân vùng” ở một endpoint và là “đường dẫn sai” ở endpoint khác. Không thể áp một ánh xạ mã HTTP chung cho mọi hệ thống.

Không nên bắt mọi exception rồi trả `False`. Nếu mật khẩu đã hết hạn, vòng lặp kiểu đó có thể biến một lỗi rõ ràng thành hàng giờ “chờ dữ liệu” và báo sai đội chịu trách nhiệm.

Ngược lại, không nên biến mỗi lần `NOT_READY` thành một task failure để tận dụng retry. Đó là tiến trình nghiệp vụ bình thường, cần số liệu riêng với lỗi kỹ thuật.

## 5. Ba cách tổ chức việc chờ

### Giữ worker trong suốt thời gian chờ

Một tiến trình thực hiện:

```text
kiểm tra -> chưa đủ -> ngủ -> kiểm tra -> ...
```

Ưu điểm là trạng thái cục bộ đơn giản và không cần tái xếp lịch giữa hai lần kiểm tra. Nhược điểm là worker và những quyền đi kèm có thể bị giữ trong cả thời gian ngủ.

Cách này có thể hợp lý nếu thời gian chờ ngắn, số sensor nhỏ, giới hạn tài nguyên rõ ràng và yêu cầu phản ứng nhanh không phù hợp với chi phí tái lập lịch. Cần đo thay vì chọn theo cảm giác “sensor nhẹ”.

### Kiểm tra ngắn rồi trả worker

Mỗi lần thực thi chỉ thực hiện một probe có giới hạn thời gian. Nếu chưa đủ điều kiện, hệ thống lưu trạng thái và thời điểm đánh giá tiếp theo, sau đó trả worker.

```text
lần 1: kiểm tra -> chưa đủ -> lưu lịch tiếp theo -> trả worker
lần 2: cấp worker -> kiểm tra -> ...
```

Cách này giảm thời gian chiếm worker nhưng tạo thêm lượt lập lịch, khởi chạy và ghi metadata. Polling quá dày có thể chuyển nút thắt từ worker sang scheduler.

Trạng thái cần thiết phải tồn tại qua lần thực thi tiếp theo: target partition, deadline gốc, lần kiểm tra gần nhất và bằng chứng đã quan sát. Không dựa vào một biến trong bộ nhớ của worker cũ.

### Chuyển việc chờ sang thành phần chuyên dụng

Một thành phần theo dõi dùng I/O bất đồng bộ hoặc subscription để quản lý nhiều điều kiện, rồi gửi tín hiệu cho tác vụ tiếp tục.

Nó giải phóng worker trong pha chờ, nhưng vẫn cần năng lực theo dõi, bộ nhớ, socket, timeout và đường phục hồi khi thành phần này chết. Nếu phía sau vẫn polling mỗi 10 giây, tải API không biến mất chỉ vì worker đã được trả.

Không đồng nhất “bất đồng bộ” với “không giữ worker”. Một tiến trình worker có thể chạy `asyncio` mà vẫn chiếm một slot trong suốt vòng đời tác vụ. Cần kiểm tra cơ chế cấp và trả slot của nền tảng.

Trong Airflow, các tên `poke` và `reschedule` ánh xạ tương ứng sang giữ worker và trả worker giữa các lần kiểm tra. Đây là đặc tính sử dụng tài nguyên của sensor, không phải sự thay đổi ý nghĩa dữ liệu sẵn sàng. [Tài liệu Airflow về sensors](https://airflow.apache.org/docs/apache-airflow/stable/concepts/sensors.html).

## 6. Tình huống: sensor chặn chính producer của mình

Giả sử một nền tảng có:

| Thành phần | Số lượng/giới hạn |
|---|---|
| Worker slot dùng chung | 24 |
| Sensor chờ các phân vùng | 80 |
| Thời gian nguồn thường cần để sẵn sàng | Khoảng 20 phút |
| Một probe metadata | Khoảng 2 giây |
| Khoảng kiểm tra dự kiến | 60 giây |
| Producer cũng cần worker dùng chung | Có |
| Pool kiểm tra nguồn dự kiến | 8 probe đồng thời |

Nếu 24 sensor đầu tiên vào chế độ giữ worker, cả 24 slot bị chiếm. 56 sensor còn lại xếp hàng. Các producer cần worker để tạo phân vùng cũng xếp hàng. Điều kiện sensor chờ sẽ không thể trở thành đúng vì công việc tạo dữ liệu chưa được chạy.

```mermaid
flowchart LR
    S["Sensor đang giữ toàn bộ worker"] --> D["Chờ partition được tạo"]
    D --> P["Producer cần chạy"]
    P --> W["Chờ worker rảnh"]
    W --> S
```

Đây là vòng phụ thuộc tài nguyên. Nếu sensor có timeout thì hệ thống có thể chỉ thoát sau khi sensor thất bại; đó không phải một cơ chế tiến triển lành mạnh.

Các hướng xử lý thường cần kết hợp:

1. Trả worker giữa các probe hoặc dùng cơ chế chờ chuyên dụng phù hợp.
2. Tách/gìn giữ năng lực cho producer để nó có thể tạo dữ liệu.
3. Kiểm tra pool của cả sensor và producer, không chỉ tổng số worker.
4. Giới hạn probe đồng thời vào nguồn để tránh gây nghẽn khi giải phóng sensor.
5. Theo dõi hàng đợi producer và sensor trong cùng một góc nhìn phụ thuộc.

Chỉ tăng từ 24 lên 48 worker chưa giải quyết nguyên nhân nếu 48 sensor lại chiếm hết 48 slot. Cách giải quyết phải bảo đảm producer có cơ hội tiến triển.

Cũng có thể tái tạo bế tắc dù đã trả worker: nếu sensor vẫn giữ toàn bộ quyền của một pool mà producer cần, producer vẫn bị chặn. Phải kiểm kê quyền bị giữ trong pha chờ của cấu hình thực tế.

## 7. Tính tải polling và nhu cầu worker

Gọi:

- N: số điều kiện đang được theo dõi.
- P: chu kỳ kiểm tra tính từ đầu probe này đến đầu probe tiếp theo trong mô hình lý tưởng.
- c: thời gian worker thực hiện một probe.
- W: số worker slot có thể dùng.

Nếu mọi điều kiện đều được kiểm tra theo nhịp đều, không có retry và không có trễ lập lịch:

```text
số_probe_mỗi_giây ≈ N / P
worker_slot_trung_bình_cho_probe ≈ N × c / P
```

Với N = 80, P = 60 giây và c = 2 giây:

```text
80 / 60       ≈ 1,33 probe/giây
80 × 2 / 60   ≈ 2,67 worker slot trung bình
```

Nếu giữ worker liên tục, nhu cầu để cả 80 sensor cùng chờ là 80 slot, vượt năng lực 24 slot. Đây là **nhu cầu lý thuyết**, không phải số worker thực tế đang chạy: với giới hạn 24, chỉ tối đa 24 sensor kiểu đó chiếm worker tại một thời điểm.

So sánh một số chu kỳ lý tưởng:

| P | Probe/giây với 80 sensor | Worker trung bình cho probe 2 giây | Độ trễ phát hiện trung bình lý tưởng |
|---|---:|---:|---:|
| 30 giây | 2,67 | 5,33 | 15 giây |
| 60 giây | 1,33 | 2,67 | 30 giây |
| 120 giây | 0,67 | 1,33 | 60 giây |

Ước tính P/2 cho độ trễ phát hiện chỉ hợp lý khi thời điểm điều kiện trở thành đúng phân bố gần đều so với nhịp kiểm tra. Nó chưa tính thời gian probe, hàng đợi và khởi chạy.

Cần đo cả **trung bình lẫn đỉnh**. Nếu cả 80 sensor thức dậy cùng lúc, tải không phải một dòng đều 1,33 probe/giây. Với pool cho phép 8 probe đồng thời và mỗi probe đúng 2 giây, một đợt 80 probe cần ít nhất 10 lượt, tương đương 20 giây, nếu không có overhead và nguồn không chậm đi.

Một giới hạn đồng thời 8 không đồng nghĩa giới hạn 8 request/giây. Nếu request hoàn tất trong 0,1 giây, 8 quyền đồng thời có thể tạo lưu lượng lớn hơn nhiều. Khi nguồn có cả quota đồng thời lẫn quota theo thời gian, cần cả semaphore/pool và rate limiter phù hợp.

Trong thực tế, nhiều nền tảng hiểu interval là thời gian đợi **sau khi probe kết thúc**. Khi đó chu kỳ đầu-đến-đầu xấp xỉ c + interval, cộng thêm thời gian xếp lịch. Không thay số vào công thức N/P mà không xác định P của nền tảng đang dùng.

## 8. Chọn interval, backoff và jitter

### Interval phải bắt nguồn từ nhu cầu độ trễ

Nếu dữ liệu thường đến sau hàng chục phút và người dùng chấp nhận phát hiện trong vài phút, polling mỗi giây tạo nhiều request mà ít cải thiện giá trị nghiệp vụ.

Ngược lại, nếu yêu cầu phát hiện trong 10 giây, interval 5 phút không đáp ứng dù sensor tiết kiệm worker. Có thể cần cơ chế sự kiện hoặc bộ theo dõi chuyên dụng, kèm kiểm tra trạng thái và đường phục hồi.

Một ngân sách độ trễ đầy đủ:

```text
độ_trễ_phản_ứng =
    chờ_đến_lần_kiểm_tra
  + thời_gian_probe
  + chờ_lập_lịch_tiếp_tục
  + thời_gian_tiếp_tục
```

### Jitter giảm các đợt đồng loạt

Có thể đặt một offset ban đầu ổn định theo khóa điều kiện:

```text
offset = stable_hash(dataset, partition) mod interval
```

Các điều kiện được trải trong khoảng kiểm tra thay vì cùng thức vào giây 00. Cần dùng hàm băm ổn định theo thiết kế, không mặc định mọi hàm hash của ngôn ngữ đều giữ giá trị qua restart.

Một lựa chọn khác là thêm jitter ngẫu nhiên vào lần chờ. Phải giới hạn jitter theo ngân sách độ trễ; jitter rất lớn có thể làm mất tác dụng của interval đã chọn.

### Backoff cho lỗi kỹ thuật và chờ nghiệp vụ không nhất thiết giống nhau

Khi nguồn trả lỗi tạm thời hoặc quá tải, backoff có thể tăng khoảng nghỉ:

```text
delay_k = min(delay_max, delay_initial × 2^k)
```

Có thể thêm jitter và tôn trọng tín hiệu retry của API. Nhưng một lần kiểm tra thành công với kết quả `NOT_READY` không nhất thiết cần cùng backoff với lỗi mạng.

Nếu tăng interval quá nhanh trong lúc dữ liệu sắp đến, sensor có thể phát hiện muộn hơn yêu cầu. Chọn chính sách riêng cho:

- Chờ điều kiện chưa đúng.
- Lỗi kết nối hoặc timeout một probe.
- Quota/rate limit của nguồn.
- Lỗi cấu hình hoặc quyền truy cập không nên retry vô hạn.

Không đặt lại deadline gốc sau mỗi lần backoff. Thời gian đợi tiếp theo phải được chặn bởi thời gian còn lại của ngân sách.

## 9. Ba đồng hồ phải được quản lý riêng

| Đồng hồ | Bảo vệ điều gì? | Ví dụ |
|---|---|---|
| Timeout của một probe | Một lần I/O không treo mãi | 5 giây cho một lần đọc metadata |
| Ngân sách toàn bộ lần chờ | Một điều kiện không chiếm trạng thái vô hạn | 30 phút kể từ mốc bắt đầu được định nghĩa |
| Deadline nghiệp vụ | Đầu ra phải sẵn sàng trước thời điểm cụ thể | Công bố trước 07:00 |

Ngoài ra còn có timeout của attempt, DAG/workflow hoặc job bên ngoài. Không giả định các timeout này dùng cùng mốc bắt đầu và cùng cách tính thời gian.

Một sensor có timeout 30 phút kể từ lần probe đầu tiên nhưng nằm trong hàng đợi 40 phút trước đó có thể chưa dùng phút nào của ngân sách sensor. Nếu hạn nghiệp vụ tính theo giờ đồng hồ, cần theo dõi deadline độc lập với việc sensor đã được chạy hay chưa.

Khi thiết kế, hãy ghi rõ:

```text
wait_started_at:  mốc ngân sách chờ được bắt đầu
wait_deadline:    mốc tuyệt đối không được đặt lại khi retry/resume
business_deadline: hạn của sản phẩm dữ liệu
last_probe_at:    lần gần nhất có kết quả quan sát
```

Thời gian chờ không nên tự reset khi chuyển worker, khởi động lại trigger hoặc nhận một sự kiện đánh thức. Nếu không, một điều kiện không bao giờ đúng có thể sống mãi bằng chuỗi retry.

Trong Airflow `reschedule`, API mô tả `timeout` tính thời gian từ probe đầu tiên, gồm khoảng reschedule; `execution_timeout` loại trừ khoảng reschedule. Vì vậy không dùng hai tham số này như hai tên của một đồng hồ. [Tham chiếu BaseSensorOperator trong Airflow Task SDK](https://airflow.apache.org/docs/task-sdk/stable/api.html#airflow.sdk.BaseSensorOperator).

Tài liệu tác vụ Airflow cũng phân biệt timeout chờ sensor với timeout một execution, và nêu retry không đặt lại timeout toàn bộ trong ví dụ sensor reschedule. Cần kiểm tra hành vi của operator/provider cụ thể khi triển khai. [Tài liệu Airflow về task timeouts](https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/tasks.html#timeouts).

Timeout tác vụ cũng không thay thế mọi timeout I/O. Một HTTP client có thể có connect timeout, read timeout và ngân sách tổng khác nhau; query có thể cần statement timeout phía server. Cần xác định việc hủy ở phía client có thực sự dừng công việc phía server không.

Khi deadline đến, không tự đánh dấu `READY`. Kết quả có thể là thất bại, bỏ qua theo chính sách hoặc chuyển sang quy trình xử lý thiếu dữ liệu được định nghĩa riêng. Nhãn timeout phải giữ nguyên ý nghĩa là “không xác nhận được điều kiện đúng trong ngân sách”.

## 10. Giữ probe ngắn và trả tài nguyên đúng chỗ

Một probe tốt thường có cấu trúc:

```text
nhận đúng khóa điều kiện
    -> kiểm tra ngân sách còn lại
    -> lấy kết nối/quyền truy cập trong thời gian giới hạn
    -> đọc một bằng chứng nhỏ
    -> phân loại READY / NOT_READY / ERROR
    -> đóng cursor, kết thúc transaction, trả kết nối
    -> trả kết quả nhỏ
```

Khoảng nghỉ nằm **sau khi** đã trả tài nguyên, không nằm bên trong một transaction.

Ví dụ sai ở mức luồng điều khiển:

```text
mở transaction
    lặp:
        đọc trạng thái
        nếu chưa đủ:
            ngủ 60 giây
đóng transaction
```

Ví dụ đúng hơn:

```text
lặp theo cơ chế lập lịch:
    mở một lần đọc ngắn
    đọc trạng thái
    đóng/trả mọi handle của lần đọc
    nếu chưa đủ:
        lưu trạng thái và hẹn lần tiếp theo
```

Các yêu cầu thực hành:

- Không lấy khóa ghi của producer chỉ để xem producer đã hoàn tất chưa.
- Không giữ connection “cho nhanh lần sau” nếu số điều kiện có thể vượt connection budget.
- Không tải hàng triệu dòng hoặc toàn bộ đối tượng dữ liệu chỉ để xác nhận manifest tồn tại.
- Không tạo Spark application mỗi lần poke để hỏi một bảng metadata.
- Không giữ warehouse ở trạng thái hoạt động chỉ để thực hiện các truy vấn kiểm tra nhỏ, nếu có catalog phù hợp hơn.
- Không dùng vòng polling đồng bộ kéo dài trong một bước vốn được kỳ vọng chỉ chạy vài giây.
- Không ghi bí mật kết nối hoặc payload nghiệp vụ lớn vào trạng thái sensor.

Việc trả handle cần có nhánh `finally`/context manager phù hợp thư viện, kể cả khi probe timeout, bị hủy hoặc nhận kết quả lỗi. Cần hiểu context manager đang kết thúc transaction hay thực sự đóng/trả connection; hai thao tác có thể khác nhau.

Nếu một phép kiểm tra phải lấy semaphore, nên tránh chiếm một worker trong thời gian dài chỉ để đợi semaphore đó. Tốt hơn là bộ điều phối cấp phép trước khi đưa probe vào worker, hoặc dùng hàng đợi/thành phần chờ phù hợp.

## 11. Ánh xạ sang Airflow: mode, pool và deferral

Airflow có deferrable operator chuyển pha chờ sang triggerer và trả worker. Tín hiệu của trigger dẫn đến lập lịch tiếp tục, nên vẫn có thể có queue delay. State cần để tiếp tục phải theo giao thức deferral; biến cục bộ không tự tồn tại. Với deferral, tài liệu mô tả `execution_timeout` tính trên tổng runtime, không áp cách hiểu mỗi-probe của reschedule. [Tài liệu Airflow về deferrable operators và triggers](https://airflow.apache.org/docs/apache-airflow/stable/authoring-and-scheduling/deferring.html).

Airflow pool giới hạn mức song song của nhóm tác vụ; `pool_slots` xác định số quyền một tác vụ sử dụng. Cấu hình pool có lựa chọn tính cả deferred task vào số slot bị chiếm. Vì vậy cần xem pool thực tế trước khi kết luận deferral đã giải phóng mọi quyền. [Tài liệu Airflow về pools](https://airflow.apache.org/docs/apache-airflow/stable/administration-and-deployment/pools.html).

Không thêm `deferrable=True` vào mọi operator một cách máy móc. Operator/provider phải hỗ trợ cơ chế tương ứng; cũng cần có hạ tầng theo dõi hoạt động.

### Fragment PythonSensor với reschedule

Fragment sau đặt bên trong một DAG đã định nghĩa. Nó minh họa việc chờ manifest JSON trên filesystem dùng chung, không phải một DAG hoàn chỉnh và không phải adapter catalog cho production.

```python
import json
from datetime import timedelta
from pathlib import Path

from airflow.providers.standard.sensors.python import PythonSensor


def manifest_ready(
    manifest_path: str, dataset: str, partition: str
) -> bool:
    try:
        with Path(manifest_path).open("r", encoding="utf-8") as handle:
            record = json.load(handle)
    except FileNotFoundError:
        return False

    # File duoc producer cong bo theo giao thuc manifest bat bien.
    if record["dataset"] != dataset or record["partition"] != partition:
        raise ValueError("Manifest khong khop dieu kien duoc giao")
    if record["quality"] == "FAIL":
        raise ValueError("Snapshot da bi tu choi boi kiem tra chat luong")

    return (
        record["committed"] is True
        and record["complete"] is True
        and record["quality"] == "PASS"
        and isinstance(record["version"], str)
        and bool(record["version"])
    )


wait_manifest = PythonSensor(
    task_id="wait_payments_manifest",
    python_callable=manifest_ready,
    op_kwargs={
        "manifest_path": "/mnt/catalog/payments/2025-02-03/manifest.json",
        "dataset": "payments",
        "partition": "2025-02-03",
    },
    mode="reschedule",
    poke_interval=120,
    timeout=30 * 60,
    execution_timeout=timedelta(seconds=5),
    retries=2,
    retry_delay=timedelta(seconds=30),
    pool="metadata_probe",
    pool_slots=1,
    soft_fail=False,
)
```

`PythonSensor` gọi callable và chờ kết quả đúng; API cung cấp `op_kwargs` cho các đối số. Fragment không giả định callable Python bất kỳ tự trở thành trigger bất đồng bộ. [Tham chiếu PythonSensor của standard provider](https://airflow.apache.org/docs/apache-airflow-providers-standard/stable/_api/airflow/providers/standard/sensors/python/index.html).

Điều kiện môi trường của fragment:

- Pool `metadata_probe` phải được tạo và đặt giới hạn phù hợp.
- Mọi worker có thể nhận lần kiểm tra phải nhìn cùng đường dẫn và cùng dữ liệu.
- Producer công bố manifest hoàn chỉnh theo giao thức đã thống nhất, không để consumer đọc JSON đang ghi dở.
- Dataset, partition và trạng thái của manifest là dữ liệu hợp đồng; thiếu field hoặc JSON hỏng cần được xử lý như lỗi.
- Fixture cố định ngày để diễn giải; triển khai thực phải truyền partition bất biến từ run request, không suy bằng ngày hiện tại.

Timeout 5 giây là ví dụ ngân sách execution, không bảo đảm mọi filesystem/network call đều hỗ trợ hủy tức thời. Cần kiểm tra adapter và cơ chế dừng tác vụ trong môi trường triển khai.

### Fragment FileSensor có deferral

```python
from airflow.providers.standard.sensors.filesystem import FileSensor

wait_marker = FileSensor(
    task_id="wait_completion_marker",
    filepath="/mnt/catalog/payments/2025-02-03/COMPLETE",
    fs_conn_id="fs_default",
    deferrable=True,
    poke_interval=120,
    timeout=30 * 60,
    pool="metadata_probe",
)
```

`FileSensor` kiểm tra filesystem và có chế độ deferrable trong standard provider. Đường dẫn/connection phải được cấu hình phù hợp. [Hướng dẫn FileSensor](https://airflow.apache.org/docs/apache-airflow-providers-standard/stable/sensors/file.html).

Fragment này chỉ kiểm tra điều kiện về marker theo ngữ nghĩa của operator. Nó không đọc và xác minh toàn bộ manifest như fragment trước. Chỉ dùng marker làm bằng chứng readiness nếu producer cam kết tạo marker sau khi các điều kiện cần thiết đã đạt.

Các đường dẫn `/mnt/...` là đường dẫn của môi trường triển khai minh họa, không phải đường dẫn đã được tạo trong máy người học.

## 12. Thành phần chờ chuyên dụng vẫn cần được bảo vệ

Chuyển hàng nghìn điều kiện khỏi worker là một thay đổi về nơi tiêu thụ tài nguyên. Cần lập ngân sách mới cho:

| Thành phần | Nguy cơ |
|---|---|
| Event loop | Một lời gọi đồng bộ chặn mọi điều kiện cùng tiến trình |
| Socket/connection | Mỗi điều kiện giữ một kết nối lâu dài |
| Bộ nhớ | State hoặc payload lớn cho từng điều kiện |
| API nguồn | Nhiều trigger vẫn polling cùng nguồn |
| Hàng đợi tiếp tục | Nhiều điều kiện cùng đúng một lúc |
| Kho trạng thái | Checkpoint/heartbeat quá dày |
| Restart | Tất cả điều kiện được nạp lại và probe đồng thời |

Hàm `async` không làm các thư viện bên trong nó tự trở thành không chặn. `time.sleep()`, filesystem trên mạng hoặc client đồng bộ có thể giữ event loop nếu gọi trực tiếp. Cần adapter I/O phù hợp, giới hạn đồng thời và timeout; nếu chuyển công việc sang thread pool thì thread pool cũng có giới hạn và chi phí riêng.

Một đối tượng chờ phải có đủ tham số để tái dựng sau restart: khóa điều kiện, deadline gốc và vị trí kiểm tra. Không giữ trạng thái quan trọng duy nhất trong một closure hoặc một handle socket.

Thành phần quan sát cũng không nên thực hiện tác động nghiệp vụ không có khóa chống trùng. Nếu cùng điều kiện được theo dõi lại sau lỗi mạng, thao tác như cộng tiền, ghi thêm báo cáo hoặc submit job mới có thể xảy ra lặp.

Sự kiện “điều kiện đã đúng” nên mang định danh bằng chứng. Khi tác vụ tiếp tục, có thể kiểm tra lại tính hợp lệ theo hợp đồng trước khi thực hiện bước đắt tiền. Điều này đặc biệt quan trọng nếu thông báo đã cũ hoặc snapshot có thể bị thu hồi.

## 13. Mô phỏng Python: cùng điều kiện, khác thời gian chiếm worker

Ví dụ dùng Python 3.11 và thư viện chuẩn. Người học có thể lưu khối mã thành `sensor_wait_model.py` và tự chạy bằng `python sensor_wait_model.py`.

Mô hình dùng đồng hồ giả, không ngủ thật, không gọi API và không thực thi tác vụ Airflow. Nó so sánh:

- `blocking`: giữ worker cả lúc kiểm tra và lúc nghỉ.
- `release`: chỉ giữ worker trong mỗi probe; khoảng nghỉ không giữ worker.
- Một timeout toàn bộ lần chờ.
- Một probe mất quá lâu.
- Một lỗi quyền không nên bị biến thành “chưa sẵn sàng”.

Fixture tính thời gian bằng giây từ lúc bắt đầu:

| Khoảng thời gian bắt đầu probe | Kết quả nguồn giả |
|---|---|
| Trước giây 120 | NOT_READY |
| Từ 120 đến trước 135 | Lỗi tạm thời |
| Từ 135 đến trước 195 | NOT_READY |
| Từ 195 trở đi | READY, snapshot `p31` |

Probe bình thường mất 2 giây. Nghỉ sau NOT_READY là 60 giây; nghỉ sau lỗi tạm thời là 15 giây. Ngân sách chờ mặc định 240 giây và timeout một probe là 5 giây. Chấp nhận tối đa hai lỗi tạm thời; lỗi thứ ba kết thúc thất bại.

```python
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ProbeOutcome:
    kind: str
    duration_s: float
    reason: str
    snapshot: str | None = None


@dataclass(frozen=True)
class WaitResult:
    state: str
    elapsed_s: float
    worker_slot_s: float
    probes: int
    reason: str
    snapshot: str | None
    log: tuple[str, ...]


def fake_probe(now_s: float, source_case: str) -> ProbeOutcome:
    if source_case == "hanging":
        # Model biet loi goi se mat 999 giay neu khong bi chan.
        return ProbeOutcome("READY", 999, "slow_source", "p31")
    if source_case == "permission":
        return ProbeOutcome("PERMANENT", 1, "permission_denied")
    if source_case != "normal":
        raise ValueError("Unknown source_case")
    if now_s < 120:
        return ProbeOutcome("NOT_READY", 2, "partition_not_published")
    if now_s < 135:
        return ProbeOutcome("TRANSIENT", 2, "temporary_network_error")
    if now_s < 195:
        return ProbeOutcome("NOT_READY", 2, "partition_not_published")
    return ProbeOutcome("READY", 2, "manifest_valid", "p31")


def simulate_wait(
    strategy: str,
    *,
    source_case: str = "normal",
    wait_budget_s: float = 240,
    probe_timeout_s: float = 5,
    regular_delay_s: float = 60,
    error_delay_s: float = 15,
    max_transient_errors: int = 2,
) -> WaitResult:
    if strategy not in {"blocking", "release"}:
        raise ValueError("Unknown strategy")
    if min(
        wait_budget_s, probe_timeout_s, regular_delay_s, error_delay_s
    ) <= 0:
        raise ValueError("Time budgets must be positive")
    if max_transient_errors < 0:
        raise ValueError("Error budget must not be negative")

    now_s = 0.0
    worker_slot_s = 0.0
    probes = 0
    transient_errors = 0
    log: list[str] = []
    last_reason = "not_started"

    def finish(
        state: str, reason: str, snapshot: str | None = None
    ) -> WaitResult:
        return WaitResult(
            state=state,
            elapsed_s=now_s,
            worker_slot_s=worker_slot_s,
            probes=probes,
            reason=reason,
            snapshot=snapshot,
            log=tuple(log),
        )

    while now_s < wait_budget_s:
        started_s = now_s
        outcome = fake_probe(now_s, source_case)
        probes += 1
        remaining_s = wait_budget_s - now_s
        used_s = min(
            outcome.duration_s, probe_timeout_s, remaining_s
        )
        now_s += used_s
        worker_slot_s += used_s

        # Quy uoc demo: phai xac nhan READY truoc deadline.
        if now_s >= wait_budget_s:
            log.append(f"{started_s:g}->{now_s:g} WAIT_DEADLINE")
            return finish("TIMED_OUT", "wait_budget_exhausted")

        if outcome.duration_s > probe_timeout_s:
            kind = "TRANSIENT"
            reason = "probe_timeout"
        else:
            kind = outcome.kind
            reason = outcome.reason
        last_reason = reason
        log.append(f"{started_s:g}->{now_s:g} {kind}:{reason}")

        if kind == "READY":
            if not outcome.snapshot:
                return finish("FAILED", "ready_without_snapshot")
            return finish("READY", reason, outcome.snapshot)
        if kind == "PERMANENT":
            return finish("FAILED", reason)
        if kind == "TRANSIENT":
            transient_errors += 1
            if transient_errors > max_transient_errors:
                return finish("FAILED", "transient_error_budget_exhausted")
            delay_s = error_delay_s
        elif kind == "NOT_READY":
            delay_s = regular_delay_s
        else:
            return finish("FAILED", "unknown_probe_outcome")

        sleep_s = min(delay_s, wait_budget_s - now_s)
        if strategy == "blocking":
            worker_slot_s += sleep_s
        now_s += sleep_s

    return finish(
        "TIMED_OUT",
        f"wait_budget_exhausted; last_observation={last_reason}",
    )


def main() -> None:
    blocking = simulate_wait("blocking")
    release = simulate_wait("release")
    deadline = simulate_wait("release", wait_budget_s=130)
    probe_timeout = simulate_wait("release", source_case="hanging")
    permission = simulate_wait("release", source_case="permission")

    assert blocking.state == release.state == "READY"
    assert blocking.elapsed_s == release.elapsed_s == 205
    assert blocking.worker_slot_s == 205
    assert release.worker_slot_s == 10
    assert blocking.probes == release.probes == 5
    assert blocking.snapshot == release.snapshot == "p31"

    assert deadline.state == "TIMED_OUT"
    assert deadline.elapsed_s == 130
    assert deadline.worker_slot_s == 6
    assert deadline.probes == 3

    assert probe_timeout.state == "FAILED"
    assert probe_timeout.elapsed_s == 45
    assert probe_timeout.worker_slot_s == 15
    assert probe_timeout.probes == 3

    assert permission.state == "FAILED"
    assert permission.elapsed_s == 1
    assert permission.probes == 1

    for name, result in (
        ("blocking", blocking),
        ("release", release),
        ("deadline", deadline),
        ("probe_timeout", probe_timeout),
        ("permission", permission),
    ):
        print(
            f"{name}: state={result.state} "
            f"elapsed={result.elapsed_s:g}s "
            f"worker={result.worker_slot_s:g}s "
            f"probes={result.probes}"
        )


if __name__ == "__main__":
    main()
```

Kết quả kỳ vọng để người học tự đối chiếu:

```text
blocking: state=READY elapsed=205s worker=205s probes=5
release: state=READY elapsed=205s worker=10s probes=5
deadline: state=TIMED_OUT elapsed=130s worker=6s probes=3
probe_timeout: state=FAILED elapsed=45s worker=15s probes=3
permission: state=FAILED elapsed=1s worker=1s probes=1
```

Mã và kết quả trên là nội dung thực hành; chúng không phải bằng chứng một môi trường Airflow đã được triển khai hoặc đo tải.

## 14. Phân tích timeline của mô hình

Trong hai nhánh bình thường:

| Probe | Bắt đầu | Kết thúc | Kết quả | Nghỉ tiếp |
|---:|---:|---:|---|---:|
| 1 | 0 | 2 | NOT_READY | 60 giây |
| 2 | 62 | 64 | NOT_READY | 60 giây |
| 3 | 124 | 126 | TRANSIENT | 15 giây |
| 4 | 141 | 143 | NOT_READY | 60 giây |
| 5 | 203 | 205 | READY | Không nghỉ |

Nguồn bắt đầu sẵn sàng từ giây 195. Lần kiểm tra tiếp theo bắt đầu ở 203 và xác nhận ở 205. Theo độ phân giải fixture, độ trễ từ thời điểm nguồn ready đến xác nhận là 10 giây.

Tổng thời gian thực hiện probe là 5 × 2 = 10 giây. Tổng thời gian nghỉ là 60 + 60 + 15 + 60 = 195 giây.

- `blocking` giữ worker 10 + 195 = 205 slot-giây.
- `release` giữ worker 10 slot-giây.
- Cả hai kết thúc ở giây 205 vì mô hình không tính overhead cấp lại worker.

Không diễn giải 10 slot-giây thành 10 giây CPU: probe có thể chủ yếu chờ I/O. Slot-giây đo quyền sử dụng worker bị chiếm, không đo số chu kỳ CPU.

Với ngân sách chờ 130 giây, ba probe kết thúc ở 2, 64 và 126. Lần nghỉ sau lỗi bị chặn còn 4 giây; sensor timeout ở 130. Nó không được kéo dài sang 141 bằng cách đặt lại timeout sau retry.

Với nguồn mất 999 giây mỗi lần gọi, mô hình chặn mỗi probe ở 5 giây. Các probe bắt đầu ở 0, 20, 40 và kết thúc ở 5, 25, 45. Lỗi thứ ba vượt ngân sách hai lỗi nên kết thúc FAILED lúc 45. Đây là thất bại vì vượt ngân sách lỗi, không phải vì hết ngân sách chờ 240 giây.

Các giới hạn của mô hình phải được giữ rõ:

| Giản lược | Điều cần bổ sung khi triển khai |
|---|---|
| Deadline tương đối từ mốc 0 | Mốc tuyệt đối bền vững và đồng hồ nhất quán |
| Không có queue delay | Thời gian chờ worker và tiếp tục |
| Trả worker tức thì | Overhead lưu state, reschedule, container |
| Probe bị chặn đúng timeout | Client/server cancellation và xác nhận cleanup |
| Không có source quota | Pool, rate limit và giới hạn kết nối |
| Không có restart | Khôi phục khóa điều kiện và deadline |
| Một sensor | Tranh chấp và tải đồng loạt của nhiều sensor |
| Không có remote job thật | Theo dõi job ID, quyền hủy và công bố kết quả |

Trong một tiến trình, đồng hồ đơn điệu phù hợp để đo duration. Qua restart, cần lưu deadline tuyệt đối có múi giờ; không lưu một giá trị monotonic của tiến trình cũ rồi coi nó còn cùng ý nghĩa trên máy mới.

## 15. Điều kiện chờ phải có thể phục hồi

Một sensor có thể bị chuyển sang worker khác, component theo dõi có thể restart và notification có thể đến nhiều lần. State phục hồi tối thiểu thường gồm:

```text
condition_key
dataset / partition hoặc external_job_id
predicate_version
wait_started_at
wait_deadline
last_observation_at
last_observation_kind
last_evidence_reference
next_check_at
technical_error_count
```

Không phải mọi nền tảng đều yêu cầu tự tạo một bảng chứa các field này. Có thể dùng trạng thái do orchestrator quản lý, nhưng phải xác nhận nó thực sự giữ các bảo đảm cần thiết.

Một vòng đời điều kiện minh họa:

```mermaid
stateDiagram-v2
    [*] --> WAITING
    WAITING --> CHECKING: được đánh thức
    CHECKING --> WAITING: NOT_READY
    CHECKING --> BACKOFF: lỗi tạm thời
    BACKOFF --> CHECKING: còn ngân sách
    CHECKING --> READY: bằng chứng hợp lệ
    CHECKING --> FAILED: lỗi không phục hồi
    WAITING --> TIMED_OUT: hết deadline
    BACKOFF --> TIMED_OUT: hết deadline
    CHECKING --> TIMED_OUT: hết deadline
    READY --> [*]
    FAILED --> [*]
    TIMED_OUT --> [*]
```

Các cạnh thể hiện hợp đồng logic, không phải tên state chính thức của Airflow.

Một lần resume cần trả lời:

1. Tôi đang chờ đúng điều kiện nào?
2. Deadline gốc còn bao nhiêu thời gian?
3. Lần quan sát trước là chưa đủ dữ liệu hay là lỗi kỹ thuật?
4. Bằng chứng đánh thức có còn hợp lệ không?
5. Kết quả READY đã được xử lý trước đó chưa?

Nếu điều kiện gắn với snapshot bất biến và manifest có hợp đồng rõ, việc xác nhận có thể được tái lập. Nếu điều kiện là “hàng đợi hiện đang rỗng”, nó có thể đúng ở thời điểm kiểm tra rồi sai ngay sau đó. Cần hiểu tính ổn định của predicate và chọn thêm giao thức chốt khi downstream cần một ảnh chụp nhất quán.

Sensor không thể biến một phép quan sát rời rạc thành một transaction kéo dài giữa hai hệ thống. Ví dụ, kiểm tra rằng bảng không còn writer rồi mới đọc không tự ngăn writer mới bắt đầu. Cần snapshot isolation, phiên bản dữ liệu hoặc giao thức khóa/chốt phù hợp tại nơi dữ liệu được quản lý.

Đối với sự kiện đánh thức, hãy giữ định danh bằng chứng và xử lý trùng an toàn. Không đặt tác động nghiệp vụ không có khả năng chạy lại vào callback quan sát chỉ vì callback “thường chạy một lần”.

## 16. Chờ tác vụ bên ngoài: worker đã trả, compute có thể vẫn chạy

Một trường hợp quan trọng là:

```text
submit Spark/query/export job
    -> lưu external_job_id
    -> chờ trạng thái
    -> xác minh kết quả
    -> công bố đầu ra
```

Trong pha chờ, worker có thể được trả nhưng Spark application, query hoặc export job vẫn sử dụng tài nguyên thật. Không báo “không tốn tài nguyên” chỉ từ số worker sensor đang chạy bằng 0.

Cần phân biệt hai loại điều kiện:

| Loại chờ | Khi timeout nên quyết định gì? |
|---|---|
| Chờ dữ liệu do hệ thống khác tạo | Có tiếp tục theo dõi, báo trễ hay kết thúc nghĩa vụ? |
| Chờ job do workflow này đã submit | Có hủy job, giữ chạy nền hay chuyển người xử lý? |

Timeout sensor không mặc nhiên hủy công việc bên ngoài. Quy trình vận hành cần ghi rõ ai sở hữu job và kết quả sau timeout sẽ được xử lý thế nào.

Các yêu cầu thực hành:

- Lưu external job ID ngay khi biết; giữ khóa submit ổn định nếu API hỗ trợ.
- Khi mất phản hồi submit, tra cứu trước khi tạo một job mới.
- Retry probe trạng thái khác với retry submit hoặc retry toàn bộ phép biến đổi.
- Khi hủy, xác minh trạng thái terminal của job nếu cần giải phóng quota.
- Nếu để job tiếp tục, phải có registry và bộ đối soát để không tạo job mồ côi.
- Kết quả xuất hiện sau deadline không tự được phép thay đầu ra đã chốt.

Pool có thể đại diện cho hai chính sách khác nhau:

**Pool cho probe metadata:** bảo vệ số lần gọi trạng thái đồng thời. Thông thường chỉ cần quyền trong lúc probe thực hiện I/O.

**Quota cho job bên ngoài đang sống:** giới hạn số application/query đã submit và chưa terminal. Quyền có thể cần giữ qua toàn bộ pha chờ, kể cả khi worker đã trả.

Vì vậy, không đặt quy tắc “mọi quyền pool phải được trả khi defer” cho mọi loại công việc. Phải xác định pool đang bảo vệ thứ gì. Giữ quota của một job đã chạy không giống việc giữ hết quyền mà producer chưa chạy cần để tạo dữ liệu.

Nếu quota được quản lý bằng lease, việc lease hết hạn khi watcher chết không chứng minh remote job đã dừng. Cấp quyền mới mà không đối soát job cũ có thể vượt giới hạn thực. Cần một nguồn trạng thái hoặc giao thức thu hồi có khả năng xác nhận vòng đời job.

## 17. Kiểm soát đợt đánh thức đồng loạt

Khi nhiều phân vùng được công bố cùng lúc, hệ thống có thể chuyển từ “rất nhiều việc đang chờ” sang “rất nhiều việc có thể chạy” trong vài giây.

Giải phóng worker trong pha chờ là cần thiết, nhưng không có nghĩa tất cả downstream được phép chạy ngay. Cần tách giới hạn của:

1. Probe metadata.
2. Tác vụ tiếp tục sau khi điều kiện đúng.
3. Phép biến đổi nặng hoặc remote job.
4. Bước công bố vào hệ đích.

Trong tình huống 80 sensor, pool 8 probe chỉ bảo vệ việc đọc nguồn. Nếu cả 80 điều kiện đúng, các phép biến đổi vẫn cần một ngân sách đồng thời khác. Không dùng một pool “metadata” để suy ra warehouse hoặc Spark có thể nhận mọi việc vừa được đánh thức.

Các kỹ thuật thường hữu ích:

| Kỹ thuật | Mục đích | Điều cần tránh |
|---|---|---|
| Jitter khi bắt đầu hoặc khôi phục | Trải tải kiểm tra | Kéo dài độ trễ quá hợp đồng |
| Giới hạn resume/concurrency | Bảo vệ worker và downstream | Để việc ưu tiên thấp chặn producer quan trọng |
| Gom kiểm tra metadata | Giảm số request tới catalog | Ghép nhầm partition hoặc deadline |
| Theo dõi chung một điều kiện | Giảm nhiều watcher giống nhau | Làm mất nghĩa vụ riêng của từng consumer |
| Hàng đợi có ưu tiên | Bảo vệ live workload khi backfill | Bỏ đói lịch sử vô hạn |
| Backpressure | Không nhận thêm việc vượt năng lực | Chỉ giấu backlog mà không quan sát nó |

Nếu nhiều consumer chờ cùng một manifest bất biến, có thể dùng một observer và phân phối kết quả cho nhiều consumer. Mỗi consumer vẫn cần trạng thái tiến độ, deadline và khóa thực thi riêng. “Một sự kiện đã được consumer A dùng” không có nghĩa consumer B đã hoàn tất nghĩa vụ.

Không gom các điều kiện chỉ vì chúng cùng tên dataset. Partition khác, phiên bản predicate khác hoặc đợt chốt khác có thể có ý nghĩa khác nhau.

Khi điều kiện được xác nhận, cần chốt tham chiếu đầu vào cho downstream. Fragment PythonSensor trong bài minh họa trả boolean; một triển khai đầy đủ phải bổ sung cách lưu/truyền snapshot đã được xác nhận, hoặc tạo run request chứa bằng chứng. Không coi boolean là một snapshot lock.

## 18. Quan sát đúng tài nguyên và đúng lý do chờ

Một màn hình chỉ có số task “running” thường không giải thích được sensor đang làm gì. Cần nhìn đồng thời tài nguyên và trạng thái điều kiện.

| Nhóm | Chỉ số nên theo dõi |
|---|---|
| Worker | Slot đang dùng bởi sensor, producer và biến đổi; queue delay |
| Pool/quota | Quyền đang bị giữ, loại quyền, thời gian giữ, hàng đợi |
| Probe | Số lần gọi, duration, tỷ lệ NOT_READY/READY/lỗi |
| Nguồn | Request rate, connection count, lỗi quota, độ trễ API |
| Thành phần theo dõi | Số điều kiện, năng lực còn lại, heartbeat, độ trễ xử lý |
| Scheduler | Lượt reschedule, thời gian cấp lại, tải metadata |
| Deadline | Thời gian còn lại, số điều kiện chưa được probe lần nào |
| Remote job | Job đang sống, terminal, mồ côi hoặc quá hạn |
| Phục hồi | Điều kiện được nạp lại, notification trùng, deadline bị thay đổi |

Một chỉ số theo từng lần chờ:

```text
worker_hold_ratio =
    tổng_thời_gian_chiếm_worker
    / thời_gian_từ_bắt_đầu_đến_kết_thúc_chờ
```

Trong mô hình bình thường:

```text
blocking: 205 / 205 = 100%
release:   10 / 205 ≈ 4,88%
```

Tỷ lệ này không đo CPU utilization và không bao gồm tài nguyên bên ngoài. Nó giúp phát hiện một sensor giữ worker hầu hết thời gian dù chỉ có vài probe.

Cũng cần tách:

```text
condition_not_ready_duration
observation_unavailable_duration
scheduler_resume_delay
remote_job_running_duration
```

Nếu nguồn đã ready nhưng component theo dõi chết, thời gian không tiến triển không còn là “nguồn chưa sẵn sàng”. Nếu trigger đã phát tín hiệu mà task chưa có worker, nguyên nhân là hàng đợi tiếp tục.

Số lượng điều kiện chờ có thể ước tính bằng quan hệ ổn định:

```text
số_điều_kiện_đang_chờ ≈ tốc_độ_vào × thời_gian_chờ_trung_bình
```

Ví dụ, một workload khác nhận 10 điều kiện/phút và chờ trung bình 20 phút có khoảng 200 điều kiện cùng tồn tại khi hệ thống ở trạng thái ổn định. Đây là ước tính số đối tượng chờ, không phải 200 worker cần chạy. Tăng thời gian chờ của nguồn sẽ làm số điều kiện tồn tại tăng ngay cả khi tốc độ vào không đổi.

Không nên đưa mọi partition hoặc job ID vào nhãn metric có cardinality không giới hạn. Có thể dùng metric tổng hợp theo workflow/nguồn/trạng thái, rồi giữ khóa điều kiện và bằng chứng chi tiết trong log/traces/registry để điều tra.

Một sự kiện quan sát tối thiểu có thể gồm:

```json
{
  "condition_key": "payments:2025-02-03:manifest-v1",
  "observation": "NOT_READY",
  "reason": "manifest_not_published",
  "probe_duration_ms": 120,
  "worker_strategy": "release_between_checks",
  "wait_deadline": "2025-02-04T06:50:00+07:00",
  "next_check_at": "2025-02-04T06:32:00+07:00"
}
```

Các giá trị chỉ minh họa định dạng. Lý do chờ nên có mã máy đọc được và diễn giải đủ để người vận hành biết cần kiểm tra nguồn, quyền truy cập hay hạ tầng điều phối.

## 19. Chuyển đổi sensor đang giữ worker

Một thay đổi cơ chế chờ cần giữ nguyên ý nghĩa dữ liệu và cách xử lý kết quả. Không đánh giá thành công chỉ bằng việc số worker running giảm.

Quy trình áp dụng cho người triển khai:

1. **Lập danh mục:** sensor chờ đối tượng nào, thời gian chờ và probe duration thực tế, pool nào, nguồn nào.
2. **Xác định tài nguyên:** worker, connection, transaction, quota hoặc remote job nào bị giữ.
3. **Kiểm tra predicate:** target partition và bằng chứng hoàn tất có tường minh không.
4. **Chọn cơ chế:** giữ worker cho trường hợp ngắn có căn cứ; trả worker hoặc dùng hỗ trợ deferral cho chờ dài.
5. **Giữ deadline:** xác nhận mốc thời gian không bị đặt lại khi reschedule, resume hoặc retry.
6. **Giới hạn nguồn:** bảo vệ API bằng concurrency và rate budget phù hợp.
7. **Thử phạm vi nhỏ:** quan sát cả producer, sensor, thành phần theo dõi và downstream.
8. **Mở rộng theo bằng chứng:** so sánh độ trễ đầu cuối, lỗi và tài nguyên với baseline.

Ma trận tình huống cần đối chiếu trước khi mở rộng:

| Tình huống | Kết quả mong đợi |
|---|---|
| Điều kiện đã đúng trước lần probe đầu | Kết thúc nhanh, trả bằng chứng đúng |
| Điều kiện chưa bao giờ đúng | Kết thúc theo deadline đã định nghĩa |
| Nguồn tạm thời không truy cập được | Lỗi được phân loại, retry hữu hạn |
| Sai quyền hoặc sai target | Báo lỗi rõ, không giả thành NOT_READY vô hạn |
| Worker bị dừng sau một probe | Khôi phục đúng condition và deadline |
| Thành phần theo dõi restart | Không mất nghĩa vụ hoặc tạo tác động trùng |
| Nhiều điều kiện cùng đúng | Downstream được bảo vệ bằng concurrency |
| Remote job hoàn tất sau timeout | Kết quả được đối soát theo chính sách |
| Nguồn sẵn sàng nhưng signal bị bỏ lỡ | Có lần đánh giá/đối soát phục hồi |

Đây là kế hoạch xác minh triển khai, không phải kết quả đo hiệu năng đã thực hiện trong bài.

Với workload lịch sử, cần chú ý số lượng run được nhận vào hệ thống. Dù mỗi sensor không giữ worker dài hạn, hàng nghìn run đang chờ vẫn có thể dùng metadata, giới hạn vòng đời run hoặc năng lực của component theo dõi. Có thể cần cấp phát backfill theo đợt.

Cũng cần kiểm tra topology: worker cũ nhìn thấy một thư mục cục bộ không có nghĩa component theo dõi trên máy khác cũng nhìn thấy nó. Chuyển nơi thực hiện probe có thể làm thay đổi mạng, quyền truy cập và đường dẫn filesystem.

## 20. Runbook cho các triệu chứng thường gặp

### CPU thấp nhưng không có tác vụ nào tiến triển

Kiểm tra worker slot có bị sensor giữ không, producer có xếp hàng sau chúng không và pool nào đang hết quyền. Vẽ chuỗi “ai chờ ai” trước khi tăng tài nguyên.

Nếu có vòng phụ thuộc tài nguyên, cần trả hoặc tách quyền giữ trong pha chờ. Timeout dài hơn có thể làm tình trạng kéo dài hơn.

### Sensor chuyển sang chờ chuyên dụng nhưng workload vẫn nghẽn

Kiểm tra pool có tính cả tác vụ đang chờ không; giới hạn vòng đời run còn chặn việc mới không; thành phần theo dõi có đủ năng lực không; và hàng đợi tiếp tục có đang dồn lại không.

Không chỉ nhìn tổng worker rảnh. Nút thắt có thể đã chuyển vị trí.

### API nguồn bị tăng lỗi sau khi đổi mode

So sánh probe rate, đỉnh đồng thời, retry và jitter trước/sau. Việc trả worker có thể cho phép nhiều sensor cùng hoạt động hơn, khiến nguồn bị hỏi nhiều hơn dù từng sensor không đổi interval.

Cần giới hạn ở tầng thực sự gọi nguồn. Thêm worker không sửa được quota API.

### Sensor chờ mãi sau thay đổi tài khoản/quyền

Kiểm tra exception có bị nuốt thành `False` không. Xác minh thông điệp và hợp đồng lỗi của API trước khi phân loại là lỗi quyền không phục hồi.

Giữ riêng số liệu “không truy cập được” và “đã kiểm tra, chưa có dữ liệu”.

### Sensor timeout nhưng Spark/query vẫn tiếp tục

Tra cứu external job ID và chính sách khi chờ quá hạn. Nếu phải hủy thì gửi yêu cầu hủy theo quyền sở hữu, theo dõi đến trạng thái phù hợp và ghi kết quả. Nếu được phép tiếp tục thì chuyển sang cơ chế đối soát để không bỏ quên job.

Không submit lại chỉ vì sensor không còn theo dõi.

### Producer hoàn tất nhưng sensor không nhìn thấy

Đối chiếu dataset, partition, version, connection, vùng mạng và filesystem mà nơi probe thực sự dùng. Kiểm tra freshness/cache của metadata và thời điểm lần probe gần nhất.

Không tự đánh dấu thành công chỉ từ lời báo “producer đã chạy”. Cần bằng chứng đúng target.

### Hàng nghìn sensor thức dậy sau restart

Bảo vệ nguồn và scheduler bằng giới hạn nhận lại, jitter và ưu tiên. Giữ nguyên deadline gốc để các điều kiện đã quá hạn được xử lý đúng; không cho tất cả bắt đầu lại một ngân sách chờ mới.

## 21. Bài tập thực hành

1. Có 80 sensor cần chờ dài, 24 worker dùng chung với producer. Nếu 24 sensor đầu giữ worker suốt thời gian chờ, vì sao CPU có thể thấp nhưng producer không chạy?
2. Với mô hình chu kỳ đầu-đến-đầu P = 60 giây, N = 80 và c = 2 giây, tính probe rate và số worker trung bình dành cho probe.
3. Pool cho phép 8 probe đồng thời. Có thể kết luận request rate tối đa là 8 request/giây không? Nêu điều còn cần biết.
4. Theo mô hình Python, hai chế độ bình thường xác nhận READY lúc nào và giữ bao nhiêu slot-giây? Chúng có cùng CPU usage không?
5. Vì sao nhánh ngân sách chờ 130 giây timeout ở 130 thay vì bắt đầu probe tiếp theo tại 141?
6. Với nguồn giả mất 999 giây cho mỗi probe, timeout probe 5 giây, nghỉ lỗi 15 giây và cho phép hai lỗi, tại sao thất bại ở giây 45?
7. Sensor chỉ bắt đầu probe lúc 06:40. Timeout tương đối của nó là 30 phút. Báo cáo phải công bố 07:00 và downstream cần ngân sách 10 phút. Sensor có thể chờ tới 07:10 không?
8. Một deferrable sensor không giữ worker nhưng vẫn giữ quyền của pool dùng chung với producer chưa chạy. Vấn đề tài nguyên đã được giải quyết chưa?
9. Cùng pool name được đề xuất cho probe metadata và quota Spark job đang chạy. Vì sao cần làm rõ ý nghĩa trước khi quyết định trả quyền trong pha chờ?
10. Một lần gọi kiểm tra nhận thông báo rõ rằng tài khoản không có quyền đọc target. Vì sao bắt exception rồi trả False làm việc vận hành khó hơn?
11. Mô tả điều gì xảy ra nếu một callback quan sát submit một job mới mỗi lần được khôi phục sau restart, không có khóa chống trùng.
12. Lập hồ sơ cho một sensor của bạn: predicate, target, strategy, tài nguyên giữ/trả, ba đồng hồ và quy trình khi timeout.

## 22. Tự đối chiếu

1. Slot bị chiếm dù tiến trình đang ngủ. Producer cần cùng worker để tạo dữ liệu, nên bị chặn bởi chính các sensor đang đợi nó. CPU thấp không phản ánh quyền lập lịch còn trống.
2. Probe rate xấp xỉ 80/60 = 1,33 probe/giây; nhu cầu trung bình xấp xỉ 80 × 2/60 = 2,67 worker. Đây là ước tính lý tưởng, chưa gồm overhead và burst.
3. Không. Cần thời gian request, hành vi tái sử dụng quyền và quota theo cửa sổ thời gian. Giới hạn đồng thời khác giới hạn tốc độ.
4. Cả hai xác nhận ở giây 205; blocking giữ 205 slot-giây, release giữ 10. Fixture chỉ đo thời gian giữ slot, không đo CPU usage nên không kết luận CPU bằng nhau hay bằng các giá trị đó.
5. Deadline gốc không reset. Probe thứ ba kết thúc ở 126; chỉ còn 4 giây nghỉ, sau đó hết ngân sách. Không được nghỉ đủ 15 giây để vượt deadline.
6. Probe diễn ra tại 0–5, 20–25 và 40–45. Probe thứ ba là lỗi thứ ba, vượt ngân sách hai lỗi. Tổng thời gian giữ worker của nhánh release là 15 giây.
7. Không. Mốc ready muộn nhất theo ngân sách là 06:50 nếu không có ngân sách khác. Phải kết hợp timeout tương đối với mốc tuyệt đối này; lúc 06:40 chỉ còn 10 phút cho việc chờ theo ngân sách sản phẩm.
8. Chưa. Pool vẫn có thể chặn producer dù worker rảnh. Cần xác định quyền pool bảo vệ gì và có vòng phụ thuộc hay không.
9. Probe metadata chỉ cần quyền trong thời gian gọi trạng thái; quota remote job có thể phải phản ánh job sống suốt nhiều phút. Trả quota job quá sớm có thể cho phép submit vượt mức đồng thời.
10. Nó biến lỗi truy cập thành chờ dữ liệu, gây báo sai nguyên nhân và tiếp tục tiêu thụ request cho đến timeout. Cần phân loại theo hợp đồng lỗi của API.
11. Có thể tạo nhiều remote job cho cùng ý định. Callback/observer có thể được tái thực hiện; việc submit cần định danh ổn định, tra cứu và giao thức chống trùng phù hợp.
12. Hồ sơ đạt yêu cầu khi người khác có thể chỉ ra sensor sẽ nhả tài nguyên ở đâu, timeout dựa vào mốc nào và ai chịu trách nhiệm cho dữ liệu/job còn thiếu sau khi sensor dừng.

Bài thực hành mở rộng có thể thay thời điểm nguồn ready, interval, độ dài probe hoặc error budget trong mô hình. Khi tự đối chiếu, hãy giữ rõ chu kỳ là đầu-đến-đầu hay khoảng nghỉ sau probe; không so hai con số khác quy ước.

## 23. Hồ sơ điều kiện chờ có thể review

Một hồ sơ minh họa cho sensor manifest:

```yaml
condition:
  key: "payments:2025-02-03:manifest-v1"
  dataset: payments
  partition: "2025-02-03"
  evidence: committed_complete_manifest_with_quality_pass
  output: immutable_snapshot_reference

waiting:
  strategy: release_worker_between_probes
  interval_seconds: 120
  per_probe_budget_seconds: 5
  first_probe_wait_budget_seconds: 1800
  persist_original_deadline: true
  technical_errors: bounded_retry_with_backoff
  not_ready: next_scheduled_probe

resources:
  worker_while_sleeping: released
  metadata_probe_concurrency: 8
  connection_between_probes: released
  transaction_between_probes: closed
  remote_job_created_by_sensor: false

business:
  output_deadline: "2025-02-04T07:00:00+07:00"
  downstream_budget_seconds: 600
  absolute_ready_deadline: "2025-02-04T06:50:00+07:00"

on_timeout:
  mark_ready: false
  preserve_reason_and_last_observation: true
  alert_owner: true
```

Đây là hồ sơ quyết định theo quy ước của bài, không phải một định dạng cấu hình Airflow. Giới hạn 8 probe phải được thực thi ở tầng thích hợp; bản thân dòng YAML không tạo pool hay rate limiter.

Mốc chờ hiệu lực được tính theo chính sách:

```text
effective_wait_deadline =
    min(first_probe_at + 1800 giây,
        absolute_ready_deadline)
```

Nếu probe đầu diễn ra lúc 06:20, cả hai mốc là 06:50. Nếu bị xếp hàng đến 06:40, mốc hiệu lực vẫn là 06:50. Fragment PythonSensor chỉ có timeout tương đối, nên muốn đạt hồ sơ này phải bổ sung kiểm soát mốc tuyệt đối trong triển khai; không suy rằng tham số `timeout=1800` tự biết deadline nghiệp vụ.

Một hồ sơ review đầy đủ cần trả lời được:

- Sensor đang quan sát bằng chứng nào và cho đúng partition nào?
- Trong lúc chưa ready, worker, pool, connection và transaction đang ở đâu?
- Cơ chế chờ mới có chuyển tải sang scheduler, API hay thành phần theo dõi không?
- Deadline có tồn tại qua retry, resume và restart không?
- READY trả về snapshot nào để downstream sử dụng?
- Khi bị hủy/timeout, công việc bên ngoài có còn sống và ai đối soát?
- Khi nhiều điều kiện cùng đúng, tài nguyên downstream được bảo vệ thế nào?

Một sensor được quản lý tốt vừa xác nhận đúng điều kiện, vừa nhường tài nguyên để hệ thống có thể tạo ra điều kiện đó.
