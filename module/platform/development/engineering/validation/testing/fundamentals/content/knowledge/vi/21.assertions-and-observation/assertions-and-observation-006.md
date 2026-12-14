# Sai số cho giá trị số và điều kiện so sánh thời gian

> **Mục tiêu học tập:** Sau bài này, người học có thể (1) giải thích vì sao hai giá trị số hoặc thời điểm có thể khác nhau ở mức biểu diễn dù cùng ý nghĩa theo yêu cầu; (2) phân biệt so sánh bằng tuyệt đối, sai số tuyệt đối, sai số tương đối và khoảng dung sai kết hợp; (3) chọn tolerance từ yêu cầu, độ chính xác dữ liệu và rủi ro thay vì đặt một epsilon tùy tiện; (4) phân biệt sai số tính toán với quy tắc làm tròn nghiệp vụ; (5) xử lý số thực, số thập phân, tiền tệ, NaN và vô cực trong assertion; (6) phân biệt instant, local date/time, timezone và duration; (7) thiết kế điều kiện so sánh timestamp theo độ chính xác, cửa sổ thời gian và ranh giới bao gồm/loại trừ; (8) tránh flaky test do clock, timezone, sleep cố định và bất đồng bộ; và (9) viết assertion có thông báo chẩn đoán đủ để điều tra.

Bài thuộc chương **Assertion và quan sát** của mô-đun **VALIDATION_TESTING_FUNDAMENTALS**. Mô-đun xây dựng nền tảng kiểm thử phần mềm từ phân biệt *error – defect – failure*, *verification – validation*, cấp độ và loại kiểm thử đến thiết kế test case, chuẩn bị dữ liệu/môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro. Bài này tập trung vào hai tình huống dễ làm assertion thiếu ổn định hoặc sai ý nghĩa: **so sánh giá trị số có sai số biểu diễn** và **so sánh thời gian có độ chính xác, timezone hoặc ranh giới khác nhau**.

## 1. Assertion phải phản ánh đúng quy tắc so sánh

Assertion là điều kiện dùng để quyết định một quan sát có đáp ứng kết quả mong đợi hay không. Với một số loại dữ liệu, so sánh bằng tuyệt đối là phù hợp. Với loại khác, phép so sánh cần dung sai hoặc quy tắc thời gian rõ ràng.

Ví dụ:
- Số lượng sản phẩm lưu bằng số nguyên: thường cần bằng chính xác.
- Số tiền đã được chuẩn hóa về đơn vị nhỏ nhất của tiền tệ: thường cần bằng chính xác theo quy tắc nghiệp vụ.
- Kết quả tính toán dấu phẩy động: có thể cần tolerance vì cách biểu diễn nhị phân.
- Timestamp lưu đến mili giây nhưng API trả đến giây: cần quy định cách so sánh precision.
- Thời gian phản hồi: cần kiểm tra một giới hạn hoặc phân phối, không so sánh với một thời điểm cố định.
- Job bất đồng bộ: cần kiểm tra hoàn tất trong một deadline hoặc một cửa sổ cho phép.

Không nên dùng cùng một phép so sánh cho mọi loại dữ liệu. Trước khi viết assertion, hãy xác định:
1. Đại lượng đang so sánh là gì?
2. Đơn vị và precision của mỗi phía là gì?
3. Contract yêu cầu bằng chính xác, nằm trong khoảng hay chỉ giữ một quan hệ?
4. Sai lệch nào được chấp nhận và căn cứ từ đâu?
5. Ranh giới có bao gồm giá trị đúng tại ngưỡng không?
6. Nếu fail, cần hiển thị dữ liệu nào để chẩn đoán?

## 2. Vì sao số thực có thể không bằng giá trị thập phân mong đợi?

Máy tính thường biểu diễn số thực bằng định dạng dấu phẩy động nhị phân. Nhiều phân số thập phân hữu hạn không có biểu diễn nhị phân hữu hạn, tương tự như một số phân số không có biểu diễn thập phân hữu hạn.

Ví dụ trong nhiều ngôn ngữ:

~~~js
0.1 + 0.2 === 0.3
// false trong phép so sánh số thực thông thường
~~~

Kết quả cộng có thể gần 0.3 nhưng lưu thành một giá trị nhị phân lân cận. Điều này không nhất thiết là defect của phép cộng; nó là đặc tính của kiểu biểu diễn và phép toán.

### 2.1. Sai số biểu diễn và sai số thuật toán

Cần phân biệt:
- **Sai số biểu diễn:** giá trị không thể biểu diễn chính xác trong kiểu dữ liệu đang dùng.
- **Sai số làm tròn:** kết quả được làm tròn theo precision hoặc rounding mode.
- **Sai số tích lũy:** nhiều phép tính nối tiếp làm sai lệch tăng lên.
- **Sai số thuật toán:** thuật toán xấp xỉ hoặc có độ ổn định số học hữu hạn.
- **Sai lệch nghiệp vụ:** kết quả vi phạm quy tắc sản phẩm, ví dụ tính sai thuế hoặc phí.

Không được dùng tolerance để che một sai lệch nghiệp vụ. Tolerance chỉ phù hợp khi yêu cầu cho phép sai số hoặc khi kiểu số tạo ra sai khác biểu diễn đã biết.

### 2.2. So sánh chính xác vẫn cần ở những nơi phù hợp

