# Load test, số kết nối đồng thời và đánh giá điểm bão hòa

> **Trọng tâm bài học:** Đọc các kết quả tổng hợp đã có để đặt thông lượng thành công cạnh p95, lỗi và dấu hiệu chờ trước khi quyết định năng lực. **Nguyên tắc cốt lõi:** Chỉ so sánh số liệu cùng định nghĩa và ranh giới đo; chọn mốc đạt chất lượng với dự phòng nêu rõ, không biến dấu hiệu bão hòa thành kết luận nguyên nhân hay lời bảo đảm vận hành.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt kết nối mở, yêu cầu đang xử lý, người dùng và worker của ứng dụng.
- Tính thông lượng và tỷ lệ lỗi với mẫu số, đơn vị và cửa sổ đo rõ ràng.
- Đọc p95 mà không nhầm nó với trung bình, cực đại hay tỷ lệ thành công.
- Nhận ra vùng có dấu hiệu bão hòa trong dữ liệu nhưng không khẳng định quá mức về nguyên nhân.
- Viết một kết luận phòng vệ: mức nào đáp ứng tiêu chí, mức nào không và còn thiếu bằng chứng gì trước khi cam kết năng lực.

## Bối cảnh và phạm vi

Một ứng dụng Python có thể trả thêm nhiều kết quả mỗi giây nhưng phục vụ người dùng kém hơn nếu độ trễ đuôi và tỷ lệ lỗi cùng tăng. Bài học này tập trung vào **đọc báo cáo đã có**, phân biệt các loại đồng thời, tính thông lượng hữu ích và đưa ra quyết định năng lực có dự phòng.

Cần biết Python cơ bản, CSV và luồng xử lý yêu cầu của ứng dụng web. Dữ liệu bên dưới hoàn toàn tổng hợp, được cung cấp sẵn trong bài. Mã Python chỉ phân tích chuỗi CSV cố định trong bộ nhớ; không tạo lưu lượng, không mở kết nối, không truy cập dịch vụ. Bài không hướng dẫn vận hành thử tải hoặc tìm giới hạn trên hệ thống thật.

Trong phạm vi xây dựng và phát hành ứng dụng Python, kết quả phân tích có thể phục vụ rà soát một dịch vụ WSGI hoặc ASGI cùng cơ sở dữ liệu, API phụ thuộc và tác vụ nền. Nó bổ sung góc nhìn chất lượng phục vụ, không thay thế kiểm thử tính đúng hay kiểm thử đóng gói.

## 1. Đọc đúng thứ đang được đếm

### 1.1. Đồng thời không đồng nghĩa với số kết nối

| Đại lượng | Nghĩa trong một báo cáo | Điều không được suy ra trực tiếp |
|---|---|---|
| Kết nối mở | Kết nối còn tồn tại tại ranh giới quan sát | Tất cả đều đang có yêu cầu hoạt động |
| Yêu cầu đang diễn ra, hay in-flight | Yêu cầu đã bắt đầu nhưng chưa kết thúc tại cùng ranh giới | Mỗi yêu cầu chiếm một kết nối riêng |
| Người dùng đồng thời | Thực thể người dùng hoặc phiên đang hoạt động theo định nghĩa của báo cáo | Mỗi người dùng luôn gửi đúng một yêu cầu |
| Worker ứng dụng | Đơn vị thực thi theo mô hình máy chủ, có thể là tiến trình hoặc luồng | Bằng số kết nối, hoặc bằng số yêu cầu đang chờ |
| Kết nối cơ sở dữ liệu đang dùng | Kết nối đã được mượn từ pool tại tầng dữ liệu | Bằng số kết nối HTTP ở phía trước |

