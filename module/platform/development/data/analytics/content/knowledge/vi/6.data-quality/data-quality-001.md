# Đánh giá tính đầy đủ, duy nhất, hợp lệ, nhất quán và kịp thời

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt năm chiều chất lượng dữ liệu: **đầy đủ** (*completeness*), **duy nhất** (*uniqueness*), **hợp lệ** (*validity*), **nhất quán** (*consistency*) và **kịp thời** (*timeliness*).
2. Xác định phạm vi, đơn vị quan sát (*grain*), mẫu số, quy tắc và ngưỡng đánh giá cho từng chiều.
3. Tính các chỉ số chất lượng bằng SQL hoặc Python và chỉ ra khi nào một tỷ lệ có thể gây hiểu lầm.
4. Khoanh vùng nguyên nhân, đánh giá tác động lên KPI, chọn cách xử lý mà vẫn giữ khả năng đối soát.
5. Trình bày kết quả kiểm tra dữ liệu thành khuyến nghị phục vụ quyết định kinh doanh có căn cứ.

Trong module **DATA_ANALYTICS**, người phân tích chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Một phép kiểm định đúng công thức vẫn có thể dẫn đến kết luận sai nếu đơn hàng bị đếm hai lần hoặc sự kiện chưa đến đầy đủ. Vì vậy, trong phần **Chất lượng dữ liệu**, đánh giá chất lượng phải đi trước việc diễn giải các chỉ số.

## 1. Chất lượng dữ liệu phụ thuộc mục đích sử dụng

Không tồn tại một điểm số chất lượng duy nhất phù hợp mọi quyết định. Một đơn không có số điện thoại có thể vẫn đủ để tính doanh thu nhưng không đủ cho một quy trình liên hệ khách. Dữ liệu cập nhật trễ 30 phút có thể chấp nhận với báo cáo tháng, nhưng không phù hợp với màn hình giám sát sự cố cần cập nhật trong 5 phút.

Trước khi kiểm tra, hãy ghi rõ:

- **Mục đích:** dữ liệu dùng cho KPI vận hành, báo cáo tài chính, phân tích phân khúc hay thử nghiệm?
- **Đơn vị và phạm vi:** một dòng là sự kiện, phiên, đơn hàng, khách hàng hay bản ghi lịch sử? Kỳ dữ liệu, kênh và trạng thái nào?
- **Hợp đồng dữ liệu:** trường nào bắt buộc, khóa nào phải duy nhất, các giá trị nào được phép, các hệ thống nào cần khớp?
- **Yêu cầu thời gian:** bản ghi phải xuất hiện trước thời hạn nào, đã sẵn sàng cho phân tích hay chỉ vừa được thu nhận?
- **Quyết định khi vi phạm:** cảnh báo, cách ly, tạm dừng KPI, sửa nguồn hay chấp nhận với ghi chú?

| Chiều chất lượng | Câu hỏi cần trả lời | Dấu hiệu cần kiểm tra |
| --- | --- | --- |
| **Đầy đủ** | Có đủ trường và đủ đối tượng cần thiết không? | Giá trị null, chuỗi rỗng, sự kiện vắng mặt. |
| **Duy nhất** | Có ghi lặp cùng một thực thể ngoài mong đợi không? | Trùng khóa logic tại grain của bảng. |
| **Hợp lệ** | Giá trị có đúng kiểu, miền và quy tắc không? | Số âm ngoài hợp đồng, mã trạng thái lạ, ngày sai. |
| **Nhất quán** | Các biểu diễn của cùng một sự việc có mâu thuẫn không? | Số tiền không khớp giữa hệ thống đơn hàng và thanh toán. |
| **Kịp thời** | Dữ liệu có đến và sẵn sàng trước hạn cần dùng không? | Độ trễ lớn, pipeline chưa hoàn tất kỳ, bản ghi đến muộn. |

Một bản ghi có mặt đầy đủ vẫn có thể **không hợp lệ**. Một bảng có khóa duy nhất vẫn có thể **thiếu nhiều đơn hàng**. Một bảng hợp lệ và nhất quán vẫn có thể **đến quá muộn**. Do đó phải đo từng chiều thay vì gắn nhãn chung “dữ liệu sạch”.

## 2. Năm chiều chất lượng và cách đo

### 2.1. Tính đầy đủ — Completeness

**Đầy đủ ở mức trường** là tỷ lệ bản ghi có giá trị cần thiết trong tập được kiểm tra:

\[
\text{Completeness}(c)=
\frac{\text{Số bản ghi có giá trị hiện diện ở cột }c}
{\text{Tổng bản ghi thuộc phạm vi kiểm tra}}.
\]

Ví dụ trong 1.000 đơn có 970 đơn điền customer_id, độ đầy đủ của customer_id là **97%**.

Phải thống nhất thế nào là thiếu: **null**, chuỗi rỗng, chuỗi chỉ có khoảng trắng hoặc ký hiệu “N/A” có thể được xem là thiếu tùy hợp đồng. **Số 0** không tự động là thiếu, bởi đơn giá bằng 0 hoặc lượng tồn bằng 0 có thể hợp lệ.