Các trường hợp thường nên so sánh chính xác:
- số nguyên đếm;
- enum hoặc mã trạng thái;
- số tiền đã được chuẩn hóa về đơn vị nhỏ nhất;
- giá trị decimal được lưu theo scale và quy tắc xác định;
- checksum hoặc digest;
- kết quả theo bảng dữ liệu chuẩn khi contract yêu cầu chính xác.

Ví dụ, nếu số lượng hàng phải là 3, assertion so sánh actual với 3 là phù hợp. Dùng tolerance 0.01 cho số lượng có thể che lỗi tạo ra 3.005 hoặc 2.995 dù các giá trị đó không hợp lệ.

## 3. Sai số tuyệt đối (absolute tolerance)

**Sai số tuyệt đối** là khoảng cách giữa giá trị thực tế và giá trị mong đợi:

\[
e_{abs} = |actual - expected|
\]

Một assertion với absolute tolerance yêu cầu:

\[
|actual - expected| \leq \epsilon_{abs}
\]

Trong đó \(\epsilon_{abs}\) là ngưỡng sai số tuyệt đối được chấp nhận.

Ví dụ:
- Expected: 10.0
- Actual: 10.0004
- Absolute tolerance: 0.001
- Sai số: 0.0004
- Kết quả: đạt vì 0.0004 nhỏ hơn hoặc bằng 0.001.

### 3.1. Khi nào absolute tolerance phù hợp?

- Đại lượng có đơn vị và thang đo ổn định.
- Sai số cho phép gần như không phụ thuộc độ lớn của giá trị.
- Đo lường vật lý có độ phân giải xác định.
- Kết quả gần zero, nơi relative tolerance đơn thuần có thể quá nghiêm.
- Một API cam kết giá trị lệch không quá một lượng cố định.

Ví dụ, cảm biến nhiệt độ có sai số cho phép ±0.2 độ C theo đặc tả. Absolute tolerance 0.2 độ C có ý nghĩa vì yêu cầu định nghĩa trực tiếp độ lệch tối đa.

### 3.2. Hạn chế

Một absolute tolerance cố định có thể quá rộng ở thang nhỏ và quá hẹp ở thang lớn.

Ví dụ tolerance 0.01:
- Với expected 0.02, sai lệch 0.009 là gần một nửa giá trị.
- Với expected 1.000.000, sai lệch 0.009 gần như không đáng kể.

Do đó cần cân nhắc độ lớn của giá trị và ý nghĩa domain trước khi chọn một ngưỡng cố định.

## 4. Sai số tương đối (relative tolerance)

**Sai số tương đối** đo độ lệch so với quy mô của giá trị:

\[
e_{rel} = \frac{|actual - expected|}{|expected|}
\]

Với expected khác zero, assertion tương đối có thể yêu cầu:

\[
|actual - expected| \leq \epsilon_{rel} \cdot |expected|
\]

Ví dụ:
- Expected: 1.000
- Actual: 1.002
- Relative tolerance: 0.5%
- Sai lệch: 0.2%
- Kết quả: đạt.

### 4.1. Khi nào relative tolerance phù hợp?

- Kết quả có thể ở nhiều thang giá trị.
- Yêu cầu được mô tả theo phần trăm sai số.
- Thuật toán số học có sai số tỷ lệ theo độ lớn đầu vào.
- So sánh hiệu năng hoặc throughput theo tỷ lệ thay đổi, khi yêu cầu định nghĩa theo phần trăm.

### 4.2. Vì sao relative tolerance khó dùng gần zero?

Nếu expected bằng zero, phép chia không xác định. Nếu expected rất nhỏ, một sai lệch tuyệt đối nhỏ vẫn có thể tạo ra sai số tương đối rất lớn.

Ví dụ:
- Expected: 0.000001
- Actual: 0.0000011
- Sai số tuyệt đối: 0.0000001
- Sai số tương đối: 10%.

Tùy domain, sai lệch tuyệt đối này có thể nhỏ hoặc lớn. Relative tolerance không đủ để quyết định nếu chưa có ngưỡng tuyệt đối.

## 5. Kết hợp absolute và relative tolerance

Trong nhiều bài toán, nên kết hợp cả hai. Một quy tắc phổ biến là:

\[
|a-b| \leq \max\left(\epsilon_{abs},\ \epsilon_{rel}\cdot\max(|a|,|b|)\right)
\]

Trong đó:
- \(a\): giá trị thực tế;
- \(b\): giá trị mong đợi;
- \(\epsilon_{abs}\): dung sai tuyệt đối;
- \(\epsilon_{rel}\): dung sai tương đối.

Cách này đối xứng theo hai giá trị và có ngưỡng tuyệt đối để xử lý vùng gần zero. Một số thư viện dùng biến thể hoặc quy ước khác; hãy đọc đúng semantics của assertion library trước khi dùng.

### 5.1. Ví dụ tính ngưỡng

Giả sử:
- \(a = 100.0005\)
- \(b = 100\)
- \(\epsilon_{abs}=0.000001\)
- \(\epsilon_{rel}=0.00001\)

Ngưỡng kết hợp:

\[
\max(0.000001,\ 0.00001 \times 100.0005)
\approx 0.001000005
\]

Sai số thực tế là 0.0005 nên assertion đạt.

Nếu expected gần zero, thành phần absolute tolerance sẽ quyết định ngưỡng tối thiểu. Đây là lý do phải chọn cả hai tham số dựa trên yêu cầu và miền dữ liệu.

### 5.2. Pseudocode assertion

