# Phân biệt snapshot metric, flow metric và chỉ số tích lũy

> **Chương:** Chỉ số và KPI  
> **Phạm vi:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Ba câu hỏi thời gian đằng sau một chỉ số

Khi người quản lý hỏi “Hiện có bao nhiêu hợp đồng thuê?”, “Tháng này phát sinh bao nhiêu hợp đồng?” hoặc “Từ đầu năm đến nay đã phát sinh bao nhiêu hợp đồng?”, cả ba câu đều nhắc đến **số hợp đồng** nhưng có ý nghĩa khác nhau:

- **Snapshot metric (chỉ số tại một thời điểm):** *Tại thời điểm xác định, đang có bao nhiêu?* Ví dụ: số hợp đồng còn hiệu lực ngay cuối ngày 30/6.
- **Flow metric (chỉ số phát sinh trong khoảng thời gian):** *Trong một khoảng xác định, đã phát sinh bao nhiêu?* Ví dụ: số hợp đồng được kích hoạt trong tháng 6.
- **Cumulative metric (chỉ số tích lũy/lũy kế):** *Từ mốc gốc đến thời điểm hiện tại, tổng đã phát sinh là bao nhiêu?* Ví dụ: số hợp đồng được kích hoạt từ ngày 1/1 đến hết ngày 30/6.

Chọn sai loại chỉ số dẫn đến sai công thức, sai phép cộng và sai diễn giải. Cộng số hợp đồng đang hoạt động cuối mỗi ngày để gọi là “tổng hợp đồng trong tháng” sẽ đếm lặp nhiều lần cùng một hợp đồng. Ngược lại, chỉ nhìn số hợp đồng đang hoạt động cuối tháng có thể che giấu lượng lớn hợp đồng mới và hợp đồng kết thúc trong tháng.

| Đặc điểm | Snapshot | Flow | Cumulative |
| --- | --- | --- | --- |
| Câu hỏi | **Đang có bao nhiêu tại thời điểm \(t\)?** | **Đã xảy ra bao nhiêu trong \([a,b)\)?** | **Đã xảy ra bao nhiêu từ mốc \(t_0\) đến \(t\)?** |
| Chiều thời gian | Một mốc được định nghĩa rõ | Một khoảng có đầu và cuối | Một khoảng kéo dài từ mốc gốc cố định |
| Ví dụ | Hợp đồng còn hiệu lực cuối tháng | Hợp đồng kích hoạt trong tháng | Hợp đồng kích hoạt từ đầu năm |
| Dạng thường thấy | Số dư, tồn kho, quy mô đang hoạt động | Sự kiện, giao dịch, doanh thu phát sinh | Tổng chạy, year-to-date (YTD), số sự kiện kể từ khởi đầu |
| Cộng theo thời gian? | **Không** cộng các snapshot liên tiếp | Có thể cộng nếu khoảng **không trùng** và sự kiện được đếm một lần | Không cộng các mốc lũy kế; tính từ các dòng phát sinh hoặc từ chênh lệch lũy kế |
| Cộng theo nhóm? | Có thể, nếu nhóm loại trừ nhau và cùng mốc | Có thể, nếu không đếm trùng sự kiện | Có thể với tổng số sự kiện thuộc nhóm rời nhau; cần cẩn thận với người dùng duy nhất |
| Ví dụ quyết định | Cần bao nhiêu nhân sự hỗ trợ hiện tại? | Tháng này tải công việc tăng ra sao? | Tiến độ thực hiện chỉ tiêu năm đến đâu? |

Điểm cần nhớ: **“snapshot”, “flow” và “cumulative” mô tả bản chất phép đo theo thời gian, không phụ thuộc tên biểu đồ**. Một dashboard có thể hiển thị ba thẻ KPI trông giống nhau nhưng phải đọc chúng bằng ba quy tắc khác nhau.

## 2. Snapshot metric: trạng thái tại một thời điểm

**Snapshot** mô tả mức đang tồn tại tại một thời điểm hoặc thời điểm chốt. Các ví dụ:

- Số hợp đồng thuê **đang hiệu lực** vào thời điểm chốt cuối ngày.
- Số sản phẩm **đang sẵn cho thuê** lúc 08:00.
- Số dư công nợ **chưa thanh toán** tại cuối tháng.
- Giá trị tồn kho và số lượng yêu cầu hỗ trợ **đang mở** tại một mốc.
- Doanh thu định kỳ hằng tháng (MRR) **đang có hiệu lực** tại ngày chốt, theo định nghĩa hợp đồng và kế toán áp dụng.

Ký hiệu \(S(t)\) là số hợp đồng hiệu lực tại mốc \(t\). Mỗi hợp đồng đang hoạt động đóng góp **một đơn vị** vào snapshot đó, cho dù đã bắt đầu từ một ngày hay một năm trước.

### Một snapshot cần định nghĩa gì?

1. **Trạng thái hợp lệ:** “đang hoạt động” có bao gồm hợp đồng tạm ngưng, quá hạn hay đang chờ nhận hàng không?
2. **Mốc chốt và múi giờ:** “cuối ngày” là cuối ngày theo múi giờ nào?
3. **Thời điểm hiệu lực:** dùng lúc nghiệp vụ thực sự có hiệu lực hay lúc hệ thống nhận được bản ghi?
4. **Đơn vị đếm:** hợp đồng, người dùng có hợp đồng, đơn vị tài sản hay giá trị tiền?
5. **Quy tắc bản ghi trùng/chỉnh sửa:** một hợp đồng có thể thay đổi trạng thái nhiều lần; lấy trạng thái hợp lệ tại mốc, không lấy trạng thái hiện tại để áp ngược về quá khứ.