**Đầy đủ ở mức đối tượng/sự kiện** là một kiểm tra khác. Giả sử hệ thống phát xác nhận có 10.000 giao dịch, kho dữ liệu mới nhận 9.800 giao dịch; mức phủ là 98% nếu hai hệ thống dùng cùng điều kiện và đơn vị đếm. Chỉ nhìn vào bảng 9.800 dòng **không thể biết** liệu có 200 giao dịch vắng mặt nếu thiếu nguồn xác nhận kỳ vọng.

Quy tắc có thể **có điều kiện**: cancellation_reason bắt buộc khi status là cancelled nhưng được phép rỗng khi đơn chưa hủy. Không áp cùng yêu cầu 100% cho mọi trường và mọi dòng.

### 2.2. Tính duy nhất — Uniqueness

**Duy nhất** được đánh giá trên **khóa của grain mong đợi**. Trong bảng đơn hàng hiện tại, mỗi order_id nên có một dòng. Trong bảng dòng hàng, cùng order_id xuất hiện nhiều lần là bình thường; khóa có thể là **(order_id, line_no)**. Trong bảng lịch sử cập nhật, một đơn có thể có nhiều phiên bản hợp lệ với khóa **(order_id, version)**.

Nếu mọi khóa không null, bảng có \(N\) dòng và \(K\) khóa phân biệt:

\[
\text{Tỷ lệ dòng dư do khóa trùng}=\frac{N-K}{N}.
\]

Một chỉ số khác là **tỷ lệ dòng thuộc nhóm khóa trùng**: số dòng có khóa xuất hiện ít nhất hai lần chia cho \(N\). Hai chỉ số không giống nhau. Nếu một khóa xuất hiện hai lần trong tám dòng thì có **1 dòng dư (12,5%)** nhưng **2 dòng nằm trong nhóm trùng (25%)**.

Trước khi dùng công thức trên, kiểm tra **khóa null** riêng. Không xóa trùng tự động khi chưa rõ có phải retry, dữ liệu phiên bản hay những sự kiện kinh doanh khác nhau.

### 2.3. Tính hợp lệ — Validity

**Hợp lệ** nghĩa là tuân thủ quy tắc kiểu dữ liệu, định dạng, miền giá trị và ràng buộc nghiệp vụ:

| Loại quy tắc | Ví dụ |
| --- | --- |
| Kiểu dữ liệu | amount_vnd là số; event_time có thể đọc thành timestamp. |
| Miền giá trị | payment_status thuộc tập pending, paid, cancelled. |
| Khoảng giá trị | amount_vnd không âm nếu cột biểu diễn giá trị đơn gộp theo hợp đồng. |
| Liên hệ các trường | Nếu trạng thái thanh toán thành công, phải có thời điểm thanh toán theo quy trình. |
| Khóa tham chiếu | customer_id phải tồn tại trong bảng khách hàng nếu nguồn yêu cầu liên kết này. |

Với quy tắc \(r\):

\[
\text{Validity}(r)=
\frac{\text{Số bản ghi thỏa quy tắc }r}
{\text{Số bản ghi thuộc diện phải kiểm tra }r}.
\]

Giá trị “shipped” có thể hợp lệ ở **trạng thái giao hàng**, nhưng sai ở **payment_status** nếu cột đó chỉ cho ba trạng thái kể trên. Hợp lệ không thể xác định chỉ bằng hình thức của chuỗi.

Khi trường null, phải nói rõ đang tính tỷ lệ hợp lệ **trên các giá trị có mặt** hay **trên toàn bộ bản ghi bắt buộc phải có giá trị**. Nên báo riêng completeness và validity để tránh che lỗi bằng cách bỏ những dòng khó kiểm tra khỏi mẫu số.

### 2.4. Tính nhất quán — Consistency

**Nhất quán** là không mâu thuẫn giữa các biểu diễn liên quan sau khi thống nhất khóa, định nghĩa và thời điểm đối soát. Ví dụ, giá trị thanh toán thành công trong hệ thống đơn hàng cần khớp với tiền thực thu trong sổ giao dịch **sau khi đã điều chỉnh đúng** thuế, phí, hoàn tiền, tiền tệ và thời điểm hạch toán.

Nếu có \(M\) cặp bản ghi ghép được và đủ điều kiện đối soát:

\[
\text{Consistency}=
\frac{\text{Số cặp đáp ứng quy tắc khớp}}
{M}.
\]

Nên báo thêm **coverage** = số cặp ghép được / số đối tượng cần đối soát. Một báo cáo 100% khớp trên 10 cặp không có ý nghĩa đầy đủ nếu 90 đối tượng còn lại **không tìm được cặp**. Chênh lệch không tự cho biết nguồn nào sai; cần truy lại cơ chế kinh doanh và phiên bản ghi nhận.

### 2.5. Tính kịp thời — Timeliness

Tính kịp thời thường được đánh giá qua độ trễ:

