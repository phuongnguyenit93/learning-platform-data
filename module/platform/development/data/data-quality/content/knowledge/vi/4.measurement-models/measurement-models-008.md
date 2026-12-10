# Lựa chọn ngưỡng tuyệt đối, ngưỡng tương đối và ngưỡng động

Trong **DATA_QUALITY**, một chỉ số chỉ hữu ích cho vận hành khi có quy tắc trả lời câu hỏi: **mức nào cần chú ý, mức nào phải cảnh báo, và khi nào phải dừng pipeline để tránh phát tán dữ liệu lỗi?** Cùng một tỷ lệ lỗi 1,2% có thể là rủi ro nghiêm trọng với giao dịch tài chính, nhưng chỉ là biến động thông thường của một nguồn dữ liệu có tính mùa vụ. Cách chọn **ngưỡng (threshold)** cần xuất phát từ mục tiêu nghiệp vụ, bản chất chiều chất lượng, độ tin cậy của chỉ số và tính ổn định của tập dữ liệu.

Bài thuộc chương **Mô hình đo lường** phân biệt **ngưỡng tuyệt đối (absolute)**, **ngưỡng tương đối (relative)** và **ngưỡng động (dynamic)**; hướng dẫn chọn, tính, kiểm chứng và đưa các ngưỡng vào giám sát chất lượng theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**. Người học sẽ thực hành với tỷ lệ bản ghi vi phạm, dữ liệu lịch sử và cách triển khai bằng PostgreSQL/Java 17.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Nêu đặc điểm, lợi ích, giới hạn và tình huống sử dụng ba loại ngưỡng.
2. Phân biệt **giá trị chỉ số**, **ngưỡng**, **hướng vi phạm**, **mức nghiêm trọng** và **hành động khi vượt ngưỡng**.
3. Tính chênh lệch tuyệt đối theo **điểm phần trăm** và chênh lệch tương đối theo **phần trăm so với mốc**, tránh nhầm hai đại lượng.
4. Thiết lập ngưỡng động từ cửa sổ lịch sử bằng **trung vị và độ lệch tuyệt đối trung vị (MAD)**, hiểu những điều kiện khiến mô hình kém tin cậy.
5. Triển khai kiểm tra mẫu bằng **SQL và Java**, kèm xử lý mẫu số bằng 0, thiếu lịch sử, dữ liệu đến muộn và phiên bản quy tắc.
6. Thiết kế chính sách cảnh báo đủ chặt chẽ để không biến dao động bình thường thành hàng loạt cảnh báo giả.

## 2. Trước tiên: xác định chỉ số và chiều vi phạm

Giả sử hệ thống đánh giá tính hợp lệ của cột **amount_vnd** trong các đơn hàng đã thanh toán. Quy tắc: số tiền không được âm. Sau khi chạy kiểm tra từng bản ghi, ta có:

- **N**: số bản ghi đủ điều kiện được chấm PASS hoặc FAIL.
- **F**: số bản ghi FAIL theo quy tắc đã xác định.
- **U**: số bản ghi UNKNOWN, ví dụ không thể chấm tính chính xác vì thiếu nguồn đối chiếu.
- **R = F / N**: *failure rate*, chỉ tính khi N > 0.
- **P = (N − F) / N**: *pass rate* khi hai kết quả PASS/FAIL bao trùm toàn bộ N.

R là chỉ số có hướng **càng thấp càng tốt**; P có hướng **càng cao càng tốt**. Nếu chọn quy tắc “tỷ lệ lỗi lớn hơn 1%” thì biểu thức cảnh báo là **R > 0,01**, không phải **R < 0,01**. Nếu chọn “độ đầy đủ thấp hơn 99%” thì biểu thức là **P < 0,99**.

Một bản ghi thiếu giá trị bắt buộc có thể là **FAIL của completeness**, nhưng lại là **UNKNOWN của validity trên giá trị hiện diện**. Đối với accuracy hoặc consistency, thiếu nguồn tham chiếu phải có chỉ số **evaluation coverage** riêng. Không được nâng tỷ lệ đạt bằng cách loại UNKNOWN khỏi mẫu số mà không công bố U.

| Thành phần của một ngưỡng | Câu hỏi phải trả lời | Ví dụ |
|---|---|---|
| **Metric** | Đo đại lượng nào, đơn vị nào? | Tỷ lệ đơn có số tiền âm |
| **Population** | Bản ghi nào thuộc phạm vi? | Đơn PAID của từng ngày nghiệp vụ |
| **Direction** | Cao hay thấp là xấu? | Failure rate: càng cao càng xấu |
| **Operator** | So sánh >, >=, < hay <=? | Cảnh báo nếu R > 1% |
| **Threshold value** | Mốc bao nhiêu? | 0,01 (tức 1%) |
| **Time/window** | Đánh giá cửa sổ nào, đã chốt chưa? | Ngày địa phương; kết quả FINAL |
| **Minimum evidence** | Có đủ mẫu và chứng cứ không? | Ít nhất 100 dòng được đánh giá |
| **Action** | Khi vượt ngưỡng sẽ làm gì? | Alert chủ dữ liệu, giữ bản ghi lỗi, hoặc tạm dừng xuất |

Ngưỡng cảnh báo là **quy tắc xử lý tín hiệu**, không tự chứng minh bản ghi cụ thể là sai. Bản ghi có **amount_vnd = −50** không hợp lệ theo quy tắc cứng bất kể tỷ lệ lỗi chung chưa chạm ngưỡng.

## 3. Ngưỡng tuyệt đối: một mốc cố định được định nghĩa trước

**Ngưỡng tuyệt đối** so sánh giá trị quan sát với một **con số cố định theo phiên bản chính sách**. Con số đó có thể áp dụng trên giá trị từng bản ghi, số lượng lỗi hoặc một tỷ lệ.

