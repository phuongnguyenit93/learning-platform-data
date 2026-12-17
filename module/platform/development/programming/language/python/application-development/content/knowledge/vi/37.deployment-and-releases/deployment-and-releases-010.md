# Theo dõi chỉ số và lỗi trong giai đoạn đầu của bản phát hành

> **Trọng tâm bài học:** Đọc ảnh chụp chỉ số của bản Python mới theo từng cohort để nhận diện hồi quy mà không nhầm số lỗi tuyệt đối với tỷ lệ lỗi. **Nguyên tắc cốt lõi:** Chỉ so sánh các tập có cùng định nghĩa, giữ nguyên bằng chứng và giới hạn kết luận; thiếu dữ liệu hoặc vượt cổng đánh giá phải được ghi nhận để người có thẩm quyền xem xét.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Chọn chỉ số gắn với kết quả người dùng thay vì chỉ nhìn trạng thái tiến trình.
- So sánh hai nhóm bản phát hành có cùng phạm vi, cửa sổ và cách đếm.
- Tính tỷ lệ lỗi, mức chênh lệch, tỷ lệ chậm và tỷ lệ tổng hợp đúng mẫu số.
- Nhận ra giới hạn của phân vị, số mẫu nhỏ và dữ liệu còn thiếu.
- Dùng nhóm lỗi để định hướng điều tra mà không khẳng định nguyên nhân quá sớm.
- Viết đề nghị `HOLD` hoặc chuyển cấp xem xét rollback có bằng chứng và điều kiện an toàn.

Một ứng dụng Python khởi động được chưa có nghĩa là bản phát hành đã khỏe. API có thể trả về lỗi khi đọc một kiểu dữ liệu ít gặp; tác vụ nền có thể nhận việc nhưng không hoàn tất; công cụ dòng lệnh có thể kết thúc mà kết quả nghiệp vụ không đầy đủ. Trong giai đoạn đầu, câu hỏi quan trọng là: **bản mới có làm trải nghiệm hoặc tính đúng đắn xấu đi so với bản đối chứng, và bằng chứng đã đủ để quyết định chưa?**

Bài này thuộc phạm vi xây dựng và phát hành ứng dụng Python: liên hệ mã ứng dụng, môi trường, phụ thuộc, cơ sở dữ liệu, API, tiến trình WSGI/ASGI và tác vụ nền với sức khỏe bản phát hành. Trọng tâm là đọc bằng chứng, phân biệt sự kiện với giả thuyết và chuyển quyết định giữ nguyên hay đề nghị quay lui tới người có thẩm quyền.

> Toàn bộ tình huống và số đếm dưới đây là dữ liệu tổng hợp tĩnh do bài học tạo ra cho một ứng dụng giả định thuộc quyền quản lý của nhóm học tập. Không có đích mạng, dữ liệu người dùng thật hoặc hệ thống đang chạy. Bài học không yêu cầu cài hệ thống theo dõi, gửi yêu cầu thăm dò, tạo lưu lượng, thực hiện phát hành hay thực thi quay lui. Mọi thao tác thực hành chỉ là tính toán và viết nhận định trên các bảng đã cho.

Nên biết HTTP, exception Python, log, phiên bản gói và ý nghĩa cơ bản của worker xử lý yêu cầu hoặc tác vụ. Không cần biết một sản phẩm theo dõi cụ thể.

## 1. Xác định đúng đối tượng trước khi đọc chỉ số

### 1.1. Bản đối chứng và bản ứng viên

Trong một đánh giá có đối chứng:

- **Baseline/control**: nhóm chạy bản ổn định, dùng làm đối chứng.
- **Candidate**: nhóm gắn với bản mới cần đánh giá.
- **Cohort**: tập quan sát được quy về một nhóm theo quy tắc đã xác định.
- **Cửa sổ đánh giá**: khoảng thời gian mà số đếm hoặc phân bố đại diện.