\[
\text{Latency}=\text{available\_at}-\text{event\_time}.
\]

**event_time** là thời điểm sự kiện xảy ra; **ingested_at** là thời điểm hệ thống nhận bản ghi; **available_at** là thời điểm dữ liệu sẵn sàng cho người dùng/ứng dụng phân tích. Khi cam kết cho dashboard, available_at mới là mốc phù hợp; nếu chỉ có ingested_at thì phép đo mới phản ánh **độ trễ ingest**.

Với SLA ≤ 5 phút, có thể đo:

- **Tỷ lệ đúng hạn trong các bản ghi đo được:** số bản ghi có latency từ 0 đến 5 phút / số bản ghi có đủ timestamp hợp lệ để đo.
- **Tỷ lệ phủ đúng hạn trên toàn bộ tập kỳ vọng:** số sự kiện đã xuất hiện đúng hạn / tổng sự kiện kỳ vọng theo nguồn đáng tin.

Bản ghi thiếu thời gian **không được tự coi là đúng hạn**. Độ trễ âm cũng không phải hiệu năng “siêu nhanh”: cần kiểm tra múi giờ, đồng hồ và thời điểm ghi.

**Freshness** (lần cập nhật gần nhất cách hiện tại bao lâu) và **timeliness** (từng bản ghi đến trễ bao lâu) liên quan nhưng không đồng nghĩa. Một batch mới cập nhật không bảo đảm toàn bộ giao dịch của kỳ đã đến.

## 3. Tình huống xuyên suốt: bảng đơn hàng có lỗi chủ động

Nhóm phân tích cần tính **doanh thu từ các đơn thanh toán thành công trong ngày 10/11/2026**. Dưới đây là **dữ liệu giả định phục vụ học tập**, tiền tệ VND, giờ địa phương Việt Nam (+07:00). Hợp đồng cho bảng **orders_current** yêu cầu **mỗi order_id xuất hiện đúng một lần**.

| Dòng | order_id | customer_id | amount_vnd | payment_status | event_time (+07) | ingested_at (+07) |
| --- | --- | --- | ---: | --- | --- | --- |
| 1 | O101 | C01 | 120.000 | paid | 10/11 09:00 | 10/11 09:01 |
| 2 | O102 | C02 | 80.000 | paid | 10/11 09:10 | 10/11 09:12 |
| 3 | O103 | **null** | 50.000 | paid | 10/11 09:20 | 10/11 09:23 |
| 4 | O104 | C04 | **−20.000** | paid | 10/11 09:30 | 10/11 11:10 |
| 5 | O105 | C05 | 90.000 | **shipped** | 10/11 09:40 | 10/11 09:41 |
| 6 | O102 | C02 | 80.000 | paid | 10/11 09:10 | 10/11 09:12 |
| 7 | O106 | C06 | 75.000 | paid | 10/11 10:00 | 10/11 10:04 |
| 8 | O107 | C07 | 60.000 | paid | 10/11 10:10 | **null** |

**Quy tắc áp dụng trong ví dụ:**

1. order_id phải có mặt và duy nhất tại grain một đơn.
2. customer_id bắt buộc với mọi đơn trong phạm vi học tập.
3. amount_vnd phải không âm; nếu có khoản hoàn tiền/bút toán đảo, nguồn phải biểu diễn riêng theo hợp đồng.
4. payment_status chỉ nhận **pending**, **paid**, **cancelled**. “shipped” thuộc ngữ cảnh vận chuyển, không thuộc miền trạng thái thanh toán.
5. ingested_at bắt buộc và không sớm hơn event_time; SLA ingest là **không quá 5 phút**.
6. Đối soát số tiền giữa hai hệ thống chỉ hợp lệ khi ghép đúng đơn, cùng loại tiền, cùng định nghĩa và thời điểm.

Không xem tổng tiền “paid” từ bảng thô là doanh thu đã được xác nhận: dữ liệu có lỗi trùng khóa, tiền âm và vấn đề nhất quán chưa điều tra.

### 3.1. Kết quả kiểm tra tính đầy đủ

- order_id có mặt ở **8/8** dòng: **100%** đầy đủ, nhưng vẫn có khóa trùng.
- customer_id có mặt ở **7/8** dòng: **87,5%**.
- ingested_at có mặt ở **7/8** dòng: **87,5%**.
- event_time, payment_status và amount_vnd đều hiện diện ở **8/8** dòng; điều này không chứng minh các giá trị đều hợp lệ.

Nếu ứng dụng thực tế cho phép khách mua ẩn danh, customer_id null có thể là hợp lệ; phải sửa quy tắc cho đúng nghiệp vụ. Ở đây **hợp đồng giả định** yêu cầu customer_id.

### 3.2. Kết quả kiểm tra tính duy nhất

Có **8 dòng** nhưng chỉ có **7 order_id** khác nhau; khóa **O102 xuất hiện hai lần**.

- Số dòng dư sau khi chọn một dòng đại diện cho mỗi khóa: \(8-7=1\).
- Tỷ lệ dòng dư: \(1/8=12{,}5\%\).
- Hai dòng thuộc nhóm trùng O102 chiếm \(2/8=25\%\).