Ví dụ:

- **Quy tắc mức bản ghi:** amount_vnd >= 0. Mọi số âm là vi phạm, không phụ thuộc lịch sử.
- **Ngưỡng số đếm:** cảnh báo khi hơn 10 đơn sai số tiền trong một cửa sổ 1 giờ.
- **Ngưỡng tỷ lệ:** cảnh báo khi tỷ lệ đơn không hợp lệ **lớn hơn 1%** mỗi ngày.
- **Ngưỡng tính kịp thời:** độ trễ nạp bản ghi không vượt quá 15 phút theo SLA.

**Điểm mạnh:** dễ hiểu, dễ kiểm tra, có tính dự đoán; phù hợp với **cam kết nghiệp vụ, pháp lý, hợp đồng SLA** hoặc các giới hạn mang tính bất biến (ví dụ số lượng không âm, mã định danh duy nhất toàn cục).

**Giới hạn:** mốc cố định có thể quá nhạy hoặc quá lỏng khi khối lượng, phân bố hoặc hành vi nguồn thay đổi. Chẳng hạn, **10 lỗi trên 100 dòng = 10%**, còn **10 lỗi trên 1.000.000 dòng = 0,001%**. Hai kỳ có cùng số lỗi nhưng mức độ phủ lỗi rất khác nhau.

Nếu chọn **số lỗi tuyệt đối**, nên đi kèm tỷ lệ lỗi và khối lượng; nếu chọn **tỷ lệ**, vẫn nên có một **điều kiện chặn rủi ro nghiêm trọng** theo số lượng hoặc loại lỗi. Với tình huống 1 giao dịch trùng gây thanh toán hai lần, không nên chờ tỷ lệ trùng vượt ngưỡng mới xử lý.

## 4. Ngưỡng tương đối: so với một mốc tham chiếu

**Ngưỡng tương đối** đánh giá **mức thay đổi so với mốc tham chiếu**: kỳ trước, trung bình lịch sử, nhóm đối chứng hoặc một tập dữ liệu tương đương.

Giả sử tỷ lệ lỗi hôm qua là **0,3%**, hôm nay là **1,2%**.

**Chênh lệch tuyệt đối theo điểm phần trăm**:

\[
\Delta_{pp} = (1,2\% - 0,3\%) = 0,9 \text{ điểm phần trăm}
\]

**Tỷ lệ tăng tương đối so với mốc**:

\[
\Delta_{rel} = \frac{1,2\%-0,3\%}{0,3\%}\times100\% = 300\%
\]

**Hệ số thay đổi**:

\[
\text{Factor} = \frac{1,2\%}{0,3\%} = 4
\]

Ba kết quả **0,9 điểm phần trăm**, **300%**, và **gấp 4 lần** diễn đạt ba cách nhìn khác nhau của cùng biến động. Cần ghi rõ ý nghĩa trong dashboard và alert.

Ví dụ chính sách tương đối:

> Cảnh báo nếu **failure rate hiện tại > 1,5 lần failure rate của kỳ trước** và cả hai kỳ đều có mẫu số đủ lớn.

Trong ví dụ, 1,2% > 1,5 × 0,3% = 0,45%, nên cảnh báo. Ngưỡng này nhạy với sự thay đổi đột ngột dù cả hai mức đều nằm dưới một ngưỡng tuyệt đối khá cao.

### 4.1. Điểm mạnh và giới hạn

Ngưỡng tương đối hữu ích khi **mức nền của các hệ thống khác nhau**. Ví dụ chất lượng dữ liệu của nguồn A ổn định ở 0,1% lỗi, nguồn B ổn định ở 0,6%; cùng một mốc 1% có thể bỏ lỡ việc lỗi của A tăng gấp năm lần.

Tuy nhiên, khi mốc gần **0**, tỷ lệ tăng tương đối có thể rất lớn hoặc không xác định. Nếu hôm qua có **0 lỗi**, phép chia cho 0 không được báo thành “tăng vô hạn %” rồi tự động kết luận mức độ nghiêm trọng. Có thể:

1. Dùng **chênh lệch tuyệt đối** (điểm phần trăm) kèm mốc tỷ lệ lỗi tối thiểu.
2. Sử dụng **số lỗi tối thiểu** hoặc điều kiện số mẫu đủ lớn.
3. Chuyển sang ngưỡng động có mô hình thích hợp cho xác suất hiếm.
4. Gắn trạng thái **BASELINE_UNAVAILABLE** nếu kỳ trước không có bản ghi đủ điều kiện.

Cũng cần phân biệt “so với ngày hôm qua” và “so với cùng thứ trong tuần trước”: hai mốc có thể tạo quyết định khác nhau nếu lưu lượng có **mùa vụ** hoặc lịch kinh doanh đặc biệt.

## 5. Ngưỡng động: điều chỉnh từ dữ liệu lịch sử

**Ngưỡng động** được cập nhật theo **phân bố nền (baseline)** của chỉ số, thay vì đặt một con số cố định cho mọi thời điểm. Có thể dùng trung bình và độ lệch chuẩn, trung vị và MAD, phân vị lịch sử, EWMA, hoặc mô hình phát hiện điểm thay đổi có kiểm soát.

Ví dụ cho **failure rate** có hướng càng thấp càng tốt:

\[
T_{\mathrm{upper}} = \mathrm{median}(R_{\mathrm{history}})
  + k \times 1,4826 \times \mathrm{MAD}(R_{\mathrm{history}})
\]

Trong đó:

\[
\mathrm{MAD} = \mathrm{median}(
  |R_i - \mathrm{median}(R_{\mathrm{history}})|
)
\]

