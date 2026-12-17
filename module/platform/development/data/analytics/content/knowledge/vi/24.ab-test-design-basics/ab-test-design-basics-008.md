# A/A test để kiểm tra phân bổ và hệ thống đo lường

## Mục tiêu học tập

Trước khi đưa một thay đổi giao diện vào **A/B test**, nhóm phân tích cần tin rằng hệ thống **phân người dùng vào đúng nhóm**, **ghi nhận đúng người**, **thu thập sự kiện nhất quán** và **tính đúng mẫu số/kết quả**. Nếu một nhánh bị mất log nhiều hơn nhánh còn lại, dashboard có thể kết luận nhánh B làm giảm chuyển đổi dù **A và B thực chất hiển thị cùng một sản phẩm**.

**A/A test** là thử nghiệm trong đó người dùng được phân ngẫu nhiên vào hai hoặc nhiều nhánh có **trải nghiệm sản phẩm tương đương**. Mục tiêu chính không phải tìm tính năng tốt hơn mà là **kiểm tra tính toàn vẹn của hạ tầng thực nghiệm và hệ thống đo lường**.

Sau bài học, bạn có thể:

1. Phân biệt **A/A test**, **A/B test**, **sample ratio mismatch (SRM)**, **data quality test** và **kiểm định chênh lệch KPI**.
2. Thiết kế đơn vị phân nhóm, quy tắc 50:50 hoặc tỷ lệ khác, tính **sticky assignment**, điều kiện đủ tiêu chuẩn, mốc `t_0` và cửa sổ outcome.
3. Kiểm tra phân bổ bằng **kiểm định chi-bình phương** hoặc **binomial exact test**, biết khi nào giả định của chúng không phù hợp.
4. Phân biệt SRM ở **assignment source** và SRM ở **tập event/triggered cohort**; truy vết mất sự kiện từ nguồn qua từng bước pipeline.
5. Nhận diện việc cùng một sản phẩm cho ra chênh lệch chuyển đổi **giả** do mẫu số, numerator hoặc event tracking khác nhau.
6. Xây bộ kiểm tra **user-level deduplication**, event schema, ingestion delay, cửa sổ 7 ngày, nguồn xác thực booking, phân khúc và đa thiết bị.
7. Đọc đúng p-value trong A/A: **p-value nhỏ có thể xuất hiện ngẫu nhiên**, còn p-value lớn **không chứng minh** hệ thống đo lường hoàn hảo.
8. Viết mã **SQL, Python và R** để kiểm tra SRM, tỷ lệ capture, chênh lệch KPI và điều kiện chuyển sang A/B test.

Bài thuộc chương **Thiết kế A/B test cơ bản** của **DATA_ANALYTICS**. Dịch vụ này chuyển câu hỏi kinh doanh thành kế hoạch phân tích, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. **Mọi số liệu, hệ thống và chi phí đề cập trong bài là tình huống giả định phục vụ học tập**, không phải dữ liệu doanh nghiệp thật.

## 1. A/A test là gì và khác A/B test ở đâu?

### 1.1. Ý tưởng trực quan

Trong A/B test:

```text
          Người dùng đủ điều kiện
                     |
               Phân nhóm ngẫu nhiên
                  /        \
                 A          B
          Giao diện cũ  Giao diện mới
                  \        /
             So sánh outcome
```

Trong A/A test:

```text
          Người dùng đủ điều kiện
                     |
               Phân nhóm ngẫu nhiên
                  /        \
                 A          A'
         Cùng trải nghiệm  Cùng trải nghiệm
                  \        /
         Kiểm tra phân bổ, tracking, KPI
```

Hai nhánh có thể mang nhãn `A` và `B` trong hệ thống để kiểm tra pipeline, nhưng **nội dung sản phẩm cần tương đương**; ký hiệu `B` trong A/A **không có nghĩa là một tính năng mới**.

### 1.2. A/A không chỉ hỏi “hai nhóm có bằng nhau không?”

Mục tiêu kiểm tra gồm nhiều tầng:

| Tầng kiểm tra | Câu hỏi | Dấu hiệu cần điều tra |
|---|---|---|
| **Eligibility** | Ai được vào thử nghiệm, vào đúng thời điểm chưa? | Các điều kiện tham gia không đối xứng hoặc thay đổi theo nhánh. |
| **Assignment** | Người dùng được phân đúng tỷ lệ và ổn định không? | SRM, người đổi nhánh, ID bị trùng, bucketing không nhất quán. |
| **Exposure/trigger** | Ai thực sự đi tới điểm cần đo, có log sự kiện không? | Một nhánh mất nhiều impression/trigger hơn. |
| **Numerator** | Booking/sự kiện kết quả có đếm đúng không? | Event bị mất, gửi trùng, sai trạng thái, lỗi schema. |
| **Denominator** | Tỷ lệ dùng đúng số người được gán hoặc đủ điều kiện? | Lấy số phiên thay số người, dùng mẫu số sau lọc khác nhau. |
| **Timing** | Cửa sổ outcome và ingestion lag có tương đồng không? | Người chưa đủ 7 ngày bị gán là không booking; múi giờ lệch. |
| **Statistical behavior** | KPI có hành vi phù hợp khi không có tác động sản phẩm? | Chênh lệch có hệ thống, p-value bất thường qua nhiều lần chạy. |

**A/A đạt một số kiểm tra không có nghĩa mọi thứ đều đúng.** Một lỗi làm mất sự kiện **đều ở cả hai nhánh** có thể không tạo SRM hoặc chênh lệch KPI, nhưng vẫn làm sai tỷ lệ tuyệt đối.

### 1.3. A/A không phải A/B với “biến thể B thất bại”

Nếu hai nhóm thực sự nhận **hai giao diện khác nhau**, đó không còn là A/A đúng nghĩa, dù kỳ vọng hiệu ứng bằng 0. A/A cần xác nhận code path, flag, content, pricing và các điều kiện mà người dùng trải nghiệm **không khác về mặt sản phẩm**.

Trong vài hệ thống, A/A vẫn dùng hai **đường triển khai kỹ thuật** khác nhau để kiểm tra instrumentation. Nếu chúng thay đổi hiệu năng, nội dung, latency hoặc hành vi sản phẩm, giả thuyết “không có tác động thực” cần được đánh giá lại thay vì mặc định.

## 2. Thiết kế A/A trước khi xem dashboard

### 2.1. Xác định population và đơn vị phân nhóm

Ví dụ bài toán:

> “Chúng ta muốn kiểm tra hệ thống phân nhóm và pipeline đo tỷ lệ người dùng có **ít nhất một booking thuê hợp lệ trong 7 ngày** trước khi chạy A/B test biểu mẫu gửi yêu cầu thuê.”

Quy ước:

- **Population:** người dùng đủ điều kiện lần đầu xuất hiện trong thời gian A/A, trong các thị trường được định nghĩa.
- **Randomization unit:** `user_id` ổn định, không phải lượt mở app hoặc `session_id`.
- **Treatment:** nhãn kỹ thuật `A` hoặc `B`, **cùng trải nghiệm sản phẩm**.
- **Assignment time `t_0`:** lúc người dùng đầu tiên đủ điều kiện và được phân.
- **Outcome:** `booked_7d=1` nếu có ít nhất một booking hợp lệ trong `[t_0,t_0+7\text{ ngày})`.
- **Denominator chính (ITT-like):** tất cả người dùng đủ điều kiện được gán một lần, không tự loại người không mở app sau khi gán.
- **Mục tiêu A/A:** phân bổ, event tracking và độ nhất quán KPI; **không ước lượng tác động của giao diện mới**.

Nếu một người có nhiều thiết bị, cần bảo đảm họ không nhận **hai nhãn khác nhau**. Nếu việc nhận booking ở một người ảnh hưởng người khác do cạnh tranh nguồn cung, cần ghi nhận khả năng **interference** khi suy luận outcome, dù mục tiêu SRM vẫn là kiểm tra assignment.

### 2.2. Sticky assignment và cơ chế bucket

Một kiến trúc thường dùng là:

```text
user_id ổn định + experiment_id + salt/version
                       |
                  Hash / bucket
                       |
             A hoặc B theo cấu hình
                       |
              Lưu/đọc assignment
                       |
          Phục vụ cùng nội dung sản phẩm
                       |
            Ghi exposure và outcome
```

Một người đủ điều kiện không nên nhảy từ A sang B chỉ vì:

- Đổi thiết bị, đăng nhập lại hoặc mở phiên mới.
- Client và server dùng **khác salt/experiment_id**.
- Cấu hình phân bổ thay đổi mà không có chính sách migration/version.
- ID người dùng chưa hợp nhất hoặc sự kiện đăng nhập muộn.
- Thử nghiệm bị tái tạo ID khi restart.

**Quyết định quan trọng:** Một người có thể được phân **một lần**, nhưng event `exposure` có thể xuất hiện nhiều lần. Đếm `COUNT(*)` trên event để kiểm tra số người được gán thường sai grain.

### 2.3. Tỷ lệ phân bổ cần được chốt

Trong ví dụ chính:

\[
\pi_A=0{,}5,\qquad \pi_B=0{,}5.
\]

Nhưng A/A có thể dùng `70:30`, `90:10` hoặc phân bổ thay đổi theo vùng/thời gian. Không được áp kiểm định `50:50` lên một thử nghiệm được cấu hình `70:30` rồi báo SRM giả.

Nếu quy tắc phân bổ theo **stratum hoặc thời gian** khác nhau, số dự kiến phải được tính theo **cấu hình áp dụng với từng người/stratum**, không đơn giản lấy một tỷ lệ cố định cho toàn bộ dữ liệu.

### 2.4. Chốt kiểm tra và ngưỡng báo động

Trước khi mở outcome, nên ghi:

1. Cấu hình assignment, expected ratio, ngưỡng cảnh báo SRM và khi nào đủ cỡ mẫu.
2. Nguyên tắc dedup/user identity/sticky assignment.
3. Data contract cho exposure, booking, trạng thái hủy/hoàn.
4. Thời điểm đủ cửa sổ bảy ngày và **ingestion lag**.
5. Nguồn nào là assignment log đáng tin, nguồn nào là hệ thống booking độc lập để đối soát.
6. Ngưỡng chấp nhận cho **differential event coverage** giữa nhánh, sai khác source-of-truth và các invariant quan trọng.
7. Quy tắc kiểm tra theo thời gian/phân khúc, tránh “xem p mỗi giờ tới lúc thấy nhỏ”.
8. Quyết định **PASS/INVESTIGATE/BLOCK**, người phụ trách và cách rollback/hotfix.

Ngưỡng như `p_{\mathrm{SRM}}<10^{-3}` có thể được dùng làm **cảnh báo mạnh minh họa**, nhưng **không phải tiêu chuẩn cố định cho mọi hệ thống**, không chứng minh lỗi, và phải xem cỡ mẫu/quy tắc nhìn dữ liệu.

## 3. Bộ dữ liệu giả định: cùng sản phẩm, khác chất lượng log

Giả sử 10.000 người dùng thực sự được phân ngẫu nhiên 1:1 vào **hai nhãn kỹ thuật có cùng sản phẩm**. Nhóm kỹ thuật có ba nguồn:

1. **Assignment service:** nguồn gốc ghi nhận ai được gán A/B.
2. **Exposure/telemetry pipeline:** sự kiện client/server gửi về hệ thống analytics.
3. **Booking ledger độc lập:** nguồn nghiệp vụ đối soát số người có booking hợp lệ trong bảy ngày.

Các con số sau là **kịch bản cố ý tạo lỗi telemetry**. Booking ledger được **giả định là đúng** trong bài; thực tế cũng phải audit nguồn này, không thể tự coi mọi ledger là hoàn hảo.

### 3.1. Bảng dữ liệu tổng hợp

| Chỉ số theo người dùng | A | B | Ghi chú |
|---|---:|---:|---|
| Đã đủ điều kiện và **được gán** | **5.000** | **5.000** | Nguồn assignment |
| Có `exposure` unique trong telemetry | **4.800** | **4.200** | Mất event khác nhau |
| **Không có exposure log** dù đã gán | **200** | **800** | 4% A, 16% B |
| Có booking hợp lệ 7 ngày theo **ledger** | **500** | **500** | Nguồn độc lập, 10% mỗi nhánh |
| Có booking ghi nhận ở **analytics telemetry** | **480** | **336** | Event kết quả bị thiếu nhiều hơn ở B |