Hai dòng O102 giống nhau trong bảng minh họa. Trong hệ thống thực, cần kiểm tra source_event_id, version, thời điểm cập nhật và hợp đồng bảng **trước khi xóa**. Nếu đây là bảng lịch sử trạng thái thì vấn đề có thể là xác định sai grain, thay vì dữ liệu nạp lặp.

### 3.3. Kết quả kiểm tra tính hợp lệ

| Quy tắc | Dòng đạt | Tỷ lệ đạt | Dòng vi phạm |
| --- | ---: | ---: | --- |
| amount_vnd ≥ 0 | 7/8 | 87,5% | O104 có −20.000 |
| payment_status đúng tập cho phép | 7/8 | 87,5% | O105 có shipped |
| order_id hiện diện | 8/8 | 100% | Không có |

Không tự diễn giải tiền âm là một khoản hoàn và lấy trị tuyệt đối để “sửa”. Cũng không tự đổi shipped thành paid. Phải kiểm tra nguồn và trường được ánh xạ.

### 3.4. Kết quả kiểm tra tính nhất quán

Giả sử một nguồn **sổ thanh toán độc lập** có ba bản ghi được xác nhận cùng định nghĩa giá trị, trạng thái và thời điểm:

| order_id | amount_vnd ở nguồn đơn | settled_amount_vnd ở sổ thanh toán | So sánh |
| --- | ---: | ---: | --- |
| O101 | 120.000 | 120.000 | Khớp |
| O102 | 80.000 | 80.000 | Khớp |
| O103 | 50.000 | 45.000 | Lệch 5.000 |

Sau khi **xác thực và chọn một bản ghi duy nhất của O102** để ghép, có **2/3 cặp khớp ≈ 66,7%**. Không được nói toàn bộ dữ liệu đã khớp 66,7% nếu chỉ ba đơn được đối soát: còn những đơn chưa có cặp và điều kiện giải thích chênh lệch cần đánh giá riêng.

Chênh lệch O103 có thể xuất phát từ phí, giảm giá, thời điểm hạch toán hoặc lỗi hệ thống; chưa thể kết luận bên nào sai chỉ từ phép so sánh.

### 3.5. Kết quả kiểm tra tính kịp thời

| Dòng | Độ trễ ingest | SLA ≤ 5 phút |
| --- | --- | --- |
| O101 | 1 phút | Đạt |
| O102 (dòng 2) | 2 phút | Đạt |
| O103 | 3 phút | Đạt |
| O104 | 100 phút | Không đạt |
| O105 | 1 phút | Đạt |
| O102 (dòng 6) | 2 phút | Đạt |
| O106 | 4 phút | Đạt |
| O107 | Không xác định vì thiếu ingested_at | Không kết luận đúng hạn |

Trên **8 dòng thô**, có **7 dòng đo được độ trễ**, trong đó **6 dòng đúng hạn**:

- **6/7 ≈ 85,7%** trên các dòng có thể đo.
- **6/8 = 75%** trên toàn bộ dòng thô đã có mặt trong bảng.

Nếu kiểm tra **theo đơn duy nhất** sau khi xác nhận hai dòng O102 là bản sao và khử trùng có kiểm soát, có **6 đơn đo được** độ trễ, **5 đơn đúng hạn**, tương ứng **5/6 ≈ 83,3%**. Chỉ số khác vì **mẫu số và grain khác**.

Các phép tính này **chưa** tính được tỷ lệ trên mọi đơn đã phát sinh nhưng **chưa được gửi tới kho**, bởi chưa có nguồn đối chiếu toàn bộ sự kiện kỳ vọng.

## 4. Tính các chỉ số bằng Python

Ví dụ sử dụng pandas, chạy độc lập với số liệu ở mục 3. Code cố ý tính chất lượng trên **dòng thô trước**, sau đó minh họa cách thay đổi mẫu số khi đánh giá theo đơn duy nhất. Không dùng lệnh khử trùng minh họa làm chính sách xử lý dữ liệu thật.

~~~python
import pandas as pd

rows = [
    ("O101", "C01", 120000, "paid", "09:00", "09:01"),
    ("O102", "C02", 80000, "paid", "09:10", "09:12"),
    ("O103", None, 50000, "paid", "09:20", "09:23"),
    ("O104", "C04", -20000, "paid", "09:30", "11:10"),
    ("O105", "C05", 90000, "shipped", "09:40", "09:41"),
    ("O102", "C02", 80000, "paid", "09:10", "09:12"),
    ("O106", "C06", 75000, "paid", "10:00", "10:04"),
    ("O107", "C07", 60000, "paid", "10:10", None),
]
cols = [
    "order_id", "customer_id", "amount_vnd", "payment_status",
    "event_hhmm", "ingest_hhmm",
]
df = pd.DataFrame(rows, columns=cols)

def to_timestamp(hhmm):
    if pd.isna(hhmm):
        return pd.NaT
    return pd.Timestamp(f"2026-11-10T{hhmm}:00+07:00")