- **R_i** là tỷ lệ lỗi của một kỳ lịch sử **đã chốt** và phù hợp để so sánh.
- **k** là hệ số độ nhạy do nhóm phụ trách chọn; ví dụ **k = 3**.
- **1,4826** là hệ số thường dùng để liên hệ MAD với độ lệch chuẩn của phân bố chuẩn trong những giả định phù hợp. Đây **không phải** cam kết xác suất báo động sai cho mọi phân bố.
- **Cảnh báo** khi R hiện tại > T_upper và các điều kiện về cỡ mẫu, độ phủ, tính ổn định của baseline đều đạt.

Trung vị và MAD thường ít bị ảnh hưởng bởi vài kỳ bất thường hơn **trung bình ± k × độ lệch chuẩn**. Dù vậy, cách tính này **không tự thích hợp cho mọi tỷ lệ**: khi nhiều kỳ có tỷ lệ lỗi 0, MAD có thể bằng 0. Với tập dữ liệu hiếm lỗi, có thể cần mô hình nhị thức, kiểm soát tỷ lệ bằng biểu đồ p, khoảng tin cậy hoặc ngưỡng sàn theo nghiệp vụ.

### 5.1. Không để ngưỡng học từ chính ngày cần kiểm tra

Ví dụ đánh giá **ngày 09/12/2026** với baseline các ngày **02–08/12/2026**. Khi tính T_upper cho ngày 09/12, phải loại **chính ngày 09/12** khỏi baseline. Nếu đưa ngày bất thường vào để tính lại ngưỡng rồi đánh giá nó, ngưỡng có thể tự bị kéo lên và làm mất cảnh báo.

Nên chỉ dùng kỳ **FINAL**, cùng phiên bản chỉ số, cùng đơn vị, cùng quy tắc lọc, với số mẫu đủ và không bị gián đoạn bởi đổi schema hoặc thay chính sách. Với backfill, phải xác định phiên bản baseline đã dùng tại thời điểm phát hành alert.

### 5.2. Mùa vụ và thay đổi cấu trúc

Nếu pipeline mỗi cuối tuần có tải lớn, hãy tính baseline tương ứng **cùng ngày trong tuần** hoặc cùng phân đoạn tải, thay vì trộn mọi ngày rồi đặt một ngưỡng. Khi service triển khai phiên bản mới làm dữ liệu đổi phân bố, có thể cần **khởi tạo lại baseline** và được chủ dữ liệu phê duyệt.

Ngưỡng động có nguy cơ **bình thường hóa chất lượng kém** nếu lịch sử nhiều lỗi. Một hệ thống luôn có 4% bản ghi không hợp lệ có thể không bị báo bất thường động, dù đang vi phạm **mục tiêu nghiệp vụ 1%**. Vì vậy ngưỡng động thường nên **bổ sung**, không thay thế giới hạn cứng.

## 6. So sánh để lựa chọn

| Tiêu chí | Tuyệt đối | Tương đối | Động |
|---|---|---|---|
| Mốc so sánh | Con số cố định từ chính sách | Kỳ hoặc nhóm tham chiếu cụ thể | Phân bố lịch sử theo phương pháp đã chọn |
| Phù hợp nhất | Giới hạn nghiệp vụ, SLA, lỗi nghiêm trọng | Phát hiện bước nhảy so với mức nền | Giám sát biến động theo bối cảnh và mùa vụ |
| Giải thích cho người vận hành | Rất trực quan | Cần nói rõ mốc và cách tính | Cần trình bày baseline, phương pháp, phiên bản |
| Khi lịch sử chưa đủ | Vẫn có thể kiểm tra | Thiếu kỳ tham chiếu → chưa đánh giá được | Chưa đủ lịch sử → chưa tính được |
| Rủi ro chính | Mốc không phản ánh tải hoặc ngữ cảnh mới | Chia cho mốc 0, nhạy với kỳ tham chiếu ngẫu nhiên | Dữ liệu nền lỗi, trôi ngưỡng, biến động đột ngột |
| Ví dụ | R > 1% | R > 1,5 × R_hôm_qua | R > median_7_ngày + 3 × 1,4826 × MAD_7_ngày |

**Không có một kiểu ngưỡng tốt nhất trong mọi tình huống.** Lựa chọn hợp lý thường là tổ hợp: dùng **ngưỡng tuyệt đối** để bảo vệ yêu cầu bắt buộc, **ngưỡng tương đối** để nhận ra biến động nhanh, và **ngưỡng động** để phát hiện khác biệt so với xu hướng lịch sử có kiểm soát.

## 7. Bài toán số: cùng chỉ số, ba loại ngưỡng

Xét chỉ số **số dòng không hợp lệ trên 1.000 dòng được đánh giá**:

\[
\text{failures per 1,000} = 1.000 \times \frac{F}{N}
\]

Một dòng là một đơn vị quan sát đã được chấm **PASS/FAIL**. UNKNOWN được báo riêng, không tính vào N. Bảy ngày gần nhất là dữ liệu **FINAL**, cùng định nghĩa, cùng quy tắc và mỗi ngày có 1.000 dòng đủ điều kiện:

| Ngày (tháng 12/2026) | Số dòng được chấm N | Số dòng lỗi F | Lỗi trên 1.000 dòng |
|---|---:|---:|---:|
| 02/12 | 1.000 | 2 | 2 |
| 03/12 | 1.000 | 4 | 4 |
| 04/12 | 1.000 | 3 | 3 |
| 05/12 | 1.000 | 5 | 5 |
| 06/12 | 1.000 | 4 | 4 |
| 07/12 | 1.000 | 3 | 3 |
| 08/12 | 1.000 | 3 | 3 |
| **09/12 (hiện tại)** | **2.000** | **24** | **12** |

Ngày hiện tại: **24 / 2.000 = 1,2%**, tương đương **12 lỗi trên 1.000 dòng**.

### 7.1. Áp dụng ngưỡng tuyệt đối