Các đại lượng này được xác định theo **user unique**. Mỗi người booking 1 lần hay nhiều lần vẫn chỉ có giá trị `booked_7d=1`. Các booking telemetry được giả định là **một tập con hợp lệ** của booking ledger, không có false positive trong ví dụ.

### 3.2. Đối soát assignment → exposure

Tỷ lệ có exposure log theo nhánh:

\[
\operatorname{ExposureCoverage}_A
=\frac{4\,800}{5\,000}
=\mathbf{96\%}.
\]

\[
\operatorname{ExposureCoverage}_B
=\frac{4\,200}{5\,000}
=\mathbf{84\%}.
\]

Chênh lệch coverage:

\[
84\%-96\%=\boxed{\mathbf{-12\text{ điểm phần trăm}}}.
\]

Hai nhánh cùng sản phẩm mà khả năng có exposure log chênh tới **12 pp** là tín hiệu cần điều tra **cơ chế trigger, SDK, client version, event delivery, bộ lọc hoặc join**.

**Không nên lập tức kết luận “B bị mất đúng 800 event vì SDK lỗi”.** Bảng chỉ chứng minh **800 người được gán B không có exposure log trong nguồn đang xét**. Nguyên nhân có thể là không thật sự tới vị trí exposure, sự kiện thất lạc, consent, schema, clock skew, bộ lọc hoặc lỗi nối dữ liệu. Cần phân tích funnel/sự kiện để quy nguyên nhân.

### 3.3. Đối soát booking event → ledger

Tỷ lệ booking ledger được bắt lại trong telemetry:

\[
\operatorname{BookingCapture}_A
=\frac{480}{500}=\mathbf{96\%}.
\]

\[
\operatorname{BookingCapture}_B
=\frac{336}{500}=\mathbf{67{,}2\%}.
\]

Số booking hợp lệ chưa thấy trong telemetry:

- A: `500-480=\mathbf{20}` người.
- B: `500-336=\mathbf{164}` người.

**B bị thiếu 164 người booking trong nguồn telemetry**, theo cách đối chiếu giả định ở bài. Khi dùng sự kiện analytics để tính KPI, tử số có thể bị lệch theo nhánh ngay cả khi assignment đúng.

### 3.4. So một KPI bị sai do đo lường

Một analyst lấy **booking telemetry / exposure unique**:

\[
\widehat p_A^{\mathrm{telemetry}}
=\frac{480}{4800}=\mathbf{10\%}.
\]

\[
\widehat p_B^{\mathrm{telemetry}}
=\frac{336}{4200}=\mathbf{8\%}.
\]

\[
\widehat\Delta_{\mathrm{telemetry}}
=8\%-10\%=\boxed{\mathbf{-2\text{ pp}}}.
\]

Nhìn dashboard sai lệch này, người ta có thể nói “B làm giảm booking 2 điểm phần trăm”. Nhưng **A/B không khác về sản phẩm**, và ledger độc lập cho thấy:

\[
\widehat p_A^{\mathrm{ledger,assigned}}
=\frac{500}{5000}=10\%,\qquad
\widehat p_B^{\mathrm{ledger,assigned}}
=\frac{500}{5000}=10\%.
\]

\[
\widehat\Delta_{\mathrm{ledger,assigned}}
=\mathbf{0\text{ pp}}.
\]

**Thông điệp cốt lõi:** Cả **tử số** và **mẫu số** từ hệ thống telemetry đều có thể lệch theo nhánh. Một KPI khác 0 trong A/A có thể phản ánh **lỗi đo lường** chứ không phải tác động sản phẩm.

Nếu lấy **booking telemetry / tất cả người được gán**, ta cũng được:

\[
\frac{480}{5000}=9{,}60\%,\qquad
\frac{336}{5000}=6{,}72\%.
\]

Chênh lệch là **−2,88 pp**. Đây là **một KPI telemetry với mẫu số khác**, không thể trộn vào tỷ lệ `480/4800` và `336/4200`. Khi báo cáo, bắt buộc ghi rõ **grain, numerator source và denominator source**.

### 3.5. Bảng “đúng/sai” cho người ra quyết định

| Kết quả | A | B | Chênh B−A | Có thể tin là tác động sản phẩm? |
|---|---:|---:|---:|---|
| Assignment theo dịch vụ gốc | 5.000 | 5.000 | 0 người | **Không**: đây là phân bổ, không phải outcome. |
| Unique exposure telemetry | 4.800 | 4.200 | −600 người | **Không**: nghi vấn coverage/trigger. |
| Booking **telemetry / exposure telemetry** | 10% | 8% | **−2 pp** | **Không**: pipeline đo có sai lệch. |
| Booking **ledger / assignment** | 10% | 10% | **0 pp** | Cùng phiên bản trong ví dụ; vẫn cần kiểm tra độ tin cậy ledger. |

## 4. Sample Ratio Mismatch (SRM): kiểm tra phân bổ

### 4.1. SRM là gì?

**SRM** xảy ra khi số đơn vị được ghi nhận ở các nhánh lệch khỏi tỷ lệ phân bổ kỳ vọng **mạnh hơn mức hợp lý theo cơ chế ngẫu nhiên đã chốt**. SRM là **tín hiệu chẩn đoán**, không phải một chỉ số hiệu quả kinh doanh và không phải bằng chứng tự thân về tác động.

Giả sử `n` người được phân độc lập với xác suất `\pi_A,\pi_B`:

\[
E_A=n\pi_A,\qquad E_B=n\pi_B.
\]

Kiểm định Pearson chi-bình phương:

\[
\chi^2
=\sum_{g\in\{A,B\}}\frac{(O_g-E_g)^2}{E_g}.
\]

Với hai nhánh có `\pi_A+\pi_B=1` và **không ước lượng tỷ lệ kỳ vọng từ chính mẫu**, bậc tự do thường là `df=1`.

Giả thuyết không `H_0` ở đây là **phân bổ theo xác suất được cấu hình**, không phải `H_0:p_{\mathrm{booking},A}=p_{\mathrm{booking},B}`. Đây là **hai bài kiểm định khác nhau**.

### 4.2. SRM ở assignment gốc

Với `n=10\,000`, `\pi_A=\pi_B=0{,}5`:

\[
E_A=E_B=5000.
\]

Nguồn assignment quan sát `O_A=5000` và `O_B=5000`:

\[
\chi^2_{\mathrm{assignment}}
=\frac{(5000-5000)^2}{5000}
+\frac{(5000-5000)^2}{5000}
=\boxed{0}.
\]

p-value `=1` theo xấp xỉ chi-bình phương. Điều này chỉ nói **số lượng đúng kỳ vọng**, không chứng minh hash assignment ngẫu nhiên hoặc sticky đúng. Ví dụ, một bug luôn phân người dùng mobile vào A và desktop vào B vẫn có thể tạo 5.000/5.000.

**Số lượng chính xác 50:50 không phải yêu cầu thường trực của randomization Bernoulli.** Khi phân độc lập, chênh lệch vừa phải vẫn xảy ra ngẫu nhiên; ở một hệ thống dùng **quota/blocked randomization** bảo đảm số lượng bằng nhau, phân phối kiểm định SRM thông thường cần được điều chỉnh cho **cơ chế gán thực tế**.

### 4.3. SRM trong telemetry exposure

Trong bảng telemetry:

\[
O_A=4800,\quad O_B=4200,\quad n=9000.
\]

Nếu **hai nhánh có cùng xác suất thật để được trigger và ghi log**, kỳ vọng sau trigger là:

\[
E_A=E_B=4500.
\]

\[
\chi^2_{\mathrm{exposure}}
=\frac{(4800-4500)^2}{4500}
+\frac{(4200-4500)^2}{4500}.
\]

\[
=\frac{90000}{4500}+\frac{90000}{4500}
=\boxed{\mathbf{40}}.
\]

Với `df=1`:

\[
p_{\mathrm{SRM,exposure}}
\approx\boxed{\mathbf{2{,}54\times10^{-10}}}.
\]

Đây là **cảnh báo cực mạnh** về việc **tập người được nhìn thấy bởi analytics không còn cân theo phân bổ 50:50**, dưới giả định null của kiểm định.

**Phân biệt nguồn:** Assignment `p=1` nhưng exposure `p\approx2{,}54\times10^{-10}`. Điều đó gợi ý kiểm tra **đoạn sau assignment** (eligibility/trigger/exposure/logging/filter/join) thay vì kết luận ngay thuật toán randomization bị hỏng.

### 4.4. Điều kiện để kiểm định exposure theo 50:50

Kiểm định `4800:4200` so với `50:50` có ý nghĩa chỉ khi:

- Hai nhánh A/A **thực sự cùng trải nghiệm** và cùng cơ hội tới điểm trigger.
- Mọi người được gán có **xác suất lọt vào tập exposure được kiểm tra** như nhau giữa nhánh dưới giả thuyết không.
- Tập exposure không được xác định bằng một biến **bị tác động khác nhau bởi hai nhánh**.
- Không có sai khác thời gian, điều kiện đủ tiêu chuẩn, khu vực, thiết bị hoặc tỷ lệ phân bổ cấu hình tạo khác biệt kỳ vọng.

Nếu nhóm B chỉ có thể trigger ở một màn hình khác hoặc thực sự nhận một chức năng khác, subset exposure có thể mất cân do **hành vi sản phẩm** chứ không chỉ bug đo lường. Khi đó không nên coi 50:50 là null hợp lệ của mọi subset.

### 4.5. Phân bổ không cân bằng theo thiết kế

Ví dụ độc lập: hệ thống cấu hình `70\%` vào A, `30\%` vào B với 10.000 người đủ điều kiện:

\[
E_A=7000,\qquad E_B=3000.
\]

Nếu quan sát 6.950/3.050, kiểm định phải so với **7.000/3.000**, không phải 5.000/5.000.

\[
\chi^2
=\frac{50^2}{7000}+\frac{50^2}{3000}
\approx1{,}1905.
\]

p-value với một bậc tự do khoảng **0,275**. Đây là tình huống khác với kịch bản chính; **không cộng số của ví dụ 70:30 vào bộ dữ liệu A/A 10.000 người 50:50**.

### 4.6. Mẫu nhỏ, quota và phân nhóm theo cụm

- Nếu số kỳ vọng trong một nhánh **quá nhỏ** (ví dụ `E<5`), xấp xỉ chi-bình phương có thể kém; cân nhắc **binomial exact test** với hai nhánh.
- Nếu hệ thống phân **chính xác 5.000/5.000 bằng quota**, giá trị `\chi^2=0` là đặc điểm cơ chế, không phải một lần kiểm chứng ngẫu nhiên dựa trên Bernoulli.
- Nếu randomization theo **cửa hàng, đội, gia đình hoặc thị trường**, người dùng trong cùng cụm không phải các đơn vị gán độc lập; kiểm định phải xét **cấp randomization/cluster**.
- Nếu cấu hình thay đổi theo thời gian hoặc tầng, cần biết tỷ lệ **tại từng lần gán** trước khi tính expected counts.

**Không được mặc định mọi bảng có cột variant là một thí nghiệm Bernoulli 50:50.**

## 5. Kiểm định KPI trong A/A: khi “khác biệt có ý nghĩa” là báo động

### 5.1. Chênh lệch conversion giả từ telemetry

Trong dữ liệu **telemetry / exposure**:

\[
\hat p_A=\frac{480}{4800}=0{,}10,\quad
\hat p_B=\frac{336}{4200}=0{,}08.
\]

Với kiểm định z hai tỷ lệ độc lập, giả thuyết không:

\[
H_0:p_A=p_B.
\]

Tỷ lệ gộp dưới `H_0`:

\[
\hat p_{\mathrm{pool}}
=\frac{480+336}{4800+4200}
=\frac{816}{9000}
\approx0{,}090667.
\]

Sai số chuẩn dưới `H_0`:

\[
SE_0=\sqrt{
\hat p_{\mathrm{pool}}(1-\hat p_{\mathrm{pool}})
\left(\frac1{4800}+\frac1{4200}\right)}.
\]

\[
\approx0{,}00607.
\]

Thống kê kiểm định:

\[
z=\frac{0{,}08-0{,}10}{SE_0}
\approx-3{,}30.
\]

P-value hai phía:

\[
p_{\mathrm{telemetry}}
\approx\mathbf{0{,}001}.
\]

Nếu nhìn riêng KPI này, analyst có thể báo B thấp hơn A “có ý nghĩa thống kê”. **Nhưng cùng sản phẩm và ledger đúng như giả định vẫn cho 10%/10%**. Nguyên nhân có thể là **sai đo lường/tập quan sát không tương đương**, không phải sự thay đổi hiệu năng sản phẩm.

**Khi SRM hoặc integrity check thất bại, không nên dùng p-value KPI để ra quyết định A/B.** Phải đối soát nguồn và sửa pipeline trước.

### 5.2. Một CI cho thấy mức lệch có thể trông rất thuyết phục

CI Wald xấp xỉ 95% cho chênh lệch `\Delta=p_B-p_A` (phương sai **không gộp**) là:

\[
\hat\Delta\pm1{,}96\sqrt{
\frac{\hat p_A(1-\hat p_A)}{n_A}
+\frac{\hat p_B(1-\hat p_B)}{n_B}
}.
\]

Thay số:

\[
\hat\Delta=-0{,}02,\qquad
SE_{\mathrm{Wald}}
=\sqrt{\frac{0{,}1(0{,}9)}{4800}
+\frac{0{,}08(0{,}92)}{4200}}
\approx0{,}00602.
\]

\[
CI_{95\%,\,\mathrm{Wald}}(\Delta)
\approx[-0{,}0318;\,-0{,}0082],
\]

tức **khoảng −3,18 tới −0,82 điểm phần trăm**. Khoảng này không chứa 0 **trong tập telemetry bị lỗi và theo công thức minh họa**, nhưng **không xác nhận tác động thực**.

Wald CI có thể bao phủ kém ở tỷ lệ sát 0/1 hoặc mẫu nhỏ; ở đây mục đích là chỉ ra rằng **một khoảng trông “rất có ý nghĩa” vẫn sai mục tiêu khi dữ liệu đo sai**.

### 5.3. Tại sao A/A thỉnh thoảng vẫn có p-value nhỏ?

Ngay cả hệ thống hoàn hảo, nếu A và B là hai mẫu ngẫu nhiên độc lập từ cùng population, khác biệt outcome **không nhất thiết đúng bằng 0 trong mỗi lần chạy**.

Với một kiểm định hợp lệ, `\alpha=0{,}05` và giả thuyết không đúng, trong điều kiện lý tưởng:

- Khoảng **5% số lần kiểm định** có thể cho `p<0{,}05` do dao động ngẫu nhiên.
- `p`-value của các phép kiểm định liên tục được hiệu chuẩn thích hợp có phân phối gần **đều trên [0,1]** dưới `H_0`; kiểm định rời rạc/exact thường có tính chất khác.
- Một lần A/A có `p=0{,}04` **không tự chứng minh bug**.
- Một lần A/A có `p=0{,}9` **không chứng minh pipeline đúng**.

Ví dụ nếu làm **1.000 lần kiểm định độc lập hợp lệ** ở mức 5%, số lần false alarm **kỳ vọng** là:

\[
1000\times0{,}05=\mathbf{50}.
\]

Đó là **giá trị kỳ vọng**, không phải bảo đảm chính xác có 50 lần. Nếu nhìn 20 KPI và nhiều phân khúc, nguy cơ ít nhất một p-value nhỏ vì ngẫu nhiên tăng, đặc biệt khi chọn ra kết quả cực đoan nhất để báo.

### 5.4. SRM p-value và KPI p-value khác ý nghĩa

| Kiểm tra | Null hypothesis | Đại lượng kiểm tra | Khi p-value nhỏ |
|---|---|---|---|
| **SRM assignment** | Số người theo tỷ lệ gán đã cấu hình | Số user được phân nhóm | Điều tra bucketing/eligibility/config, nhưng vẫn xem ngẫu nhiên và cơ chế gán. |
| **SRM exposure** | Phân bố người trong tập exposure theo tỷ lệ kỳ vọng hợp lệ | Số unique exposure theo variant | Điều tra trigger, coverage, SDK, filtering, join; chỉ khi null của subset hợp lệ. |
| **A/A outcome z-test** | Xác suất outcome thật bằng nhau trong hai nhánh tương đương | Hai tỷ lệ booking | Có thể là fluctuation, measurement bias, selection hoặc lỗi sản phẩm/cấu hình. |

**Không suy ra “SRM p cực nhỏ thì conversion effect chắc chắn giả”, cũng không suy ra “p KPI nhỏ chứng minh SRM”.** Chúng kiểm tra **những giả thuyết khác nhau**; cần xem đồng thời bằng chứng kỹ thuật.

## 6. Điều tra SRM theo luồng dữ liệu

### 6.1. Vẽ nguồn sự kiện và mẫu số

```mermaid
flowchart TD
    A["Eligible user / user_id"] --> B["Assignment service: A hoặc B"]
    B --> C["Exposure / trigger SDK"]
    C --> D["Event ingestion / dedup / schema"]
    D --> E["Analytics user-level denominator"]
    B --> F["Booking ledger / source of truth"]
    F --> G["Valid booking trong 7 ngày"]
    D --> H["Telemetry booking event"]
    E --> I["Dashboard CVR từ telemetry"]
    H --> I
    G --> J["Đối soát ledger với assignment"]
    B --> J
```

Nếu nguồn assignment đạt 50:50 nhưng bảng exposure không đạt, bắt đầu kiểm tra **đường từ assignment đến exposure**. Nếu denominator đúng nhưng tỷ lệ booking event lệch, ưu tiên đối soát **numerator**. Nếu ledger và telemetry đều lệch, cần kiểm tra **trải nghiệm sản phẩm có thật sự giống nhau**, cửa sổ, eligibility, hệ thống booking và cơ chế phân nhóm.

### 6.2. Các câu hỏi truy vết bắt buộc

1. Có bao nhiêu `user_id` **đủ điều kiện** và được gán **chính xác một nhánh**?
2. Có bao nhiêu người có **hai nhãn variant** trong cùng experiment?
3. Mất exposure xảy ra theo **thiết bị, app version, khu vực, thời gian hoặc consent** nào?
4. Event exposure được ghi **trước hay sau** khi người dùng thật sự vào vị trí trigger?
5. Hai nhánh có **cùng code path** để phát exposure event không?
6. Có retry, event bị duplicate, idempotency key, schema version khác nhau không?
7. Bộ lọc analytics có loại một số bản ghi B vì **schema/field null** không?
8. Có chênh lệch **ingestion delay** hoặc clock skew giữa hai nhánh không?
9. User **chưa đủ 7 ngày** có bị gán outcome 0 không?
10. Nguồn ledger độc lập có đối soát được **booking hợp lệ, hủy/hoàn, đồng bộ ID** không?
11. Có leakage do join nhiều-nhiều giữa assignment và event không?
12. Có sự khác nhau giữa **mẫu số assigned** và **triggered denominator** khi thống kê KPI không?

**Thứ tự điều tra:** trước hết xác nhận definition/lineage của event, sau đó phân rã theo **hệ thống**, không nhảy từ p-value sang chỉnh sửa thuật toán ngẫu nhiên khi chưa biết lỗi nằm ở đâu.

### 6.3. SRM theo kênh/thời gian có thể bị che ở tổng thể

Một ca **độc lập với bảng 10.000 người**: giả sử 1.000 người mỗi ngày trong hai ngày, cấu hình tỷ lệ **A:B = 70:30 ngày 1**, **A:B = 30:70 ngày 2**.

| Ngày | Tỷ lệ A dự kiến | A dự kiến | B dự kiến | A quan sát | B quan sát |
|---|---:|---:|---:|---:|---:|
| Ngày 1 | 70% | 700 | 300 | **500** | **500** |
| Ngày 2 | 30% | 300 | 700 | **500** | **500** |
| **Tổng** | — | **1.000** | **1.000** | **1.000** | **1.000** |

Nếu chỉ nhìn tổng, ta thấy **1.000/1.000** đúng kỳ vọng gộp, nhưng **cả hai ngày đều lệch mạnh** khỏi cấu hình của ngày đó. Vì thế, kiểm tra SRM phải dùng expected ratio **đúng theo thời điểm/stratum**, thay vì chỉ một kiểm định tổng dễ bỏ sót lỗi.

**Không chạy đồng thời hàng trăm phép kiểm định strata rồi coi mỗi p<0,05 là bug chắc chắn.** Cần thiết kế cảnh báo, điều chỉnh cho nhiều lần nhìn, xem cỡ mẫu và đối soát log cấu hình.

### 6.4. Không phải mọi nơi nên có 50:50

Ví dụ:

- Assignment gốc có tỷ lệ 50:50.
- Chỉ 30% người được gán có truy cập màn hình cần đo.
- Nếu nhánh A/B cùng trải nghiệm và đo trigger công bằng, **trong kỳ vọng** triggered users cũng theo tỷ lệ 50:50.
- Nhưng nếu được gán B chỉ ở một thiết bị có tỷ trọng khác hoặc trigger tồn tại khác theo nhánh, phải kiểm tra xem đây là **lỗi assignment, lỗi logging hay khác biệt thiết kế eligibility**.

Khi A/B **thực sự thay đổi sản phẩm**, conditioning trên một biến chịu ảnh hưởng treatment có thể tạo **post-treatment selection**; việc đòi mọi triggered subset đều 50:50 là không đúng cho mọi thiết kế.

## 7. Mỗi tầng dữ liệu có hợp đồng đo khác nhau

### 7.1. Assignment events

Tối thiểu nên có:

| Trường | Vai trò |
|---|---|
| `experiment_id` / `experiment_version` | Xác định chính xác thử nghiệm và cấu hình. |
| `user_id` | Đơn vị phân ngẫu nhiên ổn định. |
| `assigned_variant` | Nhánh được phân, không phải nhánh tự đọc từ client event. |
| `assignment_at` | Mốc `t_0` mở cửa sổ đo outcome. |
| `allocation_config`/`salt_version` | Kiểm tra thay đổi phân bổ và hash. |
| `eligible_flag` hoặc tiêu chí đủ điều kiện | Chặn nhóm không đúng population. |
| `region`, `platform`, `client_version` | Chẩn đoán SRM/coverage theo phân khúc. |

**Cần kiểm tra uniqueness:** một người trong một experiment/version không nên có hai assignment khác nhau, trừ khi thiết kế chủ động cho phép và phân tích đã xử lý sự thay đổi đó.

### 7.2. Exposure events

Nên có:

- `user_id`, `experiment_id`, `assigned_variant` nếu kế thừa từ assignment service.
- `exposed_at`/`ingested_at`, loại trigger, màn hình/đường dẫn thực tế.
- `event_id` hoặc idempotency key để dedup.
- `SDK_version`/`app_version`, device, market, consent state nếu hợp lệ theo chính sách dữ liệu.
- Các trường phục vụ đối soát tới assignment và kiểm tra `exposed_at\ge assignment_at`.

**Số exposure event khác số người có exposure**: một người có thể gửi nhiều event. Muốn đo exposure coverage theo assignment, dùng **`COUNT(DISTINCT user_id)` sau khi kiểm tra định danh/joins**.

### 7.3. Booking outcome

Outcome chính `booked_7d`:

- `1` nếu có **ít nhất một booking hợp lệ** sau assignment và trước đủ bảy ngày.
- Không đếm thanh toán thử, đơn thất bại, đơn hủy không hợp lệ theo quy tắc đã chốt.
- Không đánh dấu 0 cho người chưa được theo dõi đủ bảy ngày như thể outcome đã quan sát hoàn toàn.
- Nếu booking được phát qua nhiều event, dedup trên `booking_id` rồi chuyển thành **cờ user-level**.
- Cần phân biệt **ledger booking** và **telemetry booking**, không âm thầm thay tử số khi thấy hai nguồn khác nhau.

### 7.4. “Có số liệu” khác “đã đủ trưởng thành”

Nếu A/A khởi chạy ngày 1/12 và xem dữ liệu ngày 3/12, nhiều người chưa có đủ **7 ngày** để quyết định `booked_7d`. Nên định nghĩa:

\[
\operatorname{matured}_i
=\mathbf{1}\{
t_{\mathrm{snapshot}}\ge
t_{0,i}+7\text{ ngày}+\text{ingestion lag}
\}.
\]

Chỉ gán kết quả nhị phân đầy đủ cho cohort có `matured_i=1` nếu thiết kế phân tích cần quan sát trọn cửa sổ. Với cohort chưa mature, có thể dùng phương pháp theo dõi/censoring thích hợp chứ không tùy tiện gán 0.

**Nếu tỷ trọng người chưa mature khác giữa hai nhánh**, dashboard có thể tạo chênh lệch giả và SRM ở **tập phân tích đã lọc**.

## 8. A/A test có những tiêu chí kết thúc nào?

### 8.1. Không có “một p-value PASS mọi thứ”

Để quyết định **có thể mở A/B test** hay chưa, cần kiểm tra đồng thời:

1. **Assignment integrity:** không có variant switching trái quy tắc, ID trùng bất thường và cơ chế gán đúng.
2. **Allocation check:** các số lượng phù hợp với expected ratio theo thiết kế; SRM nếu có được điều tra.
3. **Exposure integrity:** event coverage/trigger công bằng theo định nghĩa; không có chênh lệch hệ thống chưa giải thích.
4. **Numerator integrity:** booking telemetry được đối soát với nguồn độc lập theo thời gian/trạng thái.
5. **Metric parity:** công thức KPI, unit và window nhất quán; kiểm định null có hành vi hợp lý.
6. **Cohort maturity:** đủ thời gian kết quả, ingestion lag và snapshot rule.
7. **Segments & devices:** không có bug chỉ xảy ra trên app version hoặc thị trường quan trọng.
8. **Operating readiness:** dashboard, alert, owner, incident plan và data contract có sẵn.

### 8.2. Ví dụ phân loại trạng thái

| Tình huống | Hành động đề xuất |
|---|---|
| Assignment có SRM cực nhỏ và nhiều người nhảy variant | **BLOCK**: kiểm tra bucketing trước A/B. |
| Assignment đúng nhưng exposure 4.800/4.200 với expected 50:50 | **BLOCK/INVESTIGATE**: truy vết pipeline exposure. |
| Booking ledger mỗi nhánh 500 nhưng telemetry 480/336 | **BLOCK** nếu KPI A/B sẽ dùng telemetry booking; cần sửa và đối soát. |
| Một KPI có p=0,04 nhưng các kiểm tra nguồn/coverage tốt | **INVESTIGATE**: có thể là false alarm ngẫu nhiên; kiểm tra nhiều chỉ số và hiệu ứng. |
| Tất cả p-value >0,05 nhưng thiếu 30% event **đều ở hai nhánh** | **Không PASS**: absolute data quality vẫn kém. |
| Các kiểm tra bắt buộc đạt theo tiêu chí đã chốt, không còn lỗi trọng yếu | Có thể **PASS hạ tầng để chạy A/B**, không phải bảo đảm thử nghiệm tương lai không lỗi. |

Ngưỡng PASS/BLOCK phải phù hợp **rủi ro quyết định, quy mô lưu lượng và khả năng đo lỗi**, không được bịa thành một chuẩn duy nhất cho mọi doanh nghiệp.

### 8.3. Có cần A/A chạy bao lâu?

Không có số ngày chung cho mọi hệ thống. Thời lượng cần đủ để:

- Có đủ người theo các thiết bị, phiên bản app, thị trường và khung giờ quan trọng.
- Bao phủ chu kỳ **trong tuần/cuối tuần** khi sản phẩm có hành vi theo ngày.
- Đủ **cửa sổ outcome 7 ngày** và độ trễ ingest trước khi đối chiếu KPI.
- Có đủ dữ liệu để phát hiện chênh lệch coverage hoặc SRM mang ý nghĩa vận hành.

Ví dụ, nếu chỉ chạy hai giờ vào sáng thứ Hai, lỗi tracking chỉ xuất hiện vào tối Chủ nhật sẽ không được quan sát. Nhưng kéo dài A/A không tự đảm bảo phát hiện lỗi **rất hiếm**, và số lượng lớn cũng không thay thế kiểm tra event contract/QA kỹ thuật.

### 8.4. Monitoring liên tục không đồng nghĩa fixed-horizon inference tùy ý

Kiểm tra operational metrics liên tục là cần thiết để bảo vệ hệ thống. Nhưng nếu **mỗi giờ chạy một phép kiểm định fixed-horizon ở `\alpha=0{,}05` rồi báo bug khi thấy p<0,05**, tỷ lệ báo động ngẫu nhiên trên chuỗi thời gian có thể lớn hơn 5%.

Lựa chọn:

- Phân biệt **alert kỹ thuật** (ví dụ trường schema bị null, assignment missing) với kiểm định thống kê.
- Dùng ngưỡng và persistence rules được **hiệu chuẩn** cho monitoring.
- Chọn thời điểm kiểm định xác nhận hoặc dùng thủ tục **sequential** thích hợp nếu cần.
- Đặt mức độ nghiêm trọng theo **effect size/coverage gap** cùng với bằng chứng định lượng.

**Không dùng p-value cực nhỏ thay cho kiểm tra logic**. Một lỗi schema có bằng chứng trực tiếp có thể bị chặn ngay dù chưa đủ cỡ mẫu cho kiểm định.

## 9. Ví dụ SQL: đối soát đúng user-level và cửa sổ 7 ngày

Trong hệ thống thật, bảng assignment, exposure và ledger thường nằm ở những nguồn dữ liệu khác nhau. SQL phải giữ **đơn vị người dùng**, tránh join nhiều-nhiều làm tăng mẫu số hoặc tử số.

**Đây là SQL minh họa theo cú pháp PostgreSQL**, sử dụng các bảng/field giả định. Tên bảng, schema, timezone, trạng thái booking và độ trễ ingestion cần được thay theo data contract thực tế. Đoạn mã **không phải kết quả đã chạy** trên dữ liệu 10.000 người của bài.

### 9.1. Kiểm tra user có đổi variant

Chạy trước khi dedup:

```sql
-- Nguồn thô: một user có thể có nhiều assignment events.
-- Thay experiment_id bằng ID thật của lần A/A cần kiểm tra.
SELECT
    experiment_id,
    user_id,
    COUNT(*) AS assignment_event_count,
    COUNT(DISTINCT assigned_variant) AS distinct_variant_count
FROM assignment_log
WHERE experiment_id = 'aa_rental_form_001'
GROUP BY experiment_id, user_id
HAVING COUNT(DISTINCT assigned_variant) > 1;
```

Nếu truy vấn trả người dùng có **hơn một variant** trong cùng experiment/version nhưng thiết kế yêu cầu sticky, phải điều tra. **Không chữa bằng cách chọn đại một variant rồi tiếp tục phân tích**; như vậy có thể giấu lỗi assignment.

Ngoài variant switching, nên kiểm tra:

- `user_id` rỗng hoặc thay đổi sau login/merge ID.
- `experiment_id`/`version` không nhất quán.
- Các assignment khác nhau phát sinh bởi retry hoặc client/server.
- Một người được gán trước khi thật sự đủ điều kiện.
- Cấu hình allocation thay đổi giữa các thời điểm mà không có lịch sử.

### 9.2. Tạo cohort assignment duy nhất

Sau khi các trường hợp variant switching đã được xử lý theo chính sách xác định trước:

```sql
WITH assigned AS (
    SELECT
        experiment_id,
        user_id,
        MIN(assigned_at) AS assigned_at,
        MIN(assigned_variant) AS variant
    FROM assignment_log
    WHERE experiment_id = 'aa_rental_form_001'
      AND eligible_flag = TRUE
      AND user_id IS NOT NULL
    GROUP BY experiment_id, user_id
    HAVING COUNT(DISTINCT assigned_variant) = 1
)
SELECT
    variant,
    COUNT(*) AS assigned_users
FROM assigned
GROUP BY variant
ORDER BY variant;
```

**Lưu ý:** `MIN(assigned_variant)` chỉ an toàn để lấy một giá trị khi `COUNT(DISTINCT assigned_variant)=1` và đã xem các trường hợp bất thường. Nếu assignment được tái phân trong một phiên bản mới theo thiết kế, cần định nghĩa khóa **`(experiment_id, experiment_version, user_id)`** thay vì gộp sai.

### 9.3. Kiểm tra exposure coverage và booking source

Một mẫu truy vấn có thể chuẩn hóa từng nguồn về **một user duy nhất**, sau đó nối theo assignment:

```sql
WITH assigned AS (
    SELECT
        experiment_id,
        user_id,
        MIN(assigned_at) AS t0,
        MIN(assigned_variant) AS variant
    FROM assignment_log
    WHERE experiment_id = 'aa_rental_form_001'
      AND eligible_flag = TRUE
      AND user_id IS NOT NULL
    GROUP BY experiment_id, user_id
    HAVING COUNT(DISTINCT assigned_variant) = 1
),
-- Snapshot giả định đủ thời gian đo 7 ngày + 1 ngày ingest.
matured AS (
    SELECT *
    FROM assigned
    WHERE t0 + INTERVAL '8 days' <= :snapshot_at
),
exposed AS (
    SELECT DISTINCT
        a.experiment_id, a.user_id
    FROM matured a
    JOIN exposure_event e
      ON e.experiment_id = a.experiment_id
     AND e.user_id = a.user_id
     AND e.event_at >= a.t0
     AND e.event_at < a.t0 + INTERVAL '7 days'
     AND e.ingested_at <= :snapshot_at
),
ledger_booked AS (
    SELECT DISTINCT
        a.experiment_id, a.user_id
    FROM matured a
    JOIN booking_ledger b
      ON b.user_id = a.user_id
     AND b.booked_at >= a.t0
     AND b.booked_at < a.t0 + INTERVAL '7 days'
     AND b.status = 'VALID'
     AND b.ingested_at <= :snapshot_at
),
telemetry_booked AS (
    SELECT DISTINCT
        a.experiment_id, a.user_id
    FROM matured a
    JOIN booking_telemetry t
      ON t.user_id = a.user_id
     AND t.event_at >= a.t0
     AND t.event_at < a.t0 + INTERVAL '7 days'
     AND t.ingested_at <= :snapshot_at
     AND t.event_name = 'valid_booking'
)
SELECT
    a.variant,
    COUNT(*) AS n_assigned_matured,
    COUNT(e.user_id) AS n_exposed_unique,
    COUNT(l.user_id) AS n_ledger_booked_unique,
    COUNT(t.user_id) AS n_telemetry_booked_unique
FROM matured a
LEFT JOIN exposed e
  ON e.experiment_id = a.experiment_id
 AND e.user_id = a.user_id
LEFT JOIN ledger_booked l
  ON l.experiment_id = a.experiment_id
 AND l.user_id = a.user_id
LEFT JOIN telemetry_booked t
  ON t.experiment_id = a.experiment_id
 AND t.user_id = a.user_id
GROUP BY a.variant
ORDER BY a.variant;
```

**Điểm cần điều chỉnh trong dữ liệu thật:**

1. `:snapshot_at` là **tham số của trình thực thi**, không phải cú pháp literal của mọi SQL engine.
2. Cần biết ingestion lag thực tế, không luôn là **một ngày** như giả định trong ví dụ.
3. `status='VALID'` là placeholder nghiệp vụ cho trạng thái booking hợp lệ; phải áp quy tắc **hủy/hoàn/đơn trùng** đúng dữ liệu thật.
4. Nếu nhiều dòng booking hợp lệ của một người, `DISTINCT user_id` giữ outcome nhị phân theo người.
5. Nên **so tập ID** ledger với telemetry, không chỉ so số đếm: một nguồn có thể thiếu 100 người và thừa 100 người mà tổng vẫn bằng nhau.
6. Query mẫu chỉ tính assignment trưởng thành theo `t_0`; nếu một nhánh có nhiều người chưa mature, cần báo **matured coverage** theo nhánh và lý do trước khi so KPI.
7. Cần xác định `t0` cùng ngữ nghĩa cho cả A/B; không dùng `exposed_at` cho một nhóm và `assigned_at` cho nhóm kia.
8. Việc lọc cohort trưởng thành có thể tạo **sample ratio mismatch khác** nếu assignment time, eligibility hoặc ingestion khác theo nhánh.