~~~ts
function assertClose(
  actual: number,
  expected: number,
  absTol: number,
  relTol: number
): void {
  if (Number.isNaN(actual) || Number.isNaN(expected)) {
    throw new Error("NaN is not an acceptable numeric result");
  }

  if (actual === expected) {
    return; // Bao gồm hai giá trị cùng dấu vô cực nếu contract cho phép
  }

  if (!Number.isFinite(actual) || !Number.isFinite(expected)) {
    throw new Error("Unexpected infinite numeric value");
  }

  if (!Number.isFinite(absTol) || absTol < 0 ||
      !Number.isFinite(relTol) || relTol < 0) {
    throw new Error("Tolerances must be finite and non-negative");
  }

  const difference = Math.abs(actual - expected);
  const scale = Math.max(Math.abs(actual), Math.abs(expected));
  const relativeDifference = scale === 0
    ? 0
    : Math.abs(actual / scale - expected / scale);

  if (difference > absTol && relativeDifference > relTol) {
    throw new Error(
      "Numeric mismatch: actual=" + actual +
      ", expected=" + expected +
      ", difference=" + difference +
      ", absTol=" + absTol +
      ", relativeDifference=" + relativeDifference +
      ", relTol=" + relTol
    );
  }
}
~~~

Đây là pseudocode theo cú pháp TypeScript. Phép so sánh tương đối được chuẩn hóa theo scale để giảm nguy cơ overflow khi trừ hai số hữu hạn rất lớn hoặc nhân scale với relTol. Nếu miền yêu cầu phân biệt +0 và -0, phép so sánh bằng thông thường chưa đủ; cần assertion riêng cho dấu của zero.

### 5.3. Không dùng một tolerance toàn cục cho mọi đại lượng

Một tolerance chung như 0.001 cho toàn bộ test suite thường thiếu căn cứ:
- tiền có thể yêu cầu chính xác đến đơn vị nhỏ nhất;
- góc đo có thể cho phép sai số theo độ;
- tọa độ có thể dùng mét hoặc độ;
- latency dùng mili giây;
- tỷ lệ dùng phần trăm;
- mô hình số có thể dùng sai số tương đối.

Đặt tên ngưỡng theo domain và đơn vị, ví dụ temperature tolerance in Celsius, coordinate tolerance in meters, latency budget in milliseconds. Điều này làm assertion dễ đọc và review hơn.

## 6. Chọn tolerance từ yêu cầu, không từ kết quả quan sát

Tolerance là một phần của tiêu chí chấp nhận. Không nên chạy test nhiều lần, quan sát sai lệch lớn nhất rồi đặt tolerance rộng hơn để suite xanh.

Một quy trình chọn ngưỡng:

1. **Đọc requirement/contract:** có quy định sai số hoặc độ chính xác không?
2. **Xác định domain:** giá trị có đơn vị, thang đo và miền hợp lệ nào?
3. **Xác định nguồn sai số:** biểu diễn, thuật toán, thiết bị đo, chuyển đổi, truyền tải hay làm tròn?
4. **Xác định sai số được phép:** theo đặc tả, tiêu chuẩn hoặc giới hạn kỹ thuật được duyệt.
5. **Chọn absolute/relative hoặc kết hợp:** phù hợp với thang giá trị.
6. **Kiểm tra ở các mức:** gần zero, giá trị thường, giá trị lớn, biên và cực trị.
7. **Review độc lập:** người có trách nhiệm xác nhận tolerance.
8. **Ghi lại đơn vị và rationale:** để không bị thay đổi tùy tiện.

### 6.1. Tolerance phải nhỏ hơn khoảng cách tới defect có ý nghĩa

Nếu một lỗi nghiệp vụ làm kết quả lệch 1 đơn vị, nhưng tolerance cho phép lệch 2 đơn vị, test không thể phát hiện lỗi đó. Hãy xác định mức sai lệch nhỏ nhất mà hệ thống phải phát hiện theo yêu cầu và rủi ro.

### 6.2. Độ chính xác đầu vào và đầu ra

Nếu input chỉ chính xác đến 0.1 nhưng output contract yêu cầu 0.001, cần hiểu hệ thống có nội suy hoặc tính toán bổ sung hay không. Không thể chọn tolerance chỉ từ số chữ số hiển thị.

Ví dụ một cảm biến gửi nhiệt độ theo bước 0.1 độ C. API có thể trả 23.4 hoặc 23.400; khác format không nhất thiết khác giá trị. Nhưng nếu API tính trung bình nhiều mẫu, precision đầu ra có thể được quy định riêng.

### 6.3. Sai số tích lũy và chuỗi phép tính

Nếu mỗi bước có sai số nhỏ, nhiều bước có thể tạo sai lệch đáng kể. Cần kiểm:
- số lượng phần tử lớn;
- phép cộng lặp;
- phép nhân/chia;
- điều kiện cancellation giữa số lớn gần nhau;
- thuật toán lặp;
- dữ liệu cực trị.

Tolerance của kết quả cuối phải dựa vào yêu cầu và phân tích sai số của toàn chuỗi, không chỉ sai số một phép toán đơn lẻ.

## 7. Sai số số học và quy tắc làm tròn là hai vấn đề khác nhau

**Tolerance** quyết định hai giá trị có đủ gần nhau hay không. **Rounding** quyết định một giá trị được chuyển thành số chữ số hoặc đơn vị cụ thể như thế nào.