Giả sử chủ dữ liệu đã đặt hai mốc cảnh báo:

- **Số lỗi > 10** trong ngày → **ALERT** vì 24 > 10.
- **Tỷ lệ lỗi > 1%** → **ALERT** vì 1,2% > 1%.

Lưu ý riêng ngưỡng số lỗi: khối lượng 2.000 dòng hôm nay cao gấp hai lần mỗi ngày baseline, nên số lỗi không thể so trực tiếp nếu thiếu bối cảnh. Mức 1,2% đã chuẩn hóa theo khối lượng phù hợp hơn để so sánh.

### 7.2. Áp dụng ngưỡng tương đối

Ngày trước (08/12) có **3/1.000 = 0,3%**. Ngày hiện tại có **1,2%**:

- Tăng **0,9 điểm phần trăm**.
- Tăng tương đối **300%**.
- Bằng **4 lần** tỷ lệ ngày trước.

Với quy tắc cảnh báo khi tỷ lệ hiện tại **> 1,5 lần** hôm trước, kết quả là **ALERT**.

### 7.3. Áp dụng ngưỡng động

Bảy mức lỗi lịch sử đã sắp xếp: **2, 3, 3, 3, 4, 4, 5** (trên 1.000).

- **Median = 3** lỗi trên 1.000.
- Độ lệch tuyệt đối so với 3: **1, 1, 0, 2, 1, 0, 0**.
- Dãy độ lệch đã sắp: **0, 0, 0, 1, 1, 1, 2** nên **MAD = 1**.
- Với k = 3, ngưỡng trên:

\[
T = 3 + 3\times1,4826\times1 = 7,4478
\]

Ngày hiện tại có **12 lỗi/1.000**, lớn hơn **7,4478**, nên **ALERT**.

| Cơ chế | Ngưỡng minh họa | Giá trị hiện tại | Kết quả |
|---|---|---|---|
| Tuyệt đối theo số lỗi | F > 10 | F = 24 | ALERT |
| Tuyệt đối theo tỷ lệ | R > 1% | R = 1,2% | ALERT |
| Tương đối | R > 1,5 × 0,3% = 0,45% | R = 1,2% | ALERT |
| Động theo MAD | Lỗi/1.000 > 7,4478 | 12 | ALERT |

Các ngưỡng ở đây được **chọn để minh họa cách tính**. Không có căn cứ để coi 1%, 1,5 lần hay k = 3 là mức an toàn mặc định cho mọi hệ thống. Với chỉ số **càng cao càng tốt** như completeness, cần đảo hướng: xét giảm so với mốc hoặc dùng một **ngưỡng dưới**.

## 8. Thực hành PostgreSQL: tính cả ba ngưỡng trên cùng tập

Truy vấn PostgreSQL dưới đây tạo dữ liệu 8 ngày và tính:

- Số lỗi, tỷ lệ lỗi của ngày 09/12/2026.
- So sánh tuyệt đối **F > 10** và **R > 1%**.
- So sánh tương đối với **ngày 08/12**.
- Median và MAD từ **02–08/12**, rồi so với ngưỡng động.

Các ngày baseline được gắn **FINAL**. Tính theo **lỗi trên 1.000 dòng** giúp biểu diễn thuận tiện khi tỷ lệ nhỏ. Phép kiểm tra động trả **UNKNOWN** nếu không đủ 7 kỳ, số mẫu quá thấp hoặc MAD bằng 0; khi đó đội vận hành phải áp dụng quy tắc dự phòng đã định.

~~~sql
WITH daily (
    business_date, evaluated_rows, failed_rows, unknown_rows, state
) AS (
    VALUES
        (DATE '2026-12-02', 1000, 2, 0, 'FINAL'),
        (DATE '2026-12-03', 1000, 4, 0, 'FINAL'),
        (DATE '2026-12-04', 1000, 3, 0, 'FINAL'),
        (DATE '2026-12-05', 1000, 5, 0, 'FINAL'),
        (DATE '2026-12-06', 1000, 4, 0, 'FINAL'),
        (DATE '2026-12-07', 1000, 3, 0, 'FINAL'),
        (DATE '2026-12-08', 1000, 3, 0, 'FINAL'),
        (DATE '2026-12-09', 2000, 24, 0, 'FINAL')
),
rates AS (
    SELECT
        business_date, evaluated_rows, failed_rows,
        unknown_rows, state,
        1000.0 * failed_rows / NULLIF(evaluated_rows, 0)
            AS failed_per_1000
    FROM daily
    WHERE evaluated_rows >= failed_rows
      AND failed_rows >= 0
),
baseline AS (
    SELECT *
    FROM rates
    WHERE business_date >= DATE '2026-12-02'
      AND business_date < DATE '2026-12-09'
      AND state = 'FINAL'
      AND evaluated_rows >= 100
),
baseline_center AS (
    SELECT
        COUNT(*) AS baseline_days,
        percentile_cont(0.5) WITHIN GROUP (
            ORDER BY failed_per_1000::double precision
        ) AS median_per_1000
    FROM baseline
),
baseline_mad AS (
    SELECT
        percentile_cont(0.5) WITHIN GROUP (
            ORDER BY ABS(
                b.failed_per_1000::double precision
                - c.median_per_1000
            )
        ) AS mad_per_1000
    FROM baseline AS b
    CROSS JOIN baseline_center AS c
),
current_day AS (
    SELECT * FROM rates
    WHERE business_date = DATE '2026-12-09'
),
previous_day AS (
    SELECT * FROM rates
    WHERE business_date = DATE '2026-12-08'
      AND state = 'FINAL'
),
evaluated AS (
    SELECT
        t.failed_rows,
        t.evaluated_rows,
        t.failed_per_1000 AS current_per_1000,
        p.failed_per_1000 AS previous_per_1000,
        c.baseline_days,
        c.median_per_1000,
        m.mad_per_1000,
        CASE
            WHEN c.baseline_days >= 7
             AND m.mad_per_1000 > 0
             AND t.evaluated_rows >= 100
            THEN c.median_per_1000
                 + 3.0 * 1.4826 * m.mad_per_1000
            ELSE NULL
        END AS dynamic_upper
    FROM current_day AS t
    CROSS JOIN previous_day AS p
    CROSS JOIN baseline_center AS c
    CROSS JOIN baseline_mad AS m
)
SELECT
    failed_rows, evaluated_rows,
    ROUND(current_per_1000::numeric, 2) AS current_per_1000,
    ROUND(previous_per_1000::numeric, 2) AS previous_per_1000,
    ROUND(median_per_1000::numeric, 2) AS baseline_median,
    ROUND(mad_per_1000::numeric, 2) AS baseline_mad,
    ROUND(dynamic_upper::numeric, 2) AS dynamic_upper,
    CASE WHEN failed_rows > 10
        THEN 'ALERT' ELSE 'OK' END AS count_alert,
    CASE WHEN current_per_1000 > 10
        THEN 'ALERT' ELSE 'OK' END AS fixed_rate_alert,
    CASE WHEN previous_per_1000 IS NULL
               OR previous_per_1000 <= 0
        THEN 'UNKNOWN'
        WHEN current_per_1000 > 1.5 * previous_per_1000
        THEN 'ALERT' ELSE 'OK' END AS relative_alert,
    CASE WHEN dynamic_upper IS NULL
        THEN 'UNKNOWN'
        WHEN current_per_1000 > dynamic_upper
        THEN 'ALERT' ELSE 'OK' END AS dynamic_alert