# Chuyển thời gian có múi giờ về UTC để tính hiệu đúng.
df["event_time"] = pd.to_datetime(
    df["event_hhmm"].map(to_timestamp), utc=True
)
df["ingested_at"] = pd.to_datetime(
    df["ingest_hhmm"].map(to_timestamp), utc=True
)
assert len(df) == 8

# 1. Đầy đủ: mẫu số là 8 dòng thô.
assert df["customer_id"].notna().sum() == 7
assert df["ingested_at"].notna().sum() == 7
print("Customer completeness:", df["customer_id"].notna().mean())

# 2. Duy nhất: khóa mong đợi là order_id.
assert df["order_id"].notna().all()
assert df["order_id"].nunique() == 7
extra_rows = df.duplicated("order_id", keep="first")
rows_in_duplicate_groups = df.duplicated("order_id", keep=False)
assert extra_rows.sum() == 1
assert rows_in_duplicate_groups.sum() == 2

# 3. Hợp lệ: mỗi quy tắc một bộ đếm.
allowed = {"pending", "paid", "cancelled"}
valid_amount = df["amount_vnd"].ge(0)
valid_status = df["payment_status"].isin(allowed)
assert valid_amount.sum() == 7
assert valid_status.sum() == 7

# 4. Kịp thời: ghi rõ mẫu số những dòng có thể đo.
latency_min = (
    df["ingested_at"] - df["event_time"]
).dt.total_seconds() / 60
measurable = latency_min.notna()
on_time = measurable & latency_min.between(0, 5, inclusive="both")
assert measurable.sum() == 7
assert on_time.sum() == 6
print("On-time among measurable:", on_time.sum() / measurable.sum())
print("On-time among raw rows:", on_time.sum() / len(df))

# Ví dụ O102 được xác minh là bản sao y hệt.
# Với dữ liệu thật, quy tắc chọn bản ghi phải do nghiệp vụ xác định.
unique_orders = df.drop_duplicates("order_id").copy()
unique_latency = (
    unique_orders["ingested_at"] - unique_orders["event_time"]
).dt.total_seconds() / 60
u_measurable = unique_latency.notna()
u_on_time = u_measurable & unique_latency.between(0, 5, inclusive="both")
assert u_measurable.sum() == 6
assert u_on_time.sum() == 5

# 5. Nhất quán: một dòng duy nhất cho mỗi đơn ở mỗi nguồn.
ledger = pd.DataFrame([
    {"order_id": "O101", "settled_amount_vnd": 120000},
    {"order_id": "O102", "settled_amount_vnd": 80000},
    {"order_id": "O103", "settled_amount_vnd": 45000},
])
assert ledger["order_id"].is_unique
reconciled = unique_orders.merge(
    ledger, on="order_id", how="inner", validate="one_to_one"
)
reconciled["matches"] = (
    reconciled["amount_vnd"] == reconciled["settled_amount_vnd"]
)
assert len(reconciled) == 3
assert reconciled["matches"].sum() == 2
print("Consistency among matched pairs:", reconciled["matches"].mean())
~~~

Trong đoạn mã, **drop_duplicates** chỉ hợp lệ vì ví dụ đã xác định hai bản ghi O102 là bản sao. Nếu đơn có nhiều thay đổi trạng thái hoặc nhiều phiên bản, thao tác này có thể giữ nhầm bản cũ, làm mất lịch sử hoặc gộp hai sự kiện có thật. Hãy xác định lại grain và quy tắc ưu tiên bản ghi trước.

### Những điểm cần xác minh trước khi dùng code với dữ liệu thật

- Chuỗi rỗng, khoảng trắng, ký hiệu “unknown” và null có thể cần chuẩn hóa theo **định nghĩa nguồn**.
- Đơn vị tiền tệ và cách biểu diễn dấu phẩy/dấu chấm trong số phải được thống nhất trước khi ép kiểu.
- Múi giờ cần được giữ hoặc chuyển về UTC khi đo độ trễ; khi báo cáo theo ngày địa phương cần cắt kỳ theo múi giờ kinh doanh.
- payment_status và các mã trạng thái cần gắn với phiên bản hợp đồng dữ liệu.
- Việc đọc thành công một tệp chưa chứng minh mọi bản ghi kỳ vọng đã xuất hiện: cần đối soát nguồn và kiểm tra cửa sổ cập nhật.

## 5. Kiểm tra chất lượng bằng SQL

Giả sử một bảng PostgreSQL tên **orders_current** có các cột order_id, customer_id, amount_vnd, payment_status, event_time, ingested_at; hai cột thời gian có kiểu TIMESTAMPTZ. Truy vấn sau đo chất lượng theo **dòng thô** của ngày 10/11/2026 tại Việt Nam:

~~~sql
SELECT
    COUNT(*) AS raw_rows,
    COUNT(*) FILTER (WHERE customer_id IS NOT NULL) AS customer_present,
    COUNT(*) FILTER (WHERE ingested_at IS NOT NULL) AS ingested_present,
    COUNT(*) FILTER (WHERE amount_vnd >= 0) AS valid_amount_rows,
    COUNT(*) FILTER (
        WHERE payment_status IN ('pending', 'paid', 'cancelled')
    ) AS valid_status_rows,
    COUNT(DISTINCT order_id) AS distinct_order_ids,
    COUNT(*) FILTER (
        WHERE event_time IS NOT NULL AND ingested_at IS NOT NULL
    ) AS measurable_latency_rows,
    COUNT(*) FILTER (
        WHERE event_time IS NOT NULL
          AND ingested_at >= event_time
          AND ingested_at <= event_time + INTERVAL '5 minutes'
    ) AS on_time_rows
FROM orders_current
WHERE event_time >= TIMESTAMPTZ '2026-11-10 00:00:00+07'
  AND event_time < TIMESTAMPTZ '2026-11-11 00:00:00+07';
~~~

Với dữ liệu minh họa, kết quả tương ứng là 8, 7, 7, 7, 7, 7, 7 và 6. Lưu ý: **điều kiện lọc theo event_time sẽ loại các dòng có event_time null**, nên cần một phép kiểm tra khác trên toàn bộ nguồn để đánh giá độ đầy đủ event_time. **COUNT(DISTINCT)** cũng không tính null là một khóa riêng; kiểm tra khóa null trước khi dùng số đếm này.

Để tìm những order_id có nhiều hơn một dòng:

~~~sql
SELECT
    order_id,
    COUNT(*) AS row_count
FROM orders_current
GROUP BY order_id
HAVING COUNT(*) > 1;
~~~

Truy vấn sẽ nêu O102 trong ví dụ. Nếu bảng là lịch sử trạng thái, cần đổi khóa kiểm tra sang khóa của **bản ghi lịch sử**, chứ không kết luận mọi order_id lặp đều sai.

### Quy tắc hợp lệ có điều kiện

Nếu một bảng còn có **cancellation_reason**, và nghiệp vụ yêu cầu lý do hủy cho các bản ghi cancelled, có thể kiểm tra:

~~~sql
SELECT
    COUNT(*) FILTER (
        WHERE payment_status = 'cancelled'
    ) AS cancelled_count,
    COUNT(*) FILTER (
        WHERE payment_status = 'cancelled'
          AND NULLIF(TRIM(cancellation_reason), '') IS NULL
    ) AS cancelled_missing_reason
FROM orders_current;
~~~

Đây là **mẫu mở rộng**; cột cancellation_reason chưa có trong bộ dữ liệu giả định mục 3. Không thể chạy nguyên văn trên bảng chỉ gồm những cột đã khai báo. Mẫu số của tỷ lệ vi phạm phải là **số đơn cancelled**, không phải tổng số đơn nếu quy tắc chỉ yêu cầu lý do với trạng thái đó.

## 6. Thiết lập ngưỡng chất lượng và cách phản ứng

Ngưỡng cần gắn với mức độ rủi ro của quyết định. Bảng dưới đây là **mục tiêu minh họa**, không phải tiêu chuẩn bắt buộc:

| Quy tắc | Mục tiêu minh họa | Phản ứng |
| --- | --- | --- |
| order_id hiện diện | 100% | Cách ly dòng không thể xác định đơn; báo nguồn. |
| order_id duy nhất tại grain một đơn | 100% | Tìm nguyên nhân lặp và tạm dừng KPI đếm đơn/doanh thu nếu ảnh hưởng trọng yếu. |
| customer_id hiện diện theo điều kiện | ≥ 99% | Đánh giá mất dữ liệu ở phân khúc nào, yêu cầu bổ sung nếu hợp lệ. |
| amount_vnd đúng miền cho đơn tính doanh thu | 100% | Không cộng dòng bất thường vào doanh thu chính thức trước khi điều tra. |
| payment_status đúng miền | 100% | Kiểm tra ánh xạ trạng thái, hợp đồng API và thay đổi phiên bản. |
| đối soát số tiền và coverage | 100% trong tập bắt buộc đối soát | Tạm dừng chốt số khi còn chênh lệch chưa giải thích được. |
| sự kiện sẵn sàng trong 5 phút | ≥ 99% trên tập sự kiện kỳ vọng | Cảnh báo pipeline và trạng thái dữ liệu chưa hoàn tất. |

Không nên cộng năm điểm chất lượng thành **một điểm trung bình** rồi quyết định cho xuất bản. Chỉ **một đơn giá trị lớn bị nhân đôi** có thể gây sai lệch doanh thu trọng yếu dù tỷ lệ bản ghi vi phạm rất nhỏ.

Khi báo cáo, ngoài phần trăm phải có:

- **Số lượng vi phạm** và số lượng thuộc diện kiểm tra.
- **Giá trị kinh doanh bị ảnh hưởng**, chẳng hạn tổng tiền của những đơn cần cách ly.
- **Phạm vi**, thời gian và nhóm chịu tác động (nguồn, thiết bị, phiên bản, địa lý).
- **Mức độ nghiêm trọng**, owner, hạn xử lý và trạng thái chốt dữ liệu.
- **Coverage đối soát**, đặc biệt khi phép so sánh chỉ dùng một phần tập dữ liệu.