Ví dụ giá tiền:
- giá trị trước làm tròn: 10.005;
- quy tắc làm tròn: half-up, half-even hoặc một chính sách khác;
- giá trị lưu: phụ thuộc quy tắc và currency.

Không nên dùng tolerance để thay thế quy tắc làm tròn. Nếu chính sách yêu cầu kết quả là 10.01, kết quả 10.00 không được chấp nhận chỉ vì sai lệch 0.01 nhỏ hơn tolerance.

### 7.1. Tiền tệ nên dùng kiểu biểu diễn phù hợp

Với tiền:
- ưu tiên integer minor units (ví dụ xu/đơn vị nhỏ nhất) hoặc decimal có precision rõ;
- không dùng binary floating point cho các phép tính cần chính xác nghiệp vụ nếu có lựa chọn phù hợp;
- xác định currency và số chữ số thập phân;
- xác định thứ tự áp dụng discount, tax, fee;
- xác định rounding mode và thời điểm làm tròn;
- xác định cách phân bổ phần dư.

Ví dụ lưu 12.345 VND như số nguyên 12.345 nếu currency và domain dùng đơn vị VND nguyên. Với currency có minor unit nhỏ hơn, lưu theo đơn vị nhỏ nhất được quy định.

### 7.2. Decimal vẫn cần kiểm tra scale và rounding

Decimal tránh nhiều sai số biểu diễn nhị phân nhưng không tự giải quyết mọi vấn đề:
- scale có thể bị cắt;
- rounding mode có thể khác;
- phép chia có thể không có kết quả thập phân hữu hạn;
- database column có precision/scale giới hạn;
- chuyển đổi giữa decimal và float có thể mất chính xác.

Test nên kiểm cả giá trị và scale/format nếu contract yêu cầu.

### 7.3. Không làm tròn actual trước khi so sánh nếu điều đó che lỗi

Anti-pattern:

~~~ts
expect(round(actual, 2)).toBe(round(expected, 2));
~~~

Nếu contract yêu cầu precision 4 chữ số, làm tròn cả hai xuống 2 chữ số có thể che sai lệch ở hai chữ số còn lại. Chỉ chuẩn hóa theo rounding rule khi chính quy tắc đó thuộc contract đang kiểm.

## 8. Giá trị số đặc biệt và trường hợp biên

Assertion số cần định nghĩa hành vi với các giá trị không thông thường.

### 8.1. NaN

NaN biểu thị kết quả không phải số. Trong nhiều ngôn ngữ, NaN không bằng chính nó theo phép so sánh thông thường. Một phép tính lỗi có thể trả NaN nhưng assertion không được vô tình coi đó là giá trị hợp lệ.

Cần xác định:
- NaN có được phép theo contract không?
- Nếu không, assertion phải fail rõ ràng.
- Nếu có, cần kiểm bằng predicate chuyên biệt và kiểm nguyên nhân/nguồn tạo ra.

### 8.2. Infinity

Positive infinity và negative infinity có thể xuất hiện do chia cho zero hoặc overflow. Nếu miền nghiệp vụ không cho phép, test phải từ chối. Nếu thuật toán có thể dùng infinity như sentinel, contract cần nêu rõ.

Không để phép so sánh tolerance xử lý infinity một cách ngầm định. Hãy kiểm tra hữu hạn trước, hoặc xử lý các giá trị đặc biệt theo chính sách rõ.

### 8.3. Positive zero và negative zero

Một số kiểu dấu phẩy động phân biệt +0 và -0 ở cấp biểu diễn, dù phép so sánh số thông thường coi chúng bằng nhau. Nếu dấu có ý nghĩa đối với thuật toán, cần assertion chuyên biệt. Trong phần lớn nghiệp vụ, chúng tương đương nhưng phải biết hành vi này tồn tại.

### 8.4. Overflow, underflow và giá trị cực trị

Kiểm:
- số rất lớn;
- số rất nhỏ;
- giá trị vượt miền;
- kết quả nhân/chia;
- tổng nhiều phần tử;
- chuyển kiểu;
- giá trị null hoặc parse lỗi.

Không chỉ kiểm các giá trị trung bình. Các lỗi số học thường xuất hiện tại miền cực trị hoặc khi độ lớn khác nhau nhiều bậc.

## 9. Mô hình thời gian: instant, local time và duration

So sánh thời gian bắt đầu bằng việc xác định đang so sánh loại thời gian nào.

### 9.1. Instant

**Instant** là một thời điểm xác định trên trục thời gian toàn cục, thường được biểu diễn bằng timestamp UTC hoặc epoch. Hai biểu diễn có timezone offset khác nhau có thể cùng chỉ một instant.

Ví dụ:
- 2026-12-14T10:00:00Z
- 2026-12-14T17:00:00+07:00

Hai chuỗi này biểu diễn cùng một instant. Nếu mục tiêu là so sánh thời điểm, cần parse/normalize theo instant, không so sánh chuỗi nguyên văn.

### 9.2. Local date/time

**Local date/time** là ngày hoặc giờ theo lịch địa phương, có thể không gắn với một instant duy nhất nếu thiếu timezone.

Ví dụ “09:00 ngày 15/12” cần biết timezone và quy tắc vùng. Không được tự coi đó là UTC.

Các kiểu thường gặp:
- Date-only: ngày lịch, không có giờ.
- LocalDateTime: ngày và giờ địa phương, không có offset.
- OffsetDateTime: ngày giờ có offset.
- ZonedDateTime: ngày giờ gắn với vùng timezone và quy tắc lịch.
- Instant: thời điểm toàn cục.
- Duration: khoảng thời gian đã trôi qua.