Cách dễ hiểu nhất là coi snapshot như **ảnh chụp công việc đang dở tại một mốc thời gian**. Có thể đo cùng đại lượng ở nhiều mốc để vẽ xu hướng, nhưng các giá trị đó không phải những sự kiện độc lập.

### Tính cộng được của snapshot

Giả sử cuối ba ngày liên tiếp có 120, 125 và 130 hợp đồng đang hoạt động. Phép cộng \(120+125+130=375\) **không** có nghĩa có 375 hợp đồng khác nhau. Nhiều hợp đồng được tính ở cả ba ngày.

Các phép tổng hợp hợp lệ có thể là:

- **Chốt cuối kỳ:** lấy snapshot tại mốc chốt cuối tháng.
- **Trung bình theo thời gian:** lấy trung bình số hợp đồng đang hoạt động qua ngày để ước lượng tải công việc thông thường; nếu thời điểm đo không cách đều, cần trung bình có trọng số theo thời gian.
- **Cực đại/cực tiểu:** xem tải đỉnh hoặc mức thấp nhất.
- **Chênh lệch snapshot:** tính số hợp đồng đang hoạt động tăng/giảm giữa hai mốc.

Snapshot được gọi là **semi-additive (cộng được một phần)**: có thể cộng qua các nhóm loại trừ nhau ở *cùng một thời điểm*, nhưng không cộng trực tiếp dọc trục thời gian.

> **Lưu ý:** Chỉ số “số người dùng hoạt động trong 30 ngày gần nhất” (MAU/active users over rolling 30 days) là số người dùng **duy nhất có hành động trong một cửa sổ thời gian**; nó không phải stock hợp đồng tại một thời điểm theo nghĩa đơn giản. Một chỉ số được cập nhật hằng ngày vẫn có thể đo hoạt động trong **khoảng** 30 ngày. Cần xem định nghĩa nghiệp vụ, không suy loại KPI chỉ từ việc nó được “chụp” hằng ngày.

## 3. Flow metric: phát sinh trong một khoảng thời gian

**Flow** đo những gì đã **xảy ra** trong một kỳ:

- Số hợp đồng được kích hoạt mới trong tháng.
- Số hợp đồng hết hạn/chấm dứt trong tháng.
- Số đơn thuê hoàn tất và doanh thu được ghi nhận trong tuần.
- Số yêu cầu hỗ trợ được tạo hoặc giải quyết mỗi ngày.
- Số giờ giao hàng hoặc chi phí phát sinh trong một khoảng.

Nếu \(A[a,b)\) là số hợp đồng kích hoạt trong khoảng từ \(a\) (bao gồm) đến \(b\) (không bao gồm), thì đây là **tổng sự kiện phát sinh**, khác số hợp đồng đang hiệu lực ở \(b\).

Một số flow như số sự kiện hay doanh thu có thể **cộng theo những khoảng không chồng lấn**:

\[
A[\text{tháng 5}]+\ A[\text{tháng 6}]
=A[\text{tháng 5 và tháng 6}]
\]

nếu đơn vị, định nghĩa và quy tắc ghi nhận không đổi, và một sự kiện chỉ xuất hiện đúng một lần. Với flow đo **số người dùng duy nhất trong kỳ**, không cộng trực tiếp số người dùng duy nhất từng ngày thành số người dùng duy nhất trong tháng vì một người có thể hoạt động ở nhiều ngày.

### Cách đặt cửa sổ và đơn vị

Ghi rõ cả hai đầu kỳ. Ví dụ theo giờ Việt Nam:

- Tháng 5: từ **00:00 ngày 01/05/2026** đến **trước 00:00 ngày 01/06/2026**.
- Tháng 6: từ **00:00 ngày 01/06/2026** đến **trước 00:00 ngày 01/07/2026**.

Ký hiệu nhất quán là khoảng **nửa mở** \([a,b)\): bao gồm đầu, loại trừ cuối. Nhờ đó, sự kiện xảy ra chính xác tại 00:00 ngày 1/6 chỉ được tính ở tháng 6.

Nếu theo dõi “lượt kích hoạt/ngày”, đơn vị là **hợp đồng/ngày** khi nói về tốc độ bình quân, còn “số lượt kích hoạt trong ngày 30/6” là **hợp đồng trong một ngày**. Phải thể hiện rõ kỳ đo nếu so báo cáo hằng ngày với hằng tháng; lượng flow trong 31 ngày thường cao hơn lượng trong 28 ngày ngay cả khi tốc độ bình quân không đổi.

**Không nhầm flow với tốc độ (rate):** 410 hợp đồng kích hoạt trong tháng là *số lượng flow*. Nếu chia 30 ngày ta được khoảng 13,67 hợp đồng/ngày, một **tốc độ bình quân**. Nếu chia cho 1.250 hợp đồng tồn đầu tháng, ta tạo ra một tỷ lệ khác với ý nghĩa nghiệp vụ cần giải thích riêng, không thể mặc nhiên gọi là tỷ lệ tăng trưởng.

## 4. Cumulative metric: tổng phát sinh kể từ mốc gốc

**Cumulative** là phép tổng hợp theo thời gian từ một mốc bắt đầu. Với số hợp đồng kích hoạt mới \(A_k\) theo tháng:

\[
C(t)=C(t_0)+\sum_{k=t_0}^{t} A_k.
\]

Nếu tính lại từ đầu năm và chưa có giá trị tích lũy tại mốc đầu năm thì \(C(t_0)=0\); nếu bắt đầu xem dữ liệu từ giữa năm, phải bổ sung **giá trị lũy kế trước đoạn dữ liệu hiện có**.

Những cách đo thường gặp:

- **MTD:** lũy kế từ đầu tháng đến ngày báo cáo.
- **QTD:** lũy kế từ đầu quý đến ngày báo cáo.
- **YTD:** lũy kế từ đầu năm đến ngày báo cáo.
- **Life-to-date:** lũy kế từ khi bắt đầu vận hành đến ngày báo cáo.

Lũy kế số sự kiện không âm thường **không giảm** khi giữ nguyên dữ liệu và mốc gốc. Tuy nhiên, số liệu có thể được **điều chỉnh hồi tố** vì hủy giao dịch, hoàn tiền, ghi nhận muộn, sửa dữ liệu hoặc thay đổi định nghĩa. **Lũy kế chênh lệch ròng** (ví dụ doanh thu trừ hoàn tiền) cũng có thể giảm vì có khoản âm.

### Lũy kế khác rolling window

- **YTD hợp đồng mới đến 30/6:** tổng hợp đồng kích hoạt từ 01/01 đến hết 30/6.
- **Hợp đồng mới 30 ngày gần nhất:** chỉ tính các sự kiện trong **30 ngày lùi từ mốc báo cáo**, những ngày cũ sẽ rời cửa sổ khi thời gian tiến lên.

Cả hai đều trả lời một câu hỏi theo kỳ, nhưng **YTD giữ mốc gốc cố định**, còn **rolling window có hai đầu cùng dịch chuyển**. Một rolling total có thể giảm do dữ liệu cũ rời cửa sổ ngay cả khi mỗi ngày vẫn phát sinh sự kiện mới.

### Tích lũy những gì có thể cộng?

Với dòng sự kiện đếm riêng lẻ, có thể dùng phép cộng chạy theo kỳ. Nhưng lũy kế **số người dùng duy nhất** phải tính **distinct trên toàn bộ khoảng**, không cộng số distinct từng tháng:

- Tháng 5 có 120 người thuê, tháng 6 có 150 người thuê.
- Nếu có 40 người thuê ở **cả hai tháng**, số người thuê duy nhất trong hai tháng là \(120+150-40=230\), **không phải 270**.

Với tỷ lệ, phần trăm và trung bình, không được “lũy kế” bằng cách cộng phần trăm từng tháng. Phải tính lại từ **tổng tử số và tổng mẫu số phù hợp**, hoặc dùng mô hình trọng số đúng định nghĩa.

## 5. Tình huống xuyên suốt: hợp đồng cho thuê trong tháng 5 và 6

Giả sử đội vận hành một nền tảng cho thuê muốn theo dõi:

1. Có bao nhiêu hợp đồng **đang hiệu lực** ở cuối mỗi tháng?
2. Trong mỗi tháng có bao nhiêu hợp đồng **kích hoạt** và **kết thúc**?
3. Từ **đầu năm 2026** đã kích hoạt tất cả bao nhiêu hợp đồng?

**Toàn bộ số liệu sau là giả định để học tập**, không lấy từ hệ thống thực tế. Giả sử một hợp đồng chỉ có một lần kích hoạt và một lần kết thúc, không được mở lại; không có điều chỉnh ngoài các sự kiện đó; một thời điểm nghiệp vụ được dùng nhất quán theo giờ Việt Nam.

Số hợp đồng đang hiệu lực ngay trước 00:00 ngày 1/5 là **1.200**. Số hợp đồng đã kích hoạt từ 1/1 đến hết 30/4 là **1.450**.

| Kỳ | Snapshot đầu kỳ: hợp đồng hiệu lực | Flow: kích hoạt mới | Flow: kết thúc | Snapshot cuối kỳ: hợp đồng hiệu lực | Kích hoạt lũy kế từ 1/1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Tháng 5/2026 | 1.200 | 340 | 290 | 1.250 | 1.790 |
| Tháng 6/2026 | 1.250 | 410 | 360 | 1.300 | 2.200 |

**Cách đọc ba cột quan trọng:**

- **Snapshot tháng 6:** cuối tháng còn **1.300** hợp đồng hiệu lực. Đây là năng lực hoặc tải đang quản lý tại mốc chốt, không phải số hợp đồng được tạo trong tháng.
- **Flow tháng 6:** phát sinh **410** hợp đồng mới và **360** hợp đồng kết thúc. Hai luồng biến động có thể rất lớn ngay cả khi tồn cuối kỳ tăng ít.
- **Cumulative tháng 6:** từ ngày 1/1 đến hết 30/6 có **2.200** hợp đồng kích hoạt. Không được cộng 1.790 và 2.200 vì hợp đồng đã tích lũy đến tháng 5 được tính lại trong tháng 6.

### Quan hệ stock–flow: phép cân đối bắt buộc

Trong mô hình đơn giản nêu trên:

\[
\text{Tồn cuối kỳ}
=\text{Tồn đầu kỳ}
+\text{Kích hoạt trong kỳ}
-\text{Kết thúc trong kỳ}.
\]

Với tháng 5:

\[
1.200+340-290=\boxed{1.250}.
\]

Với tháng 6:

\[
1.250+410-360=\boxed{1.300}.
\]

Kiểm tra cả hai tháng:

\[
1.300-1.200=(340+410)-(290+360)=100.
\]

Tức **tồn tăng ròng 100 hợp đồng trong hai tháng**, còn **lượng kích hoạt mới trong hai tháng là 750 hợp đồng**. Hai con số khác nhau vì một phần hợp đồng đã kết thúc.

Với hệ thống thực tế có chuyển trạng thái khác, điều chỉnh thủ công, hợp đồng bị chuyển đơn vị quản lý, nhập dữ liệu trễ hoặc thay đổi phạm vi, phương trình tổng quát hơn:

\[
\text{Tồn cuối}
=\text{Tồn đầu}+\text{Luồng vào}-\text{Luồng ra}
+\text{Điều chỉnh ròng}.
\]

Khoản điều chỉnh không nên được dùng như “số bù” tùy tiện cho lỗi dữ liệu. Phải phân loại và kiểm tra nguyên nhân từng loại chênh lệch.

### Tính lũy kế trong cùng ví dụ

Vì đã có 1.450 hợp đồng kích hoạt trước tháng 5:

\[
C_{\text{cuối tháng 5}}=1.450+340=\boxed{1.790}
\]

\[
C_{\text{cuối tháng 6}}=1.790+410=\boxed{2.200}.
\]

Chênh lệch giữa hai mốc lũy kế là **410** hợp đồng, đúng bằng flow kích hoạt tháng 6 trong điều kiện không điều chỉnh lại dữ liệu. **Không thể lấy tồn cuối tháng 6 là 1.300 để suy ra lũy kế kích hoạt 2.200** nếu không có dữ liệu luồng kết thúc và mốc khởi đầu phù hợp.

## 6. Ba kiểu cộng: theo thời gian, theo chiều dữ liệu và theo cohort

### Cộng theo thời gian

| Phép tính | Có hợp lệ? | Vì sao? |
| --- | --- | --- |
| 340 + 410 = 750 hợp đồng kích hoạt tháng 5–6 | **Có** | Hai kỳ không trùng và đếm từng hợp đồng kích hoạt một lần |
| 1.250 + 1.300 = 2.550 “hợp đồng đang hoạt động trong hai tháng” | **Không** | Snapshot trùng nhiều hợp đồng giữa hai mốc |
| 2.200 − 1.790 = 410 hợp đồng kích hoạt tháng 6 | **Có điều kiện** | Mốc gốc, định nghĩa và dữ liệu lũy kế nhất quán; không có điều chỉnh hồi tố |
| 1.790 + 2.200 = 3.990 hợp đồng lũy kế hai tháng | **Không** | Dữ liệu tích lũy ở tháng 6 đã chứa tháng 5 |
| Trung bình snapshot cuối tháng 5 và 6 = 1.275 | **Chỉ mô tả trung bình hai mốc chốt** | Không đại diện chính xác cho **tồn trung bình mỗi ngày** |

Nếu cần **số hợp đồng hiệu lực trung bình trong tháng** để hoạch định nhân lực, cần snapshot hằng ngày hoặc dữ liệu biến động đủ chi tiết để ước lượng trung bình theo thời gian. Chỉ có snapshot cuối tháng thường không đủ.

### Cộng theo nhóm

Ví dụ cuối tháng 6 có 800 hợp đồng ở vùng A và 500 ở vùng B. Nếu mỗi hợp đồng được gán **duy nhất một vùng tại cùng mốc**, snapshot tổng bằng \(800+500=1.300\).

Nếu cùng hợp đồng xuất hiện trong nhiều vùng, hoặc phép đo là số **người duy nhất** hoạt động ở cả hai kênh, không thể cộng số distinct từng vùng rồi gọi là tổng distinct. Khi phải tổng hợp theo nhiều chiều, cần quy định **grain** (độ hạt dữ liệu) và phép cộng hợp lệ của từng chỉ số.

### Cộng theo cohort

Một **cohort** tập hợp đối tượng theo sự kiện khởi đầu, ví dụ hợp đồng được kích hoạt trong tháng 5. Số hợp đồng còn hoạt động sau 30 ngày của cohort tháng 5 là chỉ số theo **độ tuổi cohort**, không phải snapshot tổng toàn hệ thống cuối tháng 5.

Ví dụ hợp đồng kích hoạt ngày 30/5 có thể chưa đủ 30 ngày quan sát ở thời điểm chốt 31/5. Nếu tính tỷ lệ còn hiệu lực sau 30 ngày, chỉ đưa cohort đã đủ cửa sổ quan sát vào mẫu số. Khi gộp tỷ lệ từ các cohort, phải tính theo **tổng tử số/tổng mẫu số phù hợp**, không trung bình tỷ lệ không trọng số khi cỡ mẫu khác nhau.

## 7. Công thức thời gian và cách lưu thời điểm chốt

Trong một hệ thống sự kiện, có thể dùng ký hiệu:

- \(S(t^-)\): tồn ngay **trước** mốc thời gian \(t\).
- \(A[a,b)\): số kích hoạt có thời điểm hiệu lực trong khoảng \([a,b)\).
- \(D[a,b)\): số kết thúc có thời điểm hiệu lực trong khoảng \([a,b)\).

Khi mọi biến động đã được ghi nhận và không có chuyển trạng thái khác:

\[
S(b^-)=S(a^-)+A[a,b)-D[a,b).
\]

Cách ký hiệu này bảo đảm sự kiện xảy ra **đúng 00:00 ngày đầu kỳ** nằm trong flow của kỳ mới và chưa nằm trong snapshot chốt kỳ trước.

Ví dụ:

- Tồn cuối tháng 5: \(S(\text{01/06/2026 00:00}^-)\).
- Kích hoạt tháng 6: \(A[\text{01/06/2026 00:00},\ \text{01/07/2026 00:00})\).
- Tồn cuối tháng 6: \(S(\text{01/07/2026 00:00}^-)\).

Cần thống nhất **múi giờ doanh nghiệp** (ví dụ Asia/Ho_Chi_Minh) và chuyển dữ liệu thời gian trong kho theo quy ước rõ ràng. Thường nên lưu timestamp có múi giờ/UTC và chuyển sang giờ báo cáo khi xác định kỳ. Một bản ghi lúc 23:30 UTC có thể thuộc **ngày hôm sau ở Việt Nam**.

### Event time và ingestion time khác nhau