## 7. Quy trình xử lý khi phát hiện dữ liệu kém chất lượng

~~~text
Xác định mục đích sử dụng và hợp đồng dữ liệu
              ↓
Chạy kiểm tra và lưu số đạt / số vi phạm / mẫu số
              ↓
Đánh giá ảnh hưởng tới KPI và quyết định
              ↓
Truy nguồn lỗi, phân biệt dữ liệu sai với định nghĩa sai
              ↓
Sửa tại nguồn hoặc áp quy tắc xử lý có kiểm soát
              ↓
Chạy lại, đối soát và ghi nhận phiên bản sửa
              ↓
Công bố kết quả hoặc cảnh báo giới hạn còn lại
~~~

| Lỗi | Nguyên nhân cần điều tra | Hướng xử lý |
| --- | --- | --- |
| customer_id thiếu | Khách ẩn danh, lỗi ánh xạ, API gửi thiếu trường, quyền truy cập. | Giữ trạng thái thiếu, làm rõ điều kiện bắt buộc; chỉ bổ sung từ nguồn đáng tin. |
| order_id trùng | Retry không idempotent, nạp lại lịch sử, bảng có nhiều phiên bản. | Xác định grain; chọn bản đại diện theo quy tắc hoặc sửa cơ chế ghi, giữ audit. |
| amount_vnd âm | Lẫn bút toán hoàn tiền, lỗi dấu, sai loại giao dịch. | Kiểm tra quy tắc tiền tệ; không tự lấy trị tuyệt đối. |
| payment_status lạ | Thay đổi phiên bản API, nhầm trạng thái giao hàng và thanh toán. | Sửa hợp đồng/ánh xạ trạng thái; không mặc định lạ thành paid. |
| Số tiền hai nguồn lệch | Khác thời điểm, phí, giảm giá, hoàn tiền, sai khóa. | Chuẩn hóa định nghĩa, kiểm tra từng giao dịch và thời gian hạch toán. |
| Dữ liệu đến chậm | Queue tồn đọng, batch trễ, lỗi đồng hồ, pipeline chưa xử lý xong. | Đo độ trễ từng bước, backfill, theo dõi watermark và trạng thái hoàn tất kỳ. |

**Không tự động xóa mọi dòng có vấn đề.** Nếu dữ liệu thiếu tập trung ở một nhóm người dùng, xóa nhóm này sẽ làm lệch phân tích chuyển đổi hoặc thử nghiệm. Nên giữ nguồn thô, lưu **mã lỗi, điều kiện kiểm tra, thời điểm phát hiện và cách xử lý**, đồng thời tạo lớp dữ liệu đã xác minh riêng cho phân tích. Thông tin nhạy cảm không nên xuất hiện nguyên văn trong các log cảnh báo chung.

## 8. Ảnh hưởng tới các công việc phân tích

| Bài toán | Rủi ro khi dữ liệu kém | Kiểm tra cần ưu tiên |
| --- | --- | --- |
| **KPI doanh thu** | Đơn trùng khiến doanh thu tăng giả; trạng thái sai cộng nhầm đơn chưa thanh toán. | Khóa đơn, trạng thái, đối soát tài chính, kỳ chốt. |
| **Phễu chuyển đổi** | Thiếu sự kiện tạo điểm rơi giả; sự kiện đến chậm làm tỷ lệ hôm nay giảm. | Độ phủ theo bước và phiên bản, cửa sổ quan sát đầy đủ. |
| **Phân khúc** | Thiếu user_id hoặc thuộc tính sai làm méo cơ cấu nhóm. | Độ thiếu theo phân khúc, cơ chế thiếu dữ liệu. |
| **Thử nghiệm A/B** | Lỗi tracking khác nhau theo biến thể làm lệch hiệu ứng; lặp sự kiện tạo sai mẫu số. | Đơn vị ngẫu nhiên hóa, đo lường theo biến thể, trùng định danh. |
| **Kiểm định giả thuyết** | Bản ghi lặp bị coi là quan sát độc lập làm sai sai số chuẩn. | Grain, dữ liệu cụm/lặp và quy tắc chọn mẫu. |
| **Dự báo** | Dữ liệu kỳ mới đến trễ làm mô hình tưởng nhu cầu giảm. | Freshness, backfill, phiên bản dữ liệu huấn luyện. |

Khi phát hiện lỗi, cần hỏi: **lỗi ảnh hưởng quyết định nào và ảnh hưởng bao nhiêu?** Một dashboard chất lượng tốt hiển thị **tỷ lệ**, **số lượng**, **mức độ tác động**, **xu hướng**, **thời điểm kiểm tra**, **owner** và **trạng thái xử lý**. Một nguồn sai có thể ảnh hưởng đồng thời nhiều báo cáo; sửa riêng một biểu đồ chỉ che nguyên nhân.