### 9.3. Duration

Duration đo khoảng cách hoặc thời lượng giữa hai thời điểm. Khi đo thời gian thực thi trong một tiến trình, nên dùng monotonic clock nếu nền tảng hỗ trợ, vì wall clock có thể bị chỉnh bởi đồng bộ thời gian hoặc người vận hành.

- Wall clock trả về giờ lịch, phù hợp ghi timestamp và đối chiếu với hệ thống khác.
- Monotonic clock chỉ dùng để đo khoảng trôi qua, không dùng như thời điểm lịch có thể hiển thị cho người dùng.

## 10. Timezone, UTC và daylight saving time

### 10.1. Chuẩn hóa instant nhưng giữ đúng ý nghĩa local

Lưu hoặc truyền instant theo UTC thường giúp so sánh nhất quán. Tuy nhiên, các quy tắc nghiệp vụ như giờ mở cửa, ngày nghỉ, lịch hẹn hoặc hạn thanh toán có thể dựa trên timezone địa phương.

Cần phân biệt:
- thời điểm xảy ra;
- ngày lịch theo vùng;
- giờ địa phương;
- timezone của người dùng;
- timezone của địa điểm kinh doanh.

Ví dụ lịch khám lúc 09:00 tại một địa điểm phải được diễn giải theo timezone của địa điểm khám nếu chính sách quy định như vậy, không phụ thuộc timezone máy của tester.

### 10.2. Daylight saving time

Ở những vùng có daylight saving time (DST), đồng hồ địa phương có thể:
- nhảy qua một khoảng giờ khi chuyển sang giờ mùa hè;
- lặp lại một khoảng giờ khi quay về giờ chuẩn.

Một local time có thể không tồn tại hoặc xuất hiện hai lần vào ngày chuyển DST. Nếu sản phẩm hỗ trợ các vùng đó, test cần xác định:
- cách xử lý giờ không tồn tại;
- cách phân biệt giờ bị lặp;
- timezone database version;
- cách hiển thị và lưu offset;
- quy tắc nhắc lịch hoặc hết hạn.

Không tự áp dụng giả định DST cho mọi timezone; nhiều vùng không sử dụng DST.

### 10.3. Không dùng timezone mặc định của máy chạy test

Môi trường CI có thể dùng UTC, máy developer có thể dùng timezone khác. Test cần:
- chỉ rõ timezone trong dữ liệu;
- cố định locale nếu format phụ thuộc locale;
- tránh parse chuỗi ngày giờ không có offset khi contract yêu cầu instant;
- kiểm tra kết quả sau khi chuyển đổi ở ranh giới ngày.

## 11. Điều kiện so sánh timestamp

### 11.1. So sánh bằng chính xác

Dùng exact equality khi:
- hai giá trị được kỳ vọng là cùng một instant;
- cả hai dùng cùng precision;
- contract yêu cầu đúng timestamp;
- không có bước chuyển đổi làm mất precision.

Nếu database lưu microsecond nhưng API chỉ trả millisecond, so sánh chính xác có thể fail dù hệ thống đáp ứng contract. Cần xác định contract trả precision nào.

### 11.2. So sánh trong tolerance thời gian

Nếu contract cho phép sai lệch thời gian, có thể kiểm:

\[
|t_{actual}-t_{expected}| \leq \epsilon_t
\]

Trong đó \(\epsilon_t\) có đơn vị rõ ràng, ví dụ milliseconds.

Ví dụ hệ thống ghi timestamp sự kiện với sai số tối đa 500 ms do nguồn clock được đồng bộ trong giới hạn đó. Test có thể so với mốc tham chiếu trong tolerance 500 ms nếu requirement cho phép.

Không tự chọn tolerance 1 giây chỉ vì test chạy ổn hơn. Cần căn cứ vào:
- độ chính xác clock;
- độ chính xác lưu trữ;
- độ trễ truyền;
- độ chính xác contract;
- giới hạn đồng bộ;
- tác động nghiệp vụ của sai lệch.

### 11.3. Kiểm tra khoảng thời gian và ranh giới

Nhiều quy tắc thời gian được mô tả bằng interval. Ví dụ một phiên hợp lệ từ start đến end.

Cần xác định interval là:
- đóng: \([start,end]\);
- mở: \((start,end)\);
- nửa mở: \([start,end)\) hoặc \((start,end]\).

Quy ước nửa mở \([start,end)\) thường hữu ích cho các khoảng liền kề vì một thời điểm ở ranh giới không bị tính hai lần. Nhưng chỉ dùng khi contract xác định như vậy.

Ví dụ lịch đặt từ 09:00 đến 10:00 và lịch kế tiếp bắt đầu 10:00:
- nếu khoảng là \([09:00,10:00)\), lịch đầu không chiếm thời điểm 10:00;
- lịch sau có thể bắt đầu đúng 10:00 mà không chồng lấn.

Nếu hệ thống dùng quy tắc khác, test phải theo quy tắc đó.

### 11.4. Thời gian hết hạn

Giả sử token hợp lệ đến thời điểm expiry. Cần xác định:
- tại đúng expiry token còn hợp lệ hay đã hết hạn?
- điều kiện kiểm tra là now nhỏ hơn expiry hay now nhỏ hơn hoặc bằng expiry?
- clock có thể lệch bao nhiêu?
- có grace period không?
- timezone và precision nào được dùng?