- **Event time:** lúc hợp đồng thực sự kích hoạt hoặc kết thúc về mặt nghiệp vụ.
- **Ingestion time:** lúc sự kiện đến kho dữ liệu.
- **Processing time:** lúc pipeline chạy và cập nhật bảng KPI.

Khi một hợp đồng thực tế kết thúc ngày 30/6 nhưng dữ liệu chỉ đến kho ngày 2/7, báo cáo June chốt sớm có thể đếm thừa tồn cuối kỳ, thiếu flow kết thúc tháng 6. Cần định nghĩa **độ trễ chấp nhận**, chính sách **chốt số liệu**, cơ chế xử lý dữ liệu đến muộn và cách ghi nhận phiên bản số liệu đã sửa.

Không nên ghi nhãn “kỳ đã chốt” cho báo cáo mà luồng sự kiện còn thiếu rõ ràng.

## 8. Thiết kế bảng dữ liệu để tính đúng ba loại chỉ số

Một mô hình dữ liệu đơn giản cho hợp đồng kích hoạt một lần và kết thúc một lần có thể có:

| Trường | Ý nghĩa | Yêu cầu kiểm tra |
| --- | --- | --- |
| contract_id | Định danh hợp đồng | Không trùng hoặc xác định rõ quy tắc phiên bản |
| activated_at | Mốc bắt đầu hiệu lực | Không rỗng; dùng thời gian nghiệp vụ |
| closed_at | Mốc kết thúc hiệu lực | Có thể rỗng; nếu có, không trước activated_at |
| customer_id | Người ký hoặc bên thuê | Xác định đếm hợp đồng hay người duy nhất |
| asset_id, region_id | Tài sản/vùng quản lý | Có lịch sử thay đổi theo thời gian nếu cần snapshot lịch sử |
| loaded_at | Mốc dữ liệu vào kho | Dùng để kiểm tra sự kiện đến muộn |

### SQL minh họa với PostgreSQL

Giả sử bảng **rental_contracts** có đúng một dòng cho mỗi contract_id, hai cột **activated_at** và **closed_at** kiểu timestamp with time zone, hợp đồng không mở lại và không có loại trạng thái khác. Dùng mốc giờ Việt Nam để tính **tháng 6/2026**:

~~~sql
WITH bounds AS (
    SELECT
        TIMESTAMPTZ '2026-06-01 00:00:00+07' AS t0,
        TIMESTAMPTZ '2026-07-01 00:00:00+07' AS t1
)
SELECT
    COUNT(*) FILTER (
        WHERE c.activated_at < b.t0
          AND (c.closed_at IS NULL OR c.closed_at >= b.t0)
    ) AS snapshot_start,       -- tồn ngay trước 00:00 ngày 1/6
    COUNT(*) FILTER (
        WHERE c.activated_at >= b.t0 AND c.activated_at < b.t1
    ) AS activations_in_month, -- flow kích hoạt tháng 6
    COUNT(*) FILTER (
        WHERE c.closed_at >= b.t0 AND c.closed_at < b.t1
    ) AS closures_in_month,    -- flow kết thúc tháng 6
    COUNT(*) FILTER (
        WHERE c.activated_at < b.t1
          AND (c.closed_at IS NULL OR c.closed_at >= b.t1)
    ) AS snapshot_end          -- tồn ngay trước 00:00 ngày 1/7
FROM rental_contracts AS c
CROSS JOIN bounds AS b;
~~~

Theo quy ước trạng thái hiệu lực trong khoảng \([\text{activated_at},\text{closed_at})\), điều kiện tồn **ngay trước** mốc chốt dùng kích hoạt **nhỏ hơn** mốc chốt và kết thúc **lớn hơn hoặc bằng** mốc chốt. Vì vậy một hợp đồng đóng **chính xác 00:00 ngày 1/7** vẫn được tính trong snapshot cuối ngày 30/6 và luồng đóng của tháng 7. Cách định nghĩa khác vẫn có thể dùng, nhưng **flow và snapshot phải cùng quy ước**.

SQL là minh họa thiết kế, **không** tự kiểm chứng rằng nguồn dữ liệu thực tế đủ các điều kiện nêu trên. Nếu hợp đồng có nhiều lần mở lại, chuyển trạng thái, tạm ngưng hoặc chuyển vùng, cần bảng **lịch sử sự kiện/trạng thái** để tái tạo snapshot theo thời điểm; một trường trạng thái hiện tại sẽ làm sai báo cáo lịch sử.

### Tính cumulative bằng các flow tháng

Nếu đã có bảng flow tháng với các dòng từ đầu năm, có thể dùng hàm cửa sổ:

~~~sql
SELECT
    month_start,
    activated_count,
    SUM(activated_count) OVER (
        PARTITION BY EXTRACT(YEAR FROM month_start)
        ORDER BY month_start
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS activated_ytd
FROM monthly_activations
ORDER BY month_start;
~~~

Truy vấn này đúng khi **mỗi tháng có một dòng**, số liệu được đếm đúng một lần, các tháng trong năm đến kỳ báo cáo đều có mặt hoặc được bổ sung mốc gốc thích hợp, và năm báo cáo bắt đầu ngày 1/1. Nếu bảng chỉ chứa tháng 5 và 6, SUM cửa sổ chỉ cho **lũy kế từ tháng 5**, không thể tự trở thành YTD tháng 6. Hãy bổ sung phần từ tháng 1–4 hoặc số lũy kế đầu kỳ là 1.450 theo ví dụ.

## 9. Python: kiểm tra tồn đầu, flow, tồn cuối và số lũy kế

Một phép kiểm tra quan trọng trong phân tích dữ liệu là **reconciliation** (đối soát). Có thể lập bảng tháng và kiểm tra phương trình stock–flow trước khi làm dashboard hoặc dự báo.

~~~python
import pandas as pd

# Số liệu hoàn toàn giả định.
monthly = pd.DataFrame({
    "month": ["2026-05", "2026-06"],
    "opening_stock": [1200, 1250],
    "activations": [340, 410],
    "closures": [290, 360],
    "reported_closing_stock": [1250, 1300],
})

# Tồn tính từ dòng phát sinh trong tháng.
monthly["expected_closing_stock"] = (
    monthly["opening_stock"]
    + monthly["activations"]
    - monthly["closures"]
)

# Đã có 1.450 hợp đồng kích hoạt từ 1/1 đến hết tháng 4.
activated_before_may = 1450
monthly["activated_ytd"] = (
    activated_before_may + monthly["activations"].cumsum()
)

# Kiểm tra cả đối soát kỳ và liên tục giữa hai tháng.
assert (
    monthly["reported_closing_stock"]
    == monthly["expected_closing_stock"]
).all()
assert (
    monthly.loc[1, "opening_stock"]
    == monthly.loc[0, "reported_closing_stock"]
)
assert monthly["activated_ytd"].tolist() == [1790, 2200]

print(monthly.to_string(index=False))
~~~

Đầu ra kỳ vọng: **tồn cuối lần lượt 1.250 và 1.300**, **kích hoạt lũy kế 1.790 và 2.200**.

Cần hiểu giới hạn: bảng trên là dữ liệu tổng hợp **đã được chuẩn bị**. Đoạn mã giúp phát hiện chênh lệch số học nhưng **không thể phát hiện sự kiện mất, trùng hoặc gán sai kỳ** nếu tất cả các cột cùng sai theo một cách. Vì vậy phải kiểm tra nguồn sự kiện, khóa định danh, trạng thái và thời điểm hiệu lực.

Nếu muốn tính **trung bình tồn hợp đồng** chính xác trong tháng, cần chuỗi snapshot hằng ngày đủ tin cậy hoặc dữ liệu thời điểm mọi hợp đồng thay đổi trạng thái, rồi tính trung bình có trọng số theo khoảng thời gian; không suy từ hai mốc đầu/cuối mà coi như sự thật nếu biến động trong kỳ mạnh.

## 10. Tỷ lệ, trung bình và người dùng duy nhất: các trường hợp dễ nhầm

Ba loại snapshot–flow–cumulative mô tả **chiều thời gian**, còn cách tổng hợp **tỷ lệ** và **distinct** tuân theo những quy tắc riêng.

### Tỷ lệ không cộng được

Giả sử một chiến dịch có hai tháng đo tỷ lệ chuyển đổi:

| Tháng | Người đủ điều kiện | Người chuyển đổi | Tỷ lệ |
| --- | ---: | ---: | ---: |
| Tháng A | 100 | 40 | 40% |
| Tháng B | 300 | 90 | 30% |
| Gộp hai tháng | 400 | 130 | **32,5%** |

Tỷ lệ gộp là:

\[
\frac{40+90}{100+300}=32{,}5\%.
\]

Không phải \((40\%+30\%)/2=35\%\), cũng không thể nói “lũy kế chuyển đổi 70%”. Dữ liệu phải dùng mẫu số phù hợp và tránh một người xuất hiện hai lần nếu mục tiêu là tỷ lệ **người duy nhất**.

### Trung bình theo thời gian phải khớp mục tiêu

Tồn hoạt động trung bình theo ngày khác:

- Tồn vào cuối tháng.
- Trung bình cộng **hai mốc** đầu và cuối tháng.
- Tổng số hợp đồng **từng** hoạt động trong tháng.
- Tổng số **hợp đồng-ngày** (contract-days), một đại lượng phơi nhiễm/tải khác.

Ví dụ một hợp đồng hoạt động 10 ngày đóng góp **10 hợp đồng-ngày**, nhưng chỉ là **một hợp đồng duy nhất**. Nếu chia tổng hợp đồng-ngày cho số ngày quan sát, ta thu được **số hợp đồng hoạt động trung bình theo ngày** trong khoảng, khi dữ liệu bao phủ đầy đủ.

### Count distinct có thể mất tính cộng được

Nếu tổng hợp “khách có giao dịch trong tháng”, một khách mua hai lần chỉ tính một. Nếu khách đó giao dịch trong hai tháng, xuất hiện ở cả hai dòng monthly distinct nhưng chỉ một trong chỉ số distinct hai tháng. Không thể biến dòng monthly distinct thành cumulative distinct bằng SUM đơn giản; cần dùng dữ liệu người–sự kiện hoặc cấu trúc phục vụ distinct đúng quy tắc.

## 11. Chọn đúng loại chỉ số cho quyết định kinh doanh

| Quyết định | Câu hỏi | Chỉ số phù hợp | Lý do |
| --- | --- | --- | --- |
| Phân ca chăm sóc khách hàng | Hiện có bao nhiêu yêu cầu đang mở? | **Snapshot** số ticket mở | Ước lượng tải tồn đọng tại mốc |
| Đánh giá năng suất đội xử lý | Tuần này giải quyết bao nhiêu yêu cầu? | **Flow** ticket đóng trong tuần | Đo lượng công việc đã hoàn thành |
| Theo dõi mục tiêu năm | Từ đầu năm xử lý được bao nhiêu ticket? | **Cumulative** ticket đóng YTD | Đo tiến độ tổng với kế hoạch năm |
| Điều tiết nguồn cung | Cuối ngày còn bao nhiêu tài sản sẵn để thuê? | **Snapshot** tài sản sẵn | Phản ánh năng lực tại mốc |
| Đánh giá tăng trưởng | Tháng này phát sinh bao nhiêu hợp đồng mới? | **Flow** kích hoạt tháng | Đo phát sinh mới trong kỳ |
| Lập dự báo vận hành | Tồn hợp đồng hoạt động tháng sau sẽ là bao nhiêu? | **Dự báo snapshot** dựa trên tồn đầu và flow vào/ra | Kết nối trạng thái và biến động |
| Đánh giá chiến dịch | Chiến dịch làm tăng bao nhiêu hợp đồng kích hoạt? | **Tác động lên flow**, có đối chứng hợp lệ | Phân biệt thay đổi quan sát với hiệu ứng nhân quả |

Không phải KPI nào cũng dùng độc lập. Nếu số ticket đang mở tăng, cần xem cả **flow ticket tạo mới và flow ticket đóng** để chẩn đoán. Nếu flow hợp đồng kích hoạt tăng nhưng snapshot tồn ổn định, có thể các hợp đồng cũng kết thúc nhanh hơn. Nếu cumulative YTD thấp hơn mục tiêu, cần xem **tốc độ flow còn phải đạt** trong các tháng tới trước khi khuyến nghị.

### So sánh với mục tiêu và dự báo

Giả sử mục tiêu cả năm là 5.000 hợp đồng kích hoạt. Đến hết tháng 6 có 2.200 hợp đồng YTD:

\[
\text{Tiến độ mục tiêu năm}=\frac{2.200}{5.000}=44\%.
\]

Đó là **44% mục tiêu năm**, không phải tăng trưởng 44% và cũng không nhất thiết là “chậm 6 điểm phần trăm” so với kế hoạch nếu mục tiêu có mùa vụ. Muốn kết luận nhanh/chậm, hãy so YTD thực tế với **YTD kế hoạch cùng ngày chốt**, hoặc mô hình mùa vụ đã được chấp thuận. Nếu ước lượng lượng hợp đồng cần kích hoạt thêm từ tháng 7 đến 12, tính \(5.000-2.200=2.800\); đó là **flow cần đạt trong tương lai**, có thể chia theo mùa vụ chứ không mặc định đều mỗi tháng.

## 12. Những sai lầm thường gặp trong dashboard

| Dấu hiệu | Sai lầm | Cách sửa |
| --- | --- | --- |
| “Tổng khách hoạt động tháng” được tính bằng SUM(DAU) | Một người hoạt động nhiều ngày bị đếm lặp | COUNT DISTINCT người trong toàn cửa sổ tháng |
| “Tổng tồn kho quý” bằng tổng tồn cuối 3 tháng | Cộng ba snapshot của cùng tài sản | Chọn snapshot cuối quý hoặc bình quân theo thời gian |
| YTD tháng 6 cộng với YTD tháng 5 | Đếm lại dữ liệu từ tháng 1–5 | Lấy YTD cuối tháng 6; hoặc SUM các flow tháng không trùng |
| Chỉ báo tồn tăng 50, nói tạo mới 50 hợp đồng | Nhầm thay đổi tồn ròng với số hợp đồng kích hoạt | Báo cả flow vào 410, flow ra 360 và net +50 |
| Tháng 6 có flow cao hơn tháng 2 nên năng suất tốt hơn | Không điều chỉnh số ngày, công suất hoặc mùa vụ | Bổ sung tốc độ/ngày và ngữ cảnh công suất |
| Lũy kế tỷ lệ bằng SUM phần trăm tháng | Tỷ lệ là đại lượng không cộng được | Gộp tử số và mẫu số đúng đơn vị |
| Tồn lịch sử tính từ status hiện tại | Ghi đè các trạng thái đã xảy ra | Dùng lịch sử hiệu lực/sự kiện để tái tạo mốc |
| Một sự kiện xuất hiện hai lần trong pipeline | Flow và cumulative phóng đại | Dedupe theo event_id/contract_id và semantics |
| Sự kiện 00:00 bị tính cả hai tháng | Cửa sổ đóng ở cả hai đầu | Dùng \([a,b)\), thống nhất timezone |
| Kỳ gần nhất giảm vì chưa đủ dữ liệu | Coi dữ liệu chưa chốt là kết quả thực | Hiển thị độ trễ, data watermark và trạng thái chốt |
| Tỷ lệ tăng dù số lượng tăng ít | Mẫu số thu hẹp hoặc quần thể thay đổi | Báo cả numerator, denominator và quy tắc phân khúc |

Đặc biệt, một KPI **có hình dáng là chuỗi thời gian** không tự nói nó thuộc loại nào. Biểu đồ ngày có thể chứa tồn cuối ngày, giao dịch phát sinh trong ngày, hoặc số tích lũy từ đầu năm. Tên cột, phép tổng hợp và chú giải phải thể hiện rõ.

## 13. Mẫu đặc tả metric để tránh tranh cãi số liệu

Trước khi viết truy vấn hoặc dashboard, nên lập **metric specification** cho mỗi KPI:

~~~text
Tên KPI:
Mục đích kinh doanh / quyết định cần hỗ trợ:
Loại: SNAPSHOT / FLOW / CUMULATIVE
Đơn vị đếm và grain: hợp đồng / người dùng / tài sản / giao dịch
Định nghĩa điều kiện hợp lệ:
Nguồn dữ liệu và khóa định danh:
Trường thời gian nghiệp vụ (event/effective time):
Múi giờ, cutoff, khoảng [start, end):
Mốc bắt đầu tích lũy (nếu CUMULATIVE):
Quy tắc tính distinct và xử lý trùng:
Phép tổng hợp hợp lệ theo thời gian / nhóm:
Quy tắc xử lý hủy, điều chỉnh, trạng thái lịch sử:
Độ trễ dữ liệu, ngày chốt, phiên bản và người sở hữu:
Kiểm tra đối soát (nếu là stock–flow):
Ví dụ một kỳ cụ thể với con số có thể tự tính lại:
~~~

Một bản đặc tả ngắn nhưng rõ giúp các nhóm phân tích, sản phẩm và vận hành có cùng cách hiểu. Khi định nghĩa đổi, ghi phiên bản và thời điểm hiệu lực; so sánh trước/sau phải tính đến thay đổi ấy.

### Đầu ra báo cáo nên ghi như thế nào?

- **Snapshot:** “1.300 hợp đồng đang hiệu lực **cuối ngày 30/06/2026, theo giờ Việt Nam**”.
- **Flow:** “410 hợp đồng **được kích hoạt trong tháng 06/2026**”.
- **Cumulative:** “2.200 hợp đồng **đã được kích hoạt từ 01/01 đến hết 30/06/2026**”.

Cách ghi này tránh nhầm “đang có”, “mới phát sinh” và “đã từng phát sinh”. Nó cũng giúp người đọc nhận ra phép so sánh nào hợp lệ.

## 14. Bài tập thực hành và tự đối chiếu

### Đề bài

Một đội vận hành có các số liệu giả định:

- Ngay trước ngày 01/07/2026, có **500** yêu cầu hỗ trợ đang mở.
- Trong tháng 7 có **240** yêu cầu mới và **210** yêu cầu được đóng.
- Từ đầu năm đến hết tháng 6 có **1.100** yêu cầu đã được tạo mới.
- Không có trường hợp mở lại, xóa, chuyển đơn vị hoặc điều chỉnh ngoài các luồng được nêu.

Hãy trả lời:

1. Số yêu cầu đang mở cuối tháng 7 là **snapshot, flow hay cumulative**? Bằng bao nhiêu?
2. Số yêu cầu mới trong tháng 7 thuộc loại nào?
3. Tổng số yêu cầu được tạo mới từ đầu năm đến hết tháng 7 là loại nào và bằng bao nhiêu?
4. Có được cộng số yêu cầu đang mở cuối tháng 6 và cuối tháng 7 để tìm “tổng số yêu cầu quý 3” không? Vì sao?
5. Nếu ngày 1/8 phát hiện 10 yêu cầu đã đóng vào 31/7 nhưng pipeline chưa ghi nhận, loại chỉ số nào cần xem lại? Nêu cách kiểm tra.

### Tự đối chiếu

1. **Snapshot** cuối tháng 7: \(500+240-210=\boxed{530}\) yêu cầu đang mở, theo quy ước đầu/cuối kỳ đã thống nhất.
2. **Flow** tháng 7: \(\boxed{240}\) yêu cầu mới trong tháng.
3. **Cumulative** từ đầu năm: \(1.100+240=\boxed{1.340}\) yêu cầu được tạo đến hết tháng 7.
4. **Không.** Snapshot cuối tháng 6 và tháng 7 có thể chứa cùng yêu cầu; cộng chúng đếm lặp. “Tổng số yêu cầu trong quý 3” phải định nghĩa là tạo mới trong quý, từng tồn tại trong quý hay tồn tại tại mốc cuối quý.
5. **Flow yêu cầu đóng tháng 7** tăng thêm 10 thành 220; nếu các yêu cầu đã được tính là đang mở do thiếu sự kiện đóng, snapshot cuối tháng 7 phải giảm từ 530 còn **520**. Cumulative **yêu cầu tạo mới** vẫn 1.340, vì sửa dữ liệu về đóng yêu cầu không làm thay đổi dòng tạo mới. Cần xác nhận event time, đối soát và quy tắc chỉnh sửa số đã công bố.

Bài tập cho thấy cùng một sự kiện ghi nhận muộn có thể làm sai flow và snapshot, trong khi cumulative của một **loại sự kiện khác** vẫn giữ nguyên.

## 15. Checklist trước khi công bố KPI

1. **Đặt đúng câu hỏi thời gian:** tại mốc, trong kỳ, hay từ mốc gốc đến nay?
2. **Định nghĩa grain và đơn vị:** hợp đồng, người duy nhất, giao dịch hay tài sản?
3. **Xác nhận cửa sổ và múi giờ:** đầu bao gồm, cuối loại trừ; event time rõ ràng.
4. **Kiểm tra phép cộng:** flow theo khoảng không trùng; snapshot không cộng qua ngày; cumulative không cộng qua các mốc.
5. **Kiểm tra distinct và tỷ lệ:** không cộng người dùng duy nhất hoặc phần trăm sai cách.
6. **Tính stock–flow reconciliation:** đầu kỳ + vào − ra ± điều chỉnh = cuối kỳ.
7. **Chỉ hiển thị số liệu đủ chín:** ghi rõ thời điểm chốt và chính sách sửa dữ liệu muộn.
8. **So đúng mốc:** cuối tháng với cuối tháng; kỳ với kỳ; YTD với YTD kế hoạch cùng ngày.
9. **Gắn quyết định:** mỗi KPI phải hỗ trợ câu hỏi có thể hành động, không chỉ là con số đẹp trên dashboard.

**Ghi nhớ:** Snapshot cho biết **đang có bao nhiêu tại một mốc**, flow cho biết **phát sinh bao nhiêu trong kỳ**, cumulative cho biết **đã tích lũy bao nhiêu từ mốc gốc**. Ba loại liên hệ với nhau nhưng không thể thay thế. Phân biệt đúng giúp viết SQL/Python chính xác, phát hiện chênh lệch dữ liệu và đưa ra khuyến nghị vận hành dựa trên số đo có ý nghĩa.