FROM evaluated;
~~~

Kết quả mong đợi:

| failed_rows | evaluated_rows | current_per_1000 | previous_per_1000 | baseline_median | baseline_mad | dynamic_upper | count_alert | fixed_rate_alert | relative_alert | dynamic_alert |
|---:|---:|---:|---:|---:|---:|---:|---|---|---|---|
| 24 | 2.000 | 12,00 | 3,00 | 3,00 | 1,00 | 7,45 | ALERT | ALERT | ALERT | ALERT |

**Cần làm rõ khi dùng dữ liệu thật:**

1. **evaluated_rows** là số bản ghi đã có kết quả PASS/FAIL. **unknown_rows** phải được báo thêm trong dashboard để không che độ phủ thấp; không được tự động tính UNKNOWN là “không lỗi”.
2. Cửa sổ được xác định bằng **event time, múi giờ, thời điểm chốt và phiên bản nguồn** trước khi tạo bảng thống kê ngày. Trong truy vấn mẫu, các dữ liệu đó đã được tổng hợp sẵn.
3. **Baseline không chứa ngày hiện tại**, chỉ lấy kết quả **FINAL** với đủ số dòng và cùng định nghĩa. Nếu so với một ngày trước nhưng thiếu ngày đó, truy vấn minh họa sẽ không trả dòng; sản xuất nên dùng LEFT JOIN và trạng thái **UNKNOWN**.
4. Trường hợp **MAD = 0**, quy tắc trả UNKNOWN để tránh biến ngưỡng bất thường thành 0 hoặc ngưỡng quá sát nền. Có thể dùng ngưỡng tuyệt đối dự phòng, mô hình nhị thức hoặc yêu cầu điều tra, tùy quy trình.
5. **>** khác **>=**: tỷ lệ bằng đúng ngưỡng trong ví dụ **không** phát cảnh báo. Phải giữ quy tắc so sánh nhất quán trong SQL, Java và dashboard.
6. Nếu một kỳ có ít mẫu hoặc mức UNKNOWN tăng mạnh, **tỷ lệ lỗi thấp không đồng nghĩa chất lượng tốt**; có thể thiếu bằng chứng để đánh giá.

Đối với các tập dữ liệu bị cập nhật hoặc xóa, cần snapshot/CDC hoặc bảng phiên bản để tái lập baseline tại thời điểm ra cảnh báo. SQL trên chỉ minh họa một tập dữ liệu bất biến đã được tổng hợp theo ngày.

## 9. Thực hành Java 17: cùng dữ liệu và quyết định cảnh báo

Java có thể xử lý cùng ba mô hình một cách rõ ràng. Ví dụ sau lưu dữ liệu theo ngày, tính median/MAD với dữ liệu đã sắp xếp và chỉ phát kết quả động khi đủ **7 kỳ FINAL**, mỗi kỳ có ít nhất **100 bản ghi**, MAD > 0.

~~~java
import java.time.LocalDate;
import java.util.List;
import java.util.Locale;
import java.util.Arrays;

public final class ThresholdExample {

    record DailyMetric(
        LocalDate day, int evaluated, int failed, boolean isFinal
    ) {
        double failuresPer1000() {
            if (evaluated <= 0 || failed < 0 || failed > evaluated) {
                throw new IllegalArgumentException("Invalid counts");
            }
            return 1000.0 * failed / evaluated;
        }
    }

    static double median(double[] data) {
        if (data.length == 0) {
            throw new IllegalArgumentException("Empty baseline");
        }
        double[] copy = Arrays.copyOf(data, data.length);
        Arrays.sort(copy);
        int n = copy.length;
        return (n % 2 == 1)
            ? copy[n / 2]
            : (copy[n / 2 - 1] + copy[n / 2]) / 2.0;
    }