Các test biên nên kiểm:
- ngay trước expiry;
- đúng expiry;
- ngay sau expiry.

Dùng fake clock để điều khiển các điểm này, không chờ đồng hồ thật chạy đến mốc hết hạn.

## 12. Clock skew và hệ thống phân tán

Trong hệ thống nhiều node, clock của các máy có thể lệch nhau. Một timestamp được tạo ở service A và kiểm tra ở service B có thể khác nhau dù cùng sự kiện.

### 12.1. Nguồn gây clock skew

- đồng hồ máy chưa đồng bộ;
- NTP hoặc time service gặp sự cố;
- VM/container resume;
- clock bị chỉnh;
- network delay;
- timestamp do client gửi không đáng tin;
- timezone hoặc parse khác nhau.

### 12.2. Chọn assertion theo contract

Nếu hệ thống yêu cầu timestamp giữa các node lệch không quá một ngưỡng, test cần:
- tạo hoặc mô phỏng clock skew;
- xác định nguồn timestamp;
- đo độ lệch theo một clock tham chiếu;
- kiểm hành vi khi lệch trong giới hạn;
- kiểm hành vi khi vượt giới hạn.

Nếu mục tiêu là thứ tự sự kiện, không phải lúc nào timestamp wall clock cũng là nguồn thứ tự đáng tin. Có thể cần sequence number, logical clock, version hoặc ordering theo partition.

### 12.3. Không dùng timestamp để thay thế tính duy nhất

Hai event có thể có timestamp giống nhau do precision thấp. Không nên giả định timestamp duy nhất nếu contract không bảo đảm. Dùng event ID, sequence hoặc idempotency key cho định danh.

## 13. Kiểm tra thời gian chờ và xử lý bất đồng bộ

Một anti-pattern phổ biến là sleep cố định rồi giả định công việc đã hoàn tất:

~~~ts
await sleep(1000);
expect(await repository.findById(id)).toBeDefined();
~~~

Test có thể fail trên môi trường chậm hoặc mất thời gian không cần thiết trên môi trường nhanh.

### 13.1. Poll theo điều kiện với deadline

Cách tốt hơn là chờ điều kiện mong đợi, có deadline rõ:

~~~ts
async function waitUntil(
  predicate: () => Promise<boolean>,
  timeoutMs: number,
  intervalMs: number
): Promise<void> {
  const deadline = monotonicNow() + timeoutMs;

  while (monotonicNow() < deadline) {
    if (await predicate()) return;
    await sleep(intervalMs);
  }

  throw new Error("Condition was not met before deadline");
}
~~~

Đây là pseudocode; monotonicNow cần là đồng hồ monotonic của môi trường test. Trong thực tế cần thêm:
- log lần polling;
- trạng thái cuối;
- timeout đã cấu hình;
- lỗi từ dependency;
- interval/backoff phù hợp;
- cancellation để không tiếp tục sau khi test kết thúc.

### 13.2. Timeout không phải expected completion time

Nếu SLA nói job hoàn tất trong 30 giây ở tải xác định, test có thể đặt deadline theo tiêu chí đó. Nếu test chỉ là integration test trên môi trường chậm hơn, timeout phải được cấu hình theo điều kiện test và không được dùng để khẳng định SLA production.

Báo cáo phải phân biệt:
- functional timeout để test không treo;
- service-level objective;
- deadline nghiệp vụ;
- retry/backoff policy.

### 13.3. Eventual consistency

Với dữ liệu cập nhật bất đồng bộ, trạng thái có thể chưa xuất hiện ngay. Test cần định nghĩa:
- trạng thái cuối;
- thời gian tối đa chấp nhận;
- điều kiện polling;
- cách xác minh không có side effect trùng;
- hành vi khi hết deadline.

Không nên assert record phải xuất hiện trong cùng millisecond với publish nếu kiến trúc là eventual consistency.

## 14. Thiết kế test case và assertion có thể chẩn đoán

Một assertion tốt không chỉ pass/fail; nó còn giúp người đọc hiểu sai lệch.

### 14.1. Ghi rõ đại lượng và đơn vị

Tránh:
- assertion close-to không nêu tolerance;
- kiểm tra time nhỏ hơn limit mà không giải thích đơn vị.

Nên ghi:
- actual latency: 420 ms;
- maximum allowed latency: 500 ms;
- timestamp difference: 120 ms;
- absolute tolerance: 0.001 độ C;
- relative tolerance: 0.01%.

### 14.2. Ví dụ test số có tolerance

~~~ts
const actual = calculateDistance(pointA, pointB);

assertClose(
  actual,
  expectedMeters,
  0.001,  // absolute tolerance: meters
  0.00001 // relative tolerance
);
~~~

Expected phải đến từ oracle độc lập. Tolerance phải có rationale theo yêu cầu về độ chính xác của khoảng cách.

### 14.3. Ví dụ so sánh timestamp

~~~ts
const actual = parseInstant(apiResponse.createdAt);
const expected = parseInstant("2030-06-30T10:00:00Z");

const differenceMs = Math.abs(actual.epochMs - expected.epochMs);

expect(differenceMs).toBeLessThanOrEqual(500);
~~~

Chỉ dùng 500 ms nếu contract thực sự cho phép sai lệch đó. Nếu API cam kết trả chính xác timestamp đã lưu đến millisecond, hãy so sánh theo precision đó.

### 14.4. Assertion theo interval