### 9.4. Đối soát ID, không chỉ kiểm tra tỷ lệ

Sau khi tạo tập `ledger_booked` và `telemetry_booked`, hãy phân loại:

- Có ở cả hai nguồn.
- Chỉ có ở ledger.
- Chỉ có ở telemetry.
- Có cùng booking nhưng khác `user_id` do ID merge.
- Có booking xuất hiện ở telemetry **ngoài cửa sổ 7 ngày**.
- Có trạng thái không hợp lệ hoặc event bị retry nhiều lần.

Với tình huống chính, số booking user chỉ thấy ở ledger là **20 A** và **164 B** nếu telemetry được xác định là tập con của ledger. Trong thực tế, phải kiểm chứng **bao hàm tập hợp** này từ ID, không chỉ suy từ hiệu số tổng.

## 10. Thực hành Python: tái tạo SRM, coverage và KPI giả

Đoạn mã sau dùng `pandas`, `numpy` và `scipy`. Mọi đầu vào lấy đúng từ **bảng tổng hợp giả định** ở mục 3; không cần đọc file ngoài. **Không tạo 10.000 dòng “phân ngẫu nhiên” nhân tạo từ những số đã chốt rồi xem đó là bằng chứng randomization hoạt động.**

### 10.1. Khai báo và kiểm tra dữ liệu tổng hợp

```python
import numpy as np
import pandas as pd
from scipy.stats import chi2, chisquare, norm

aa = pd.DataFrame({
    "variant": ["A", "B"],
    "assigned_users": [5000, 5000],
    "exposure_users": [4800, 4200],
    "ledger_booked_users": [500, 500],
    "telemetry_booked_users": [480, 336],
}).set_index("variant")

assert set(aa.index) == {"A", "B"}
assert aa["assigned_users"].sum() == 10_000
assert aa["exposure_users"].sum() == 9_000

assert (
    aa["exposure_users"] <= aa["assigned_users"]
).all()
assert (
    aa["ledger_booked_users"] <= aa["assigned_users"]
).all()
assert (
    aa["telemetry_booked_users"]
    <= aa["ledger_booked_users"]
).all()

print(aa)
```

Mỗi cột `*_users` là số **người dùng duy nhất**; không thể thay bằng số event nếu người dùng có nhiều sự kiện.

### 10.2. SRM tại hai tầng

```python
allocation = np.array([0.5, 0.5])

def srm_test(observed, allocation):
    observed = np.asarray(observed, dtype=float)
    allocation = np.asarray(allocation, dtype=float)
    assert np.isclose(allocation.sum(), 1.0)
    assert (allocation > 0).all()
    expected = observed.sum() * allocation
    assert (expected >= 5).all(), (
        "Nếu expected quá nhỏ, xem xét exact test"
    )
    chi2_stat, p_value = chisquare(
        f_obs=observed, f_exp=expected
    )
    return {
        "n": int(observed.sum()),
        "expected": expected,
        "chi2": float(chi2_stat),
        "p_value": float(p_value),
    }

assignment_srm = srm_test(
    aa["assigned_users"].to_numpy(), allocation
)
exposure_srm = srm_test(
    aa["exposure_users"].to_numpy(), allocation
)

assert np.isclose(assignment_srm["chi2"], 0.0)
assert np.isclose(assignment_srm["p_value"], 1.0)
assert np.isclose(exposure_srm["chi2"], 40.0)
assert np.isclose(
    exposure_srm["p_value"], chi2.sf(40, df=1)
)
assert 2.0e-10 < exposure_srm["p_value"] < 3.0e-10

print("SRM assignment:", assignment_srm)
print("SRM exposure:", exposure_srm)
```

**Đọc kết quả:** Trong mô hình phân bổ Bernoulli 50:50 và exposure thực sự đối xứng, assignment `p=1` còn exposure `p≈2,54×10⁻¹⁰`. Kiểm định này **không phân biệt được nguyên nhân cụ thể của sự thiếu exposure**; cần truy vết pipeline.

### 10.3. Tính coverage và đối soát booking

```python
aa["exposure_coverage"] = (
    aa["exposure_users"] / aa["assigned_users"]
)
aa["missing_exposure_users"] = (
    aa["assigned_users"] - aa["exposure_users"]
)
aa["booking_capture"] = (
    aa["telemetry_booked_users"] / aa["ledger_booked_users"]
)
aa["missing_booking_users"] = (
    aa["ledger_booked_users"]
    - aa["telemetry_booked_users"]
)

assert np.isclose(aa.loc["A", "exposure_coverage"], .96)
assert np.isclose(aa.loc["B", "exposure_coverage"], .84)
assert np.isclose(aa.loc["A", "booking_capture"], .96)
assert np.isclose(aa.loc["B", "booking_capture"], .672)
assert aa.loc["A", "missing_exposure_users"] == 200
assert aa.loc["B", "missing_exposure_users"] == 800
assert aa.loc["A", "missing_booking_users"] == 20
assert aa.loc["B", "missing_booking_users"] == 164

exposure_gap_pp = 100 * (
    aa.loc["B", "exposure_coverage"]
    - aa.loc["A", "exposure_coverage"]
)
capture_gap_pp = 100 * (
    aa.loc["B", "booking_capture"]
    - aa.loc["A", "booking_capture"]
)

assert np.isclose(exposure_gap_pp, -12.0)
assert np.isclose(capture_gap_pp, -28.8)

print(aa[[
    "exposure_coverage",
    "booking_capture",
    "missing_exposure_users",
    "missing_booking_users",
]])
print({
    "exposure_coverage_gap_pp_B_minus_A": exposure_gap_pp,
    "booking_capture_gap_pp_B_minus_A": capture_gap_pp,
})
```

**Không được nhầm hai loại capture:** exposure coverage lấy `exposure_users/assigned_users`; booking capture lấy `telemetry_booked/ledger_booked`. Một giá trị **84%** không thể thay thế giá trị **67,2%** vì tử/mẫu khác nhau.

### 10.4. Tính hai bộ KPI với nguồn đo khác nhau

```python
aa["cvr_ledger_assigned"] = (
    aa["ledger_booked_users"] / aa["assigned_users"]
)
aa["cvr_telemetry_exposure"] = (
    aa["telemetry_booked_users"] / aa["exposure_users"]
)
aa["cvr_telemetry_assigned"] = (
    aa["telemetry_booked_users"] / aa["assigned_users"]
)

ledger_diff = (
    aa.loc["B", "cvr_ledger_assigned"]
    - aa.loc["A", "cvr_ledger_assigned"]
)
telemetry_diff = (
    aa.loc["B", "cvr_telemetry_exposure"]
    - aa.loc["A", "cvr_telemetry_exposure"]
)
telemetry_assigned_diff = (
    aa.loc["B", "cvr_telemetry_assigned"]
    - aa.loc["A", "cvr_telemetry_assigned"]
)

assert np.isclose(ledger_diff, 0.0)
assert np.isclose(telemetry_diff, -0.02)
assert np.isclose(telemetry_assigned_diff, -0.0288)
assert np.isclose(
    aa.loc["A", "cvr_telemetry_exposure"], 0.10
)
assert np.isclose(
    aa.loc["B", "cvr_telemetry_exposure"], 0.08
)

print({
    "ledger_assigned_difference_pp": 100*ledger_diff,
    "telemetry_exposure_difference_pp": 100*telemetry_diff,
    "telemetry_assigned_difference_pp": 100*telemetry_assigned_diff,
})
```

Kết quả **0 pp**, **−2 pp** và **−2,88 pp** không mâu thuẫn toán học: chúng là **ba estimand/định nghĩa KPI dữ liệu khác nhau**. Chỉ `ledger/assignment` được **giả định là dữ liệu đúng** trong tình huống học tập.

### 10.5. Kiểm định hai tỷ lệ từ telemetry

```python
n_a = int(aa.loc["A", "exposure_users"])
n_b = int(aa.loc["B", "exposure_users"])
x_a = int(aa.loc["A", "telemetry_booked_users"])
x_b = int(aa.loc["B", "telemetry_booked_users"])

p_a = x_a / n_a
p_b = x_b / n_b
delta = p_b - p_a

# Kiểm định z hai phía với pooled rate dưới H0.
p_pool = (x_a + x_b) / (n_a + n_b)
se_null = np.sqrt(
    p_pool * (1-p_pool) * (1/n_a + 1/n_b)
)
z_stat = delta / se_null
p_two_sided = 2 * norm.sf(abs(z_stat))

# CI Wald 95%, KHÔNG pooled (minh họa).
se_wald = np.sqrt(
    p_a*(1-p_a)/n_a + p_b*(1-p_b)/n_b
)
zcrit = norm.ppf(0.975)
ci_diff = (
    delta-zcrit*se_wald,
    delta+zcrit*se_wald,
)

assert np.isclose(delta, -0.02)
assert -3.4 < z_stat < -3.1
assert 0.0008 < p_two_sided < 0.0012
assert np.allclose(
    100*np.array(ci_diff), [-3.18, -0.82], atol=0.04
)

print({
    "delta_B_minus_A_pp": 100*delta,
    "z_statistic": z_stat,
    "p_two_sided": p_two_sided,
    "Wald_95_CI_pp": tuple(
        100*v for v in ci_diff
    ),
})
```

**Bẫy cần nhớ:** `p≈0,001` và CI không chứa 0 là bằng chứng rằng **dữ liệu telemetry được phân tích đang lệch**, trong những giả định của kiểm định. Nó không chứng minh B thực sự xấu hơn A vì **hai nhánh cùng sản phẩm** và phép đo đã có sai lệch lớn so với ledger.

### 10.6. Mẫu số exposure bị chọn lọc: không dùng để đo ITT

Khi muốn báo **tác động của việc được phân nhóm** (intention-to-treat) trong một A/B test, mẫu số chính thường dựa trên **người được gán và đủ điều kiện**; việc dùng chỉ những người có exposure event có thể thay đổi population và gây selection bias, nhất là khi treatment làm thay đổi khả năng đạt trigger.

Trong A/A, tỷ lệ `480/4800` và `336/4200` giúp phát hiện lỗi instrumentation, nhưng không thay cho KPI định nghĩa `booked_7d` trên **toàn bộ assignment**.

### 10.7. Ví dụ thứ hai: phân bổ 70:30

Đây là **trường hợp độc lập** để luyện dùng expected ratio khác, không trộn vào bảng chính.

```python
custom_srm = srm_test(
    observed=np.array([6950, 3050]),
    allocation=np.array([0.7, 0.3]),
)

assert np.allclose(custom_srm["expected"], [7000, 3000])
assert np.isclose(custom_srm["chi2"], 2500/7000 + 2500/3000)
assert 0.25 < custom_srm["p_value"] < 0.30
print(custom_srm)
```

Nếu sai cấu hình `allocation=[0.5,0.5]`, bạn sẽ nhận một SRM alarm **không phản ánh thiết kế thực**. Việc khớp expected ratio là một phần của **data contract**, không phải tham số có thể tùy chỉnh để lấy p-value đẹp.

### 10.8. Mô phỏng false alarms trong A/A hợp lệ

Để thấy `p<0,05` đôi khi xuất hiện dưới null, mô phỏng **1.000 lần A/A độc lập** với hai nhóm **mỗi nhóm 5.000 người** và xác suất booking thật `p_A=p_B=0,10`:

```python
rng = np.random.default_rng(2026)
R = 1000
n_per_arm = 5000

# Mỗi hàng là một lần A/A độc lập dưới null.
bookings = rng.binomial(
    n=n_per_arm, p=0.10, size=(R, 2)
)
p1 = bookings[:, 0] / n_per_arm
p2 = bookings[:, 1] / n_per_arm
pool = bookings.sum(axis=1) / (2*n_per_arm)
se = np.sqrt(
    pool*(1-pool)*(2/n_per_arm)
)
z = (p2-p1) / se
aa_pvalues = 2*norm.sf(np.abs(z))

false_alarm_rate = float(np.mean(aa_pvalues < .05))
expected_false_alarms = R * .05

print({
    "simulated_false_alarm_rate": false_alarm_rate,
    "simulated_false_alarm_count": int(
        (aa_pvalues < .05).sum()
    ),
    "expected_false_alarm_count": expected_false_alarms,
})

# Thống kê mô phỏng dao động, không assert phải đúng 50.
assert 0.02 < false_alarm_rate < 0.08
```