    public static void main(String[] args) {
        List<DailyMetric> history = List.of(
            new DailyMetric(LocalDate.of(2026, 12, 2), 1000, 2, true),
            new DailyMetric(LocalDate.of(2026, 12, 3), 1000, 4, true),
            new DailyMetric(LocalDate.of(2026, 12, 4), 1000, 3, true),
            new DailyMetric(LocalDate.of(2026, 12, 5), 1000, 5, true),
            new DailyMetric(LocalDate.of(2026, 12, 6), 1000, 4, true),
            new DailyMetric(LocalDate.of(2026, 12, 7), 1000, 3, true),
            new DailyMetric(LocalDate.of(2026, 12, 8), 1000, 3, true)
        );
        DailyMetric current = new DailyMetric(
            LocalDate.of(2026, 12, 9), 2000, 24, true);

        double currentRate = current.failuresPer1000();
        double previousRate = history.get(6).failuresPer1000();

        boolean countAlert = current.failed() > 10;
        boolean fixedRateAlert = currentRate > 10.0;
        boolean relativeAlert = previousRate > 0
            && currentRate > 1.5 * previousRate;

        double[] baseline = history.stream()
            .filter(DailyMetric::isFinal)
            .filter(d -> d.day().isBefore(current.day()))
            .filter(d -> d.evaluated() >= 100)
            .mapToDouble(DailyMetric::failuresPer1000)
            .toArray();

        // Quy ước: 7 ngày liên tiếp trước ngày hiện tại đã được
        // đưa vào history. Cần kiểm tra đủ ngày ở hệ thống thật.
        if (baseline.length < 7 || current.evaluated() < 100) {
            System.out.println("Dynamic threshold: UNKNOWN");
            return;
        }

        double center = median(baseline);
        double[] deviations = Arrays.stream(baseline)
            .map(rate -> Math.abs(rate - center))
            .toArray();
        double mad = median(deviations);

        if (mad == 0.0) {
            System.out.println("Dynamic threshold: UNKNOWN (MAD=0)");
            return;
        }

        double dynamicUpper = center + 3.0 * 1.4826 * mad;
        boolean dynamicAlert = currentRate > dynamicUpper;

        System.out.printf(Locale.ROOT,
            "current=%.2f previous=%.2f median=%.2f " +
            "MAD=%.2f dynamicUpper=%.2f%n",
            currentRate, previousRate, center, mad, dynamicUpper);
        System.out.printf(Locale.ROOT,
            "count=%s fixed=%s relative=%s dynamic=%s%n",
            countAlert, fixedRateAlert, relativeAlert, dynamicAlert);
    }
}
~~~

Kết quả mong đợi:

~~~text
current=12.00 previous=3.00 median=3.00 MAD=1.00 dynamicUpper=7.45
count=true fixed=true relative=true dynamic=true
~~~

Đối với hệ thống thật, lớp dữ liệu ngày nên có **run_id, source_snapshot, metric_version, business_timezone, window_start/end, evaluated_at, status** và số PASS/FAIL/UNKNOWN; không chỉ một mảng double. Khi muốn tính theo cùng thứ trong tuần, các ngày baseline phải được chọn theo lịch nghiệp vụ, không chỉ lấy bảy bản ghi gần nhất.

Truy vấn SQL và mã Java minh họa tỷ lệ lỗi đủ lớn để có thể giải thích bằng MAD. Với lỗi hiếm và mẫu nhỏ, dùng tỷ lệ thống kê riêng cho dữ liệu đếm (như mô hình nhị thức) sau khi được chủ dữ liệu và đội phân tích thống nhất, thay vì mặc định thay hệ số k.

## 10. Tùy chỉnh ngưỡng theo chiều chất lượng

| Chiều chất lượng | Chỉ số minh họa | Ngưỡng phù hợp | Lưu ý nghiệp vụ |
|---|---|---|---|
| **Đầy đủ** | % dòng có mọi trường bắt buộc | Tuyệt đối **P >= mục tiêu**; tương đối/động để phát hiện giảm bất thường | Không dùng số liệu có mẫu số 0 để báo đạt |
| **Hợp lệ** | % giá trị đạt miền dữ liệu; số lỗi nghiêm trọng | Tuyệt đối cho bất biến (tiền không âm), động cho biến động tỷ lệ lỗi | Phải giữ riêng lỗi missing và invalid |
| **Chính xác** | % bản ghi khớp chứng từ đã xác minh | Tuyệt đối theo mức rủi ro; kèm coverage; động hỗ trợ giám sát | UNKNOWN do thiếu nguồn chuẩn không được tính là PASS |
| **Nhất quán** | % khớp trạng thái hai hệ thống | Ngưỡng sau thời gian chờ đồng bộ; tương đối theo từng nguồn | Snapshot và mốc tham chiếu không đồng nhất dễ tạo cảnh báo giả |
| **Duy nhất** | Số khóa trùng; % dòng thuộc nhóm trùng | Lỗi trùng giao dịch nghiêm trọng thường cần ngưỡng tuyệt đối **0** | Khóa duy nhất toàn cục phải kiểm tra ngoài cửa sổ ngày |
| **Kịp thời** | % bản ghi đạt SLA; P95 độ trễ | Tuyệt đối theo SLA; động hỗ trợ nhận ra thay đổi vận hành | Phân biệt trễ nạp so với sự kiện trễ và dữ liệu đến sau chốt |

Một loại chỉ số có thể được đánh giá theo hai hướng. Ví dụ **completeness thấp** cần ngưỡng dưới cho pass rate, hoặc ngưỡng trên cho missing rate. Nên chọn một cách biểu diễn thống nhất để tránh dashboard đọc “cao hơn ngưỡng” mà lại báo xấu ở chỉ số này, tốt ở chỉ số khác.

## 11. Chính sách vận hành: cảnh báo có chứng cứ và hành động

Khi đưa ngưỡng vào pipeline, thiết kế một **hợp đồng cảnh báo** gồm:

| Trường | Ví dụ / mục đích |
|---|---|
| **metric_id, rule_version** | Xác định đúng định nghĩa tỷ lệ lỗi |
| **threshold_id, threshold_type, version** | Tuyệt đối/tương đối/động và phiên bản công thức |
| **direction / operator / value** | Upper bound, toán tử > và giá trị ngưỡng |
| **window_start/end, timezone, evaluated_at** | Tập dữ liệu được quan sát tại thời điểm nào |
| **baseline_window, baseline_result_version** | Phạm vi và snapshot dùng để tính ngưỡng lịch sử |
| **numerator, denominator, unknown_count** | Số lỗi, số đủ điều kiện, số chưa thể kết luận |
| **min_sample, min_coverage** | Điều kiện để kết quả đủ tin cậy |
| **severity, owner, action** | Ai được báo, xử lý hoặc tạm dừng pipeline |
| **observed_value, threshold_value, outcome** | Giá trị đo, ngưỡng, ALERT/OK/UNKNOWN |
| **reason_code, incident_id** | Lý do vượt ngưỡng và dấu vết xử lý |

Một chính sách cảnh báo điển hình cần tách:

1. **Kiểm tra chặn cứng:** vi phạm điều kiện quan trọng (ví dụ khóa giao dịch đã thanh toán trùng) có thể chặn phân phối các bản ghi liên quan.
2. **Cảnh báo xu hướng:** tỷ lệ lỗi vượt mốc tương đối hoặc động; tạo ticket điều tra và xem phân bố theo nguồn.
3. **Điều kiện đủ chứng cứ:** chưa đủ mẫu, thiếu lịch sử, thiếu tham chiếu hoặc kỳ còn PROVISIONAL → đánh dấu UNKNOWN hoặc tạm tính; không tự tuyên bố OK.
4. **Giảm nhiễu cảnh báo:** cân nhắc liên tiếp 2–3 cửa sổ vi phạm, mức độ ưu tiên theo tác động, cơ chế *hysteresis* (ngưỡng bật/tắt khác nhau) và thời gian chờ xử lý. Các biện pháp này phải được cấu hình rõ, không che rủi ro nghiêm trọng.
5. **Phản hồi và cải thiện:** điều tra nguồn, xử lý bản ghi lỗi, ghi nguyên nhân, cập nhật quy tắc khi được phê duyệt và kiểm tra lại với dữ liệu đã chốt.

Ví dụ *hysteresis*: bật cảnh báo khi tỷ lệ lỗi **> 1,0%**, chỉ tắt sau khi về **< 0,8%** trong các cửa sổ đủ điều kiện. Khoảng đệm giảm trạng thái bật/tắt liên tục quanh 1%; đây là chính sách vận hành minh họa, không phải một tiêu chuẩn chung.

### 11.1. Kết hợp nhiều ngưỡng mà không gây mâu thuẫn

Có thể áp dụng các mức nghiêm trọng khác nhau:

- **CRITICAL:** vi phạm bất biến nghiêm trọng, như khóa giao dịch bị xử lý thanh toán lặp.
- **HIGH:** tỷ lệ lỗi vượt giới hạn tuyệt đối của hợp đồng dữ liệu.
- **WARNING:** có biến động tương đối hoặc động dù chưa vượt ngưỡng tuyệt đối.
- **UNKNOWN:** chưa đủ độ phủ hoặc lịch sử, cần thu thập thêm bằng chứng.

Nếu nhiều điều kiện cùng kích hoạt, một sự cố có thể gộp các tín hiệu vào **một incident có lý do chi tiết**, thay vì gửi ba cảnh báo giống nhau từ ba loại ngưỡng. Không nên để ngưỡng động cao bất thường tự ghi đè một giới hạn tuyệt đối bắt buộc.

## 12. Trường hợp cần tránh dùng ngưỡng động máy móc

**Baseline bị nhiễm lỗi:** nếu sự cố kéo dài vài tuần, dữ liệu lỗi trở thành “bình thường”, ngưỡng động tăng lên. Giải pháp là duy trì **hard limit** và gắn nhãn loại trừ các kỳ đã được điều tra xác nhận là incident khỏi baseline khi chính sách cho phép.

**Mẫu quá nhỏ:** 1 lỗi trên 10 dòng là 10%, còn 1 lỗi trên 100.000 dòng là 0,001%; không so sánh xu hướng mà bỏ qua mẫu số. Sử dụng cỡ mẫu tối thiểu và phương pháp thống kê phù hợp với dữ liệu đếm.

**Tỷ lệ nền bằng 0:** ngưỡng tương đối chia cho 0, còn MAD có thể bằng 0. Trả UNKNOWN hoặc dùng phương án dự phòng có quy tắc rõ, không báo tăng “vô cực” rồi đưa ra quyết định tự động.

**Có mùa vụ:** mỗi ngày đầu tháng có thêm batch đối soát và số lỗi/khối lượng tăng; so với ngày bất kỳ dễ cảnh báo giả. Tính baseline cho **những cửa sổ có điều kiện tương đồng**.

**Thay đổi quy tắc:** khi đổi định nghĩa “hợp lệ” hoặc cách chuẩn hóa dữ liệu, tỷ lệ lỗi có thể đổi mạnh dù dữ liệu gốc giống hệt. Thời điểm đó cần phiên bản metric và baseline mới hoặc một phép chuyển đổi đã được kiểm chứng.

**Dữ liệu đến muộn/backfill:** nếu mỗi lần chạy lại cập nhật các kỳ lịch sử, ngưỡng ngày hôm qua không còn tái lập được. Lưu **source_snapshot_id**, trạng thái FINAL và **baseline_version** đã dùng cho alert.

**Dữ liệu kiểm thử và dữ liệu sản xuất trộn lẫn:** phân bố của môi trường staging không đại diện cho production. Đặt tập áp dụng theo đúng hệ thống, nghiệp vụ và tenant cần đo.