~~~ts
expect(actualInstant).toBeGreaterThanOrEqual(windowStart);
expect(actualInstant).toBeLessThan(windowEnd);
~~~

Đoạn này biểu diễn interval \([windowStart, windowEnd)\). Cần kiểm tra cả hai phía để tránh lỗi chỉ kiểm start hoặc end.

## 15. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| So sánh float bằng tuyệt đối | Flaky hoặc fail do biểu diễn | Dùng tolerance có căn cứ |
| Dùng tolerance quá lớn | Che defect nghiệp vụ | Chọn theo requirement và risk |
| Chỉ dùng relative tolerance gần zero | Ngưỡng không có ý nghĩa hoặc quá nghiêm | Kết hợp absolute tolerance |
| Một epsilon cho mọi đại lượng | Bỏ qua đơn vị và scale | Tolerance riêng theo domain |
| Làm tròn cả actual và expected tùy tiện | Che sai lệch ở precision bị bỏ | Theo đúng rounding contract |
| Dùng float cho tiền | Sai số tích lũy và làm tròn khó kiểm soát | Integer minor units hoặc decimal |
| Không kiểm NaN/infinity | Kết quả bất thường lọt qua | Xử lý giá trị đặc biệt tường minh |
| So timestamp dưới dạng chuỗi | Khác format/offset nhưng cùng instant | Parse và so theo kiểu thời gian đúng |
| Bỏ timezone | Lệch ngày hoặc giờ | Ghi rõ zone/offset |
| Dùng wall clock đo duration | Clock adjustment làm thời lượng sai | Dùng monotonic clock |
| Sleep cố định | Flaky và chậm | Poll theo điều kiện với deadline |
| Không kiểm biên expiry | Lỗi inclusive/exclusive | Kiểm trước, tại và sau mốc |
| Dùng tolerance để che clock skew | Che lỗi đồng bộ nghiêm trọng | Định nghĩa clock budget và test skew |
| Không ghi đơn vị | Assertion khó review | Tên biến và message có đơn vị |

## 16. Ví dụ xuyên suốt: kiểm tra giá và thời hạn coupon

### 16.1. Yêu cầu

Một đơn hàng:
- có subtotal theo VND nguyên;
- coupon giảm 10%;
- phần giảm được làm tròn xuống đơn vị VND;
- coupon có hiệu lực đến thời điểm 2030-06-30T17:00:00Z;
- request được chấp nhận khi thời điểm hiện tại nhỏ hơn expiry;
- tại expiry hoặc sau expiry, coupon hết hiệu lực.

### 16.2. Test giá trị số

Vì subtotal và discount được biểu diễn bằng VND nguyên sau quy tắc làm tròn, expected nên so sánh chính xác:
- subtotal = 500.000;
- discount = 50.000;
- total = 450.000.

Không dùng float tolerance cho kết quả tiền đã chuẩn hóa. Nếu một bước trung gian dùng decimal, kiểm tra rounding mode và precision tại ranh giới phù hợp.

### 16.3. Test thời hạn

Dùng fake clock:
- 2030-06-30T16:59:59.999Z: coupon còn hiệu lực;
- 2030-06-30T17:00:00.000Z: coupon hết hiệu lực;
- 2030-06-30T17:00:00.001Z: coupon hết hiệu lực.

Expected dựa trên quy tắc now nhỏ hơn expiry. Không phụ thuộc timezone máy chạy test.

### 16.4. Test timestamp lưu trữ

Nếu database lưu timestamp đến microsecond nhưng API trả đến millisecond:
- kiểm contract API có yêu cầu truncate hoặc round không;
- so sánh instant sau khi chuẩn hóa theo precision contract;
- không bỏ qua timezone offset;
- không dùng tolerance rộng hơn độ chính xác được cam kết.

## 17. Bài thực hành: assertion cho phép đo và lịch hẹn

### Bối cảnh A – phép đo

Một dịch vụ tính khoảng cách trả kết quả theo mét. Requirement:
- sai số tuyệt đối không vượt 0.02 m với khoảng cách dưới 10 m;
- sai số tương đối không vượt 0.1% với khoảng cách từ 10 m trở lên;
- kết quả phải hữu hạn và không âm.

Nhiệm vụ:
1. Chọn assertion cho từng miền.
2. Giải thích vì sao không dùng một tolerance duy nhất.
3. Xử lý expected gần zero.
4. Xác định test cho giá trị âm, NaN, infinity và cực trị.
5. Ghi thông báo assertion gồm actual, expected, đơn vị và allowed error.

Gợi ý:
- Dưới 10 m dùng absolute tolerance 0.02 m theo requirement.
- Từ 10 m dùng relative tolerance 0.1% nếu requirement quy định đúng như vậy.
- Kiểm tra hữu hạn và actual không âm riêng.
- Không để tolerance làm giá trị âm nhỏ được chấp nhận nếu miền yêu cầu không âm.
- Kiểm cả điểm 9.999 m và 10 m để xác minh ranh giới chọn chế độ.

### Bối cảnh B – lịch hẹn

API nhận thời điểm bắt đầu và kết thúc:
- thời điểm phải ở tương lai;
- khoảng lịch là nửa mở \([start,end)\);
- độ dài lịch từ 15 đến 120 phút;
- lưu instant UTC;
- hiển thị theo timezone của địa điểm.