**Diễn giải đúng:** Nếu mô hình và test được hiệu chuẩn, trung bình dài hạn kỳ vọng khoảng **5% false alarms**. Kết quả chạy một seed cụ thể có thể khác 50/1.000; **không được điều chỉnh seed để ép ra đúng 50**.

### 10.9. Chẩn đoán tự động không phải kết luận cuối

Một rule minh họa để **chặn kết luận A/B** khi nguồn telemetry sai:

```python
srm_alert_threshold = 1e-3
max_exposure_gap_pp = 1.0  # Chỉ ví dụ về ngưỡng nghiệp vụ.

reasons = []

if exposure_srm["p_value"] < srm_alert_threshold:
    reasons.append("EXPOSURE_SRM_ALERT")

if abs(exposure_gap_pp) > max_exposure_gap_pp:
    reasons.append("DIFFERENTIAL_EXPOSURE_COVERAGE")

if abs(capture_gap_pp) > 1.0:
    reasons.append("DIFFERENTIAL_BOOKING_CAPTURE")

qa_status = "BLOCK" if reasons else "REVIEW"
assert qa_status == "BLOCK"
assert "EXPOSURE_SRM_ALERT" in reasons
assert "DIFFERENTIAL_BOOKING_CAPTURE" in reasons

print({"qa_status": qa_status, "reasons": reasons})
```

**Mức 1 pp và `10^{-3}` trong đoạn mã chỉ là ví dụ**. Tổ chức phải tự định ngưỡng theo chất lượng đo, false alarms, rủi ro triển khai và yêu cầu đo lường. `REVIEW` khi không có alert **không có nghĩa tự động PASS**.

## 11. Thực hành R: tính cùng kết quả

Ví dụ dưới dùng **base R** để tính toán từ bảng tổng hợp, không cần package thêm. Có thể chạy độc lập với Python.

### 11.1. Dữ liệu và kiểm tra ràng buộc

```r
aa <- data.frame(
  variant = c("A", "B"),
  assigned_users = c(5000L, 5000L),
  exposure_users = c(4800L, 4200L),
  ledger_booked_users = c(500L, 500L),
  telemetry_booked_users = c(480L, 336L),
  stringsAsFactors = FALSE
)
rownames(aa) <- aa$variant

stopifnot(
  sum(aa$assigned_users) == 10000L,
  sum(aa$exposure_users) == 9000L,
  sum(aa$ledger_booked_users) == 1000L,
  sum(aa$telemetry_booked_users) == 816L,
  all(aa$exposure_users <= aa$assigned_users),
  all(aa$telemetry_booked_users <= aa$ledger_booked_users)
)
print(aa)
```

### 11.2. SRM ở assignment và exposure

```r
srm_test <- function(observed, allocation) {
  stopifnot(
    all(observed >= 0),
    all(allocation > 0),
    isTRUE(all.equal(sum(allocation), 1))
  )
  expected <- sum(observed)*allocation
  stopifnot(all(expected >= 5))

  stat <- sum((observed-expected)^2/expected)
  list(
    expected = expected,
    chi2 = stat,
    df = length(observed)-1L,
    p_value = pchisq(
      stat, df=length(observed)-1L,
      lower.tail=FALSE
    )
  )
}

assigned_srm <- srm_test(
  aa$assigned_users, c(0.5, 0.5)
)
exposure_srm <- srm_test(
  aa$exposure_users, c(0.5, 0.5)
)

stopifnot(
  isTRUE(all.equal(assigned_srm$chi2, 0)),
  isTRUE(all.equal(assigned_srm$p_value, 1)),
  isTRUE(all.equal(exposure_srm$chi2, 40)),
  exposure_srm$p_value > 2e-10,
  exposure_srm$p_value < 3e-10
)

print(assigned_srm)
print(exposure_srm)
```

**Lưu ý:** `pchisq` với một bậc tự do sử dụng xấp xỉ kiểm định Pearson như Python. Với kiểm định một nhóm nhị thức có expected nhỏ, có thể dùng `binom.test()` khi thiết kế cho phép.

### 11.3. Coverage, KPI gốc và KPI telemetry

```r
aa$exposure_coverage <- (
  aa$exposure_users/aa$assigned_users
)
aa$booking_capture <- (
  aa$telemetry_booked_users/aa$ledger_booked_users
)
aa$ledger_rate <- (
  aa$ledger_booked_users/aa$assigned_users
)
aa$telemetry_rate <- (
  aa$telemetry_booked_users/aa$exposure_users
)

diff_coverage <- (
  aa["B","exposure_coverage"]
  - aa["A","exposure_coverage"]
)
diff_capture <- (
  aa["B","booking_capture"]
  - aa["A","booking_capture"]
)
diff_ledger <- aa["B","ledger_rate"] - aa["A","ledger_rate"]
diff_telemetry <- (
  aa["B","telemetry_rate"] - aa["A","telemetry_rate"]
)

stopifnot(
  isTRUE(all.equal(diff_coverage, -0.12)),
  isTRUE(all.equal(diff_capture, -0.288)),
  isTRUE(all.equal(diff_ledger, 0)),
  isTRUE(all.equal(diff_telemetry, -0.02))
)

print(aa)
print(list(
  coverage_gap_pp = 100*diff_coverage,
  booking_capture_gap_pp = 100*diff_capture,
  ledger_effect_pp = 100*diff_ledger,
  telemetry_effect_pp = 100*diff_telemetry
))
```

### 11.4. Kiểm định KPI hai tỷ lệ và CI Wald

```r
n_a <- aa["A", "exposure_users"]
n_b <- aa["B", "exposure_users"]
x_a <- aa["A", "telemetry_booked_users"]
x_b <- aa["B", "telemetry_booked_users"]

p_a <- x_a/n_a
p_b <- x_b/n_b
delta <- p_b-p_a

p_pool <- (x_a+x_b)/(n_a+n_b)
se_null <- sqrt(
  p_pool*(1-p_pool)*(1/n_a+1/n_b)
)
z <- delta/se_null
p_two <- 2*pnorm(-abs(z))

se_wald <- sqrt(
  p_a*(1-p_a)/n_a
  + p_b*(1-p_b)/n_b
)
ci <- delta + c(-1,1)*qnorm(0.975)*se_wald

stopifnot(
  isTRUE(all.equal(delta, -0.02)),
  z > -3.4, z < -3.1,
  p_two > 0.0008, p_two < 0.0012,
  all(abs(100*ci-c(-3.18,-0.82)) < 0.04)
)

print(list(
  delta_pp = 100*delta,
  z_statistic = z,
  p_two_sided = p_two,
  CI_Wald_95_pp = 100*ci
))
```

**Không nhầm A/B orientation:** `delta=p_b-p_a`, nên dấu âm nghĩa B có tỷ lệ **telemetry thấp hơn** A. Trong ví dụ cùng sản phẩm này, đó không phải bằng chứng B làm giảm booking.

### 11.5. Trường hợp phân bổ 70:30 và false alarms

```r
custom <- srm_test(
  observed=c(6950,3050),
  allocation=c(0.7,0.3)
)
stopifnot(
  isTRUE(all.equal(custom$chi2, 2500/7000+2500/3000)),
  custom$p_value > 0.25,
  custom$p_value < 0.30
)

set.seed(2026)
R <- 1000L
n_per_arm <- 5000L

bookings_a <- rbinom(R, n_per_arm, 0.10)
bookings_b <- rbinom(R, n_per_arm, 0.10)
p_a_sim <- bookings_a/n_per_arm
p_b_sim <- bookings_b/n_per_arm
p_pool_sim <- (
  bookings_a+bookings_b
)/(2*n_per_arm)

se_sim <- sqrt(
  p_pool_sim*(1-p_pool_sim)*2/n_per_arm
)
pvals <- 2*pnorm(
  -abs((p_b_sim-p_a_sim)/se_sim)
)
false_alarm_fraction <- mean(pvals < 0.05)

stopifnot(
  false_alarm_fraction > 0.02,
  false_alarm_fraction < 0.08
)
print(list(
  allocation_70_30=custom,
  false_alarm_fraction=false_alarm_fraction,
  expected_false_alarms=R*0.05
))
```

Khi hai nhóm thật có cùng xác suất booking, một phần phép kiểm định vẫn cho `p<0,05`. Điều cần xem là **hành vi tổng thể và tính hợp lệ dữ liệu**, không kỳ vọng mọi lần A/A đều ra p-value lớn.

## 12. Đánh giá chất lượng A/A trên nhiều lần chạy

### 12.1. Vì sao một lần A/A chưa đủ?

Một lần chạy chỉ bao phủ:

- Các thiết bị, client versions, khu vực và thời gian đã xuất hiện.
- Một cấu hình assignment và một snapshot dữ liệu.
- Một tập người dùng ngẫu nhiên cụ thể.
- Một mức lưu lượng đủ hoặc chưa đủ để phát hiện lỗi hiếm.

Nếu cùng một pipeline được dùng cho nhiều experiment, có thể cần **các đợt A/A định kỳ hoặc synthetic monitoring** theo quy trình vận hành. A/A không thay thế **unit test, integration test, schema contracts và QA ứng dụng**.

### 12.2. P-value histogram qua nhiều lần A/A

Nếu có nhiều lần A/A độc lập hợp lệ và một KPI theo đúng null:

- Các p-value thường không nên bị tập trung bất thường ở gần 0.
- Có thể xuất hiện khoảng 5% `p<0,05` với kiểm định hai phía hiệu chuẩn tốt.
- Kiểm định rời rạc, điều chỉnh nhiều phép kiểm định, tương quan giữa lượt chạy và chọn lọc công bố có thể làm phân phối khác lý tưởng.

**Không dùng histogram p-value để kết luận mọi sai lệch hạ tầng.** Một bug mất 20% event ở **cả hai nhánh** có thể vẫn cho histogram trông bình thường nhưng KPI absolute sai.

### 12.3. Coverage CI và ngưỡng sai khác thực tế

Nếu mục tiêu là chứng minh chênh lệch coverage giữa A/B **đủ nhỏ**, một phép kiểm định không tìm thấy khác biệt **không chứng minh tương đương**.

Ví dụ định nghĩa trước biên chấp nhận:

\[
|\operatorname{Coverage}_B-\operatorname{Coverage}_A|
<\delta_{\mathrm{coverage}},
\]

với `\delta_{\mathrm{coverage}}` do nhóm vận hành chọn theo rủi ro (ví dụ **1 pp** chỉ để minh họa). Khi muốn chứng minh **sự tương đương trong biên**, cần thiết kế suy luận **equivalence** hoặc một quy tắc CI được hiệu chuẩn với biên tương ứng, không dựa vào `p>0,05`.

Trong bộ dữ liệu chính, chênh lệch coverage **−12 pp**, đã vượt xa biên giả định 1 pp nên cần điều tra bất kể KPI p-value thế nào.

### 12.4. SRM p-value qua thời gian

Một chuỗi cảnh báo nên đi kèm **đồ thị số lượng thực tế và kỳ vọng**, thời điểm thay đổi SDK/flag và số người còn thiếu. Ví dụ:

| Giờ | A assigned | B assigned | A exposed | B exposed | Release |
|---|---:|---:|---:|---:|---|
| 09:00 | 500 | 500 | 485 | 483 | Trước cập nhật |
| 10:00 | 500 | 500 | 482 | 420 | SDK mới trên B |
| 11:00 | 500 | 500 | 480 | 408 | SDK mới trên B |

**Đây là ví dụ thời gian riêng**, không cộng vào bảng 10.000 người. Nó gợi ý một **điểm gãy** cần kiểm tra quanh bản phát hành SDK, nhưng không tự chứng minh SDK là nguyên nhân nếu còn những thay đổi đồng thời.

## 13. Những trường hợp A/A có thể “qua mặt” kiểm tra đơn giản

### 13.1. Lỗi giống nhau trên cả hai nhánh

Giả sử cả A và B đều mất **25% booking events**, tỷ lệ mất như nhau. Dashboard có thể thấy hai KPI bằng nhau và SRM không báo, nhưng **giá trị tuyệt đối bị thấp**.

Giải pháp: đối soát với **nguồn booking độc lập** và kiểm tra coverage tuyệt đối, không chỉ chênh lệch A−B.

