# Phân tích thay đổi theo thời gian, mùa vụ và sự kiện

## Mục tiêu học tập

Một chỉ số kinh doanh tăng trong tuần khuyến mại chưa đủ chứng minh chương trình khuyến mại tạo ra mức tăng đó. Số liệu có thể đang **tăng theo xu hướng**, vốn **cao hơn vào cuối tuần**, hoặc thay đổi do **lịch nghỉ, chiến dịch khác, cách đo lường hay dữ liệu ghi nhận đến muộn**. Trong **khám phá dữ liệu (Exploratory Data Analysis, EDA)**, cần phân tách những khả năng này trước khi đưa ra kết luận.

Sau bài học, bạn có thể:

1. Xác định **grain, mốc thời gian, múi giờ và mẫu số** thích hợp cho chuỗi dữ liệu theo ngày/tuần/tháng.
2. Phân biệt **xu hướng (trend)**, **chu kỳ/mùa vụ (seasonality)**, **hiệu ứng lịch**, **biến động bất thường** và **sự kiện có thời gian xác định**.
3. Tính thay đổi tuyệt đối, tăng trưởng tương đối, tỷ lệ chuyển đổi và **trung bình trượt**, nhận diện các sai lầm khi so hai kỳ không tương đương.
4. Dùng **Python/pandas** hoặc **R** để dựng chuỗi thời gian, tổng hợp đúng cấp, kiểm tra dữ liệu thiếu, so ngày trong tuần và đánh dấu cửa sổ sự kiện.
5. Xây một **đường nền mang tính mô tả** cho tuần sự kiện, diễn giải độ lệch so với nền mà **không tự khẳng định quan hệ nhân quả**.
6. Viết kết luận EDA nêu rõ **quan sát, giả thuyết, nguồn bất định, kiểm tra bổ sung và quyết định kinh doanh có thể hỗ trợ**.

Bài học thuộc chương **Khám phá dữ liệu** của module **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành kế hoạch phân tích, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. EDA không thay thế nghiên cứu nhân quả hoặc mô hình dự báo, nhưng giúp xác định **những gì cần kiểm tra trước** khi thực hiện chúng.

## 1. Trước khi vẽ biểu đồ: xác định câu hỏi và đơn vị thời gian

Giả sử nhóm sản phẩm của một nền tảng cho thuê hỏi:

> “Lượt truy cập bắt đầu phiên và số phiên có đặt thuê tăng mạnh vào tuần cuối tháng 11/2026. Đó là xu hướng tăng bình thường, do cuối tuần hay có liên quan đến chiến dịch quảng bá diễn ra từ 23/11 đến 29/11?”

Để trả lời có cơ sở, cần thống nhất:

| Thành phần | Định nghĩa cho bài học |
|---|---|
| **Grain dữ liệu đầu vào** | Một dòng/**ngày địa phương**, đã tổng hợp từ các phiên duy nhất. |
| **Múi giờ** | `Asia/Ho_Chi_Minh`; ngày báo cáo là ngày lịch tại Việt Nam. |
| **`sessions`** | Số phiên hợp lệ bắt đầu trong ngày, sau khi loại trùng theo `session_id`. |
| **`bookings`** | Số **phiên có ít nhất một đặt thuê hợp lệ** trong cùng phiên; mỗi phiên đóng góp tối đa một đơn vị vào tử số. |
| **Tỷ lệ chuyển đổi phiên** | `bookings / sessions`, chỉ tính khi mẫu số dương và dữ liệu đã đủ. |
| **Cửa sổ dữ liệu** | 28 ngày liên tiếp, từ **02/11/2026 đến hết 29/11/2026**. |
| **Tuần so sánh** | Thứ Hai đến Chủ nhật: 02–08, 09–15, 16–22, 23–29/11. |
| **Sự kiện giả định** | Một chiến dịch quảng bá bắt đầu **00:00 ngày 23/11**, kết thúc trước **00:00 ngày 30/11**. |
| **Điều kiện dữ liệu** | Trong ví dụ, cả 28 ngày đã đủ dữ liệu, không có ngày bị mất tracking và không có phiên ghi trùng. |

**Tất cả số liệu, chiến dịch và mối liên hệ trong bài là giả định phục vụ học tập**, không phải dữ liệu hoặc tuyên bố về một doanh nghiệp thực tế. Kết quả chỉ có giá trị với các định nghĩa đã cho.

### 1.1. Vì sao một chỉ số cần trục thời gian rõ ràng?

Ba câu hỏi dùng ba trục thời gian khác nhau:

- **Phiên bắt đầu vào ngày nào?** Nhóm theo thời điểm phiên xảy ra, sau khi quy đổi múi giờ kinh doanh.
- **Kho dữ liệu nhận bản ghi vào ngày nào?** Nhóm theo thời điểm nhập kho; đây là chỉ số vận hành pipeline, không phải mức hoạt động người dùng trong ngày.
- **Một người bắt đầu phiên ngày nào rồi đặt thuê trong bảy ngày?** Đây là phân tích cohort/cửa sổ kết quả, khác tỷ lệ đặt thuê **ngay trong cùng phiên** được định nghĩa ở ví dụ.

Không tráo ba định nghĩa này trong cùng biểu đồ. Nếu KPI được tính theo **event time**, dữ liệu đến muộn có thể làm số của một ngày trong quá khứ thay đổi; cần nêu **mốc chốt dữ liệu (as-of)** và chính sách chốt kỳ.

### 1.2. Mẫu số phải gắn với ý nghĩa kinh doanh

Nếu một phiên có hai lượt bấm đặt thuê, số sự kiện bấm là 2 nhưng số **phiên có đặt thuê** chỉ là 1. Dùng một tập event thô chưa khử trùng và `COUNT(*)` có thể làm số đếm tăng giả.

Trong bài này:

\[
\text{CVR}_{\text{phiên}} =
\frac{\text{số phiên có đặt thuê hợp lệ}}
     {\text{tổng số phiên hợp lệ}}.
\]

Khi tổng hợp nhiều ngày, dùng **tổng tử số chia tổng mẫu số**, không lấy trung bình đơn giản của tỷ lệ từng ngày nếu quy mô phiên không giống nhau.

## 2. Tách các dạng biến động theo thời gian

### 2.1. Xu hướng (trend)

**Xu hướng** là chuyển động tương đối dài hạn của chuỗi, chẳng hạn số phiên tăng dần do mở rộng sản phẩm hoặc giảm dần do thị trường thay đổi. Xu hướng có thể tuyến tính, phi tuyến hoặc có điểm đổi hướng.

Ví dụ một chuỗi số phiên theo tuần là `950 → 1.020 → 1.090`. Nó tăng đều **70 phiên/tuần** trong ba tuần quan sát. Đây là **một xu hướng mô tả ở khoảng dữ liệu ngắn**, không bảo đảm tuần kế tiếp cũng tăng 70.

### 2.2. Mùa vụ/chu kỳ lặp (seasonality)

**Mùa vụ** là dạng biến động lặp tương đối đều theo lịch:

- **Trong tuần:** thứ Bảy và Chủ nhật có thể nhiều phiên hơn ngày thường.
- **Trong tháng:** hoạt động có thể khác nhau ở đầu và cuối tháng.
- **Trong năm:** nghỉ lễ, mùa du lịch, mùa tựu trường hoặc thời tiết có thể ảnh hưởng theo lịch.

Không phải dao động nào cũng là mùa vụ. Một tuần có đột biến vì chiến dịch riêng **không đủ** để gọi là “chu kỳ hàng tuần”. Tương tự, 28 ngày dữ liệu chỉ đủ để thấy **một vài chu kỳ ngày-trong-tuần**, chưa thể kết luận có **mùa vụ theo năm**.

### 2.3. Sự kiện và tác động bên ngoài

Sự kiện có thể là chiến dịch quảng bá, thay đổi giá, ra mắt tính năng, lỗi hệ thống, ngày nghỉ hoặc một thay đổi vận hành. Nó có thể:

- Làm tăng hoặc giảm mức chỉ số ngay khi bắt đầu.
- Tạo hiệu ứng ngắn hạn rồi trở về bình thường.
- Tác động trễ vài ngày/tuần.
- Thay đổi cấu trúc kênh, nhóm người dùng hoặc cách đo chỉ số.

**Sự kiện trùng thời điểm với thay đổi không đồng nghĩa sự kiện gây ra thay đổi.** Có thể có yếu tố đồng diễn biến như xu hướng sẵn có, thay đổi nguồn truy cập hoặc ngày nghỉ.

### 2.4. Nhiễu, bất thường và thay đổi cách đo

Một đỉnh hoặc đáy bất thường có thể phản ánh:

1. Hành vi thực sự thay đổi.
2. Một dịp lịch/chiến dịch hiếm gặp.
3. Lỗi tracking, thiếu dữ liệu hoặc backfill.
4. Tập đối tượng và định nghĩa sự kiện thay đổi.
5. Biến động ngẫu nhiên, đặc biệt khi mẫu nhỏ.

Không xóa điểm bất thường ngay chỉ vì nó làm đồ thị “xấu”. Hãy **gắn nhãn, tìm nguyên nhân, so sánh phân tích có/không có điểm đó** và công bố quyết định xử lý.

### 2.5. Phép phân rã mang tính khái niệm

Một mô tả đơn giản là:

\[
Y_t = T_t + S_t + E_t + \varepsilon_t,
\]

trong đó `Y_t` là chỉ số tại thời điểm `t`, `T_t` là xu hướng, `S_t` là phần lặp theo lịch, `E_t` là phần gắn với sự kiện hoặc yếu tố cụ thể đã mô hình hóa, và `\varepsilon_t` là biến động còn lại.

Đây là **khung tư duy**, không phải khẳng định rằng mọi thành phần đã được ước lượng chính xác. Trong trường hợp biến động tỷ lệ theo mức nền (ví dụ tăng 10% thay vì tăng cố định 10 phiên), mô hình nhân hoặc biến đổi log có thể phù hợp hơn. Với chuỗi có giá trị 0, phép log trực tiếp không xác định và cần phương án xử lý có giải thích.

**Khó khăn nhận diện:** Nếu sự kiện chỉ xảy ra ở tuần cuối, còn xu hướng cũng thay đổi đúng tuần đó, chỉ từ một chuỗi ngắn rất khó tách “ảnh hưởng chiến dịch” ra khỏi thay đổi tự nhiên. Phân rã thống kê không tự giải quyết được vấn đề nhân quả.

## 3. Bộ dữ liệu 28 ngày: xu hướng, cuối tuần và tuần chiến dịch

Mỗi ô dưới đây ghi **số phiên / số phiên có đặt thuê**. Các ngày trong tuần được sắp từ **thứ Hai đến Chủ nhật**. Ngày 02/11/2026 là thứ Hai; bốn hàng tương ứng bốn tuần liên tiếp.

| Tuần | Thứ Hai | Thứ Ba | Thứ Tư | Thứ Năm | Thứ Sáu | Thứ Bảy | Chủ nhật |
|---|---|---|---|---|---|---|---|
| **02–08/11** | 100 / 10 | 110 / 11 | 100 / 10 | 120 / 12 | 140 / 14 | 200 / 20 | 180 / 18 |
| **09–15/11** | 110 / 11 | 120 / 12 | 110 / 11 | 130 / 13 | 150 / 15 | 210 / 21 | 190 / 19 |
| **16–22/11** | 120 / 12 | 130 / 13 | 120 / 12 | 140 / 14 | 160 / 16 | 220 / 22 | 200 / 20 |
| **23–29/11 (chiến dịch giả định)** | 160 / 16 | 170 / 17 | 160 / 16 | 180 / 18 | 220 / 22 | 300 / 30 | 270 / 27 |

**Cách tạo dữ liệu:** Trong ví dụ, mỗi giá trị `bookings` được đặt đúng bằng **10% số phiên** của ngày tương ứng. Đây là quy tắc dựng dữ liệu giả định để phân biệt **tăng lượng truy cập** với **tăng tỷ lệ chuyển đổi**, không phải một tỷ lệ cố định thường thấy trong sản phẩm thật.

### 3.1. Tổng hợp theo tuần và đối soát

| Tuần bắt đầu | Số phiên | Phiên có đặt thuê | CVR phiên | Chênh lệch phiên với tuần trước | Tăng trưởng phiên |
|---|---:|---:|---:|---:|---:|
| 02/11 | **950** | **95** | 10,0% | Chưa có tuần trước | Chưa xác định |
| 09/11 | **1.020** | **102** | 10,0% | +70 | +7,37% |
| 16/11 | **1.090** | **109** | 10,0% | +70 | +6,86% |
| 23/11 (chiến dịch) | **1.460** | **146** | 10,0% | **+370** | **+33,94%** |
| **Tổng bốn tuần** | **4.520** | **452** | **10,0%** | Không áp dụng | Không áp dụng |

Các phép tính:

\[
\Delta_{\text{tuần 4 so tuần 3}}
  =1460-1090=370\text{ phiên},
\]

\[
\text{Tăng trưởng tuần 4 so tuần 3}
  =\frac{1460-1090}{1090}\times100\%
  \approx 33{,}94\%.
\]

**Đúng điều có thể nói:** Số phiên tuần cuối **cao hơn tuần ngay trước 370 phiên, tương đương khoảng 33,94%**. Số phiên có đặt thuê tăng từ 109 lên 146, **nhưng CVR vẫn là 10%**.

**Điều chưa thể nói:** “Chiến dịch khiến số phiên tăng 33,94%”. Bởi ba tuần trước đã có xu hướng tăng và tuần cuối có các yếu tố khác chưa được kiểm soát.

### 3.2. Quan sát khác biệt ngày thường và cuối tuần

Chỉ xét **ba tuần trước chiến dịch** để không trộn tuần sự kiện vào đường nền mùa vụ:

| Nhóm ngày | Tổng phiên trước chiến dịch | Số ngày | Phiên trung bình/ngày |
|---|---:|---:|---:|
| **Thứ Hai–thứ Sáu** | 1.860 | 15 | **124** |
| **Thứ Bảy–Chủ nhật** | 1.200 | 6 | **200** |
| **Cả ba tuần** | 3.060 | 21 | **145,71** |

Trong bộ dữ liệu giả định, ngày cuối tuần có trung bình **200 phiên/ngày**, cao hơn **76 phiên/ngày** hoặc khoảng **61,3%** so với 124 phiên/ngày của ngày thường.

Không nên so trực tiếp **1.860 phiên ngày thường** với **1.200 phiên cuối tuần** rồi kết luận ngày thường “nhiều nhu cầu hơn”, bởi số ngày quan sát là **15 so với 6**. Để trả lời “một ngày cuối tuần thường cao hơn một ngày thường không?”, nên so **trung bình theo một ngày** hoặc phân phối ở grain ngày.

Đây mới là **dấu hiệu lặp theo ngày-trong-tuần** trong ba tuần giả định, chưa đủ bằng chứng để tuyên bố một đặc điểm mùa vụ bền vững của thị trường.

### 3.3. Ngày trong tuần chi tiết

Trong ba tuần đầu, số phiên trung bình theo thứ tự thứ Hai đến Chủ nhật là:

| Ngày trong tuần | Trung bình phiên/ngày | Số ngày quan sát |
|---|---:|---:|
| Thứ Hai | 110 | 3 |
| Thứ Ba | 120 | 3 |
| Thứ Tư | 110 | 3 |
| Thứ Năm | 130 | 3 |
| Thứ Sáu | 150 | 3 |
| Thứ Bảy | **210** | 3 |
| Chủ nhật | **190** | 3 |

Thứ Bảy cao nhất trong cả ba tuần trước chiến dịch. Tuy nhiên, **chỉ có ba quan sát mỗi thứ**, nên chưa nên diễn giải độ chênh lệch là một quy luật phổ quát. Khi phân tích thực tế, nên mở rộng lịch sử, quan sát các ngày nghỉ và báo khoảng biến thiên theo từng nhóm ngày.

## 4. Quy trình EDA thời gian: từ dữ liệu nguồn đến giả thuyết

Một quy trình thực hành có thể gồm:

```mermaid
flowchart TD
    A["Chốt câu hỏi, grain, KPI và múi giờ"] --> B["Kiểm tra độ đầy đủ, trùng và ngày thiếu"]
    B --> C["Tổng hợp đúng mẫu số; chuẩn hóa độ dài kỳ"]
    C --> D["Vẽ chuỗi gốc + trung bình trượt"]
    D --> E["Khám phá ngày-trong-tuần, lịch và xu hướng"]
    E --> F["Đánh dấu sự kiện, xét trước/trong/sau"]
    F --> G["So đường nền mô tả, kiểm tra kênh và chất lượng"]
    G --> H["Báo quan sát, giả thuyết, giới hạn và bước kiểm chứng"]
```

### 4.1. Xác minh dòng thời gian

Trước khi dùng thống kê:

- Kiểm tra mỗi ngày có **đúng một dòng** sau tổng hợp; không có hai dòng cùng ngày nếu grain là một dòng/ngày.
- Tạo dãy ngày **liên tục**, phát hiện ngày **không có bản ghi**.
- Phân biệt **0 phiên thật** với **dữ liệu thiếu do pipeline lỗi**. Không mặc định điền 0 khi chưa kiểm tra nguồn.
- Kiểm tra số phiên và phiên có đặt thuê không âm; `bookings <= sessions` dưới định nghĩa một phiên tối đa một đơn vị trong tử số.
- Ghi nhận **múi giờ, giờ chốt dữ liệu và độ trễ**. Dữ liệu của ngày gần nhất có thể chưa trưởng thành.
- Kiểm tra phiên bản tracking và các lần thay đổi sự kiện được dùng để tính KPI.

### 4.2. Chọn cấp tổng hợp phù hợp

| Cấp tổng hợp | Hữu ích khi | Rủi ro cần để ý |
|---|---|---|
| **Theo giờ** | Phát hiện cao điểm trong ngày, lỗi ngắn hạn | Múi giờ, giờ DST, nhiễu lớn; thời điểm đến muộn. |
| **Theo ngày** | Phân tích thứ trong tuần, đỉnh ngày sự kiện | Ngày không trọn vẹn, lễ, đổi múi giờ, nhiễu. |
| **Theo tuần** | Làm mượt biến động theo ngày; so chu kỳ 7 ngày | Tuần không đủ 7 ngày; tuần đầu/cuối tháng; thay đổi chính sách nhóm tuần. |
| **Theo tháng** | Báo cáo điều hành, xu hướng dài hạn | Tháng có 28–31 ngày, thay đổi mùa vụ, dữ liệu cuối tháng chưa đầy đủ. |

Khi so **số phiên của tháng 2 với tháng 3**, tổng tháng 3 có thể cao hơn chỉ vì có **nhiều ngày hơn**. Có thể bổ sung `sessions/day` hoặc điều chỉnh theo ngày hoạt động, nhưng không thay thế tổng tháng nếu câu hỏi thật sự là tổng khối lượng. Quan trọng là ghi rõ **đơn vị và thời gian phơi nhiễm**.

### 4.3. Vẽ dữ liệu gốc trước khi làm mượt

Một đồ thị thời gian tốt nên thể hiện:

1. **Dữ liệu gốc** theo ngày.
2. **Đường làm mượt** (ví dụ trung bình trượt 7 ngày) có ghi rõ cách tính.
3. **Cửa sổ sự kiện** được chú thích bằng ngày bắt đầu/kết thúc cụ thể.
4. Đơn vị trục tung, múi giờ và mốc chốt dữ liệu.
5. Nếu cần, một biểu đồ riêng cho **tỷ lệ chuyển đổi** thay vì gộp hai thang số khác đơn vị lên cùng trục.

Biểu đồ đã chuẩn hóa chưa có nghĩa là **đã loại hết xu hướng/mùa vụ**. Chỉ riêng trung bình trượt bảy ngày có thể làm yếu dao động thứ-trong-tuần, nhưng cũng **làm loãng đỉnh sự kiện** và tạo hiệu ứng trễ.

## 5. Thực hành pandas: tái tạo chuỗi và tính chỉ số

Đoạn mã Python dưới đây tự chứa, tạo đúng 28 ngày giả định. Không cần truy cập dữ liệu sản phẩm thật. Các ngày được lưu ở dạng **ngày lịch địa phương** (không phải timestamp sự kiện chưa biết múi giờ).

### 5.1. Tạo dữ liệu và kiểm tra grain

```python
import pandas as pd

visits_by_week = [
    [100, 110, 100, 120, 140, 200, 180],
    [110, 120, 110, 130, 150, 210, 190],
    [120, 130, 120, 140, 160, 220, 200],
    [160, 170, 160, 180, 220, 300, 270],
]

sessions = [v for week in visits_by_week for v in week]

# Chỉ trong dữ liệu ví dụ: 10% phiên có booking.
assert all(v % 10 == 0 for v in sessions)
bookings = [v // 10 for v in sessions]

df = pd.DataFrame({
    "local_date": pd.date_range(
        "2026-11-02", periods=28, freq="D"
    ),
    "sessions": sessions,
    "bookings": bookings,
})

df["day_of_week"] = df["local_date"].dt.dayofweek
df["week_start"] = (
    df["local_date"]
    - pd.to_timedelta(df["day_of_week"], unit="D")
)
df["week_no"] = df.index // 7 + 1
df["promo_week"] = df["week_start"].eq(
    pd.Timestamp("2026-11-23")
)
df["session_cvr"] = df["bookings"] / df["sessions"]

# Kiểm tra khối lượng và dữ liệu liên tục theo lịch.
expected_days = pd.date_range(
    "2026-11-02", "2026-11-29", freq="D"
)
assert len(df) == 28
assert df["local_date"].is_unique
assert df["local_date"].equals(
    pd.Series(expected_days, name="local_date")
)
assert not df[["sessions", "bookings"]].isna().any().any()
assert df["sessions"].gt(0).all()
assert df["bookings"].between(0, df["sessions"]).all()
assert df["week_start"].nunique() == 4
assert df["promo_week"].sum() == 7

print(df.head(3))
```

**Lưu ý dữ liệu thật:** Không nhất thiết mọi ngày có `sessions > 0`. Một ngày `0` có thể hợp lệ. Kiểm tra `gt(0)` ở đây chỉ xác nhận **bộ ví dụ cố định**; trong dữ liệu thật cần giữ các ngày `0` thật, phát hiện ngày nguồn không đủ và xử lý CVR khi mẫu số bằng 0 thành giá trị **không xác định**, không phải 0%.

### 5.2. Tổng hợp theo tuần

```python
weekly = (
    df.groupby("week_start", as_index=False)
      .agg(
          sessions=("sessions", "sum"),
          bookings=("bookings", "sum"),
      )
      .sort_values("week_start")
      .reset_index(drop=True)
)

weekly["cvr"] = weekly["bookings"] / weekly["sessions"]
weekly["sessions_change"] = weekly["sessions"].diff()
weekly["sessions_growth_pct"] = (
    weekly["sessions"].pct_change() * 100
)

print(weekly)

assert weekly["sessions"].tolist() == [
    950, 1020, 1090, 1460
]
assert weekly["bookings"].tolist() == [
    95, 102, 109, 146
]
assert weekly["sessions"].sum() == 4520
assert weekly["bookings"].sum() == 452
assert weekly["cvr"].eq(0.1).all()
```

Phép `pct_change()` tính **tỷ lệ thay đổi giữa hai dòng liên tiếp** của bảng `weekly`. Ở đây đã xác minh dãy tuần liên tục. Nếu nguồn **thiếu một tuần**, `pct_change()` cũng có thể so với tuần cũ hơn như thể là tuần liền trước; cần tạo calendar spine và kiểm tra độ đầy đủ trước khi diễn giải.

Nếu mẫu số có thể bằng 0, cần tự định nghĩa:

```python
import numpy as np

weekly["cvr_safe"] = np.where(
    weekly["sessions"].gt(0),
    weekly["bookings"] / weekly["sessions"],
    np.nan
)
```

`NaN` ở đây nghĩa là tỷ lệ **không xác định vì thiếu mẫu số hợp lệ**. Không thay bằng 0% nếu trong ngày không có phiên, bởi “không có phiên” và “có phiên nhưng không chuyển đổi” không giống nhau.

### 5.3. So ngày thường và cuối tuần

```python
baseline = df.loc[df["week_no"].le(3)].copy()
baseline["is_weekend"] = baseline["day_of_week"].ge(5)

by_day_type = (
    baseline.groupby("is_weekend", as_index=False)
    .agg(
        n_days=("local_date", "size"),
        total_sessions=("sessions", "sum"),
        avg_sessions=("sessions", "mean"),
    )
)
print(by_day_type)

weekdays = baseline.loc[
    ~baseline["is_weekend"], "sessions"
]
weekends = baseline.loc[
    baseline["is_weekend"], "sessions"
]

assert len(weekdays) == 15
assert len(weekends) == 6
assert weekdays.sum() == 1860
assert weekends.sum() == 1200
assert weekdays.mean() == 124
assert weekends.mean() == 200

by_weekday = (
    baseline.groupby("day_of_week", as_index=False)
    .agg(
        avg_sessions=("sessions", "mean"),
        n_days=("local_date", "size"),
    )
    .sort_values("day_of_week")
)
print(by_weekday)
assert by_weekday["avg_sessions"].tolist() == [
    110, 120, 110, 130, 150, 210, 190
]
```

Trong pandas, `dayofweek` nhận 0 cho thứ Hai đến 6 cho Chủ nhật. Nhờ đó, `>= 5` chọn **thứ Bảy và Chủ nhật**. Khi so các vùng kinh doanh, khái niệm “cuối tuần” có thể khác theo thị trường; không nên mặc định mọi nước đều có cùng lịch làm việc.

### 5.4. Trung bình trượt 7 ngày

```python
df["sessions_ma7"] = (
    df["sessions"]
    .rolling(window=7, min_periods=7)
    .mean()
)

# Sáu ngày đầu chưa đủ 7 quan sát -> NaN.
assert df["sessions_ma7"].iloc[:6].isna().all()
assert df["sessions_ma7"].iloc[6] == 950 / 7

print(df.loc[
    df["sessions_ma7"].notna(),
    ["local_date", "sessions", "sessions_ma7"]
].head())
```

`sessions_ma7` là trung bình của **ngày đang xét và sáu ngày trước**. Nó phù hợp để quan sát chuyển động ngắn hạn và, với các chu kỳ tuần ổn định, phần nào giảm dao động ngày-trong-tuần. Nhưng đây **không phải** ước lượng nguyên nhân sự kiện hay thuật toán mùa vụ đầy đủ.

**Cẩn trọng về thời gian:** Khi dùng cho dự báo tại một thời điểm, chỉ dùng dữ liệu **đã biết đến thời điểm đó**. Trung bình trượt `center=True` dùng cả ngày tương lai so với điểm đang xét, có thể gây **data leakage** trong mô hình dự báo.

### 5.5. Vẽ chuỗi, đường làm mượt và cửa sổ chiến dịch

```python
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(10, 4))

ax.plot(
    df["local_date"], df["sessions"],
    marker="o", label="Phiên/ngày"
)
ax.plot(
    df["local_date"], df["sessions_ma7"],
    label="Trung bình trượt 7 ngày"
)
ax.axvspan(
    pd.Timestamp("2026-11-23"),
    pd.Timestamp("2026-11-30"),
    alpha=0.15,
    label="Cửa sổ chiến dịch giả định"
)

ax.set(
    title="Chuỗi phiên theo ngày, 02–29/11/2026",
    xlabel="Ngày tại Việt Nam",
    ylabel="Số phiên"
)
ax.legend()
fig.autofmt_xdate()
plt.tight_layout()
plt.show()
```

Diễn giải: Các ngày cuối tuần có đỉnh lặp; mức nền tăng qua ba tuần đầu; tuần cuối cao hơn mức đã thấy. **Một đồ thị đẹp không cho biết phần tăng nào do chiến dịch**. Đây là bước xác định giả thuyết và lựa chọn phân tích tiếp theo.

## 6. So sánh tuần sự kiện với đường nền: hai phép so khác nhau

### 6.1. So trực tiếp với tuần liền trước

Tuần 23–29 có `1.460` phiên, tuần 16–22 có `1.090` phiên:

\[
\Delta_{\text{thô}} = 1460 - 1090 = 370,
\]

\[
\%\Delta_{\text{thô}}
= \frac{370}{1090}\times 100\%
\approx 33{,}94\%.
\]

Ưu điểm: dễ hiểu, hai tuần có cùng **bảy thứ trong tuần** nên hạn chế một phần sai lệch do cơ cấu ngày. Hạn chế: **không loại được xu hướng tăng sẵn có**, khác biệt chiến dịch/kênh hoặc những thay đổi khác cùng thời điểm.

### 6.2. Đường nền minh họa bằng ngoại suy xu hướng

Ba tuần trước lần lượt có `950, 1.020, 1.090` phiên, tăng **70 phiên mỗi tuần**. Nếu **giả định** xu hướng tuyến tính ngắn hạn này tiếp tục trong tuần 4 và mọi điều kiện khác không thay đổi:

\[
\widehat{Y}_{\text{tuần 4, nền}}
=1090+70=1160.
\]

Quan sát tuần 4 là `1460`, nên:

\[
\text{Độ lệch so với nền giả định}
=1460-1160=300\text{ phiên},
\]

\[
\text{Độ lệch tương đối so với nền}
=\frac{300}{1160}\times100\%
\approx25{,}86\%.
\]

| Cách so | Giá trị tham chiếu | Tuần 4 | Chênh lệch | Tỷ lệ |
|---|---:|---:|---:|---:|
| So tuần liền trước | 1.090 | 1.460 | +370 | +33,94% |
| So **nền ngoại suy tuyến tính giả định** | 1.160 | 1.460 | **+300** | **+25,86%** |

**Không đặt tên +300 là “lượt truy cập tăng thêm do chiến dịch”**. Nó là **độ lệch so với một đường nền được dựng từ đúng ba tuần lịch sử**, rất nhạy với giả định xu hướng tuyến tính, biến động ngẫu nhiên và sự kiện đồng thời.

### 6.3. Tính đường nền bằng pandas và đối soát

```python
# Sử dụng weekly đã tổng hợp ở mục 5.
pre = weekly.iloc[:3]
promo = weekly.iloc[3]

assert pre["sessions"].tolist() == [950, 1020, 1090]

# Ví dụ chỉ phù hợp với ba tuần nền có tăng đều 70.
weekly_increases = pre["sessions"].diff().dropna()
assert weekly_increases.tolist() == [70.0, 70.0]

expected_week_4 = pre["sessions"].iloc[-1] + 70
actual_week_4 = int(promo["sessions"])

raw_delta = actual_week_4 - int(pre["sessions"].iloc[-1])
baseline_gap = actual_week_4 - expected_week_4
baseline_gap_pct = 100 * baseline_gap / expected_week_4

assert expected_week_4 == 1160
assert actual_week_4 == 1460
assert raw_delta == 370
assert baseline_gap == 300
assert round(baseline_gap_pct, 2) == 25.86

print({
    "prev_week": 1090,
    "expected_week4": expected_week_4,
    "observed_week4": actual_week_4,
    "gap": baseline_gap,
    "gap_pct": round(baseline_gap_pct, 2),
})
```

Nếu ba tuần nền **không** tăng đều, không nên tùy tiện lấy `70` làm mức tăng. Có thể xây một mô hình nền theo xu hướng và lịch tuần, nhưng **vẫn cần dữ liệu lịch sử đủ dài, kiểm định độ ổn định và kiểm tra ngoại suy trên các kỳ chưa có sự kiện**. Không có mô hình nào tự biến việc so sánh mô tả thành xác định quan hệ nhân quả.

### 6.4. Kiểm tra theo từng thứ trong tuần

Trong tuần 4, số phiên theo thứ Hai đến Chủ nhật là:

```text
Thực tế tuần 4: 160 170 160 180 220 300 270
```

Nếu mỗi thứ tiếp tục tăng **10 phiên** so với tuần 3 như hai lần chuyển tuần trước, nền dự kiến là:

```text
Nền minh họa:   130 140 130 150 170 230 210
Chênh lệch:      30  30  30  30  50  70  60
```

Tổng chênh lệch bằng `30 + 30 + 30 + 30 + 50 + 70 + 60 = 300` phiên. Phần chênh lệch quan sát lớn hơn vào cuối tuần trong ví dụ; đây là **gợi ý phân tích tương tác ngày-trong-tuần × chiến dịch**, không đủ để khẳng định chiến dịch ảnh hưởng mạnh hơn cuối tuần do thiếu đối chứng.

## 7. Kiểm tra tỷ lệ và cấu trúc thay vì chỉ nhìn số tuyệt đối

### 7.1. Số phiên tăng không đồng nghĩa chất lượng chuyển đổi tăng

Trong cả bốn tuần giả định:

\[
\text{CVR}_w=\frac{\text{bookings}_w}{\text{sessions}_w}=10\%.
\]

Số phiên có đặt thuê tăng từ **109 lên 146** trong tuần sự kiện, tức tăng 37, nhưng **mẫu số cũng tăng từ 1.090 lên 1.460**. Tỷ lệ không thay đổi.

Một cách trình bày thận trọng:

> “Tuần cuối có nhiều phiên và nhiều phiên phát sinh đặt thuê hơn, nhưng **không quan sát thấy CVR theo phiên tăng** trong dữ liệu giả định. Kết quả này nhất quán với tăng khối lượng truy cập; chưa xác định nguyên nhân.”

Nếu định nghĩa chỉ số là **người dùng có ít nhất một đặt thuê**, không thể dùng số phiên làm mẫu số thay cho người dùng. Cần bảng ở grain người dùng/cohort, tránh đếm một người nhiều lần.

### 7.2. Tính tỷ lệ tổng hợp đúng trọng số

Giả sử một ngày có **1 phiên có đặt thuê / 2 phiên**, ngày khác có **90 phiên có đặt thuê / 900 phiên**:

| Ngày | Phiên có đặt thuê | Tổng phiên | CVR |
|---|---:|---:|---:|
| A | 1 | 2 | 50% |
| B | 90 | 900 | 10% |

Trung bình tỷ lệ ngày không trọng số là `(50% + 10%)/2 = 30%`, nhưng CVR chung:

\[
\frac{1+90}{2+900}=\frac{91}{902}
\approx 10{,}09\%.
\]

**Quy tắc:** Nếu KPI cần tỷ lệ chung của tất cả phiên, cộng tử số và mẫu số ở cùng phạm vi, sau đó mới chia. Trung bình CVR ngày trả lời câu hỏi **“CVR trung bình của một ngày được chọn ngẫu nhiên”**, là một đại lượng khác.

### 7.3. Phân tích theo kênh và nhóm người dùng

Chiến dịch có thể tăng tỷ trọng phiên từ một kênh cụ thể. Nếu CVR của từng kênh khác nhau, **CVR tổng có thể đổi chỉ vì cơ cấu kênh**, ngay cả khi CVR trong từng kênh không đổi.

Checklist phân tích phân khúc:

- Lượng phiên và CVR theo **organic/paid/referral** trước và trong sự kiện.
- Mức thay đổi trong từng kênh và tỷ trọng kênh trong tổng phiên.
- Thiết bị, thị trường, người dùng mới/cũ, nguồn cung khả dụng, thời gian phản hồi.
- So sánh phân khúc có đủ dữ liệu, không tạo nhóm từ thông tin chỉ xuất hiện **sau** sự kiện khi đang nghiên cứu nguyên nhân trước sự kiện.
- Đối chiếu khóa và logic JOIN; một phiên nối với nhiều lần thử thanh toán không được biến thành nhiều phiên.

Không suy luận “kênh paid gây ra mức tăng” chỉ vì tỷ lệ tăng của kênh paid cao; cần kiểm tra lịch chiến dịch, biến đồng diễn biến và thiết kế so sánh hợp lệ.

## 8. Phân tích sự kiện: cửa sổ, độ trễ và giả thuyết

### 8.1. Xác định thời điểm sự kiện chính xác

Đối với mỗi sự kiện, nên có:

| Trường | Ví dụ minh họa |
|---|---|
| `event_name` | Chiến dịch quảng bá tuần cuối tháng 11 |
| `start_at` | 2026-11-23 00:00 `Asia/Ho_Chi_Minh` |
| `end_at_exclusive` | 2026-11-30 00:00 `Asia/Ho_Chi_Minh` |
| `target_population` | Phiên hợp lệ trên sản phẩm theo phạm vi đã chốt |
| `expected_mechanism` | Có thể tăng lượng người bắt đầu phiên từ kênh được quảng bá |
| `primary_metrics` | Số phiên và phiên có đặt thuê theo ngày |
| `diagnostic_metrics` | Kênh, thiết bị, người mới/cũ, CVR, tỷ lệ lỗi |
| `data_as_of` | Mốc snapshot đã đủ dữ liệu của cả kỳ |

Ngày kết thúc được viết dưới dạng **khoảng nửa mở `[start, end)`** để tránh nhập nhằng sự kiện đúng 00:00 ngày 30/11.

### 8.2. Phân biệt thời điểm sự kiện và thời điểm dữ liệu tới kho

Một phiên xảy ra lúc `2026-11-22T17:05:00Z` tương ứng **00:05 ngày 23/11/2026** ở Việt Nam, do đó thuộc ngày đầu tuần chiến dịch theo **event time**.

```python
event_utc = pd.Timestamp("2026-11-22T17:05:00Z")
event_local = event_utc.tz_convert("Asia/Ho_Chi_Minh")

assert event_local.strftime("%Y-%m-%d %H:%M") \
    == "2026-11-23 00:05"
```

Nếu phiên chỉ được nạp vào kho ngày 24/11, nó vẫn **xảy ra ngày 23/11**. Sử dụng `ingested_at` thay cho thời điểm xảy ra sẽ đẩy sự kiện sang ngày khác; dùng ngày UTC cho KPI Việt Nam cũng có thể gán sai kỳ.

Với dữ liệu sản phẩm thật, **một ngày có ít bản ghi** không đủ để kết luận người dùng ít hoạt động: có thể còn dữ liệu đến muộn, lỗi tracking hoặc thay đổi cách lấy mẫu. Cần đối chiếu số event nhận theo ngày xảy ra ở các mốc `as_of` khác nhau, đo độ trễ và chỉ so các kỳ **đủ trưởng thành**.

### 8.3. Cửa sổ trước, trong và sau sự kiện

Nên chia:

1. **Trước sự kiện:** Ước lượng mức nền, xu hướng và mùa vụ bằng nhiều chu kỳ.
2. **Trong sự kiện:** Xem tăng/giảm bắt đầu khi nào, kênh nào thay đổi, có ngoại lệ hoặc thay đổi tracking không.
3. **Sau sự kiện:** Kiểm tra chỉ số trở về mức nền, duy trì hay thay đổi trễ.

Bộ dữ liệu 28 ngày **kết thúc đúng ngày 29/11**, không có ngày sau chiến dịch. Vì vậy **không thể đánh giá hiệu ứng kéo dài hay việc trở về mức nền**. Trong báo cáo phải ghi đây là **khoảng trống dữ liệu**, không bịa kết luận hậu sự kiện.

Nếu đơn đặt thuê có độ trễ vài ngày kể từ lúc phiên bắt đầu, phải cho các phiên cuối kỳ **đủ cửa sổ kết quả** trước khi tính tỷ lệ. Trong ví dụ chỉ có đặt thuê **trong cùng phiên**, nên không cần cửa sổ theo dõi bảy ngày.

### 8.4. Quan sát khác với tác động nhân quả

| Điều EDA có thể nói | Điều EDA này chưa đủ cơ sở để nói |
|---|---|
| Tuần 23–29 có 1.460 phiên. | Chiến dịch **gây ra** đúng 1.460 phiên. |
| Cao hơn tuần 16–22 là 370 phiên. | Chiến dịch **tạo thêm** 370 phiên. |
| Cao hơn nền ngoại suy minh họa là 300 phiên. | **Tác động nhân quả** của chiến dịch là +300 phiên. |
| CVR theo phiên vẫn 10%. | Chiến dịch chắc chắn không có tác động ở bất kỳ nhóm nào. |
| Trước chiến dịch, cuối tuần có nhiều phiên/ngày hơn ngày thường. | Sự khác biệt cuối tuần là cố định qua mọi mùa và mọi thị trường. |

Nếu cần **ước lượng tác động**, có thể cân nhắc một thí nghiệm ngẫu nhiên (khi khả thi), nhóm đối chứng tương đồng, sai khác-trong-sai khác hoặc mô hình chuỗi thời gian gián đoạn. Mỗi thiết kế đòi hỏi giả định và kiểm tra riêng: ví dụ nhóm đối chứng có xu hướng trước sự kiện tương đồng, không bị ảnh hưởng chéo và không chịu những thay đổi chính sách khác cùng thời điểm.

**Không sử dụng một hồi quy có biến `is_campaign` để tự động khẳng định quan hệ nhân quả.** Biến này chỉ gắn nhãn thời gian; nếu chiến dịch trùng thay đổi lưu lượng nền hoặc cách đo, hệ số hồi quy vẫn có thể mang thiên lệch.

## 9. Mở rộng EDA bằng R

Ví dụ R sau dùng **base R**, dựng cùng 28 ngày và đối soát số liệu. Nó không yêu cầu package ngoài R để tính các con số chính.

```r
visits_by_week <- list(
  c(100, 110, 100, 120, 140, 200, 180),
  c(110, 120, 110, 130, 150, 210, 190),
  c(120, 130, 120, 140, 160, 220, 200),
  c(160, 170, 160, 180, 220, 300, 270)
)

sessions <- unlist(visits_by_week, use.names = FALSE)
stopifnot(length(sessions) == 28L)
stopifnot(all(sessions %% 10 == 0))

dat <- data.frame(
  local_date = seq.Date(
    as.Date("2026-11-02"), by = "day", length.out = 28
  ),
  week_no = rep(1:4, each = 7),
  day_of_week = rep(1:7, times = 4),
  sessions = sessions,
  bookings = sessions / 10
)
dat$is_promo_week <- dat$week_no == 4

# Grain: 1 dòng/tuần.
weekly_r <- aggregate(
  cbind(sessions, bookings) ~ week_no,
  data = dat,
  FUN = sum
)
weekly_r$cvr <- weekly_r$bookings / weekly_r$sessions

print(weekly_r)
stopifnot(identical(
  as.numeric(weekly_r$sessions),
  c(950, 1020, 1090, 1460)
))
stopifnot(sum(weekly_r$sessions) == 4520)
stopifnot(sum(weekly_r$bookings) == 452)

# Chỉ dùng ba tuần trước chiến dịch để khảo sát ngày trong tuần.
pre <- subset(dat, week_no <= 3)
weekday_avg <- mean(
  pre$sessions[pre$day_of_week <= 5]
)
weekend_avg <- mean(
  pre$sessions[pre$day_of_week >= 6]
)
stopifnot(weekday_avg == 124)
stopifnot(weekend_avg == 200)

# Độ lệch so với nền xu hướng tuyến tính giả định.
expected_week4 <- weekly_r$sessions[3] + 70
observed_week4 <- weekly_r$sessions[4]
gap <- observed_week4 - expected_week4
stopifnot(expected_week4 == 1160, gap == 300)

print(list(
  weekday_avg = weekday_avg,
  weekend_avg = weekend_avg,
  expected_week4 = expected_week4,
  observed_week4 = observed_week4,
  descriptive_gap = gap
))
```

Để vẽ biểu đồ đơn giản trong base R:

```r
plot(
  dat$local_date,
  dat$sessions,
  type = "o",
  xlab = "Ngày tại Việt Nam",
  ylab = "Số phiên",
  main = "Phiên theo ngày (dữ liệu giả định)"
)
abline(v = as.Date("2026-11-23"), lty = 2)
```

Đường dọc đánh dấu **ngày bắt đầu** chiến dịch, không phải bằng chứng về mức tác động. Nếu dùng `ggplot2`, có thể vẽ thêm khoảng tô từ 23/11 đến trước 30/11 và các đường trung bình trượt tương tự ví dụ pandas.

## 10. Kiểm tra khi chuỗi thực phức tạp hơn

### 10.1. Xu hướng thay đổi trong các phân khúc

Một mức tăng tổng có thể do **thay đổi tỷ trọng nguồn phiên**:

- Kênh A có sẵn nhiều phiên và tăng nhanh.
- Kênh B giảm, nhưng bị che bởi mức tăng kênh A.
- Người dùng mới tăng nhưng người dùng quay lại không tăng.
- Một thị trường được mở bán và góp thêm phiên, khiến so tổng hai kỳ không còn cùng phạm vi.

Khi phân rã theo kênh, tránh `JOIN` trực tiếp các bảng một-nhiều làm số phiên bị nhân. Cần đưa dữ liệu về grain **một phiên** hoặc một dòng/**ngày × kênh** trước khi tổng hợp.

### 10.2. Đa mùa vụ

Dữ liệu dài có thể chứa đồng thời:

- Chu kỳ **ngày–đêm**.
- Chu kỳ **thứ trong tuần**.
- Chu kỳ **tháng/quý/năm**.
- Lịch nghỉ thay đổi ngày giữa các năm.

Một phương pháp có thể dùng là phân rã STL theo chu kỳ đã xác định, nhưng kết quả phụ thuộc độ dài lịch sử, tính liên tục và cách xử lý outlier. **Chỉ có 4 tuần dữ liệu trong bài không đủ để xác nhận mùa vụ năm hoặc phân rã ổn định**.

Nếu thử STL với `period=7` cho chuỗi ngày, đó là một phép **phân rã theo chu kỳ tuần được giả định**; thành phần còn lại không thể tự động gọi là “tác động chiến dịch”. Cần kiểm chứng độ ổn định bằng dữ liệu dài hơn, phân tích residual và nhãn sự kiện đã được xác minh.

### 10.3. Có ngày mất dữ liệu thì làm gì?

Giả sử nguồn không có dòng cho ngày 12/11. Không biết ngày đó:

- Thực sự có **0 phiên**, hay
- **Chưa được nạp**, hoặc
- **Hệ thống mất tracking**.

Không tự dùng `fillna(0)` khi khôi phục lịch. Nên tạo lịch ngày đầy đủ, `LEFT JOIN` vào số liệu, có **cờ `is_complete`** từ nguồn chất lượng. Chỉ điền 0 khi biết ngày đó thuộc phạm vi hoạt động và dữ liệu đã đầy đủ. Những ngày còn thiếu thật phải được đánh dấu hoặc loại có giải thích trong phân tích tương ứng.

### 10.4. Chuỗi nhỏ và biến động ngẫu nhiên

Số đơn trong ngày nhỏ có thể dao động mạnh theo tỷ lệ. Ví dụ 1 đơn trên 5 phiên tạo CVR 20%, còn 2 đơn trên 5 phiên là 40%, nhưng chỉ một đơn làm thay đổi **20 điểm phần trăm**. Không nên so tỷ lệ ở mẫu nhỏ mà bỏ qua số lượng quan sát và độ bất định. EDA có thể hiển thị số đếm và khoảng tin cậy thích hợp; kiểm định giả thuyết cần giả định lấy mẫu và thiết kế phù hợp.

### 10.5. Khi có dữ liệu đến muộn và cập nhật lịch sử

Với các bảng nguồn có `occurred_at`, `ingested_at` và `updated_at`:

- Dùng mốc **xảy ra** cho ngày nghiệp vụ.
- Dùng mốc **nhập kho** và snapshot để đánh giá độ hoàn thiện.
- Nếu giao dịch bị sửa, hủy hoặc hoàn tiền, báo cáo theo trạng thái hiện tại có thể khác báo cáo từng được công bố. Cần lịch sử trạng thái/snapshot để tái hiện.
- Khi so các tuần, tránh so một tuần đã có thêm 30 ngày backfill với một tuần mới chỉ có vài giờ dữ liệu.

## 11. Mẫu ghi chú kết luận EDA

Một báo cáo tốt không chỉ dán biểu đồ và viết “tăng mạnh”. Có thể trình bày theo cấu trúc:

**Quan sát (đã tính từ dữ liệu):**

> “Trong 28 ngày minh họa, phiên theo tuần lần lượt là 950, 1.020, 1.090, 1.460. Tuần 23–29/11 tăng 370 phiên (+33,94%) so với tuần trước; số phiên có đặt thuê tăng tương ứng, còn CVR theo phiên giữ ở 10%. Trong ba tuần trước chiến dịch, trung bình một ngày cuối tuần có 200 phiên và ngày thường có 124 phiên.”

**Giả thuyết (chưa kiểm chứng nhân quả):**

> “Tuần cuối có thể phản ánh một phần xu hướng tăng sẵn có và một phần thay đổi lưu lượng gắn với chiến dịch; cũng có thể tồn tại sự kiện đồng thời hoặc thay đổi nguồn phiên. Nếu ngoại suy tuyến tính từ ba tuần trước, mức nền minh họa là 1.160 phiên, thấp hơn quan sát 300 phiên.”

**Giới hạn:**

> “Chỉ có ba tuần tiền sự kiện, chưa có tuần sau sự kiện, chưa có đối chứng và chưa phân tích theo kênh, lịch nghỉ, nguồn cung, sai số đo hoặc độ bất định. Chênh lệch 300 phiên không phải ước lượng tác động nhân quả.”

**Bước tiếp theo:**

> “Xác nhận tracking và mốc chốt; mở rộng nhiều chu kỳ lịch sử; khảo sát chất lượng truy cập theo kênh và vùng; kiểm tra các thay đổi đồng thời; nếu mục tiêu là đánh giá tác động, thiết kế so sánh có nhóm đối chứng và giả định kiểm chứng được.”

Đó là cách biến EDA thành **kế hoạch phân tích và khuyến nghị thận trọng**, thay vì suy diễn một biểu đồ thành bằng chứng tác động.

## 12. Các lỗi thường gặp và cách phòng tránh

| Sai lầm | Hậu quả | Hướng sửa |
|---|---|---|
| So tổng tháng không xét số ngày | Tháng dài trông “tốt hơn” chỉ vì có nhiều ngày. | Báo cả tổng và trung bình/ngày hoạt động khi phù hợp. |
| So một tuần đủ 7 ngày với tuần còn 3 ngày | Tăng/giảm giả do khác thời gian phơi nhiễm. | Chọn kỳ có độ dài tương đương hoặc chuẩn hóa có giải thích. |
| Gọi thứ Bảy cao là “mùa vụ năm” | Suy rộng vượt quá dữ liệu quan sát. | Phân biệt chu kỳ tuần và mùa vụ năm; cần đủ lịch sử. |
| Dùng `LAG`/`pct_change` trên chuỗi thiếu kỳ | Dòng trước không phải kỳ liền trước. | Tạo calendar spine, kiểm tra lịch và cờ dữ liệu đầy đủ. |
| Tính trung bình tỷ lệ ngày không trọng số | Không bằng CVR chung của toàn bộ phiên. | Cộng tử số và mẫu số rồi chia. |
| Cho 0 vào ngày tracking lỗi | Tạo đáy giả, kéo lệch xu hướng. | Phân biệt 0 thật và không có dữ liệu. |
| Dùng ngày UTC cho KPI Việt Nam | Sai ngày ở các event gần nửa đêm. | Quy đổi theo múi giờ kinh doanh trước khi nhóm. |
| Dùng `ingested_at` như thời điểm phiên xảy ra | Event đến muộn bị xếp sai ngày/kỳ. | Dùng event time cho KPI hành vi, ingestion time để đo độ trễ. |
| Gọi mọi điểm bất thường là tác động sự kiện | Trộn hành vi, lịch và lỗi đo lường. | Kiểm tra log, lịch, kênh, chất lượng và sự kiện đồng thời. |
| Gọi +300 phiên vượt nền là hiệu ứng nhân quả | Đường nền chỉ là ngoại suy, chưa có đối chứng. | Gọi “độ lệch so với đường nền giả định”; thiết kế nghiên cứu nhân quả riêng. |
| Dùng trung bình trượt có ngày tương lai cho dự báo | Rò rỉ thông tin, đánh giá dự báo ảo. | Dùng rolling chỉ theo lịch sử khả dụng tại cutoff. |
| Tăng số booking được hiểu là CVR tăng | Mẫu số phiên cũng tăng. | Báo tử số, mẫu số và tỷ lệ. |
| Kết luận sự kiện có tác động kéo dài khi chưa có dữ liệu hậu kỳ | Nói điều không quan sát được. | Thu thập và kiểm tra dữ liệu sau sự kiện. |

## 13. Bài tập tự luyện

### Bài 1 — Xu hướng và thay đổi thô

Với số phiên bốn tuần là `950, 1.020, 1.090, 1.460`:

1. Số phiên tăng bao nhiêu qua từng cặp tuần liên tiếp?
2. Tăng trưởng tương đối của tuần cuối so với tuần liền trước là bao nhiêu?
3. Ba tuần trước chiến dịch cho thấy một xu hướng mô tả nào?

### Bài 2 — Mùa vụ ngày-trong-tuần

Trong ba tuần đầu, tổng phiên ngày thường là `1.860` trên `15` ngày; cuối tuần là `1.200` trên `6` ngày. Tính số phiên trung bình/ngày từng nhóm. Vì sao không kết luận ngày thường có nhu cầu cao hơn chỉ bằng cách so tổng `1.860` với `1.200`?

### Bài 3 — Sự kiện và đường nền

Giả sử xu hướng tăng `70 phiên/tuần` từ ba tuần đầu **tiếp tục giữ nguyên** khi không có chiến dịch. Tính dự báo nền tuần cuối, chênh lệch và phần trăm lệch so nền khi thực tế có `1.460` phiên. Có thể gọi chênh lệch này là tác động nhân quả của chiến dịch không? Vì sao?

### Bài 4 — Tỷ lệ và mẫu số

Ở tuần 3 có `109` phiên đặt thuê trên `1.090` phiên; tuần 4 có `146` trên `1.460`. CVR có tăng không? Tại sao số phiên đặt thuê tăng `37` không đồng nghĩa chất lượng chuyển đổi tăng?

### Bài 5 — Kỳ thời gian bị khuyết

Trong báo cáo ngày của một tháng, ngày 12 không có dòng nguồn. Nhóm vận hành xác nhận pipeline bị lỗi, **chưa biết số phiên thực tế**. Có nên điền `sessions = 0` để vẽ một chuỗi đầy đủ không? Nêu cách thể hiện trên bảng và lưu ý khi tính trung bình trượt.

### Bài 6 — Múi giờ và thời điểm sự kiện

Một phiên xảy ra lúc `2026-11-22T17:05:00Z` và đến kho ngày 24/11. Với KPI theo `Asia/Ho_Chi_Minh`, phiên thuộc **ngày nào**? Nếu truy vấn nhóm theo `ingested_at`, có đáp ứng câu hỏi “phiên xảy ra trong ngày 23/11” không?

### Bài 7 — Cấu trúc người dùng và Simpson

Giả sử tổng CVR tăng sau sự kiện nhưng CVR trong từng kênh `organic` và `paid` không thay đổi. Nêu một cơ chế có thể tạo ra hiện tượng này. Cần thu thập thêm bảng ở grain nào để kiểm tra?

### Bài 8 — Viết kết luận có căn cứ

Hãy viết ba câu cho người quản lý: (i) một **quan sát có số liệu**; (ii) một **giả thuyết** về chiến dịch; (iii) một **giới hạn và bước kiểm chứng**. Không dùng từ “gây ra” như một kết luận đã chứng minh.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** Các chênh lệch là **+70, +70, +370** phiên. Tăng trưởng tuần cuối so tuần 3 là `370 / 1090 × 100 ≈ 33,94%`. Ba tuần đầu cho thấy mức tăng đều **70 phiên/tuần** trong khoảng quan sát, chưa chứng minh xu hướng dài hạn.

**Bài 2.** Ngày thường: `1860 / 15 = 124` phiên/ngày. Cuối tuần: `1200 / 6 = 200` phiên/ngày. Tổng ngày thường lớn hơn vì có **nhiều ngày hơn**, không chứng minh mức hoạt động trung bình/ngày cao hơn.

**Bài 3.** Nền giả định `1090 + 70 = 1160` phiên. Độ lệch `1460 - 1160 = 300` phiên, tương đương `300 / 1160 × 100 ≈ 25,86%`. **Không** gọi là tác động nhân quả vì chỉ có mô hình ngoại suy ba tuần, không có đối chứng và chưa loại trừ yếu tố đồng thời.

**Bài 4.** CVR tuần 3 `109/1090 = 10%`; tuần 4 `146/1460 = 10%`. CVR **không tăng**. Số phiên đặt thuê tăng vì **quy mô phiên tăng**, với tỷ lệ giữ nguyên trong dữ liệu giả định.

**Bài 5.** **Không** điền 0 nếu dữ liệu chưa biết. Tạo đủ lịch ngày, đánh dấu `is_complete=False` hoặc `sessions=NA` cho ngày lỗi, điều tra nguồn và cân nhắc khoảng bị thiếu khi vẽ/rolling. Chỉ điền 0 khi nguồn xác nhận ngày thực sự không có phiên.

**Bài 6.** `17:05Z + 7 giờ = 00:05 ngày 23/11/2026` tại Việt Nam, nên thuộc ngày 23/11. Nhóm theo ngày nhập kho sẽ đưa phiên sang ngày 24/11, **không phù hợp** câu hỏi về thời điểm xảy ra.

**Bài 7.** Nếu tỷ trọng phiên dịch chuyển sang **kênh vốn có CVR cao hơn**, CVR tổng có thể tăng dù CVR mỗi kênh không đổi. Cần bảng **phiên hợp lệ ở grain session**, kèm kênh và cờ đặt thuê, rồi tổng hợp tử số/mẫu số theo **ngày × kênh** tại cùng mốc thời gian.

**Bài 8.** Ví dụ: “Tuần 23–29 ghi nhận 1.460 phiên, tăng 370 (+33,94%) so với tuần trước.” “Chiến dịch có thể liên quan đến phần tăng cao hơn xu hướng trước đó.” “Chưa có đối chứng/hậu kỳ; cần kiểm tra tracking, phân khúc kênh và mở rộng lịch sử trước khi đánh giá tác động.”

</details>

## Checklist EDA trước khi kết luận

- [ ] Xác nhận **câu hỏi, grain, trạng thái nghiệp vụ, mẫu số và múi giờ**.
- [ ] Phân biệt **thời gian xảy ra** với **thời gian ghi nhận** và mốc `as_of`.
- [ ] Kiểm tra ngày thiếu, trùng và **0 thật so với dữ liệu chưa đầy đủ**.
- [ ] So các kỳ cùng độ dài hoặc chuẩn hóa theo thời gian hoạt động hợp lệ.
- [ ] Quan sát chuỗi gốc, xu hướng, ngày-trong-tuần và biến động bất thường.
- [ ] Ghi rõ sự kiện bắt đầu/kết thúc theo lịch, cộng các sự kiện đồng thời có thể biết.
- [ ] Tách **số tuyệt đối** khỏi **tỷ lệ theo mẫu số**, đối soát tổng tử số/mẫu số.
- [ ] Nếu dùng đường nền, mô tả **giả định, thời gian lịch sử và độ bất định**.
- [ ] Không chuyển **tương quan về thời điểm** thành tuyên bố **nhân quả**.
- [ ] Nêu ít nhất một cách kiểm chứng tiếp theo trước khi khuyến nghị quyết định lớn.

## Ghi nhớ

**Phân tích thay đổi theo thời gian** không chỉ là so hai con số cạnh nhau. Cần xác định trục thời gian và mẫu số, kiểm tra độ đầy đủ, quan sát **xu hướng** và **mùa vụ**, đánh dấu **sự kiện** và chọn đường nền so sánh phù hợp. Trong dữ liệu minh họa, tuần cuối tăng **370 phiên (+33,94%)** so tuần trước và cao hơn đường nền tuyến tính giả định **300 phiên (+25,86%)**, nhưng **CVR giữ nguyên 10%**. Các độ lệch này là **quan sát mô tả, không phải bằng chứng tác động nhân quả**. EDA tốt giúp phát hiện vấn đề, hình thành giả thuyết kiểm chứng được và chuẩn bị dữ liệu đáng tin cho phân khúc, kiểm định và dự báo.