Nhiệm vụ:
1. Xác định kiểu thời gian cho input và storage.
2. Thiết kế test trước/tại/sau thời điểm hiện tại.
3. Kiểm interval có bao gồm start và loại end không.
4. Kiểm duration 14, 15, 120 và 121 phút.
5. Kiểm timezone khác nhau nhưng cùng instant.
6. Dùng fake clock để tránh phụ thuộc thời gian chạy.
7. Nêu test bổ sung cho DST nếu địa điểm hỗ trợ vùng có DST.

Gợi ý:
- So sánh instant sau khi parse offset.
- Kiểm start được chấp nhận theo quy tắc tương lai; end phải lớn hơn start.
- Với \([start,end)\), sự kiện đúng tại end không thuộc lịch.
- Duration 15 và 120 phút được chấp nhận; 14 và 121 bị từ chối.
- Hai chuỗi có offset khác nhau nhưng cùng instant phải được nhận diện là cùng thời điểm.
- Không suy ra giờ địa phương từ timezone mặc định của runner.

### Câu hỏi tự kiểm tra

1. Vì sao 0.1 + 0.2 có thể không bằng 0.3 khi so sánh float?
2. Absolute tolerance và relative tolerance khác nhau như thế nào?
3. Khi nào nên kết hợp hai loại tolerance?
4. Vì sao tolerance phải xuất phát từ requirement?
5. Tolerance khác rounding ở đâu?
6. Vì sao tiền thường cần integer minor units hoặc decimal?
7. NaN và infinity cần được xử lý thế nào?
8. Instant khác local date/time ra sao?
9. Vì sao cùng một instant có thể có hai chuỗi timestamp khác nhau?
10. Khi nào dùng monotonic clock?
11. Vì sao sleep cố định gây flaky test?
12. Interval \([start,end)\) có ý nghĩa gì?
13. Khi nào timestamp comparison cần tolerance?
14. Vì sao cần kiểm trước, tại và sau expiry?
15. Tại sao không được dùng tolerance rộng để che clock skew?

**Định hướng trả lời:** (1) Số thập phân có thể không biểu diễn chính xác trong nhị phân. (2) Absolute đo khoảng lệch theo đơn vị cố định; relative đo theo tỷ lệ quy mô giá trị. (3) Khi cần ngưỡng gần zero và đồng thời hỗ trợ nhiều thang giá trị. (4) Để không đặt ngưỡng tùy tiện hoặc che defect. (5) Rounding tạo giá trị theo quy tắc; tolerance đánh giá mức gần nhau. (6) Để giữ phép tính tiền theo đơn vị và precision nghiệp vụ. (7) Kiểm tường minh theo contract, không để lọt qua phép so sánh chung. (8) Instant là thời điểm toàn cục; local time là thời gian lịch cần timezone để xác định instant. (9) Khác offset/format nhưng quy đổi ra cùng instant. (10) Đo duration trong một tiến trình. (11) Thời gian hoàn tất thay đổi theo môi trường và tải. (12) Bao gồm start, loại trừ end. (13) Khi contract cho phép sai lệch do clock/precision. (14) Để phát hiện lỗi inclusive/exclusive và chuyển trạng thái. (15) Vì có thể che lỗi đồng bộ ảnh hưởng thứ tự hoặc tính đúng đắn.

## 18. Checklist assertion cho số và thời gian

**Giá trị số**
- [ ] Kiểu dữ liệu, đơn vị và precision đã rõ?
- [ ] Có thực sự cần so sánh gần đúng không?
- [ ] Absolute tolerance, relative tolerance hoặc cả hai được chọn có căn cứ?
- [ ] Tolerance có đủ nhỏ để phát hiện defect quan trọng?
- [ ] Expected oracle độc lập và được xác minh?
- [ ] Rounding mode và thời điểm làm tròn được định nghĩa?
- [ ] Tiền dùng biểu diễn phù hợp với currency?
- [ ] NaN, infinity, signed zero và cực trị được xử lý?
- [ ] Sai số tích lũy được xem xét?
- [ ] Assertion message có actual, expected, difference, allowed error và đơn vị?

**Thời gian**
- [ ] Đã phân biệt instant, local date/time và duration?
- [ ] Timezone/offset được chỉ rõ?
- [ ] Precision của storage, API và test được thống nhất?
- [ ] Ranh giới inclusive/exclusive được ghi?
- [ ] Các điểm trước, tại và sau expiry/window được kiểm?
- [ ] Fake clock dùng cho logic thời gian?
- [ ] Monotonic clock dùng để đo duration?
- [ ] Clock skew và timezone/DST được xem xét theo phạm vi hỗ trợ?
- [ ] Async test chờ điều kiện với deadline thay vì sleep cố định?
- [ ] Tolerance thời gian xuất phát từ contract và giới hạn thực tế?

---

**Ghi nhớ:** Assertion phải phản ánh đúng semantics của dữ liệu. Với số thực, dùng absolute tolerance khi sai số cố định, relative tolerance khi sai số theo quy mô và kết hợp cả hai khi cần; ngưỡng phải có căn cứ từ requirement, đơn vị và rủi ro. Phân biệt tolerance với rounding, dùng kiểu số phù hợp cho tiền và xử lý NaN/infinity rõ ràng. Với thời gian, phân biệt instant, local time và duration; chỉ rõ timezone, precision, interval boundary và clock source. Dùng fake clock để kiểm logic, monotonic clock để đo thời lượng và polling có deadline cho công việc bất đồng bộ. **Không nới tolerance chỉ để test pass; hãy làm rõ sai lệch nào thực sự được phép và cung cấp bằng chứng có thể chẩn đoán.**