### 13.2. Sticky assignment hỏng nhưng số lượng vẫn 50:50

Một người dùng đổi từ A sang B giữa hai phiên; người khác đổi từ B sang A. Tổng số người theo event cuối vẫn có thể gần đúng 50:50, nhưng treatment history bị trộn.

Giải pháp: kiểm tra **số variant khác nhau trên mỗi user/experiment/version**, user identity và timeline. Một SRM p-value tốt **không chứng minh sticky**.

### 13.3. Client/server tính hash khác nhau

Hai thành phần cùng nhận user nhưng dùng **khác salt**, khác thuật toán chuẩn hóa ID hoặc khác experiment version. User có thể bị ghi variant A ở assignment service nhưng telemetry ghi B.

Giải pháp: nguồn assignment đáng tin, contract giữa client/server, đối soát **variant theo user_id**, kiểm tra các phiên bản SDK.

### 13.4. Khác biệt phần trăm do denominator mismatch

Nhóm A dùng người được gán, B dùng người xem màn hình; hoặc A tính unique booking còn B tính số booking. Thậm chí hệ thống có thể trả số đúng về số học nhưng **không còn một định nghĩa KPI chung**.

Giải pháp: định nghĩa metric có version, numerator/denominator, grain, window, filters và status rõ ràng; cùng code path cho các variant.

### 13.5. Outcome chưa đủ thời gian

Nếu nhóm B nhiều người gán gần cuối kỳ, nhiều người B chưa đủ 7 ngày. Gán các người đó bằng 0 tạo chênh lệch giả.

Giải pháp: cohort maturity theo **assignment_at**, snapshot/lag đối xứng và đánh dấu missing/censoring.

### 13.6. Group-level assignment nhưng phân tích theo user độc lập

Nếu random theo **cửa hàng**, người dùng cùng cửa hàng chịu cùng treatment và có outcome phụ thuộc. Kiểm định z như có 10.000 user độc lập có thể **đánh giá thiếu uncertainty**.

Giải pháp: phân tích/cỡ mẫu ở cấp **randomization unit**, hoặc phương pháp cluster-aware được thiết kế phù hợp; không áp cùng kiểm định SRM user-level mặc định.

### 13.7. Các nhánh thật sự không còn cùng sản phẩm

Một nhãn chỉ bật **log mới**, nhưng code log làm tăng latency hoặc lỗi giao diện, nên trải nghiệm A/B khác. Lúc đó KPI có thể thay đổi thật vì instrumentation đã tạo **một can thiệp sản phẩm**.

Giải pháp: xác minh nội dung, performance, network, pricing, feature flags và server responses tương đương. “Gọi là A/A” không làm cho treatment effect chắc chắn bằng 0.

## 14. Mẫu báo cáo A/A cho nhóm kỹ thuật và kinh doanh

### 14.1. Executive summary nên nêu kết luận đo lường trước hiệu ứng

> **Kết quả A/A giả định:** Hai nhánh hiển thị cùng trải nghiệm và assignment service ghi nhận 5.000 người A, 5.000 người B, đúng số kỳ vọng 50:50. Tuy nhiên, analytics chỉ ghi exposure cho 4.800 A và 4.200 B (**coverage 96% so với 84%**), tạo SRM ở tầng exposure (**`\chi^2=40`, p≈2,54×10⁻¹⁰**) dưới giả định trigger đối xứng. Booking ledger đối soát 500 người mỗi nhóm (10%/10%) nhưng telemetry chỉ bắt 480 A và 336 B, tương đương capture 96% so với 67,2%. Vì vậy dashboard telemetry hiện tỷ lệ 10%/8% (**−2 pp**) dù cùng trải nghiệm; **không thể dùng KPI telemetry này để ra quyết định A/B**. Đề nghị **BLOCK** việc sử dụng pipeline hiện tại cho A/B, truy vết SDK/trigger/join/ingestion và chạy lại kiểm tra sau sửa lỗi.

Trong một báo cáo hoàn chỉnh, thêm **ID thử nghiệm, thời gian, tiêu chí đủ điều kiện, source/snapshot version, dữ liệu thiếu, phân khúc lỗi và owner điều tra**.

### 14.2. Bảng kiểm tra có thể gửi Prime/đội sản phẩm

| Gate | Bằng chứng trong ví dụ | Trạng thái |
|---|---|---|
| Assignment counts theo 50:50 | 5.000 / 5.000; `\chi^2=0` | **Không có SRM theo số lượng** |
| Sticky assignment | Chưa có dữ liệu user timeline | **CHƯA XÁC MINH** |
| Unique exposure coverage | 96% A / 84% B; gap −12 pp | **FAIL** |
| SRM trên exposure | `\chi^2=40`, p≈2,54×10⁻¹⁰ | **ALERT** |
| Booking telemetry capture | 96% A / 67,2% B | **FAIL** |
| Ledger/assignment CVR | 10% A / 10% B | **Bằng nhau trong giả định** |
| Telemetry/exposure CVR | 10% A / 8% B | **KHÔNG ĐÁNG TIN CẬY ĐỂ SO TÁC ĐỘNG** |
| Đủ cửa sổ bảy ngày | Được giả định cho bảng toy | **Chỉ giả định; phải kiểm tra trên thực tế** |
| Guardrails và phân khúc | Chưa có trong dữ liệu toy | **CHƯA XÁC MINH** |
| Sẵn sàng mở A/B dùng telemetry hiện tại | Lỗi đo theo nhánh chưa giải quyết | **BLOCK** |

**Không tự đánh dấu PASS** đối với các kiểm tra chưa có dữ liệu. Một lần A/A kỹ thuật đạt nếu đúng những **gate đã xác định trước**, chứ không phải nhờ một câu “p-value không significant”.

### 14.3. Quy trình xử lý khi có SRM

```mermaid
flowchart TD
    A["Phát hiện SRM hoặc KPI A/A lệch"] --> B["Xác nhận experiment/version và expected allocation"]
    B --> C["Đếm user assignment gốc + dedup"]
    C --> D{"Assignment lệch theo thiết kế?"}
    D -->|Có| E["Rà bucketing, eligibility, ID, config và cluster"]
    D -->|Không| F["Rà exposure/trigger/SDK, filters, joins"]
    E --> G["Đối soát source + fix nguyên nhân"]
    F --> H["Đối soát numerator với booking ledger"]
    H --> G
    G --> I["Kiểm tra lại các segment và cửa sổ matured"]
    I --> J{"Tất cả gate bắt buộc đạt?"}
    J -->|Không| K["Chưa triển khai A/B dựa trên pipeline này"]
    J -->|Có| L["Ký duyệt data contract và tiến hành A/B"]
```

**Kết quả “assignment counts không lệch” không chứng minh toàn bộ assignment integrity**, nhưng giúp định hướng điều tra theo lineage.

## 15. Các sai lầm phổ biến

| Sai lầm | Rủi ro | Cách sửa |
|---|---|---|
| “A/A đúng nghĩa thì hai CVR phải bằng chính xác” | Nhầm dao động mẫu với lỗi | Dùng ước lượng, CI, cơ chế đo và hành vi kiểm định hợp lệ. |
| “p-value A/A >0,05 nghĩa hạ tầng hoàn hảo” | Không phát hiện bug đối xứng hoặc thiếu power | Kiểm tra source-of-truth, coverage tuyệt đối, sticky và schema. |
| “SRM = bất kỳ chênh lệch số lượng nào” | Đánh dấu sai biến động ngẫu nhiên | So với expected ratio và cơ chế phân ngẫu nhiên. |
| Áp `50:50` dù cấu hình `70:30` | SRM giả | Lấy allocation config thực theo thời gian/stratum. |
| SRM chỉ ở exposure được hiểu assignment hash sai | Điều tra sai tầng | Kiểm tra source assignment, trigger, client và lọc cohort. |
| Tưởng `\chi^2=0` chứng minh randomization | Tổng đúng vẫn có thể có selection/variant switching | Audit per-user variant, hashing và các nhóm nền. |
| Đếm `COUNT(*)` trên exposure | Một user nhiều event làm n sai | Đếm distinct user, chống join nhiều-nhiều. |
| Dùng booking telemetry mà không đối soát ledger | Numerator có thể bị thất lạc theo nhánh | Kiểm tra capture theo ID và status. |
| Dùng exposure làm mẫu số ITT mà không định nghĩa | Thay đổi population và bị selection | Tách assigned KPI và triggered KPI. |
| Kết hợp tử số ledger với mẫu số session | Grain khác nhau gây KPI sai | Chuẩn hóa cả hai ở mức user. |
| Đếm người chưa đủ bảy ngày là không booking | Tạo khác biệt giả theo cohort | Chốt maturity và ingestion lag. |
| Chỉ xem toàn bộ, không xem app version/region | Bỏ qua lỗi chỉ ở một phân khúc | Chẩn đoán có hệ thống theo segment. |
| Chạy lại test đến khi p>0,05 | Chọn lọc lần chạy, che lỗi | Theo dõi nguồn lỗi và quy tắc chốt từ trước. |
| Mỗi giờ chạy fixed-horizon test và coi p<0,05 là lỗi | Tăng false alarms khi liên tục nhìn | Dùng alert được hiệu chuẩn/sequential procedure. |
| Chỉ xem p<0,05 ở một trong 20 KPI rồi kết luận | Multiple testing tạo false alarms | Báo toàn bộ và xét cơ chế/điều chỉnh thích hợp. |
| Tưởng A/A tự phát hiện mọi tracking bug | Lỗi đồng đều có thể không tạo chênh lệch | Unit/integration tests và đối soát tuyệt đối. |
| Lỗi dữ liệu nhưng vẫn tiến hành rollout A/B | Kết luận sai, chi phí kinh doanh | BLOCK metric không đáng tin, sửa và kiểm tra lại. |
| Xem A/A là kiểm định tính năng mới | Hai nhánh phải tương đương | Nếu UI khác thật, đó là A/B cần thiết kế đúng. |

## 16. Bài tập tự luyện

Các bài 1–10 dùng **bảng 10.000 người giả định ở mục 3**. Các bài 11–15 là tình huống **riêng biệt**, không được cộng dữ liệu vào bảng chính.

### Bài 1 — Tại sao cần A/A?

Một nhóm muốn thử biểu mẫu thuê mới và dự kiến chạy A/B. Hãy nêu **ba vấn đề về hạ tầng** mà A/A có thể phát hiện, một loại lỗi A/A có thể **không** phát hiện, và lý do không nên chỉ nhìn một p-value.

### Bài 2 — SRM assignment

10.000 người được gán đúng 50:50, số quan sát A=5.000 và B=5.000. Hãy tính expected counts, `\chi^2` và p-value theo chi-bình phương 1 bậc tự do. Có thể kết luận sticky assignment đã đúng chưa?

### Bài 3 — SRM exposure

Analytics chỉ có exposure unique A=4.800 và B=4.200. Nếu hai nhánh có cùng xác suất vào tập exposure, hãy tính expected counts, `\chi^2` và p-value. Vì sao phép kiểm định này không tự xác định được lỗi nằm ở SDK, trigger hay join?

### Bài 4 — Exposure coverage

Tính tỷ lệ coverage assignment→exposure của hai nhánh, số người chưa có exposure log và chênh lệch **điểm phần trăm** B−A. Có thể khẳng định tất cả người không có log đều thật sự bị SDK làm mất event không?

### Bài 5 — Booking capture

Booking ledger có 500 người mỗi nhánh, telemetry có 480 A và 336 B. Tính tỷ lệ capture, số booking không thấy trong telemetry và chênh lệch coverage booking B−A. Phải làm gì để kiểm tra việc telemetry là **tập con đúng** của ledger?

### Bài 6 — Hai KPI chuyển đổi

Tính:

1. Booking telemetry / exposure users ở A/B.
2. Booking ledger / assignment users ở A/B.
3. Booking telemetry / assignment users ở A/B.

Viết chênh lệch B−A của cả ba theo điểm phần trăm và giải thích vì sao **không được trộn mẫu số**.

### Bài 7 — Kiểm định KPI bị đo sai

Với `x_A=480,n_A=4800`, `x_B=336,n_B=4200`, hãy tính tỷ lệ gộp dưới `H_0` và kiểm định z hai phía. Vì sao p-value khoảng 0,001 **không đủ** để kết luận nhánh B gây giảm booking?