**P95/P99 được tính từ ít quan sát:** đuôi phân bố dễ biến động. Nên báo số mẫu, thuật toán percentile, khoảng tin cậy hoặc giới hạn tối thiểu phù hợp; không dùng duy nhất P99 từ 10 dòng để dừng pipeline.

## 13. Bài tập ứng dụng

Nhóm quản trị dữ liệu giám sát **tỷ lệ bản ghi thiếu mã kho** trong luồng nhập hàng; mỗi ngày có khoảng 1.000–3.000 dòng đã chốt. Chính sách thử nghiệm:

- Ngưỡng tuyệt đối: cảnh báo khi **missing_rate > 2%**.
- Ngưỡng tương đối: cảnh báo khi **missing_rate > 2 × missing_rate của ngày trước**.
- Ngưỡng động: lấy trung vị cộng **3 × 1,4826 × MAD** từ 7 ngày FINAL liền trước với cùng định nghĩa.
- Chỉ phát cảnh báo tỷ lệ nếu có ít nhất 100 bản ghi được kiểm tra; thiếu lịch sử hoặc baseline không xác định thì ghi UNKNOWN cho phép so sánh tương ứng.

Một số liệu minh họa: hôm qua có **10 bản ghi thiếu trên 1.000** (1%); hôm nay có **45 bản ghi thiếu trên 1.500** (3%). Bảy tỷ lệ lịch sử trước hôm nay theo % là **0,8; 1,0; 1,0; 1,2; 1,0; 1,4; 1,0**.

**Yêu cầu**

1. Tính missing_rate hôm nay và chênh lệch **điểm phần trăm** so với hôm qua.
2. Tính mức tăng **tương đối** và hệ số thay đổi.
3. Cả hai loại ngưỡng tuyệt đối và tương đối có kích hoạt không? Giải thích toán tử.
4. Tính trung vị, MAD và ngưỡng động cho bảy ngày lịch sử; ngưỡng động có bị vượt không?
5. Nếu ngày hôm qua có **0 dòng được đánh giá**, nên báo điều gì với ngưỡng tương đối?
6. Nếu quá nửa số ngày lịch sử đều có tỷ lệ thiếu mã kho bằng 0 và MAD = 0, hãy đề xuất cách xử lý.
7. Kể ít nhất **sáu thông tin** cần lưu để sau một tháng có thể tái hiện lý do cảnh báo của hôm nay.

### Đáp án gợi ý

1. **45/1.500 = 3%**; cao hơn **2 điểm phần trăm** so với 1%.
2. \((3\%-1\%)/1\% \times 100\%=200\%\): tăng tương đối **200%**, tức **gấp 3 lần**.
3. **Có cả hai**: 3% > 2%, và 3% > 2 × 1% = 2%. Nếu bằng đúng 2% thì với toán tử **>** sẽ không kích hoạt.
4. Bảy tỷ lệ sắp xếp: **0,8; 1,0; 1,0; 1,0; 1,0; 1,2; 1,4** nên **median = 1,0%**. Độ lệch tuyệt đối: **0,2; 0; 0; 0,2; 0; 0,4; 0**, sắp xếp cho **MAD = 0**. Theo chính sách bài học, ngưỡng động **chưa đủ điều kiện áp dụng (UNKNOWN)** vì MAD = 0; **không** tự dùng median làm ngưỡng động rồi kết luận ngày hôm nay vi phạm theo mô hình này.
5. Mẫu số hôm qua bằng 0 → tỷ lệ hôm qua là **N/A**, nên phép so sánh tương đối là **UNKNOWN**. Vẫn có thể áp dụng giới hạn tuyệt đối nếu hôm nay đủ mẫu.
6. Dùng hard limit theo nghiệp vụ, áp dụng ngưỡng sàn có lý do, mở rộng/tách lịch sử phù hợp hoặc chuyển sang mô hình đếm/tỷ lệ nhị thức có kiểm chứng. Không tự thay MAD = 0 bằng một giá trị tùy ý không được phê duyệt.
7. Ít nhất: **metric_id, metric_version, threshold_type, threshold_version, source_snapshot, window_start, window_end, evaluated_at, timezone, numerator, denominator, baseline_window, baseline_version, operator, observed_value, threshold_value, outcome, rule_version, owner**.

Ở câu 4, MAD = 0 là trường hợp có chủ đích để người học thực hành **xử lý đường biên của thuật toán**. Một mô hình ngưỡng động hoàn chỉnh phải có chính sách dự phòng hoặc phép đo khác đã được kiểm chứng, thay vì biến mọi độ lệch khác 0 thành cảnh báo.

## 14. Ghi nhớ

- **Ngưỡng tuyệt đối** bảo vệ giới hạn cố định và điều kiện cứng; **ngưỡng tương đối** phát hiện thay đổi so với mốc; **ngưỡng động** nhận diện thay đổi so với phân bố lịch sử.
- **Điểm phần trăm** khác **phần trăm thay đổi tương đối**. Luôn nêu mẫu số, đơn vị, hướng so sánh và toán tử.
- Không chọn ngưỡng chỉ bằng cảm giác hoặc vì dashboard mặc định có một con số. Liên hệ mốc với **rủi ro, SLA, chi phí lỗi, dữ liệu lịch sử, độ phủ và cỡ mẫu**.
- Với **thiếu lịch sử, mẫu số bằng 0 hoặc không đủ bằng chứng**, phải trả kết quả chưa thể kết luận hoặc dùng phương án dự phòng rõ ràng.
- Một hệ thống DATA_QUALITY tốt kết hợp **quy tắc kiểm tra từng bản ghi**, **ngưỡng giám sát có phiên bản**, **SQL/Java tái lập được**, và **quy trình xử lý ngoại lệ** để cải thiện chất lượng thực tế thay vì chỉ phát cảnh báo.