Baseline trong bài là nhóm đối chứng **cùng thời gian** với candidate, không phải số liệu của tuần trước. Số liệu lịch sử vẫn hữu ích để hiểu dao động thông thường, nhưng khác ngày, khác loại công việc hoặc khác tài nguyên đều có thể gây nhiễu. Tài liệu canary của Google SRE nhấn mạnh tính đại diện, khả năng quy thuộc và rủi ro của so sánh trước/sau đơn thuần. [Google SRE: Canarying Releases](https://sre.google/workbook/canarying-releases/)

Trước khi kết luận, phiếu đánh giá cần trả lời:

| Thông tin | Vì sao phải biết |
|---|---|
| Định danh bản bất biến của baseline và candidate | Không nhầm hai bản cùng dùng một nhãn dễ thay đổi |
| Mốc bắt đầu, kết thúc và múi giờ của dữ liệu | Không ghép số đếm thuộc hai khoảng khác nhau |
| Điểm quan sát | Kết quả tại biên dịch vụ có thể khác kết quả chỉ thấy trong ứng dụng |
| Đơn vị đếm | Một HTTP attempt, một yêu cầu nghiệp vụ và một job không đồng nghĩa |
| Cách gán cohort | Tránh gom chung công việc do bản cũ và bản mới xử lý |
| Phạm vi loại thao tác, khu vực, tài nguyên và cấu hình | Biết hai nhóm có thực sự so sánh được không |
| Độ mới và mức đầy đủ của ảnh chụp | Phân biệt dữ liệu đến chậm với kết quả tốt |

Bản phát hành không chỉ là mã nguồn. Với Python, sự khác nhau còn có thể nằm ở bản Python, tập phụ thuộc đã khóa, cấu hình ứng dụng, schema cơ sở dữ liệu hoặc phiên bản worker nền. Phiếu cần giữ được liên hệ với các thành phần đó; không cần đưa bí mật cấu hình vào báo cáo.

### 1.2. Đơn vị quan sát quyết định ý nghĩa tỷ lệ

Một thao tác nghiệp vụ có thể tạo nhiều HTTP attempt do thử lại. Một API nhận việc có thể trả phản hồi thành công trước khi job hoàn tất. Vì vậy:

- Tỷ lệ HTTP thành công không tự động là tỷ lệ nghiệp vụ thành công.
- Tỷ lệ job lỗi cần mẫu số là tập job tương ứng, không phải số HTTP request.
- Số lần thử lại không được coi là số người dùng hoặc số công việc duy nhất.
- Với job dài, cần phân biệt job được nhận trong cửa sổ với job đã kết thúc trong cửa sổ. Hai tập có thể khác nhau.

Không chuyển từ định nghĩa này sang định nghĩa khác giữa baseline và candidate. Nếu quy tắc đếm chưa rõ, kết luận phù hợp là chưa đủ điều kiện đánh giá.

## 2. Đọc một bộ tín hiệu nhỏ nhưng đủ nghĩa

Bốn nhóm tín hiệu quen thuộc là độ trễ, lượng công việc, lỗi và mức gần giới hạn tài nguyên. Chúng bổ sung cho nhau; lỗi trả nhanh có thể làm thời gian trung bình trông đẹp hơn trong khi dịch vụ xấu đi. [Google SRE: Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/)

| Nhóm | Câu hỏi khi đánh giá bản mới | Cách hiểu sai cần tránh |
|---|---|---|
| Kết quả và lỗi | Người dùng có hoàn tất thao tác đúng không? Có phát sinh lỗi nghiệp vụ không? | Đồng nhất mọi HTTP 2xx với kết quả đúng |
| Độ trễ | Bao nhiêu thao tác vượt ngưỡng chấp nhận? Đuôi phân bố thay đổi ra sao? | Chỉ xem trung bình hoặc chỉ xem phản hồi thành công |
| Lượng công việc | Candidate đã có đủ quan sát đại diện chưa? Cơ cấu công việc có giống đối chứng không? | Coi ít lỗi tuyệt đối là tốt khi candidate ít yêu cầu hơn |
| Dư địa tài nguyên | Có dấu hiệu chờ pool, hàng đợi, bộ nhớ hay worker gần giới hạn không? | Coi CPU thấp là bằng chứng mọi thứ bình thường |
| Tính đúng đắn và toàn vẹn | Có kết quả sai, công việc trùng hoặc mất kết quả không? | Bỏ qua vì mã HTTP vẫn thành công |

### Liên hệ với các dạng ứng dụng Python

| Dạng ứng dụng | Bằng chứng kết quả cần đọc | Tín hiệu bổ trợ giúp đặt giả thuyết |
|---|---|---|
| Dịch vụ WSGI | Kết quả yêu cầu, lỗi, độ trễ | Worker sẵn sàng xử lý, thời gian chờ tài nguyên |
| Dịch vụ ASGI | Kết quả yêu cầu hoặc phiên theo đúng loại giao thức | Công việc chờ, độ trễ lập lịch đã được ghi nhận, tài nguyên phụ thuộc |
| Tác vụ nền | Kết quả cuối của job, thời gian từ nhận việc tới hoàn tất | Tuổi job còn chờ, số lần thử, độ đầy đủ của kết quả |
| Công cụ dòng lệnh hoặc batch | Trạng thái kết thúc và đầu ra nghiệp vụ đúng | Thời gian chạy, số đơn vị đã xử lý, phần việc còn thiếu |

Đây là khung diễn giải, không phải danh sách phép đo phải thiết lập. Ví dụ, ASGI không tự bảo đảm mọi công việc đều không chặn; thấy phản hồi chậm chưa đủ để quy ngay cho event loop. Với batch, mã thoát thành công cũng chưa chứng minh mọi bản ghi đầu vào đều có kết quả đúng.

Lỗi 4xx cần được phân loại theo hợp đồng sản phẩm. Một yêu cầu đầu vào sai có thể là kết quả dự kiến; lỗi xác thực tăng do bản mới lại có thể là hồi quy. Không tự bỏ cả nhóm mã chỉ để làm tỷ lệ dễ nhìn hơn. Tương tự, một kết quả sai nội dung nhưng mang mã 2xx vẫn là vấn đề cần được ghi nhận bằng tiêu chí tính đúng đắn riêng.

## 3. Định nghĩa chỉ số và phép so sánh

Gọi `N` là số quan sát đủ điều kiện, `E` là số quan sát lỗi trong **chính tập đó**:

```text
Tỷ lệ lỗi (%) = E / N × 100, khi N > 0

Chênh lệch tuyệt đối (điểm phần trăm)
    = tỷ lệ candidate (%) − tỷ lệ baseline (%)

Hệ số tương đối
    = tỷ lệ candidate / tỷ lệ baseline, khi tỷ lệ baseline > 0
```

Từ 1% lên 3% là tăng **2 điểm phần trăm**, đồng thời tỷ lệ mới bằng **3 lần** tỷ lệ cũ, tức tăng tương đối 200%. Không viết “tăng 2%” nếu muốn nói 2 điểm phần trăm.

Các trường hợp đặc biệt:

- `N = 0`: tỷ lệ không xác định, không phải 0% lỗi.
- Baseline có 0 lỗi: không báo hệ số tương đối hữu hạn; dùng tỷ lệ và chênh lệch tuyệt đối kèm số đếm.
- Candidate có 0 lỗi trên một mẫu nhỏ: chỉ biết chưa thấy lỗi trong mẫu đó, không chứng minh rủi ro bằng 0.
- Thiếu dữ liệu: ghi `UNKNOWN` hoặc “chưa đủ dữ liệu”, không điền số 0.

### 3.1. Tổng hợp đúng trọng số

Với các tập quan sát không trùng nhau và có cùng định nghĩa:

```text
Tỷ lệ lỗi tổng = tổng số lỗi / tổng số quan sát
```

Không lấy trung bình cộng các tỷ lệ nếu mẫu số khác nhau. Cũng không cộng các cửa sổ chồng lấp, vì cùng một quan sát có thể bị đếm nhiều lần. Tách tỷ lệ từng cohort trước; tỷ lệ toàn dịch vụ chỉ là một góc nhìn bổ sung.

### 3.2. Đừng trộn counter và ảnh chụp tức thời

Số lỗi tích lũy từ lúc tiến trình bắt đầu không phải số lỗi của cửa sổ đánh giá. Một tiến trình khởi động lại có thể làm giá trị tích lũy thay đổi mốc đếm. Ngược lại, độ dài hàng đợi tại một thời điểm không phải tổng số job đã từng chờ.

Trong bài này, mọi số đếm đều đã được chuẩn bị thành **số phát sinh trong cửa sổ**, không phải counter thô. Nếu nhận một ảnh chụp không ghi rõ điều đó, cần ghi nhận điểm thiếu trước khi tính tỷ lệ. Không suy diễn “ít lỗi hơn” từ hai bộ đếm có thời gian sống khác nhau.

## 4. Tình huống chính: đánh giá hai cohort từ một ảnh chụp tĩnh

Nhóm sở hữu ứng dụng Python giả định đang xem một báo cáo có tên `W1`. Không có thao tác phát hành nào trong bài.

### 4.1. Hợp đồng dữ liệu của W1

- Baseline `B` và candidate `C` được ghi nhận trong cùng một cửa sổ dài 10 phút; dữ liệu của cửa sổ đã đầy đủ.
- Hai nhóm có cùng loại tài nguyên và cấu hình liên quan ngoài thay đổi đang được đánh giá; không có thay đổi đồng thời đã biết. Đây là **giả định học tập**, không phải kết luận có thể mặc nhiên áp dụng ngoài thực tế.
- Đơn vị đếm là một HTTP attempt đã kết thúc tại cùng một điểm quan sát ở biên dịch vụ. Mỗi attempt xuất hiện đúng một lần và được gán một cohort.
- Để giữ bài toán đơn giản, bộ dữ liệu không có retry, phản hồi 4xx, kết nối mất kết quả hoặc attempt chưa kết thúc. Mọi kết quả là 2xx hoặc 5xx.
- Lỗi HTTP trong W1 được định nghĩa là phản hồi 5xx. Thời gian phản hồi tính bằng mili giây, gồm cả phản hồi thành công và phản hồi lỗi.
- Hai nhóm có cùng cơ cấu `read` 90% và `export` 10%. Đây là nhóm thao tác giả định, không phải địa chỉ API thật.
- W1 chưa cung cấp thời gian riêng của các phản hồi thành công, kết quả job nền hoặc bằng chứng tính đúng đắn của nội dung trả về.

Điểm cuối rất quan trọng: dữ liệu đầy đủ **theo hợp đồng W1** không đồng nghĩa đã đầy đủ mọi khía cạnh sức khỏe sản phẩm.

### 4.2. Số kết quả trong cửa sổ

| Kết quả | Baseline B | Candidate C |
|---|---:|---:|
| Tổng attempt đã kết thúc | 10.000 | 2.000 |
| Phản hồi 2xx | 9.900 | 1.940 |
| Phản hồi 5xx | 100 | 60 |

Kiểm tra trước khi tính: `9.900 + 100 = 10.000`; `1.940 + 60 = 2.000`. Tử số không vượt mẫu số, hai nhóm dùng cùng định nghĩa lỗi.

Kết quả:

```text
B: 100 / 10.000 × 100 = 1%
C:  60 /  2.000 × 100 = 3%
Chênh lệch C − B = 2 điểm phần trăm
Hệ số C/B = 3 lần
```

Nhìn riêng số lỗi tuyệt đối, 60 nhỏ hơn 100. Nhưng candidate xử lý ít quan sát hơn nhiều, và tỷ lệ lỗi lại cao hơn. Câu “candidate ít lỗi hơn baseline” là kết luận sai nếu dùng để mô tả chất lượng.

Nếu gộp hai nhóm, tỷ lệ lỗi là `160 / 12.000 ≈ 1,33%`. Trung bình cộng `1%` và `3%` thành `2%` là sai trọng số. Mặt khác, con số toàn dịch vụ 1,33% cũng không thể thay thế việc nhìn candidate 3%.

### 4.3. Phân tách theo nhóm thao tác

| Nhóm thao tác | B: tổng | B: lỗi | B: tỷ lệ lỗi | C: tổng | C: lỗi | C: tỷ lệ lỗi |
|---|---:|---:|---:|---:|---:|---:|
| read | 9.000 | 45 | 0,5% | 1.800 | 36 | 2% |
| export | 1.000 | 55 | 5,5% | 200 | 24 | 12% |
| Tổng | 10.000 | 100 | 1% | 2.000 | 60 | 3% |

Cả hai nhóm thao tác đều có tỷ lệ lỗi candidate cao hơn. Với cơ cấu 90/10 đã cho, khác biệt tổng không thể chỉ được giải thích bằng việc candidate nhận nhiều thao tác `export` hơn.

Tuy nhiên, bảng chưa chứng minh mã mới là nguyên nhân. Những yếu tố không được quan sát vẫn có thể tồn tại. Nếu ngoài thực tế cơ cấu công việc khác nhau, cần giữ riêng các nhóm có nghĩa nghiệp vụ và xem ảnh hưởng của cơ cấu trước khi quy thuộc. Không chọn riêng nhóm đẹp để đại diện cho toàn bản phát hành.

## 5. Đọc độ trễ: tỷ lệ vượt ngưỡng trước, phân vị sau

Ảnh chụp W1 có bảng bucket **tích lũy** sau. Hàng `≤ 300 ms` đã bao gồm toàn bộ quan sát của hàng `≤ 100 ms`.

| Giới hạn trên của thời gian phản hồi | B: số tích lũy | C: số tích lũy |
|---|---:|---:|
| ≤ 100 ms | 7.000 | 1.000 |
| ≤ 300 ms | 9.400 | 1.600 |
| ≤ 1.000 ms | 9.900 | 1.940 |
| +∞, toàn bộ quan sát | 10.000 | 2.000 |

Các số tích lũy phải không giảm và hàng cuối phải bằng tổng số quan sát. Không cộng tất cả các hàng với nhau. Số quan sát trong khoảng `(100, 300] ms` là hiệu hai hàng: B có 2.400; C có 600.

### 5.1. Tỷ lệ chậm theo ranh giới có sẵn

Chọn “chậm” trong bài là thời gian **lớn hơn 300 ms**, không bao gồm đúng 300 ms:

```text
B: (10.000 − 9.400) / 10.000 = 6%
C: ( 2.000 − 1.600) /  2.000 = 20%
Chênh lệch = 14 điểm phần trăm
```

Toàn bộ hai nhóm có `1.000 / 12.000 ≈ 8,33%` phản hồi chậm. Nếu chỉ nhìn tỷ lệ gộp dưới 10%, người đọc có thể bỏ sót candidate đang ở mức 20%.

Không cộng tỷ lệ lỗi và tỷ lệ chậm thành “tỷ lệ xấu”: một phản hồi có thể vừa lỗi vừa chậm. Muốn biết hợp của hai tập cần thông tin phần giao; W1 chưa cung cấp thông tin đó.

### 5.2. Điều gì có thể và không thể nói về p95?

Để đọc bảng này, dùng vị trí thứ `ceil(0,95 × N)` trong danh sách thời gian đã sắp xếp:

- B: vị trí 9.500, nằm sau mốc 9.400 và không vượt 9.900.
- C: vị trí 1.900, nằm sau mốc 1.600 và không vượt 1.940.

Vì vậy p95 của **cả hai nhóm** đều nằm trong khoảng `(300, 1.000] ms` theo quy ước vị trí này. Không có dữ liệu để nói p95 chính xác là bao nhiêu, hoặc p95 của C chắc chắn lớn hơn p95 của B. Cũng không được nói hai nhóm có độ trễ như nhau: tỷ lệ vượt 300 ms đã khác rõ ràng.

Phân vị từ histogram thường là ước lượng phụ thuộc cách chia bucket và phép nội suy. Không lấy trung bình p95 của các worker để tạo p95 toàn dịch vụ; cần thông tin phân bố có thể tổng hợp tương ứng. [Prometheus: Histograms and summaries](https://prometheus.io/docs/practices/histograms/)

W1 gồm cả phản hồi lỗi trong phân bố. Chưa có bảng tách riêng nên chưa thể kết luận độ trễ của **các phản hồi thành công** tăng bao nhiêu. Tách rõ giới hạn này trong báo cáo thay vì biến giả định thành dữ kiện.

## 6. Dùng nhóm lỗi để đặt giả thuyết, không để thay thế tỷ lệ

Một exception có thể được ghi ở nhiều tầng. Một HTTP 5xx cũng có thể không đi qua bộ ghi lỗi của ứng dụng, chẳng hạn kết quả lỗi được tạo ở thành phần bên ngoài tiến trình ứng dụng. Vì thế số dòng log hoặc số sự kiện trong công cụ gom lỗi không mặc nhiên bằng số attempt lỗi.

Trong Python 3.13, `Logger.exception()` ghi mức `ERROR` kèm thông tin exception và được dùng trong trình xử lý exception. Cơ chế truyền log theo phân cấp cũng có thể khiến cùng bản ghi xuất hiện nhiều lần nếu nhiều handler cùng xử lý nó. Đây là lý do cần hiểu cách tạo bằng chứng trước khi đếm log thành số lỗi người dùng. [Python 3.13: logging](https://docs.python.org/3.13/library/logging.html#logging.Logger.exception)

### 6.1. Bảng phân loại lỗi tổng hợp của W1

Để bài tập có thể tính được, bảng sau **không phải số dòng log thô**. Bộ dữ liệu đã gán đúng một nhóm lỗi cho mỗi attempt 5xx; hai nhóm loại trừ nhau và bao phủ hết 5xx của W1.

| Nhóm lỗi giả định | B: attempt lỗi | C: attempt lỗi | Ý nghĩa của nhãn |
|---|---:|---:|---|
| `db_pool_wait` | 70 | 20 | Không lấy được kết nối trong thời hạn của ứng dụng giả định |
| `mapping_shape` | 30 | 40 | Kết quả đọc được không khớp dạng mà lớp ánh xạ mong đợi |
| Tổng | 100 | 60 | Khớp số 5xx ở bảng kết quả |

Tính theo **tổng attempt của cohort**, không theo tổng lỗi:

- `db_pool_wait`: B là 0,7%; C là 1%. Candidate không tốt hơn chỉ vì số tuyệt đối giảm từ 70 xuống 20.
- `mapping_shape`: B là 0,3%; C là 2%, tăng 1,7 điểm phần trăm. Đây là nhóm nên được ưu tiên đối chiếu bằng chứng đã có.

“40 trên 60 lỗi thuộc `mapping_shape`” mô tả cơ cấu lỗi candidate, khoảng 66,67%; nó không có nghĩa 66,67% mọi request bị lỗi ánh xạ.

### 6.2. Giữ ranh giới giữa dữ kiện và nguyên nhân

| Loại phát biểu | Ví dụ đúng mức độ chắc chắn |
|---|---|
| Dữ kiện | Candidate có 40 attempt thuộc `mapping_shape` trên 2.000 attempt |
| Suy luận có cơ sở | Nhóm lỗi ánh xạ đóng góp lớn vào chênh lệch lỗi giữa hai cohort |
| Giả thuyết | Có thể có khác biệt tương thích giữa mã ánh xạ, phụ thuộc và schema |
| Chưa được chứng minh | Một migration cụ thể là nguyên nhân duy nhất |

Đối chiếu chỉ dùng bản ghi, bản mô tả thay đổi và ảnh chụp được phép có sẵn. Nếu thiếu, phiếu ghi rõ bằng chứng cần người phụ trách cung cấp; không tự tạo thêm tương tác với hệ thống.

Bản ghi phục vụ bàn giao nên có định danh bản, cohort, nhóm thao tác, nhóm lỗi đã chuẩn hóa và tham chiếu nội bộ được phép. Không đưa token, mật khẩu, nội dung yêu cầu, dữ liệu cá nhân hoặc chuỗi kết nối vào báo cáo. Việc che dữ liệu nhạy cảm phải giữ nguyên sự tồn tại và mức độ của lỗi; không xóa bằng chứng hoặc đổi phân loại để làm bản phát hành trông khỏe.

## 7. Chính sách quyết định minh họa: thiếu bằng chứng không phải là đạt

Một chỉ số có thể dùng để phát hiện triệu chứng, nhưng quyết định cần một chính sách đã được thống nhất. Không tự dời ngưỡng sau khi thấy kết quả. Các ngưỡng dưới đây **chỉ dành cho bài toán tổng hợp W1**, không phải khuyến nghị vận hành cho mọi ứng dụng.

### 7.1. Ba kết quả đánh giá

- `HOLD`: đề nghị không mở rộng bản mới, chờ người phụ trách xử lý điểm thiếu hoặc dấu hiệu xấu. Đây là kết luận của phiếu học tập, không phải lệnh thay đổi hệ thống.
- `ESCALATE_ROLLBACK_REVIEW`: chuyển người chịu trách nhiệm xem xét quay lui theo quy trình được phép. Không đồng nghĩa rollback đã được thực hiện hoặc chắc chắn an toàn.
- `ELIGIBLE_FOR_REVIEW`: đủ điều kiện đưa ra xem xét tiếp; không phải tự động cho phép mở rộng hay tuyên bố bản mới an toàn tuyệt đối.

### 7.2. Cổng đánh giá của bài tập

Áp dụng theo thứ tự:

| Cổng | Điều kiện trong bài | Kết quả cần ghi |
|---|---|---|
| Chất lượng bằng chứng | Thiếu dữ liệu, sai mẫu số, không rõ cohort hoặc không so sánh được | `HOLD`; nêu điểm thiếu, chưa chấm đạt |
| Đại diện tối thiểu | Một cohort dưới 1.000 attempt trong cửa sổ hoặc thiếu nhóm nghiệp vụ bắt buộc | `HOLD`; số mẫu tối thiểu không phải bằng chứng thống kê đầy đủ |
| Hồi quy lỗi | C có tỷ lệ lỗi > 2% **và** cao hơn B ít nhất 0,5 điểm phần trăm | `HOLD` và `ESCALATE_ROLLBACK_REVIEW` |
| Hồi quy độ trễ | C có tỷ lệ > 300 ms vượt 10% **và** cao hơn B ít nhất 3 điểm phần trăm | `HOLD` và `ESCALATE_ROLLBACK_REVIEW` |
| Rủi ro toàn vẹn hoặc kết quả sai nghiêm trọng | Có bằng chứng tương ứng trong hồ sơ được cung cấp | Chuyển cấp ngay theo mức nghiêm trọng; không chờ đủ số mẫu |
| Các cổng trên không chặn | Đủ bằng chứng, không có dấu hiệu nghiêm trọng khác | Chỉ `ELIGIBLE_FOR_REVIEW`, còn cần người phụ trách xét duyệt |

Nếu cả baseline và candidate cùng xấu, không dùng phép so sánh tương đối để làm ngơ ảnh hưởng người dùng. Cần đề nghị giữ phạm vi thay đổi và chuyển điều phối sự cố chung; chưa đủ cơ sở nói bản mới là nguyên nhân. Chính sách minh họa này không thay thế các giới hạn tuyệt đối hoặc tiêu chí sự cố của sản phẩm thật.

### 7.3. Áp dụng vào W1

1. Chất lượng và cách đếm: hợp lệ theo giả định đã nêu.
2. Số mẫu: B có 10.000, C có 2.000, vượt cổng số lượng của bài.
3. Lỗi: C 3% > 2%; chênh lệch 2 điểm phần trăm ≥ 0,5. Cổng lỗi chặn.
4. Độ trễ: C 20% > 10%; chênh lệch 14 điểm phần trăm ≥ 3. Cổng độ trễ cũng chặn.
5. Kết luận: `HOLD` và `ESCALATE_ROLLBACK_REVIEW`. Chưa xác định nguyên nhân gốc; chưa có thao tác quay lui nào được thực hiện.

Không cần đợi khẳng định nguyên nhân gốc mới báo cáo một hồi quy đã vượt cổng minh họa. Ngược lại, không được dùng kết quả cổng làm bằng chứng rằng một giả thuyết nguyên nhân đã được chứng minh.

### 7.4. Sơ đồ đọc hồ sơ và lập đề nghị

```mermaid
flowchart TD
    A["Nhận ảnh chụp tĩnh được phép đọc"] --> B["Kiểm tra hợp đồng dữ liệu và tính so sánh được"]
    B --> J{"Có bằng chứng sai nghiêm trọng hoặc rủi ro toàn vẹn?"}
    J -->|Không| C{"Bằng chứng đủ và mẫu đại diện?"}
    C -->|Không| D["Ghi HOLD và liệt kê phần thiếu"]
    C -->|Có| E["Tính tỷ lệ từng cohort và đối chiếu cổng"]
    E --> F{"Có cổng hồi quy chặn?"}
    F -->|Có| G["Ghi HOLD và ESCALATE_ROLLBACK_REVIEW"]
    F -->|Không| H["Ghi ELIGIBLE_FOR_REVIEW trong phạm vi bằng chứng"]
    D --> I["Bàn giao phiếu cho người có thẩm quyền xem xét"]
    G --> I
    H --> I
    J -->|Có| K["Chuyển cấp ngay theo mức nghiêm trọng"]
    K --> I
```

Nhánh nghiêm trọng được xét ngay khi đọc hồ sơ, không phải đợi đủ mẫu hay tính xong mọi tỷ lệ. Các ô kết quả là nội dung phiếu đánh giá, không phải lệnh điều khiển phát hành; không nhánh nào cho phép người học triển khai, tạo lưu lượng hoặc tự quay lui.

## 8. Mẫu nhỏ, biến động và vùng chưa biết

Một cửa sổ dài hơn không luôn đủ nếu chưa có loại công việc quan trọng. Một cửa sổ nhiều quan sát cũng không tự bảo đảm so sánh công bằng nếu các quan sát phụ thuộc nhau, chẳng hạn cùng một lỗi gây nhiều lần thử lại.

Các dấu hiệu khiến kết luận cần thận trọng:

- C có 1 lỗi trên 20 quan sát: tỷ lệ là 5%, nhưng thêm hoặc bớt một lỗi làm tỷ lệ đổi 5 điểm phần trăm.
- C không có lỗi trên 20 quan sát: không chứng minh được các trường hợp hiếm đã an toàn.
- Hai cửa sổ cuộn chồng nhau: tín hiệu lặp lại có thể vẫn chứa những quan sát cũ, không phải hai bằng chứng độc lập.
- Chỉ có ảnh chụp bộ nhớ hoặc hàng đợi tại một thời điểm: chưa đủ để nói có xu hướng tăng kéo dài.
- Một loại công việc chưa xuất hiện: kết quả đánh giá không bao phủ loại đó.
- Dữ liệu chỉ đến từ tiến trình còn sống: tiến trình đã dừng hoặc kết quả mất ở tầng khác có thể bị bỏ sót.

Các cổng số mẫu của bài là quy tắc ra quyết định minh họa, **không phải** kiểm định ý nghĩa thống kê hay đảm bảo phát hiện mọi hồi quy. Nếu cần kết luận thống kê, phải xác định thiết kế lấy mẫu, độ biến động, độ lớn hồi quy muốn phát hiện và cách xử lý các lần xem lặp lại. Không suy ra các thông số đó chỉ từ một bảng tổng.

Khi bằng chứng thiếu, kết quả đúng có thể là `HOLD`. Không “bù mẫu” bằng tạo yêu cầu hay tác vụ trong bài tập này; chỉ ghi rõ phạm vi chưa được chứng minh và chuyển người phụ trách quyết định.

## 9. Sản phẩm mẫu: chuyển cấp xem xét quay lui mà không gây thêm rủi ro

Quay lui mã ứng dụng không luôn hoàn tác trạng thái dữ liệu hoặc tác dụng phụ đã xảy ra. Đề nghị rollback cần được tách khỏi việc **thực hiện** rollback.

Kịch bản đầu-cuối dùng đúng hồ sơ W1: nhận các bảng kết quả và bucket ở mục 4–5, kiểm tra hợp đồng dữ liệu, tính tỷ lệ riêng của B/C, đối chiếu cổng ở mục 7 rồi lập phiếu dưới đây. Sản phẩm đầu ra là **bản đánh giá tĩnh hoàn chỉnh để xét duyệt**, không phải chương trình theo dõi hay cấu hình vận hành. Các dữ kiện còn thiếu được giữ nguyên trong phiếu thay vì tự điền hoặc tự thu thập.

### 9.1. Phiếu bàn giao cần gì?

```text
Hồ sơ: W1 — dữ liệu tổng hợp tĩnh, không phải sự cố thật
Phạm vi: ứng dụng Python giả định; cohort B và C cùng cửa sổ 10 phút
Đơn vị: HTTP attempt đã kết thúc, không retry trong bộ dữ liệu

Kết quả:
- B: 100/10.000 lỗi = 1%; C: 60/2.000 lỗi = 3%
- Chênh lệch lỗi: +2 điểm phần trăm, tỷ lệ C bằng 3 lần B
- >300 ms: B 6%, C 20%; chênh lệch +14 điểm phần trăm
- Cả hai cổng hồi quy minh họa đều bị vượt

Đề nghị: HOLD và ESCALATE_ROLLBACK_REVIEW
Giả thuyết ưu tiên: khác biệt ở đường ánh xạ dữ liệu; chưa xác nhận nguyên nhân
Chưa biết: độ trễ riêng của phản hồi thành công, kết quả job nền,
           tính đúng đắn nội dung và tính tương thích khi quay lui
Người quyết định: chủ sở hữu bản phát hành và người phụ trách dữ liệu/tác vụ
Trạng thái hành động: chưa có thay đổi hệ thống nào được thực hiện
```

Nếu chưa có danh tính người chịu trách nhiệm trong hồ sơ, ghi vai trò còn thiếu, không bịa người đã đồng ý. Khi chuyển giao trong thực tế phải giữ đúng phạm vi người được phép xem bằng chứng.

Ba lựa chọn thiết kế của sản phẩm mẫu:

1. **Giữ cả tử số và mẫu số theo cohort:** người nhận kiểm tra lại được 1% và 3%, tránh hiểu 60 lỗi ít hơn 100 là cải thiện.
2. **Tách kết quả, giả thuyết và điều chưa biết:** cổng hồi quy đủ để đề nghị giữ phạm vi thay đổi, nhưng không biến nhãn `mapping_shape` thành kết luận nguyên nhân gốc.
3. **Ghi người quyết định và trạng thái hành động:** phân biệt đề nghị xem xét với phê duyệt và phục hồi đã xác nhận; tránh coi phiếu học tập là quyền thực thi rollback.

**Nhánh ngoại lệ:** nếu một hồ sơ thay thế không có mẫu số candidate hoặc có mẫu số bằng 0, không tái sử dụng kết quả 3% của W1. Phiếu thay thế phải ghi tỷ lệ candidate là `UNKNOWN`, kết quả `HOLD`, phần thiếu là tập attempt đủ điều kiện và vai trò cần cung cấp hồ sơ được phép; chưa kết luận có hồi quy hay đủ điều kiện xem xét tiếp. Đây là ca độc lập, không sửa số đếm W1 và không yêu cầu tạo thêm yêu cầu để bù mẫu.

### 9.2. Câu hỏi an toàn trước khi người có thẩm quyền quyết định

| Mặt cần xét | Rủi ro nếu mặc nhiên coi rollback là đảo ngược hoàn toàn |
|---|---|
| Schema và dữ liệu | Bản cũ có thể không đọc được trạng thái do bản mới tạo |
| Định dạng job trong hàng đợi | Worker cũ có thể không hiểu thông điệp mới |
| Tác dụng phụ | Gửi thông báo hoặc ghi nhận nghiệp vụ không tự bị hoàn tác khi đổi mã |
| Tương thích phụ thuộc và cấu hình | Bản cũ cần môi trường tương ứng, không chỉ một tệp mã cũ |
| Bằng chứng đánh giá | Không được mất lịch sử cohort, lỗi và quyết định trong quá trình xử lý |

Nếu tương thích chưa rõ, đề nghị `HOLD` và chuyển đúng chủ sở hữu xem xét phương án phục hồi. Không coi migration ngược, chạy lại công việc hoặc đổi artifact là bước tự động. Bài học không cung cấp hay thực hiện các lệnh đó.

Sau một hành động phục hồi do nhóm có thẩm quyền thực hiện, muốn kết luận đã hồi phục phải có bằng chứng mới với định nghĩa so sánh tương ứng. Không dùng lại W1 như thể nó mô tả trạng thái sau phục hồi, và không tuyên bố thành công chỉ vì thao tác thay đổi đã kết thúc.

## Bài thực hành

Làm trên giấy hoặc trong bản ghi học tập. Không có yêu cầu chạy mã, truy cập dịch vụ hay tạo dữ liệu mới.

### Bài 1 (A): giải thích W1

1. Tính tỷ lệ lỗi từng cohort và chênh lệch theo điểm phần trăm.
2. Giải thích tại sao candidate có ít lỗi tuyệt đối hơn nhưng vẫn xấu hơn.
3. Tính tỷ lệ phản hồi lớn hơn 300 ms của candidate và của toàn bộ hai nhóm.
4. Từ bảng bucket, có thể nói p95 candidate bằng 950 ms không? Có thể nói nó bằng p95 baseline không?
5. Chọn kết quả theo chính sách minh họa. Viết một dữ kiện, một giả thuyết và một điều chưa biết.
6. Vì sao không cộng 3% lỗi với 20% chậm thành 23% “request xấu”?

### Dữ kiện cho bài 2–4: ba hồ sơ độc lập

Mỗi hàng dưới là một tình huống riêng, không cộng dồn với W1 hoặc với hàng khác. Chỉ có dữ kiện đã ghi, không tự bổ sung.

| Hồ sơ | Dữ kiện tĩnh được cung cấp | Câu hỏi |
|---|---|---|
| B1 | B có 100 lỗi/10.000 attempt; C có 0 lỗi/0 attempt | Candidate đã đạt cổng lỗi chưa? |
| B2 | B có 300 lỗi/10.000 attempt; C có 60 lỗi/2.000 attempt; dữ liệu đầy đủ nhưng không có bảng độ trễ | Có thể kết luận bản mới là nguyên nhân của mức lỗi 3% không? |
| B3 | B có 100 lỗi/10.000 attempt; C có 10 lỗi/2.000 attempt; toàn bộ bằng chứng độ trễ của C bị thiếu | Có thể cho qua chỉ vì tỷ lệ lỗi thấp hơn không? |

### Bài 2 (B1): xử lý biên mẫu rỗng

Chỉ dùng dòng B1. Trả lời câu hỏi của dòng đó và viết hai dòng đầu ra: giá trị tỷ lệ lỗi candidate có thể báo cáo, cùng kết quả đánh giá và lý do. Không thay phép chia cho 0 bằng tỷ lệ 0%.

### Bài 3 (B2): phân biệt dấu hiệu chung và nguyên nhân

Chỉ dùng dòng B2. Tính tỷ lệ lỗi B/C, trả lời câu hỏi trong bảng và viết nhận định ba câu: dữ kiện quan sát được, điều chưa thể quy thuộc, kết quả đánh giá khi thiếu độ trễ. Không suy ra một nguyên nhân kỹ thuật không có trong hồ sơ.

### Bài 4 (B3): tổng hợp phiếu đánh giá có phần thiếu

Chỉ dùng dòng B3. Trả lời câu hỏi trong bảng và viết phiếu năm dòng: tỷ lệ lỗi B/C; bằng chứng còn thiếu; kết quả đánh giá; vai trò cần xem xét; trạng thái hành động. Phiếu phải phân biệt lỗi thấp hơn với đủ bằng chứng cho qua, không tuyên bố cần rollback chỉ từ ô dữ liệu thiếu.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án bài 1–4</summary>

**Bài 1 (A):**

**A1–A2:** B 1%, C 3%, tăng 2 điểm phần trăm. Candidate có mẫu số nhỏ hơn nên số lỗi tuyệt đối không đủ để so chất lượng.

**A3:** C có `(2.000 − 1.600)/2.000 = 20%` phản hồi chậm; toàn bộ hai cohort có `(600 + 400)/12.000 ≈ 8,33%`. Con số gộp che mất chênh lệch của C.

**A4:** Không. Chỉ xác định p95 của mỗi nhóm nằm trong `(300, 1.000] ms` theo quy ước vị trí đã nêu; không có giá trị chính xác hay bằng chứng hai p95 bằng nhau.

**A5:** `HOLD` và `ESCALATE_ROLLBACK_REVIEW`. Dữ kiện: C có 40/2.000 attempt thuộc `mapping_shape`. Giả thuyết: thay đổi tương thích ánh xạ dữ liệu có thể liên quan. Chưa biết: nguyên nhân gốc hoặc tính tương thích của schema với bản cũ.

**A6:** Chưa biết phần giao giữa tập lỗi và tập chậm nên phép cộng có thể đếm hai lần một attempt.

**Bài 2 (B1):** Chưa đánh giá được tỷ lệ của C vì mẫu số bằng 0; `HOLD`, không phải 0% lỗi và không phải đạt. Hai dòng có thể ghi: “Tỷ lệ lỗi C: UNKNOWN (0 attempt)”; “Kết quả: HOLD — không có mẫu để đánh giá candidate”.

**Bài 3 (B2):** Hai nhóm cùng 3%. Có dấu hiệu xấu chung cần giữ phạm vi thay đổi và chuyển điều phối; không chứng minh nguyên nhân thuộc candidate. Thiếu độ trễ cũng ngăn kết luận đầy đủ. Vì thế ghi `HOLD`; chênh lệch lỗi bằng 0 điểm phần trăm không làm cho hồ sơ đủ điều kiện xem xét tiếp khi còn thiếu bằng chứng bắt buộc.

**Bài 4 (B3):** Không. C có 0,5% lỗi, nhưng thiếu độ trễ nên chưa đủ bằng chứng cho qua; `HOLD` và ghi rõ phần thiếu. Không thay ô thiếu bằng 0 hoặc kết luận “không có chậm”. Phiếu năm dòng có thể là:

```text
Lỗi: B = 100/10.000 = 1%; C = 10/2.000 = 0,5%.
Thiếu: toàn bộ bằng chứng độ trễ candidate; chưa thể đối chiếu cổng độ trễ.
Đánh giá: HOLD vì thiếu bằng chứng, chưa có cơ sở đề nghị rollback từ hồ sơ này.
Vai trò xem xét: chủ sở hữu bản phát hành và người phụ trách bằng chứng độ trễ.
Hành động: chỉ lập phiếu học tập; chưa có thay đổi hệ thống nào được thực hiện.
```

</details>

## Lỗi thường gặp và cách sửa

| Cách nói hoặc cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa trong báo cáo |
|---|---|---|
| “Tiến trình còn chạy nên bản phát hành khỏe” | Nhầm trạng thái tiến trình với kết quả nghiệp vụ; có thể bỏ sót lỗi nội dung hoặc job chưa hoàn tất | Báo cả kết quả người dùng, độ trễ, tính đúng đắn và giới hạn bằng chứng |
| “Candidate chỉ có 60 lỗi, ít hơn 100” | Mẫu số khác nhau làm số tuyệt đối gây hiểu sai; W1 thực tế tăng từ 1% lên 3% | Ghi 60/2.000 so với 100/10.000 |
| “Tỷ lệ toàn dịch vụ đẹp nên candidate đạt” | Nhóm baseline lớn hơn có thể che hồi quy của nhóm candidate nhỏ | Giữ riêng chỉ số của từng cohort |
| “p95 đều ở một bucket nên không có hồi quy” | Bucket rộng không xác định p95 chính xác hoặc chứng minh hai phân bố giống nhau | Nêu giới hạn bucket và dùng tỷ lệ vượt ngưỡng đã tính được |
| “Số dòng ERROR chính là số request lỗi” | Một attempt có thể sinh nhiều bản ghi; một số lỗi lại không được ghi trong ứng dụng | Xác nhận đơn vị và quan hệ giữa log với attempt trước khi suy luận |
| “Lỗi bắt đầu sau phát hành, chắc chắn do mã mới” | Tương quan thời gian chưa loại trừ yếu tố chung hoặc thay đổi đồng thời | Tách tương quan thời gian, giả thuyết và bằng chứng quy thuộc |
| “Không có số liệu nghĩa là không có lỗi” | Nhầm thiếu bằng chứng với quan sát không có lỗi, dẫn đến cho qua khi chưa đánh giá được | Ghi chưa biết và giữ cổng đánh giá đóng |
| “Nới ngưỡng hoặc bỏ nhóm lỗi này là đạt” | Thay tiêu chí theo kết quả làm mất tính nhất quán và che ảnh hưởng thực tế | Giữ nguyên chính sách và bằng chứng; thay đổi chính sách phải được xét riêng |
| “Đã yêu cầu rollback nghĩa là đã hồi phục” | Đề nghị không chứng minh hành động được duyệt, thực hiện hoặc dữ liệu đã tương thích | Tách đề nghị, phê duyệt, hành động và xác nhận bằng chứng sau hành động |

## Câu hỏi tự kiểm tra

1. Vì sao bộ đếm lỗi tích lũy từ lúc tiến trình khởi động không thay thế được số lỗi phát sinh trong cửa sổ đánh giá?
2. Nếu baseline có tỷ lệ lỗi bằng 0 nhưng candidate có lỗi với mẫu số dương, nên mô tả chênh lệch thế nào thay vì báo một hệ số tương đối hữu hạn?
3. Vì sao HTTP 2xx khi nhận job không đủ để xác nhận tác vụ nền đã hoàn tất đúng?
4. Cùng một bản ghi exception xuất hiện ở handler con và handler cha có thể làm sai kết luận nào nếu đếm dòng log trực tiếp?
5. Hai cửa sổ cuộn chồng lấp cùng cho kết quả xấu có nhất thiết là hai bằng chứng độc lập không? Vì sao?
6. `ELIGIBLE_FOR_REVIEW` khác gì với phê duyệt mở rộng bản phát hành?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra 1–6</summary>

1. Bộ đếm tích lũy gồm các quan sát ngoài cửa sổ và có thể đổi mốc khi tiến trình khởi động lại. Phải xác định số phát sinh trong đúng cửa sổ và cùng tập quan sát trước khi tính tỷ lệ.
2. Báo số lỗi/tổng attempt, tỷ lệ từng cohort và chênh lệch theo điểm phần trăm. Không có hệ số tương đối hữu hạn vì mẫu số của phép chia tỷ lệ là 0; điều này khác với không có attempt để tính tỷ lệ.
3. Phản hồi có thể chỉ xác nhận nhận việc, còn job có thể thất bại, thiếu kết quả hoặc đang chờ. Cần bằng chứng kết quả cuối theo tập job tương ứng, không lấy số HTTP request làm mẫu số thay thế.
4. Có thể phóng đại số attempt lỗi do đếm lặp cùng một sự kiện khi log được truyền theo phân cấp. Phải biết quan hệ giữa bản ghi và attempt; số dòng không mặc nhiên là số lỗi người dùng.
5. Không nhất thiết, vì hai cửa sổ có thể chứa lại cùng các quan sát. Kết quả lặp chưa chứng minh đã có thêm một tập bằng chứng độc lập hoặc xu hướng mới.
6. Nó chỉ cho biết các cổng của hồ sơ không chặn việc đưa ra xem xét trong phạm vi đã đánh giá. Người có thẩm quyền vẫn phải xét duyệt; nhãn này không tự cho phép thay đổi hệ thống hay bảo đảm mọi rủi ro bằng 0.

</details>

## Checklist nghiệm thu

- [ ] Phiếu ghi rõ B/C, định danh bản hoặc phần định danh còn thiếu, cửa sổ và điểm quan sát của từng tập.
- [ ] Đơn vị đếm và định nghĩa lỗi giống nhau giữa hai cohort; HTTP attempt không bị thay bằng job hoặc người dùng.
- [ ] Tổng các loại kết quả khớp tổng attempt; tử số không vượt mẫu số và mẫu số bằng 0 được ghi chưa xác định.
- [ ] Bảng bucket tích lũy không giảm, hàng cuối khớp tổng và tỷ lệ > 300 ms không bao gồm đúng 300 ms.
- [ ] Tỷ lệ, chênh lệch theo điểm phần trăm và tỷ lệ gộp được tính đúng trọng số; chỉ số candidate vẫn được trình bày riêng.
- [ ] Nhận định p95 chỉ nêu khoảng mà bucket chứng minh được; không lấy trung bình p95 hoặc suy ra độ trễ riêng của phản hồi thành công khi chưa có dữ liệu.
- [ ] Kiểm tra đủ mẫu và nhóm nghiệp vụ bắt buộc; phần còn thiếu được ghi rõ thay vì tự điền số 0 hoặc bù mẫu bằng tương tác mới.
- [ ] Nhóm lỗi được đối soát với số attempt lỗi và giữ nguyên mức độ sự cố; phiếu không chứa token, mật khẩu, dữ liệu cá nhân hoặc chuỗi kết nối.
- [ ] Quyết định dùng nguyên cổng minh họa đã nêu; dữ kiện, giả thuyết và điều chưa biết được tách riêng, không tuyên bố nguyên nhân gốc chưa chứng minh.
- [ ] Phiếu chuyển cấp ghi vai trò quyết định, trạng thái hành động và điểm cần xét về tương thích dữ liệu, job, phụ thuộc và tác dụng phụ trước quyết định phục hồi.
- [ ] Sản phẩm chỉ là đánh giá hồ sơ tĩnh: không cài theo dõi, thăm dò, tạo lưu lượng, triển khai hay thực thi rollback; không coi W1 là bằng chứng sau phục hồi.

## Tóm tắt

Đọc sức khỏe bản phát hành bắt đầu từ hợp đồng dữ liệu: biết đang đếm gì, thuộc bản nào và trong khoảng nào. So sánh tỷ lệ từng cohort trước khi xem số tổng; dùng phân bố có cùng ý nghĩa và ghi rõ điều chưa biết. Nhóm lỗi giúp ưu tiên đối chiếu, không tự chứng minh nguyên nhân. Khi vượt tiêu chí hoặc thiếu bằng chứng bắt buộc, giữ quyết định ở `HOLD` và chuyển đúng người xem xét bước phục hồi an toàn.

## Tài liệu tham khảo

Các nguồn dưới hỗ trợ nguyên lý và hành vi thư viện được nhắc tới; **bộ số liệu, nhãn lỗi và ngưỡng W1 là thiết kế riêng của bài học**, không lấy từ hệ thống thật hay khuyến nghị mặc định của các nguồn:

- [Google SRE — Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/): khung tín hiệu sức khỏe dịch vụ.
- [Google SRE Workbook — Canarying Releases](https://sre.google/workbook/canarying-releases/): so sánh đối chứng, tính đại diện và quy thuộc.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): phân bố, giới hạn ước lượng phân vị và tổng hợp.
- [Python 3.13 — logging](https://docs.python.org/3.13/library/logging.html): hành vi `Logger.exception()` và truyền bản ghi theo phân cấp. Ví dụ diễn giải thư viện trong bài được giới hạn ở nhánh tài liệu Python 3.13; không giả định một phiên bản sản phẩm theo dõi cụ thể.