### Bài 8 — CI và tín hiệu giả

Với `\hat p_A=10\%,\hat p_B=8\%`, hãy tính xấp xỉ CI Wald 95% cho `p_B-p_A`. CI không chứa 0; điều đó cho phép và không cho phép kết luận gì trong A/A?

### Bài 9 — Cohort chưa trưởng thành

Giả sử hệ thống chốt dữ liệu sáng 10/12 nhưng một số người được phân vào A/B ngày 8/12. Outcome `booked_7d` có thể bị gán 0 hay chưa? Thiết kế snapshot nào phù hợp và sao phải chú ý ingestion lag?

### Bài 10 — Gate quyết định

Thiết kế A/A có assignment count đúng, nhưng exposure coverage A/B là 96%/84% và booking capture 96%/67,2%. Bạn nên cho phép nhóm sản phẩm **ra quyết định A/B từ telemetry** không? Viết ít nhất ba bước khắc phục.

### Bài 11 — Phân bổ 70:30

Trong một lần A/A **khác** có tổng 10.000 người, cấu hình 70% A/30% B và quan sát 6.950 A/3.050 B. Tính expected counts và `\chi^2`. Vì sao dùng expected 5.000/5.000 là sai?

### Bài 12 — Khác cấu hình theo thời gian

Ngày 1 cấu hình A:B=70:30 với 1.000 người, ngày 2 cấu hình 30:70 với 1.000 người. Mỗi ngày quan sát A=500, B=500. Vì sao tổng 1.000/1.000 không đảm bảo assignment theo mỗi ngày đúng? Cần kiểm tra gì?

### Bài 13 — 20 KPI A/A

Một nhóm kiểm định 20 KPI độc lập ở `\alpha=0,05` dưới giả thuyết không, thấy một KPI có `p=0,04`. Có thể coi đây là bằng chứng chắc chắn hệ thống bị lỗi không? Nếu các kiểm định độc lập, xác suất **ít nhất một** false alarm dưới null xấp xỉ bao nhiêu?

### Bài 14 — A/A không phát hiện bug đối xứng

Giả sử A và B đều mất 25% booking events trong telemetry, tỷ lệ mất bằng nhau. Vì sao SRM và chênh lệch KPI có thể trông bình thường? Bạn sẽ thêm kiểu kiểm tra nào?

### Bài 15 — Viết báo cáo A/A

Viết một đoạn 6–8 câu cho ban sản phẩm: mục đích A/A, số assignment, SRM hai tầng, coverage, KPI bị lệch, giới hạn về kết luận và hành động đề xuất. Không viết “B làm giảm chuyển đổi” như một kết luận nhân quả.

## 17. Gợi ý tự đối chiếu bài tập

<details>
<summary>Mở phần gợi ý và đáp án</summary>

**Bài 1.** Ví dụ: A/A có thể phát hiện **SRM do phân nhóm/eligibility sai**, mất event exposure theo nhánh, lỗi mapping variant hoặc tracking KPI. Một lỗi làm **cả hai nhánh cùng mất 25% booking events** có thể không tạo chênh lệch A−B; phải đối soát source-of-truth, không chỉ p-value.

**Bài 2.** `E_A=E_B=5000`; `\chi^2=0`; p=1 theo kiểm định chi-bình phương. Chỉ có thể nói **số lượng trùng tỷ lệ kỳ vọng**; không biết một user có đổi nhánh không, randomization có độc lập với thuộc tính nền không, hoặc có ID trùng không.

**Bài 3.** `n=9000`, `E_A=E_B=4500`. `\chi^2=(300^2/4500)+(300^2/4500)=40`, `p≈2,54\times10^{-10}`. Có mismatch mạnh ở tập exposure theo giả định null nhưng **không xác định nguyên nhân**; cần truy theo assignment, trigger, SDK, filtering, join và ingestion.

**Bài 4.** A `4800/5000=96\%`; B `4200/5000=84\%`; chưa thấy exposure log **200 A** và **800 B**; gap B−A **−12 pp**. “Không có log” có thể do không trigger thật, mất event, sai schema, consent, filtering hoặc join; cần audit.

**Bài 5.** Capture A `480/500=96\%`; B `336/500=67,2\%`. Thiếu **20 A**, **164 B** so với ledger; chênh lệch B−A **−28,8 pp**. Phải đối soát `user_id/booking_id`, trạng thái và mốc thời gian để xác nhận sự kiện telemetry là tập con hợp lệ.

**Bài 6.** (1) `480/4800=10\%` và `336/4200=8\%` → **−2 pp**. (2) `500/5000=10\%` mỗi nhánh → **0 pp**. (3) `480/5000=9,60\%` và `336/5000=6,72\%` → **−2,88 pp**. Mỗi kết quả có **numerator, denominator và population khác**; phải dán nhãn đầy đủ trước khi so.

**Bài 7.** `p_{\mathrm{pool}}=816/9000≈0,090667`. `SE_0=\sqrt{p_{\mathrm{pool}}(1-p_{\mathrm{pool}})(1/4800+1/4200)}≈0,00607`. `z=(0,08-0,10)/SE_0≈-3,30`, p hai phía khoảng **0,001**. Hai nhánh **cùng sản phẩm**; exposure SRM và booking capture khác mạnh, nên kết quả telemetry **không là bằng chứng tác động sản phẩm**.

**Bài 8.** `SE_{\mathrm{Wald}}≈\sqrt{0,1(0,9)/4800+0,08(0,92)/4200}≈0,00602`. `CI_{95\%}≈-0,02±1,96(0,00602)=[-0,0318;-0,0082]`, tức **−3,18 đến −0,82 pp**. CI có thể mô tả sai khác trong **dữ liệu đo**, không chữa sai lệch nguồn; không được suy ra B gây tác động âm.

**Bài 9.** Người gán ngày 8/12 chưa đủ **7 ngày** vào sáng 10/12, nên không được gán `booked_7d=0` như kết quả hoàn chỉnh. Cần chờ `t_0+7 ngày+ingestion lag` hoặc mô hình censoring phù hợp. Phải xét sự khác biệt tỷ trọng cohort chưa trưởng thành giữa hai nhánh.

**Bài 10.** **BLOCK** ra quyết định A/B dựa trên telemetry hiện tại. Kiểm tra (i) source assignment và sticky, (ii) event exposure/trigger theo SDK, app version, platform và region, (iii) ledger–telemetry booking theo ID, (iv) cửa sổ/ingestion lag và bộ lọc, (v) sửa/đối soát lại trước khi mở A/B.

**Bài 11.** Expected 7.000 A/3.000 B, không phải 5.000/5.000. `\chi^2=50^2/7000+50^2/3000≈1,1905`, p khoảng **0,275**. Nếu dùng 50:50, kiểm định sai null hypothesis và báo động sai.

**Bài 12.** Hai ngày lệch mạnh so với cấu hình **700/300** và **300/700**, dù tổng hợp cho 1.000/1.000. Cần kiểm tra **allocation theo thời điểm/stratum**, raw configuration history, cách lọc đủ điều kiện và randomization log từng ngày.

**Bài 13.** Một p=0,04 hoàn toàn có thể là false alarm dưới null. Với **20 kiểm định độc lập** mỗi kiểm định có xác suất dương tính giả 0,05, xác suất **ít nhất một** `p<0,05` là:

\[
1-(1-0{,}05)^{20}
=1-0{,}95^{20}
\approx\mathbf{64{,}2\%}.
\]

Nếu các KPI phụ thuộc nhau, công thức độc lập **không còn chính xác**. Cần xem multiplicity và bằng chứng kỹ thuật.

**Bài 14.** Khi mất event đều, tỷ lệ và SRM A/B có thể vẫn cân, nhưng absolute conversion bị đo thấp. Cần đối chiếu với booking ledger, đếm event missing theo ID, kiểm tra schema, ingestion và consistency của nguồn tuyệt đối.

**Bài 15.** Ví dụ: “A/A giả định cho cùng giao diện hai nhóm đã gán 5.000 A và 5.000 B, không có SRM theo số lượng assignment. Tuy nhiên exposure unique chỉ có 4.800 A/4.200 B, tạo `\chi^2=40` và p≈2,54×10⁻¹⁰ nếu kỳ vọng trigger đối xứng. Coverage tương ứng 96% và 84%. Ledger ghi 500 booking hợp lệ mỗi nhánh (10%/10%), nhưng telemetry chỉ ghi 480 A và 336 B. Vì vậy KPI telemetry/exposure ghi 10% ở A và 8% ở B, chênh −2 pp do nguồn đo chưa đáng tin. Không kết luận B làm giảm booking vì hai nhánh cùng sản phẩm. Cần block pipeline dùng cho A/B, kiểm tra mất event/SDK/join, đối soát ledger rồi thực hiện lại các gate đã chốt.”

</details>

## Checklist triển khai A/A trước A/B

- [ ] Hai nhánh **thật sự cùng trải nghiệm** về chức năng, giao diện, giá và performance.
- [ ] Đã xác định rõ **experiment_id/version**, population, eligibility, randomization unit và `t_0`.
- [ ] Cấu hình **allocation ratio** được lưu theo thời điểm và tầng; không tự mặc định 50:50.
- [ ] `user_id` ổn định, không trùng, không đổi variant trái quy tắc; có kiểm tra client/server salt.
- [ ] Đã đo **SRM trên assignment source** theo đúng cấp và cơ chế randomization.
- [ ] Đã đo **SRM trên exposure/trigger subset** với null hypothesis hợp lệ.
- [ ] Đã phân rã mất exposure theo **SDK, app version, platform, region, thời điểm, consent** nếu có dữ liệu hợp lệ.
- [ ] Đã phân biệt **assigned users**, **unique exposed users**, **event count** và **session count**.
- [ ] Đã kiểm tra `COUNT(DISTINCT user_id)` và join one-to-many/many-to-many.
- [ ] Đã chuẩn hóa **numerator booking hợp lệ**, hủy/hoàn, `booking_id` và nguồn ledger.
- [ ] Đã đối soát **người booking theo ID** giữa telemetry và ledger, không chỉ tổng count.
- [ ] Đã xác minh cohort đủ **7 ngày + ingestion lag**; không gán chưa trưởng thành bằng 0.
- [ ] Đã tính và báo **absolute exposure coverage**, **booking capture**, **chênh lệch theo nhánh**.
- [ ] Đã phân biệt **SRM p-value** với **KPI p-value** và không coi p>0,05 là bằng chứng tương đương.
- [ ] Nếu có kiểm định lặp lại/20 KPI, đã xét **monitoring, false alarms và multiplicity**.
- [ ] Đã kiểm tra **mẫu số KPI ITT** khác với denominator triggered khi cần.
- [ ] Đã kiểm tra những lỗi **đối xứng** có thể không tạo chênh lệch A−B.
- [ ] Có **gate PASS/INVESTIGATE/BLOCK**, owner, log bằng chứng, quy tắc sửa và kiểm tra lại.
- [ ] Không đưa KPI từ pipeline chưa đáng tin vào quyết định rollout tính năng.

## Ghi nhớ

**A/A test không phải để chứng minh hai nhóm có số liệu bằng nhau tuyệt đối, mà để đánh giá hệ thống thực nghiệm có đo và phân bổ đáng tin trước khi chạy A/B hay không.** Trong tình huống 10.000 người giả định, assignment nguồn gốc cân 5.000/5.000, nhưng exposure telemetry lệch 4.800/4.200, tạo **SRM `\chi^2=40`** với p-value khoảng **2,54×10⁻¹⁰** dưới giả định trigger đối xứng. Ledger cho thấy **500/5.000=10%** booking ở mỗi nhóm, trong khi telemetry/exposure cho **10% ở A và 8% ở B**, tạo chênh lệch giả **−2 điểm phần trăm** dù hai nhóm cùng sản phẩm. Vì vậy cần phân biệt **assignment, exposure, booking source, denominator, cohort maturity, kiểm định thống kê và chất lượng đo lường**. Chỉ khi các gate bắt buộc được đối soát và xử lý phù hợp, kết quả A/B tiếp theo mới đủ cơ sở để hỗ trợ khuyến nghị có căn cứ trong **DATA_ANALYTICS**.