Một kết nối có thể được giữ lại để tái sử dụng. Riêng HTTP/2 còn cho phép nhiều luồng mở đồng thời trong một kết nối, nên đếm kết nối không thay thế được đếm yêu cầu. Đây là khác biệt về mô hình giao thức, không phải hệ số quy đổi cố định. [RFC 9113, mục 5](https://www.rfc-editor.org/rfc/rfc9113.html#section-5).

Với Python, đọc chữ “đồng thời” phải hỏi thêm: ở phía người dùng, proxy, máy chủ ứng dụng hay cơ sở dữ liệu? Một tác vụ ASGI đang chờ I/O không có nghĩa CPU đang thực thi Python cho tác vụ đó. Một yêu cầu HTTP đã kết thúc cũng không có nghĩa tác vụ nền liên quan đã hoàn tất. Nếu báo cáo đo thời gian nhận xác nhận đưa việc vào hàng đợi, không được gọi đó là thời gian hoàn thành nghiệp vụ nền.

### 1.2. Bốn hướng nhìn bổ sung nhau

Google SRE nêu bốn tín hiệu gồm độ trễ, lưu lượng, lỗi và mức bão hòa. Lỗi cần được hiểu theo kết quả mong muốn, không chỉ theo mã HTTP: một phản hồi thành công về giao thức vẫn có thể sai nội dung. Vì vậy, không dùng một con số thông lượng để kết luận toàn bộ chất lượng dịch vụ. [Google SRE: Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/).

Trong bài này, “bão hòa” được đọc như dấu hiệu nguồn lực hoặc hàng đợi không còn đáp ứng thêm công việc một cách hữu ích. Không có quy tắc “CPU chưa đạt 100% thì chưa bão hòa”: dữ liệu CPU không bao quát mọi tài nguyên và mọi thời gian chờ của ứng dụng.

## 2. Hợp đồng đo lường của bộ dữ liệu

Đây là năm bản ghi giả lập A–E về cùng một dịch vụ Python. Chúng là **các quan sát được cung cấp sẵn**, không phải các bước để thực hiện một phép thử. Không có địa chỉ dịch vụ hay tham số tạo tải nào đi kèm.

Giả định của bộ dữ liệu:

1. Mỗi bản ghi tóm tắt một cửa sổ 60 giây; các cửa sổ không chồng lấn. Trong kịch bản học tập, phiên bản ứng dụng, tài nguyên, hỗn hợp nghiệp vụ, kích thước dữ liệu và chính sách phân loại kết quả được coi là không đổi.
2. Ranh giới đo kết quả và độ trễ là phía quan sát người dùng giả lập. Không trộn thời gian xử lý riêng của máy chủ với thời gian đầu cuối này.
3. `finished` là số yêu cầu có kết quả cuối cùng được ghi nhận trong cửa sổ. Nó bao gồm thành công và thất bại, kể cả trường hợp kết thúc do hết hạn chờ theo quy ước của dữ liệu. Mỗi yêu cầu chỉ xuất hiện một lần.
4. `failed` là tập con của `finished`: phản hồi không đạt nghiệp vụ, lỗi được ghi nhận hoặc hết hạn chờ. Các nhóm lỗi đã được gộp không trùng. Không có lần thử lại trong dữ liệu; đây không phải số đơn hàng hay người dùng duy nhất.
5. Không có bộ đếm yêu cầu bắt đầu hoặc số yêu cầu còn dở ở hai biên cửa sổ. Do đó không thể tính tốc độ đầu vào, tỷ lệ hoàn thành trên số bắt đầu hoặc độ tăng tồn đọng từ bảng này.
6. `p50_ok_ms` và `p95_ok_ms` chỉ tính trên yêu cầu thành công; `p95_fail_ms` chỉ tính trên yêu cầu thất bại. Thời gian của lỗi hết hạn chờ là thời gian đến lúc phía quan sát ghi nhận kết quả, không phải thời gian xử lý cuối cùng của máy chủ. Các phân vị trong dữ liệu giả lập dùng quy tắc nearest-rank.
7. `conn_mean` là trung bình số kết nối mở, `inflight_mean` là trung bình số yêu cầu đang diễn ra tại cùng ranh giới phía quan sát. Chúng không phải giới hạn cấu hình.
8. `queue_peak` là số phần tử chờ lớn nhất được ghi nhận tại hàng đợi vào ứng dụng; `db_wait_p95_ms` là p95 thời gian chờ mượn kết nối cơ sở dữ liệu. `cpu_mean_pct` là trung bình phần trăm CPU theo ngân sách CPU đã cấp cho ứng dụng trong kịch bản, không phải trung bình của cả máy có nhiều dịch vụ.

### 2.1. Kết quả và độ trễ

| Quan sát | Giây | `finished` | `failed` | p50 thành công (ms) | p95 thành công (ms) | p95 thất bại (ms) |
|---|---:|---:|---:|---:|---:|---:|
| A | 60 | 6.000 | 12 | 45 | 90 | 500 |
| B | 60 | 10.800 | 54 | 70 | 160 | 700 |
| C | 60 | 14.400 | 72 | 100 | 260 | 900 |
| D | 60 | 15.000 | 300 | 180 | 650 | 1.500 |
| E | 60 | 14.700 | 882 | 260 | 1.200 | 1.800 |

### 2.2. Đồng thời và tài nguyên liên quan

| Quan sát | `conn_mean` | `inflight_mean` | `queue_peak` | `db_wait_p95_ms` | `cpu_mean_pct` |
|---|---:|---:|---:|---:|---:|
| A | 40 | 12 | 0 | 2 | 35 |
| B | 80 | 28 | 1 | 4 | 52 |
| C | 120 | 54 | 4 | 10 | 68 |
| D | 160 | 96 | 28 | 80 | 72 |
| E | 200 | 130 | 65 | 170 | 74 |

Dấu chấm trong các bảng văn bản là dấu phân nhóm hàng nghìn. Dấu chấm trong CSV và mã Python bên dưới là dấu thập phân theo cú pháp của chúng.

## 3. Thông lượng: nhiều kết quả chưa chắc nhiều giá trị

Đặt `T` là độ dài cửa sổ theo giây, `N` là `finished`, `F` là `failed`.

```text
Thông lượng kết quả = N / T                         [kết quả/giây]
Thông lượng thành công = (N - F) / T                [thành công/giây]
Tỷ lệ lỗi = F / N × 100                             [% kết quả đã kết thúc]
```

Ở đây, “thông lượng kết quả” là cách gọi riêng để nhấn mạnh nó có tính cả thất bại. Trong một báo cáo khác, throughput có thể chỉ tính thành công. Luôn ghi rõ định nghĩa trước khi so sánh. Nếu `N = 0`, tỷ lệ lỗi không xác định; không tự ghi 0%. Nếu `T <= 0`, bản ghi không đủ điều kiện tính tốc độ.

Với C:

```text
14.400 / 60 = 240,00 kết quả/giây
(14.400 - 72) / 60 = 238,80 thành công/giây
72 / 14.400 × 100 = 0,50%
```

Bảng tính cho toàn bộ các bản ghi:

| Quan sát | Thông lượng kết quả (/s) | Thông lượng thành công (/s) | Lỗi (%) |
|---|---:|---:|---:|
| A | 100,00 | 99,80 | 0,20 |
| B | 180,00 | 179,10 | 0,50 |
| C | 240,00 | 238,80 | 0,50 |
| D | 250,00 | 245,00 | 2,00 |
| E | 245,00 | 230,30 | 6,00 |

D có thông lượng thành công lớn hơn C nhưng không mặc nhiên tốt hơn. E còn trả kết quả nhanh hơn C nếu chỉ đếm tổng kết quả mỗi giây, nhưng tạo ra ít thành công hơn C: 230,30 so với 238,80. Một thất bại kết thúc nhanh có thể làm thông lượng kết quả trông đẹp mà không tăng giá trị phục vụ.

### Không trộn mẫu số khi gộp

Nếu cần tỷ lệ lỗi chung của các cửa sổ cùng định nghĩa, lấy tổng lỗi chia tổng kết quả. Không lấy trung bình đơn giản của các tỷ lệ nếu số kết quả khác nhau.

Ví dụ chỉ gộp A và D để minh họa phép tính:

```text
(12 + 300) / (6.000 + 15.000) × 100 ≈ 1,486%
```

Trung bình của 0,20% và 2,00% là 1,10%, không phải tỷ lệ chung. Tuy vậy, gộp A và D làm mất sự khác nhau giữa hai trạng thái. Khi quyết định năng lực, vẫn giữ kết quả theo từng bản ghi. Với các cửa sổ nối tiếp không chồng lấn, thông lượng chung dùng tổng kết quả chia tổng thời gian; với nhiều tiến trình cùng một cửa sổ thời gian, không cộng thời gian của từng tiến trình như thể chúng nối tiếp nhau.

## 4. p95 nói gì và không nói gì?

Phân vị giúp nhìn phần đuôi của phân bố mà số trung bình không mô tả được. Google SRE Workbook giải thích việc đọc p50, p95, p99 để quan sát những nhóm yêu cầu có thời gian phản hồi khác nhau. [Google SRE Workbook: Monitoring](https://sre.google/workbook/monitoring/).

Với quy tắc nearest-rank dùng trong bài, sắp `n` thời gian tăng dần và chọn phần tử có thứ tự `ceil(0,95 × n)`, đếm từ 1. Các công cụ có thể dùng phương pháp khác hoặc ước lượng từ histogram; vì vậy cần biết phương pháp của nguồn xuất dữ liệu.

Ví dụ độc lập gồm 20 thời gian thành công đã sắp tăng dần, đơn vị ms:

```text
40, 42, 44, 46, 48, 50, 52, 54, 56, 58,
60, 62, 64, 66, 68, 70, 72, 74, 260, 900
```

- Vị trí p95 là `ceil(0,95 × 20) = 19`, nên p95 bằng 260 ms.
- p50 theo cùng quy tắc là phần tử thứ 10, bằng 58 ms.
- Trung bình là `2.186 / 20 = 109,3 ms`; lớn nhất là 900 ms.
- Có ít nhất 95% mẫu không vượt 260 ms. Không phải “mọi yêu cầu mất 260 ms” hoặc “yêu cầu chậm nhất mất 260 ms”. Khi có giá trị trùng nhau, tỷ lệ không vượt p95 có thể lớn hơn 95%.

Nhóm mẫu nhỏ này chỉ dạy phép tính. Nó không đủ để đưa ra cam kết ổn định về đuôi độ trễ của dịch vụ.

### 4.1. p95 thành công không che được lỗi

Ở C, p95 thành công 260 ms và tỷ lệ lỗi 0,50% trả lời hai câu hỏi khác nhau. Các thất bại không nằm trong phân bố thành công, nên phải đọc thêm cột lỗi và độ trễ thất bại. Không được biến “p95 thành công đạt” thành “95% mọi yêu cầu đều thành công trong ngưỡng”.

Nếu dùng ngưỡng 300 ms, hai chỉ số này chỉ cho một cận dưới gần đúng: ít nhất 95% của 99,5% kết quả là thành công trong ngưỡng, tương ứng khoảng 94,525% tổng kết quả. Muốn biết tỷ lệ chính xác, cần đếm trực tiếp kết quả vừa thành công vừa có độ trễ không quá 300 ms. Bảng tổng hợp hiện tại không cung cấp bộ đếm đó.

Tương tự, p95 của các thất bại ở C là 900 ms không có nghĩa mọi lỗi đều hết hạn chờ hoặc máy chủ luôn bận thêm 900 ms. Cột này gộp nhiều loại kết quả không thành công theo định nghĩa của dữ liệu.

### 4.2. Không lấy trung bình các p95

Không thể tính p95 toàn dịch vụ bằng trung bình p95 của từng worker hoặc từng cửa sổ. Cần dữ liệu quan sát gốc hoặc phân bố có thể tổng hợp phù hợp trước khi tính lại. Tài liệu Prometheus phân biệt phân vị tính sẵn với histogram và chỉ ra giới hạn tổng hợp của phân vị tính sẵn. [Prometheus: Histograms and summaries](https://prometheus.io/docs/practices/histograms/).

Do đó, với bảng hiện có, câu trả lời đúng cho “p95 chung của A–E là bao nhiêu?” là **chưa tính được từ các cột này**, không phải trung bình năm con số p95. Có `finished` cũng không đủ để phục hồi toàn bộ phân bố.

## 5. Đọc vùng bão hòa mà không suy diễn nguyên nhân

Hãy đặt thông lượng thành công cạnh p95, lỗi và dấu hiệu chờ, thay vì xếp hạng theo một cột duy nhất.

### 5.1. Từ C sang D: lợi ích nhỏ, chất lượng giảm mạnh

So sánh hai quan sát đã có:

- Số kết nối mở trung bình: 120 lên 160, tăng khoảng 33,3%.
- Thông lượng kết quả: 240 lên 250, chỉ tăng khoảng 4,17%.
- Thông lượng thành công: 238,80 lên 245,00, tăng khoảng 2,60%.
- p95 thành công: 260 lên 650 ms, bằng 2,5 lần, tức tăng 150%.
- Tỷ lệ lỗi: 0,50% lên 2,00%, tăng 1,50 điểm phần trăm, không phải tăng 1,50% tương đối.

Đây là sự đánh đổi bất lợi nếu ứng dụng cần giữ độ trễ thấp và lỗi ít. Sang E, thông lượng thành công giảm còn 230,30/s, đồng thời p95 thành công và lỗi tiếp tục xấu hơn.

**Suy luận từ dữ liệu giả lập:** vùng C–D có dấu hiệu chuyển từ tăng năng lực phục vụ hữu ích sang chờ đợi hoặc tranh chấp tài nguyên nhiều hơn. Không có đủ điểm dữ liệu để xác định một số kết nối chính xác là “điểm bão hòa”. Cũng không có căn cứ để nội suy tuyến tính rằng một mức nằm giữa C và D sẽ đạt tiêu chí.

### 5.2. Hàng đợi và cơ sở dữ liệu là dấu hiệu, chưa là kết luận

Từ C đến E, đỉnh hàng đợi tăng từ 4 lên 65 và p95 chờ mượn kết nối cơ sở dữ liệu tăng từ 10 lên 170 ms, còn CPU trung bình chỉ từ 68% lên 74%. Chúng khiến giả thuyết có thời gian chờ tại tầng dữ liệu đáng được xem xét. Chúng **không chứng minh** pool quá nhỏ hoặc CPU hoàn toàn không liên quan.

Các khả năng chưa phân biệt được gồm: giao dịch giữ kết nối lâu, tranh chấp khóa, truy vấn chậm, giới hạn ở một phụ thuộc khác hoặc phân bố công việc giữa các tiến trình không đều. Tăng kích thước pool theo phản xạ có thể chuyển áp lực xuống cơ sở dữ liệu mà không sửa nguyên nhân.

Bảng chỉ có **đỉnh** hàng đợi, không có chuỗi thời gian. Đỉnh cao hơn ở bản ghi khác không chứng minh hàng đợi tăng liên tục trong một cửa sổ hay không thể thoát hết. Tương tự, CPU trung bình không cho biết đỉnh CPU hoặc sự mất cân bằng giữa các tiến trình. Báo cáo cần ghi chính xác giới hạn của từng phép đo.

### 5.3. Không quy đổi kết nối thành năng lực bằng một hệ số

C có trung bình 120 kết nối mở và 54 yêu cầu đang diễn ra. Hai con số này đã khác nhau ngay trong dữ liệu. Không dùng công thức “mỗi kết nối tương đương hai yêu cầu/giây” để suy ra năng lực ở số kết nối khác.

Cũng không lấy `inflight_mean / p95` để tính thông lượng. Một số trung bình và một phân vị không tạo thành phép cân bằng hợp lệ. Ngay cả khi dùng mô hình hàng đợi, ranh giới đo, tính ổn định và loại trung bình phải tương thích; bảng p95 này không đáp ứng vai trò của thời gian trung bình.

## 6. Quyết định năng lực có dự phòng

### 6.1. Đặt tiêu chí riêng cho bài toán

Giả sử nhóm ứng dụng dùng ba điều kiện học tập sau để sàng lọc từng bản ghi:

- p95 của yêu cầu thành công không quá 300 ms.
- Tỷ lệ lỗi trên kết quả đã kết thúc không quá 1,00%.
- Chỉ so sánh thông lượng thành công giữa các bản ghi cùng vượt qua hai điều kiện trên.

Đây là ngưỡng giả định của bài, không phải tiêu chuẩn chung cho ứng dụng Python. Nó cũng chưa phải một SLO đầy đủ cho dịch vụ thật: một SLO cần xác định chỉ báo, mục tiêu và khoảng thời gian đánh giá. [Google Cloud: Service level objectives](https://docs.cloud.google.com/monitoring/api/ref_v3/rest/v3/services.serviceLevelObjectives).

| Quan sát | p95 thành công đạt? | Lỗi đạt? | Kết luận sàng lọc |
|---|---|---|---|
| A | Có | Có | Đạt trong cửa sổ đã cho |
| B | Có | Có | Đạt trong cửa sổ đã cho |
| C | Có | Có | Đạt, thông lượng thành công cao nhất trong nhóm đạt |
| D | Không | Không | Không chọn làm mốc chất lượng |
| E | Không | Không | Không chọn làm mốc chất lượng |

Mốc tham chiếu hợp lý nhất **trong năm bản ghi** là C, không phải D. C không phải năng lực tối đa đã được chứng nhận, không phải cấu hình nên triển khai và không bảo đảm kết quả tương tự trong mọi hoàn cảnh.

### 6.2. Minh họa dự phòng bằng phép tính, không bằng một cấu hình

Giả sử chính sách lập kế hoạch của nhóm giữ lại 30% so với thông lượng thành công tham chiếu để tránh hứa phục vụ sát mốc quan sát:

```text
Mốc C:                         238,80 thành công/giây
Phần dành cho dự phòng:         238,80 × 0,30 = 71,64
Ngân sách lập kế hoạch còn lại: 238,80 × 0,70 = 167,16 thành công/giây
```

30% ở đây là quyết định giả định để học cách biểu đạt dự phòng; không phải con số an toàn mặc định. Đó cũng không phải kết quả tính từ xác suất hay khoảng tin cậy. Năm bản ghi không cho biết cần dự phòng bao nhiêu cho hỏng hóc, biến động phụ thuộc hoặc công việc nền.

167,16 thành công/giây là **ngân sách lập kế hoạch trên cùng thước đo đầu ra**, không phải mức yêu cầu đầu vào được phép nhận, không phải giới hạn kết nối và không phải thông số máy chủ. Không nhân 120 kết nối với 0,70 rồi tuyên bố số kết nối thu được là an toàn. Chất lượng không nhất thiết biến thiên tuyến tính theo kết nối.

Nếu dự báo nhu cầu là 180 nghiệp vụ thành công/giây theo đúng cùng định nghĩa, nó vượt ngân sách minh họa này 12,84 thành công/giây. Kết luận phòng vệ là chưa đủ cơ sở chấp thuận cam kết đó theo chính sách đã chọn. Việc C từng ghi nhận 238,80 thành công/giây không xóa đi phần dự phòng của kế hoạch.

### 6.3. Hạn chế cần ghi trong quyết định phát hành

Trước khi dùng kết luận cho một bản phát hành, cần rà soát các bằng chứng đã được phép thu thập và tài liệu vận hành hiện có về:

- Tính tương đồng giữa bản dựng được đánh giá và bản phát hành, gồm phiên bản phụ thuộc và chế độ thực thi WSGI/ASGI.
- Hỗn hợp nghiệp vụ, độ lớn dữ liệu, trạng thái cache và việc cơ sở dữ liệu có cùng đặc tính với giả định không.
- Thời gian chờ ở các tầng, dấu vết truy vấn và độ phân bố công việc giữa tiến trình trong dữ liệu sẵn có.
- Công việc nền có chia sẻ tài nguyên hay không; thời gian hoàn thành nghiệp vụ có được đo riêng không.
- Số lần quan sát độc lập, độ dài cửa sổ và biến động giữa các lần; một cửa sổ ngắn không chứng minh độ bền dài hạn.
- Thiếu sót trong số đếm, đặc biệt các yêu cầu chưa kết thúc, kết quả bị mất, cách phân loại lỗi và giới hạn thời gian quan sát.

Đây là danh sách giới hạn bằng chứng cần xử lý trong quy trình phê duyệt, không phải chỉ dẫn thực hiện thêm tải. Nếu các điểm đó chưa rõ, giữ quyết định ở trạng thái có điều kiện thay vì biến một báo cáo giả lập thành lời bảo đảm vận hành.

### 6.4. Luồng rà soát báo cáo ngoại tuyến

```mermaid
flowchart TD
    A["Năm bản ghi CSV tổng hợp đã có"] --> B["Kiểm tra định nghĩa, số đếm và cửa sổ"]
    B --> C{"Dữ liệu hợp lệ?"}
    C -->|Không| D["Dừng kết luận và ghi lỗi dữ liệu"]
    C -->|Có| E["Tính thành công mỗi giây và tỷ lệ lỗi"]
    E --> F["Đọc p95 thành công cùng lỗi và dấu hiệu chờ"]
    F --> G{"Có bản ghi đạt cả hai ngưỡng?"}
    G -->|Không| H["Báo chưa có mốc tham chiếu đạt"]
    G -->|Có| I["Chọn thông lượng thành công cao nhất trong nhóm đạt"]
    I --> J["Tính dự phòng theo chính sách giả định"]
    J --> K["Ghi ngân sách và giới hạn bằng chứng"]
```

Sơ đồ chỉ mô tả đường đi của dữ liệu tĩnh và quyết định báo cáo. Nhánh không đạt không dẫn tới tăng tải, sửa cấu hình hoặc tự cấp thêm tài nguyên.

## 7. Ví dụ hoàn chỉnh: phân tích CSV cố định ngoại tuyến

### 7.1. Kịch bản và sản phẩm đầu ra

Nhóm duyệt phát hành một dịch vụ Python nhận đúng năm bản ghi tổng hợp A–E ở mục 2 và cần một bản tóm tắt có thể kiểm tra bằng tay. Đầu vào là CSV cố định bên dưới, hai ngưỡng chất lượng 300 ms và 1,00%, cùng giả định dự phòng 30%. Sản phẩm là bảng in sáu dòng: năm dòng kết quả, rồi mốc tham chiếu và ngân sách lập kế hoạch. Nhóm dùng sản phẩm để đối chiếu nhu cầu giả định 180 thành công/giây với ngân sách, không dùng để thiết lập giới hạn đầu vào.

Đoạn mã dưới dùng thư viện chuẩn để đọc đúng dữ liệu của bài. `csv.DictReader` ánh xạ hàng CSV thành từ điển theo tên cột; các giá trị số được chuyển đổi tường minh. Đây là cách đọc dữ liệu bảng, không phải công cụ tạo yêu cầu. [Python 3.12: csv](https://docs.python.org/3.12/library/csv.html).

```python
import csv
from decimal import Decimal
from io import StringIO

CSV_TEXT = """id,seconds,finished,failed,p50_ok_ms,p95_ok_ms,p95_fail_ms,conn_mean,inflight_mean,queue_peak,db_wait_p95_ms,cpu_mean_pct
A,60,6000,12,45,90,500,40,12,0,2,35
B,60,10800,54,70,160,700,80,28,1,4,52
C,60,14400,72,100,260,900,120,54,4,10,68
D,60,15000,300,180,650,1500,160,96,28,80,72
E,60,14700,882,260,1200,1800,200,130,65,170,74
"""

LATENCY_LIMIT_MS = Decimal("300")
ERROR_LIMIT_PCT = Decimal("1.00")
RESERVE_FRACTION = Decimal("0.30")
expected_ids = ("A", "B", "C", "D", "E")
records = list(csv.DictReader(StringIO(CSV_TEXT)))

if tuple(row["id"] for row in records) != expected_ids:
    raise ValueError("Bộ dữ liệu bài học không đúng năm bản ghi cố định")

results = []
for row in records:
    seconds = Decimal(row["seconds"])
    finished = int(row["finished"])
    failed = int(row["failed"])
    p50_ok = Decimal(row["p50_ok_ms"])
    p95_ok = Decimal(row["p95_ok_ms"])
    p95_fail = Decimal(row["p95_fail_ms"])
    conn_mean = Decimal(row["conn_mean"])
    inflight_mean = Decimal(row["inflight_mean"])
    queue_peak = int(row["queue_peak"])
    db_wait_p95 = Decimal(row["db_wait_p95_ms"])
    cpu_mean = Decimal(row["cpu_mean_pct"])

    if seconds <= 0 or finished <= 0 or not 0 <= failed <= finished:
        raise ValueError(f"Số đếm không hợp lệ ở {row['id']}")
    if not 0 <= p50_ok <= p95_ok or p95_fail < 0:
        raise ValueError(f"Độ trễ không hợp lệ ở {row['id']}")
    if min(conn_mean, inflight_mean, queue_peak, db_wait_p95) < 0:
        raise ValueError(f"Chỉ báo âm ở {row['id']}")
    if not 0 <= cpu_mean <= 100:
        raise ValueError(f"CPU ngoài quy ước bài học ở {row['id']}")

    outcome_rate = Decimal(finished) / seconds
    success_rate = Decimal(finished - failed) / seconds
    error_pct = Decimal(failed) / Decimal(finished) * 100
    passed = p95_ok <= LATENCY_LIMIT_MS and error_pct <= ERROR_LIMIT_PCT
    results.append({"id": row["id"], "success_rate": success_rate,
                    "passed": passed})
    label = "PASS" if passed else "FAIL"
    print(f"{row['id']}: outcome/s={outcome_rate:.2f} "
          f"success/s={success_rate:.2f} error={error_pct:.2f}% "
          f"p95_ok_ms={p95_ok:.0f} {label}")

eligible = [item for item in results if item["passed"]]
if not eligible:
    print("Không có mốc tham chiếu đạt tiêu chí")
else:
    best = max(eligible, key=lambda item: item["success_rate"])
    planning_budget = best["success_rate"] * (1 - RESERVE_FRACTION)
    print(f"reference={best['id']} planning_success/s={planning_budget:.2f}")
```

Kết quả kỳ vọng theo các phép tính ở trên:

```text
A: outcome/s=100.00 success/s=99.80 error=0.20% p95_ok_ms=90 PASS
B: outcome/s=180.00 success/s=179.10 error=0.50% p95_ok_ms=160 PASS
C: outcome/s=240.00 success/s=238.80 error=0.50% p95_ok_ms=260 PASS
D: outcome/s=250.00 success/s=245.00 error=2.00% p95_ok_ms=650 FAIL
E: outcome/s=245.00 success/s=230.30 error=6.00% p95_ok_ms=1200 FAIL
reference=C planning_success/s=167.16
```

Mã không tính lại p95 từ các hàng tổng hợp: các cột p95 là số liệu đầu vào có sẵn. `Decimal` giữ phép so sánh ngưỡng theo số thập phân; việc hiển thị hai chữ số sau dấu chấm không tham gia quyết định đạt hay không đạt. Kiểm tra cấu trúc chỉ giúp phát hiện một số dữ liệu vô lý, không chứng minh số liệu gốc đã đo đúng. Mã này chủ ý chỉ dành cho bộ dữ liệu cố định, không phải một bộ nhập báo cáo tổng quát.

### 7.2. Vì sao thiết kế như vậy?

- **Giới hạn đầu vào rõ ràng:** `StringIO` cùng `expected_ids` giữ bài toán ở đúng năm bản ghi đã cung cấp. Không có cơ chế nhận địa chỉ hay thực hiện yêu cầu tới dịch vụ; kết luận không bị hiểu nhầm thành kết quả đo mới.
- **So sánh trước, làm tròn sau:** `Decimal` giữ giá trị dùng để xét ngưỡng; định dạng `.2f` chỉ phục vụ đọc báo cáo. Nhờ vậy nhãn đạt không phụ thuộc cách hiển thị số.
- **Chất lượng là điều kiện lọc:** Danh sách `eligible` được lập trước khi lấy `max`. Điều này giữ D ngoài lựa chọn dù 245,00 thành công/giây lớn hơn C, vì D vi phạm cả p95 lẫn lỗi.
- **Dự phòng giữ nguyên đơn vị:** Ngân sách 167,16 vẫn là thành công/giây. Với nhu cầu giả định 180 cùng đơn vị, chênh lệch 12,84 cho thấy chưa nên chấp thuận cam kết theo chính sách này; không suy ra số kết nối hoặc cấu hình WSGI/ASGI.

### 7.3. Nhánh ngoại lệ và giới hạn sản phẩm

Nếu một bản ghi tĩnh có `seconds <= 0`, `finished <= 0` hoặc `failed > finished`, mã dừng bằng `ValueError` trước khi in chỉ số của bản ghi đó. Đây là cách từ chối phép chia vô nghĩa hoặc tỷ lệ lỗi sai, không phải gán tỷ lệ lỗi bằng 0. Nếu lỗi xuất hiện sau các bản ghi hợp lệ, những dòng đã in chỉ là kết quả từng phần; không được coi chúng là một báo cáo hoàn tất có dòng `reference`.

Nhánh `if not eligible` xử lý trường hợp không có mốc đạt hai tiêu chí: thông báo rõ chưa có tham chiếu, không tự chọn bản ghi “ít xấu nhất” và không phát sinh ngân sách từ dữ liệu không đạt. Với đúng CSV và ngưỡng đang dùng trong bài, nhánh bình thường chọn C. Dù chạy hết nhánh bình thường, sản phẩm vẫn không xác định được p95 tổng thể, tốc độ đầu vào hay năng lực dài hạn vì dữ liệu nguồn thiếu các bằng chứng đó.

## Lỗi thường gặp và cách sửa

| Biểu hiện / kết luận sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| “200 kết nối nghĩa là 200 người dùng” | Đồng nhất kết nối với phiên; dự báo sai số người được phục vụ. | Đọc định nghĩa kết nối và người dùng riêng; không có phép đồng nhất mặc định. |
| “D nhanh nhất vì được 250/s” | Chỉ đếm kết quả cuối cùng, kể cả lỗi; có thể chọn mốc chất lượng kém. | 250/s có cả lỗi; D còn vi phạm hai tiêu chí chất lượng. Lọc p95 và lỗi trước rồi mới so sánh thành công/giây. |
| “E đạt vì p50 chỉ 260 ms, thấp hơn 300 ms” | Dùng trung vị thay độ trễ đuôi; bỏ sót nhóm yêu cầu chậm. | Ngưỡng bài áp dụng cho p95 thành công; p95 của E là 1.200 ms nên không đạt. |
| “C đáp ứng 95% toàn bộ yêu cầu trong 300 ms” | Nhầm tập mẫu thành công với mọi kết quả; báo cáo quá mức chất lượng đầu cuối. | p95 ở đây chỉ của thành công; cần bộ đếm kết quả tốt kết hợp để xác nhận tỷ lệ toàn bộ. |
| “Lỗi tăng từ 0,5% lên 2%, tức tăng 1,5%” | Nhầm chênh lệch tuyệt đối với thay đổi tương đối; mức suy giảm bị diễn đạt sai. | Ghi tăng 1,5 điểm phần trăm, hoặc tăng tương đối 300%; nêu rõ loại so sánh. |
| “CPU 74% nên vẫn còn chắc chắn 26% năng lực” | Coi CPU trung bình là thước đo mọi tài nguyên; che mất thời gian chờ và tranh chấp. | Phần trăm CPU không phải phần trăm năng lực nghiệp vụ còn lại; đọc thêm p95, lỗi, hàng đợi và chờ DB sẵn có. |
| “Chờ pool tăng thì cứ mở rộng pool” | Biến tương quan thành nguyên nhân; thay đổi một tầng có thể làm tầng sau chịu thêm áp lực. | Tách dấu hiệu khỏi nguyên nhân; ghi giả thuyết và các bằng chứng còn thiếu thay vì đề xuất cấu hình từ bảng này. |
| “Lấy p95 trung bình để báo cáo toàn dịch vụ” | Phân vị từng nhóm không giữ đủ phân bố; tạo ra p95 tổng thể không có căn cứ. | Không phục hồi phân vị tổng thể bằng trung bình phân vị; ghi chưa tính được nếu không có phân bố tổng hợp phù hợp. |
| “Có dự phòng 30% nên đã an toàn” | Biến giả định lập kế hoạch thành bảo đảm; dễ cam kết vượt bằng chứng một cửa sổ. | Đây là giả định lập kế hoạch, chưa là bảo đảm hay bằng chứng thống kê; ghi rõ đơn vị ngân sách và điều kiện còn thiếu. |

## Bài thực hành

Chỉ dùng các bảng đã cung cấp, không cần tạo thêm bản ghi hay truy cập hệ thống.

1. D có cửa sổ 60 giây, 15.000 kết quả đã kết thúc, 300 lỗi và p95 thành công 650 ms. Tính số thành công, thông lượng thành công và tỷ lệ lỗi của D. Viết một câu giải thích vì sao không chọn D theo ngưỡng p95 300 ms và lỗi 1,00%.
2. Từ D sang E, thông lượng kết quả và thông lượng thành công thay đổi bao nhiêu phần trăm tương đối? Nêu một điều bảng chưa đủ để kết luận về nguyên nhân.
3. Giữ ngưỡng p95 thành công 300 ms nhưng giảm ngưỡng lỗi xuống 0,40%. Bản ghi nào còn đạt? Nếu vẫn giữ dự phòng 30%, ngân sách thành công/giây tương ứng là bao nhiêu?
4. Có thể suy ra p95 của tất cả kết quả, tốc độ đầu vào hoặc số người dùng tối đa từ bảng không? Nêu dữ kiện còn thiếu cho từng câu hỏi.
5. Viết một kết luận ba câu cho người duyệt phát hành: một câu về bằng chứng, một câu về giới hạn và một câu về quyết định có điều kiện.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. D có `15.000 - 300 = 14.700` thành công; `14.700 / 60 = 245,00/s`; lỗi `300 / 15.000 = 2,00%`. Không chọn vì p95 thành công 650 ms vượt 300 ms và lỗi 2,00% vượt 1,00%.
2. Thông lượng kết quả giảm từ 250 xuống 245/s, tức giảm 2%. Thông lượng thành công giảm từ 245 xuống 230,30/s, tức giảm 6%. Chưa thể khẳng định nguyên nhân là thiếu kết nối cơ sở dữ liệu: chỉ số chờ không phân biệt được truy vấn lâu, khóa hoặc các nguyên nhân giữ kết nối khác.
3. Chỉ A đạt vì lỗi 0,20%; B và C đều có lỗi 0,50%. Ngân sách theo cùng giả định là `99,80 × 0,70 = 69,86` thành công/giây. Đây là tính lại trên dữ liệu có sẵn, không phải yêu cầu thay đổi cách vận hành.
4. Không. p95 của tất cả kết quả cần phân bố chung hoặc dữ liệu thời gian gốc cùng quy tắc xử lý lỗi; tốc độ đầu vào cần số bắt đầu theo cửa sổ; số người dùng cần mô hình phiên và quan hệ giữa người dùng với yêu cầu. Đếm kết nối mở không cung cấp những dữ kiện đó.
5. Ví dụ: “Trong năm quan sát tổng hợp, C có thông lượng thành công cao nhất trong nhóm đạt hai tiêu chí, ở mức 238,80/s với p95 thành công 260 ms và lỗi 0,50%. Dữ liệu không chứng minh năng lực dài hạn, một điểm bão hòa chính xác hoặc tương đương hoàn toàn với bản phát hành. Với dự phòng giả định 30%, chỉ dùng 167,16 thành công/giây làm ngân sách tham khảo và chưa chấp thuận cam kết cao hơn khi các giới hạn bằng chứng chưa được giải quyết.”

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một kết nối HTTP/2 không đồng nghĩa một yêu cầu đang diễn ra, và số worker không thể thay thế số người dùng?
2. Với 20 thời gian thành công đã sắp ở mục 4, vì sao p95 nearest-rank là 260 ms chứ không phải 900 ms?
3. Vì sao phải trình bày tỷ lệ lỗi bên cạnh p95 thành công, dù p95 đã thấp hơn ngưỡng chất lượng?
4. Đỉnh hàng đợi và CPU trung bình có cho biết hàng đợi tăng liên tục hoặc mọi tiến trình đều rảnh không? Vì sao?
5. Nếu bản ghi tĩnh ghi `finished = 0` thì có nên báo tỷ lệ lỗi 0% không? Phép tính nào thiếu mẫu số hợp lệ?
6. Vì sao ngân sách sau dự phòng không phải giới hạn yêu cầu đầu vào hoặc giới hạn kết nối?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. HTTP/2 hỗ trợ nhiều luồng đồng thời trên một kết nối nên không có quan hệ một-một với yêu cầu. Worker là đơn vị thực thi ở máy chủ, còn người dùng là thực thể hoạt động theo định nghĩa phiên; chúng đo các đối tượng khác nhau.
2. Nearest-rank chọn vị trí `ceil(0,95 × 20) = 19`; phần tử thứ 19 là 260 ms, còn 900 ms là cực đại ở vị trí 20. Vì vậy p95 mô tả một ranh giới phân bố chứ không phải yêu cầu chậm nhất.
3. Các lỗi không nằm trong mẫu dùng tính p95 thành công. Một p95 tốt có thể đi cùng nhiều lỗi nên phải xét đồng thời hai điều kiện, không coi một chỉ số là chất lượng của mọi kết quả.
4. Không. Một đỉnh không mô tả diễn biến theo thời gian, còn một trung bình không cho thấy đỉnh CPU hay mất cân bằng giữa tiến trình; hai số này chưa đủ để khẳng định trạng thái liên tục hoặc tìm nguyên nhân.
5. Không; `failed / finished` không xác định khi mẫu số bằng 0. Không có kết quả đã kết thúc không chứng minh không có lỗi hay mọi công việc thành công; mã mẫu từ chối bản ghi đó thay vì tạo tỷ lệ 0%.
6. Ngân sách dùng thành công/giây đã trừ phần dự phòng giả định từ mốc đầu ra. Dữ liệu không có tốc độ bắt đầu hay quan hệ cố định giữa kết nối và thành công, nên không thể đổi sang hai loại giới hạn đó.

</details>

## Checklist nghiệm thu

- [ ] Báo cáo ghi rõ đây là phân tích năm bản ghi tổng hợp đã có, không phải số đo mới hoặc cam kết cho dịch vụ thật.
- [ ] Mỗi chỉ số nêu được ranh giới quan sát, đơn vị, cửa sổ 60 giây và tập mẫu được đếm.
- [ ] `failed` được kiểm tra là tập con của `finished`; bản ghi có thời gian không dương hoặc mẫu số lỗi bằng 0 không được dùng để kết luận đạt.
- [ ] Thông lượng kết quả và thông lượng thành công được tách biệt; số tính của C khớp 240,00 và 238,80 mỗi giây.
- [ ] p95 thành công được đọc riêng với tỷ lệ lỗi; báo cáo không lấy trung bình các p95 để tạo phân vị tổng thể.
- [ ] Kết nối mở, yêu cầu đang diễn ra, người dùng và worker không bị dùng thay cho nhau.
- [ ] A, B, C được lọc đúng theo cả hai ngưỡng trước khi chọn C; D và E không trở thành mốc vì thông lượng kết quả cao.
- [ ] Nhận định vùng C–D được ghi là suy luận từ dữ liệu, không gắn một số kết nối chính xác hoặc một nguyên nhân duy nhất.
- [ ] Ngân sách 167,16 thành công/giây được ghi kèm giả định dự phòng 30%, không chuyển thành giới hạn đầu vào hay cấu hình máy chủ.
- [ ] Báo cáo nêu thiếu bằng chứng về biến động, tính tương đồng bản phát hành và nghiệp vụ nền trước khi chấp thuận cam kết năng lực.
- [ ] Khi đầu vào tĩnh lỗi hoặc không có bản ghi đạt, kết quả được báo chưa hoàn tất hoặc chưa có mốc, không chọn thay một bản ghi không đạt.

## Kết luận

Đọc một báo cáo hiệu năng tốt là giữ đúng ranh giới đo: kết nối khác yêu cầu, tổng kết quả khác thành công và p95 thành công khác chất lượng của mọi kết quả. Với dữ liệu này, lợi ích thông lượng từ C sang D không bù được độ trễ và lỗi; E còn giảm thông lượng thành công. Quyết định hữu ích nhất không phải tìm một con số cực đại, mà là chọn mốc đáp ứng chất lượng, ghi rõ dự phòng và không biến điều chưa biết thành lời cam kết năng lực.

## Tài liệu tham khảo

- [Google SRE: Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/)
  Tra cứu bốn tín hiệu độ trễ, lưu lượng, lỗi và bão hòa để không đánh giá chất lượng bằng riêng thông lượng.
- [Google SRE Workbook: Monitoring](https://sre.google/workbook/monitoring/)
  Tra cứu cách đọc phân bố độ trễ và phân vị trong báo cáo giám sát dịch vụ.
- [Prometheus: Histograms and summaries](https://prometheus.io/docs/practices/histograms/)
  Tra cứu sự khác nhau giữa histogram và phân vị tính sẵn, đặc biệt giới hạn tổng hợp các phân vị.
- [RFC 9113, mục 5: Streams and Multiplexing](https://www.rfc-editor.org/rfc/rfc9113.html#section-5)
  Tra cứu mô hình luồng HTTP/2 để phân biệt kết nối mở với số yêu cầu đồng thời.
- [Python 3.12: csv](https://docs.python.org/3.12/library/csv.html)
  Tra cứu `DictReader` khi đọc các hàng CSV tĩnh thành từ điển trong ví dụ ngoại tuyến.
- [Google Cloud: Service level objectives](https://docs.cloud.google.com/monitoring/api/ref_v3/rest/v3/services.serviceLevelObjectives)
  Tra cứu cấu trúc chỉ báo, mục tiêu và cửa sổ đánh giá để phân biệt bộ lọc hai ngưỡng của bài với một SLO được định nghĩa đầy đủ.