## 9. Bài tập thực hành

### Bài A — Đánh giá đúng năm chiều

Dựa trên **tám dòng thô** của bộ dữ liệu giả định ở mục 3:

1. Tính độ đầy đủ của customer_id và ingested_at.
2. Tính số order_id khác nhau, số dòng dư và số dòng thuộc nhóm khóa trùng.
3. Tính tỷ lệ hợp lệ của amount_vnd và payment_status.
4. Với SLA ≤ 5 phút, tính tỷ lệ đúng hạn trên các dòng đủ timestamp. Kết quả đổi thế nào nếu tính ở mức đơn duy nhất? Điều kiện gì phải xác nhận trước khi khử trùng?
5. Với ba cặp đối soát O101, O102, O103 ở mục 3, tính tỷ lệ khớp và nêu kết luận không được phép suy ra.

### Bài B — Phản biện phương án “làm sạch”

Một quản lý đề xuất: “Xóa hết dòng sai rồi đưa những dòng thiếu ingested_at vào nhóm đúng hạn để đạt KPI chất lượng 95%”. Hãy nêu:

1. Ba rủi ro của cách làm đó.
2. Hai hành động nên làm trước khi công bố doanh thu ngày.
3. Hai số liệu bổ sung cần trình bày ngoài tỷ lệ vi phạm.

### Bài C — Thiết kế quy tắc cho sự kiện đăng ký

Một ứng dụng gửi sự kiện signup_completed gồm event_id, user_id, event_time, ingested_at và app_version. Có thể một người dùng phát sinh nhiều sự kiện do thử đăng ký nhiều lần.

Hãy thiết kế một phép kiểm tra tương ứng với **mỗi trong năm chiều**, nói rõ khóa và grain. Giải thích tại sao **user_id không tự động là khóa duy nhất của bảng sự kiện** và làm sao để đối soát sự kiện với trạng thái tạo tài khoản.

### Tự đối chiếu

<details>
<summary>Đáp án và hướng dẫn</summary>

**Bài A:** customer_id và ingested_at đều **7/8 = 87,5%**. Có **7 order_id**; dòng dư do trùng **1/8 = 12,5%**, dòng thuộc nhóm trùng **2/8 = 25%**. amount_vnd và payment_status đều hợp lệ **7/8 = 87,5%**. Đúng hạn trên dòng thô đo được **6/7 ≈ 85,7%**; khi O102 được **xác nhận là bản sao** và đo theo đơn duy nhất thì **5/6 ≈ 83,3%**. Trong ba cặp đối soát hợp lệ có hai cặp khớp: **2/3 ≈ 66,7%**, chưa thể suy ra tình trạng của toàn bộ đơn chưa được ghép.

**Bài B:** Xóa dòng có thể tạo sai lệch, làm mất dấu vết và ảnh hưởng KPI; thiếu ingested_at không chứng minh đúng hạn; ép tỷ lệ đạt ngưỡng che tình trạng thực. Cần xác nhận grain/trạng thái trước khi khử trùng, đối soát số tiền với nguồn thanh toán, phân loại lỗi, ghi nhận bản gốc và chỉ chốt KPI khi đã đủ điều kiện. Báo thêm **số đơn/giá trị tiền bị ảnh hưởng** và **coverage đối soát**, cùng phạm vi dữ liệu chưa hoàn tất.

**Bài C:** Có thể kiểm tra: (i) **đầy đủ** của event_id/user_id/event_time theo các sự kiện đủ điều kiện; (ii) **duy nhất** của event_id nếu mỗi sự kiện có định danh riêng, không phải của user_id; (iii) **hợp lệ** của app_version và timestamp theo hợp đồng; (iv) **nhất quán** bằng đối soát signup_completed với bản ghi tạo tài khoản theo user_id và thời điểm, báo cả coverage; (v) **kịp thời** bằng phần trăm sự kiện có dữ liệu sẵn sàng trong SLA sau event_time. Một user_id có thể có nhiều sự kiện hợp lệ nên bảng sự kiện có grain **một lần phát sự kiện**, khác grain **một người dùng**.

</details>

## Ghi nhớ

- **Đầy đủ:** có đủ giá trị và đủ đối tượng kỳ vọng không?
- **Duy nhất:** có đúng một dòng cho mỗi khóa tại grain đã định không?
- **Hợp lệ:** giá trị có tuân thủ kiểu, miền và quy tắc không?
- **Nhất quán:** các nguồn/trường liên quan có khớp theo định nghĩa và thời điểm không?
- **Kịp thời:** dữ liệu có sẵn trước hạn phục vụ quyết định không?

Mọi tỷ lệ cần có **quy tắc, grain, mẫu số, phạm vi và thời điểm** rõ ràng. Việc sửa dữ liệu phải có cơ sở nghiệp vụ, lưu dấu vết và được kiểm tra lại. Chỉ khi hiểu chất lượng dữ liệu ảnh hưởng tới KPI như thế nào, nhà phân tích mới có thể đưa ra khuyến nghị thực sự có căn cứ.
