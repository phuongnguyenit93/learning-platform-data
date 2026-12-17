# Kiểm tra dữ liệu sau mỗi bước ghép, lọc và biến đổi

## 1. Vì sao mỗi bước biến đổi cần một điểm kiểm tra?

Trong **Data Analytics**, một pipeline thường nối dữ liệu từ nhiều bảng, loại những bản ghi không phù hợp, chuẩn hóa giá trị và tạo chỉ số phân tích. Code chạy thành công chỉ có nghĩa cú pháp và thao tác thực thi được; **không bảo đảm kết quả đúng về mặt kinh doanh**. Một phép JOIN làm nhân dòng, một bộ lọc loại mất khách có dữ liệu thiếu hoặc một phép đổi trạng thái sai đều có thể tạo ra báo cáo rất hợp lý về hình thức nhưng sai mẫu số.

Ví dụ, quản lý muốn biết **tỷ lệ checkout có thanh toán thành công**. Bảng checkout có một dòng trên checkout, nhưng bảng payment attempt có thể lưu hai lần thử cho cùng checkout. Nếu JOIN trực tiếp rồi COUNT(*) hoặc SUM(amount), những checkout thử lại sẽ được tính nhiều lần. Nếu sau đó nhóm phân tích xóa các dòng không khớp để “làm sạch”, mẫu số lại thay đổi một lần nữa.

Do đó, người phân tích phải kiểm tra **ngay sau từng phép lọc, ghép và biến đổi**, thay vì chỉ đối chiếu con số cuối. Mục tiêu không phải giữ nguyên số dòng bằng mọi giá: số dòng được phép thay đổi **khi có lý do rõ ràng, dự đoán được và kiểm chứng được**.

Sau bài học, bạn có thể:

1. Xác lập grain, khóa, phạm vi, thời điểm và các **bất biến dữ liệu** trước khi xử lý.
2. Kiểm tra số dòng, khóa duy nhất, số bản ghi bị loại và **cân bằng trước–sau** sau phép lọc.
3. Phát hiện nhân dòng, khóa không khớp và sai quan hệ **1:1 / n:1 / 1:n** sau phép ghép.
4. Kiểm tra kiểu dữ liệu, giá trị thiếu, miền hợp lệ và chỉ số sau biến đổi.
5. Tạo **quality gates** bằng pandas, lưu nhật ký thay đổi và biết khi nào phải dừng công bố.
6. Giải thích tác động của lỗi chuyển đổi đến KPI, phân khúc, kiểm định và mô hình dự báo.

## 2. Thiết lập “hợp đồng dữ liệu” trước khi xử lý

Một kiểm tra chỉ hữu ích khi ta biết **điều gì đáng lẽ phải đúng**. Hãy mô tả trước:

| Thành phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Đơn vị quan sát (grain)** | Một dòng đại diện điều gì? | checkout, khách hàng hay payment attempt |
| **Khóa nghiệp vụ** | Cột hoặc tổ hợp nào xác định một đối tượng? | checkout_id duy nhất trong bảng checkout |
| **Phạm vi** | Loại đối tượng nào được đưa vào phân tích? | Chỉ checkout khách thật, loại tài khoản thử nghiệm |
| **Quy tắc chất lượng** | Giá trị nào hợp lệ? | amount_vnd không âm; attempt_status thuộc tập quy định |
| **Quan hệ ghép** | Mỗi khóa bên trái khớp tối đa bao nhiêu dòng bên phải? | checkout → customer profile: nhiều-một |
| **Tính đầy đủ** | Không khớp JOIN có chấp nhận được không? | Checkout có thể chưa có payment attempt |
| **Thời gian** | Dữ liệu thuộc kỳ nào và đã đủ nhận chưa? | Checkout bắt đầu 01/11 theo giờ Việt Nam |
| **KPI** | Tử số và mẫu số đếm đơn vị nào? | Checkout có ít nhất một attempt success / checkout đủ điều kiện |

Mỗi phép kiểm tra cần gắn với **giả định**. Ví dụ: sau một LEFT JOIN từ bảng checkout sang bảng customer profile có **đúng một dòng cho mỗi khách**, số dòng checkout **phải giữ nguyên**. Nếu profile là **lịch sử thay đổi** có nhiều phiên bản/khách, giả định đó không còn đúng; phải chọn phiên bản theo thời điểm nghiệp vụ trước khi ghép.

### Phân biệt ba dạng kiểm tra

| Dạng | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Bất biến (invariant)** | Điều bắt buộc giữ nguyên qua bước xử lý | ID checkout không trùng sau khi xây bảng một dòng/checkout |
| **Biến động được giải thích** | Dữ liệu thay đổi có chủ đích | Loại đúng 1 checkout test; tổng tiền giảm bằng tiền của checkout ấy |
| **Cảnh báo/ngoại lệ** | Chưa đủ chứng cứ xác định hợp lệ hay lỗi | Checkout không có payment attempt có thể là khách chưa thử thanh toán |

Không dùng một ngưỡng chung cho mọi lỗi. Một checkout_id NULL có thể cần dừng pipeline, trong khi region NULL có thể được giữ trong nhóm UNKNOWN và phân tích riêng.

## 3. Ví dụ xuyên suốt: checkout, hồ sơ khách và lần thử thanh toán

Ta dùng **dữ liệu giả định, không phải dữ liệu thực của doanh nghiệp**. Một nền tảng đặt thuê muốn tính tỷ lệ **checkout có ít nhất một payment attempt thành công**, trên các checkout khách thật đã đủ thời gian quan sát. Trong ví dụ, mọi checkout đã đủ thời gian, không có dữ liệu đến muộn; bảng payments đã phản ánh tất cả attempt thuộc kỳ.

### Bảng A: checkout, một dòng/checkout_id

| Checkout | Customer | Channel | Giá trị dự kiến (VND) | is_test |
| --- | --- | --- | ---: | --- |
| K101 | U01 | App | 200.000 | false |
| K102 | U02 | App | 300.000 | false |
| K103 | U03 | Web | 150.000 | false |
| K104 | U03 | Web | 0 | false |
| K105 | U04 | App | 250.000 | false |
| K106 | U05 | Web | 120.000 | false |
| K107 | U06 | App | 180.000 | false |
| K108 | U07 | Web | 400.000 | **true** |

Giả định **K104 có ưu đãi 100% được xác minh** nên giá trị 0 hợp lệ; không tự xóa checkout có giá trị 0. Mỗi checkout có started_at thuộc ngày **01/11/2026, giờ Việt Nam**, và checkout_id duy nhất. **K108 là giao dịch thử** cần loại khỏi báo cáo kinh doanh.

### Bảng B: customer profile, một dòng/customer_id

| Customer | Region |
| --- | --- |
| U01 | North |
| U02 | South |
| U03 | North |
| U04 | *NULL* |
| U05 | South |
| U06 | North |
| U07 | South |

Việc thiếu region của U04 không đồng nghĩa checkout K105 là lỗi. Nhóm phân tích có thể giữ checkout và gắn region = UNKNOWN cho **phân khúc địa lý**, nhưng không được thay bằng North/South tùy ý.

### Bảng C: payment attempt, một dòng/attempt_id

| Attempt | Checkout | Attempt status |
| --- | --- | --- |
| P01 | K101 | success |
| P02 | K102 | failed |
| P03 | K102 | success |
| P04 | K103 | failed |
| P05 | K104 | success |
| P06 | K105 | success |
| P07 | K107 | success |

**K102 có hai lần thử**, thất bại rồi thành công. **K106 không có dòng attempt**; nếu không thấy giao dịch, không được suy rằng API trả lỗi: phải phân biệt **chưa có attempt**, **attempt thất bại** và **attempt success**. Bài này định nghĩa KPI là **có ít nhất một attempt success**, không tự đồng nhất payment success với **booking được xác nhận** hay **doanh thu đã ghi nhận**.

### Số liệu nguồn cần nhớ

- Checkout raw: **8 dòng, 8 checkout duy nhất, 7 khách nhận diện được**; tổng giá trị dự kiến **1.600.000 VND**.
- Sau loại test K108: **7 checkout hợp lệ**, 6 khách, tổng giá trị dự kiến **1.200.000 VND**.
- Customer profile: **7 dòng, 7 customer_id duy nhất**, region NULL ở **U04**.
- Payment attempt: **7 dòng, 7 attempt_id duy nhất**, thuộc **6 checkout duy nhất**; có **5 attempt success**, **2 attempt failed**.
- Checkout hợp lệ có attempt success: **K101, K102, K104, K105, K107** → **5/7 = 71,43%**.

Tất cả các con số này sẽ được dùng làm **điểm kiểm tra**. Chúng là kết quả dự kiến của bộ ví dụ, không phải benchmark chung cho dữ liệu thực.

## 4. Bước 0 — Kiểm tra chất lượng dữ liệu đầu vào

Trước phép biến đổi đầu tiên, phải hiểu dữ liệu ban đầu có thật sự đáp ứng giả định hay không. Danh sách tối thiểu:

1. **Số dòng và miền khóa:** số checkout, attempt, khách; NULL và trùng của ID nghiệp vụ.
2. **Kiểu dữ liệu:** amount_vnd phải là số theo đơn vị VND, is_test là boolean, started_at là timestamp đúng múi giờ.
3. **Miền giá trị:** amount_vnd không âm; attempt status thuộc success/failed hoặc các trạng thái đã được hợp đồng nguồn cho phép.
4. **Phạm vi thời gian:** tất cả bản ghi thuộc kỳ cần đo; cohort đã đủ thời gian quan sát cho outcome.
5. **Độ đầy đủ của nguồn:** hệ thống đã xác nhận nạp đủ các partition, hay còn sự kiện đến muộn?
6. **Độ bao phủ khóa liên kết:** attempt_id duy nhất; payment.checkout_id không NULL và có thể đối soát về checkout.

Một cách kiểm tra nhanh bằng pandas:

~~~python
# Giả định đã có DataFrame checkouts, customers, attempts
# như trong khối code tự chứa tại mục 10.
assert checkouts["checkout_id"].notna().all()
assert checkouts["checkout_id"].is_unique
assert customers["customer_id"].is_unique
assert attempts["attempt_id"].is_unique
assert attempts["checkout_id"].notna().all()
assert checkouts["amount_vnd"].ge(0).all()
assert attempts["status"].isin(["success", "failed"]).all()
~~~

**Lưu ý:** is_unique chỉ xác nhận **không có khóa trùng trong dữ liệu hiện tại**; nó không chứng minh ID được định nghĩa đúng, không phát hiện một đối tượng có hai ID khác nhau, và không thay thế đối soát nguồn. Nếu dữ liệu chưa đủ nạp, một bảng tạm thời không trùng vẫn có thể bỏ sót hàng nghìn giao dịch.

## 5. Bước 1 — Lọc dữ liệu và đối soát phần bị loại

Mục tiêu của bộ lọc là loại checkout thử nghiệm, không phải chỉ làm tập nhỏ đi cho dễ xử lý. Hợp đồng lọc:

\[
\text{eligible}=\{\text{checkout}\mid \text{is\_test = false}\}.
\]

Các phép kiểm tra sau lọc:

| Kiểm tra | Kết quả cần có | Vì sao |
| --- | ---: | --- |
| Raw rows | 8 | Tổng nguồn trước lọc |
| Excluded test rows | 1 | Chỉ K108 được loại |
| Eligible rows | 7 | 8 − 1 = 7 |
| Eligible distinct checkout_id | 7 | Không đổi grain |
| Raw amount (VND) | 1.600.000 | Tổng nguồn |
| Excluded amount (VND) | 400.000 | Giá trị K108 |
| Eligible amount (VND) | 1.200.000 | 1.600.000 − 400.000 |

Hai phương trình giúp đối soát:

\[
N_{\text{raw}} = N_{\text{eligible}} + N_{\text{excluded}}
=8=7+1,
\]

\[
V_{\text{raw}} = V_{\text{eligible}} + V_{\text{excluded}}
=1.600.000=1.200.000+400.000.
\]

**Không chỉ ghi “lọc is_test == false”.** Cần lưu số lượng bị loại theo ngày, phân khúc, lý do và một tham chiếu có kiểm soát đến danh sách ID. Nếu tỷ lệ bị loại tăng bất thường sau cập nhật sản phẩm, bộ lọc có thể đang làm mất dữ liệu khách thật.

### Khi giá trị NULL ở cột điều kiện lọc

Trong thực tế, is_test có thể bị NULL. Nếu tự biến NULL thành false, analyst **khẳng định** một bản ghi chưa xác định là khách thật; nếu bỏ hết NULL, có thể loại khách thật. Cách thận trọng là báo riêng **unknown**, kiểm tra nguồn và ghi quyết định nghiệp vụ. Với trường rủi ro cao, dừng công bố cho đến khi xác minh.

Ví dụ minh họa chỉ có boolean true/false, nên kết quả 7 eligible là xác định rõ. Khi triển khai thực tế, không mặc định trường nào cũng sạch như ví dụ.

## 6. Bước 2 — Ghép hồ sơ khách và kiểm tra quan hệ n:1

Mỗi checkout thuộc một customer_id; bảng customer profile có **một dòng/customer_id**. Sau LEFT JOIN checkout với profile, kỳ vọng:

- **Số checkout không đổi:** 7 dòng trước và sau.
- **Khóa checkout vẫn duy nhất:** 7 checkout_id.
- **Không có customer_id không khớp:** mọi U01–U06 trong tập eligible đều có hồ sơ.
- **Region NULL vẫn được ghi nhận:** K105 có U04 với region chưa biết.
- **Tổng giá trị checkout vẫn 1.200.000 VND:** cột tiền không bị nhân dòng.

Trong pandas, thêm **validate="many_to_one"** để công cụ chặn tình huống profile có nhiều dòng cho cùng customer_id:

~~~python
enriched = eligible.merge(
    customers,
    on="customer_id",
    how="left",
    validate="many_to_one",
    indicator="_customer_match",
)

assert len(enriched) == len(eligible)
assert enriched["checkout_id"].is_unique
assert enriched["_customer_match"].eq("both").all()
assert enriched["amount_vnd"].sum() == 1_200_000

# Một vùng chưa biết: giữ dòng rồi báo rõ phân khúc UNKNOWN.
assert enriched["region"].isna().sum() == 1
enriched["region_for_report"] = enriched["region"].fillna("UNKNOWN")
~~~

**Một phép JOIN thành công chưa đủ.** Nếu một profile không khớp, LEFT JOIN vẫn giữ checkout nhưng region có thể NULL. Nếu dùng **INNER JOIN**, checkout không khớp sẽ biến mất hoàn toàn và có thể khiến tỷ lệ chuyển đổi bị thiên lệch. Cần phân biệt **region vốn NULL ở profile** với **không tìm thấy profile** bằng indicator hoặc anti-join.

### Nếu profile là bảng lịch sử thay đổi?

Một bảng lưu cả profile cũ và profile mới có thể chứa hai dòng của U03. JOIN chỉ theo customer_id sẽ làm các checkout của U03 **nhân đôi**, dù mỗi dòng profile đều hợp lệ về mặt lịch sử. Cần dùng quan hệ theo thời điểm hiệu lực (effective_from/effective_to) hoặc chuẩn hóa về **snapshot được chọn đúng thời điểm phân tích**, không tùy tiện drop_duplicates(keep="last") nếu nó có thể đưa thông tin tương lai vào phân tích.

## 7. Bước 3 — Ghép payment attempt: khi LEFT JOIN làm tăng dòng

Bảng checkout ở grain **một dòng/checkout** nhưng attempt ở grain **một dòng/lần thử**. K102 có hai lần thử nên JOIN trực tiếp tạo **hai dòng K102**.

Nếu JOIN 7 checkout eligible với 7 payment attempts theo checkout_id:

| Sau JOIN trực tiếp | Kết quả | Ý nghĩa |
| --- | ---: | --- |
| Số dòng JOIN | **8** | K102 xuất hiện hai lần |
| Số checkout_id phân biệt | **7** | Không có thêm checkout thật |
| Số dòng có attempt_id | **7** | K106 không có attempt, vẫn còn một dòng do LEFT JOIN |
| Giá trị checkout cộng theo dòng JOIN | **1.500.000 VND** | Sai: K102 bị cộng 300.000 VND lần thứ hai |
| Giá trị checkout đúng theo ID | **1.200.000 VND** | Bằng tổng trước JOIN |

Đây không phải một lỗi cú pháp: phép JOIN hoạt động **đúng với quan hệ 1:n**. Lỗi nằm ở việc analyst **tiếp tục tính trên grain sai**.

~~~python
naive_join = enriched.merge(
    attempts[["checkout_id", "attempt_id", "status"]],
    on="checkout_id",
    how="left",
    validate="one_to_many",  # Chấp nhận có nhiều attempt/checkout.
)

assert len(naive_join) == 8
assert naive_join["checkout_id"].nunique() == 7
assert naive_join["amount_vnd"].sum() == 1_500_000  # Chỉ để phát hiện sai!
~~~

**Không dùng 1.500.000 VND cho báo cáo.** Nếu mục tiêu là tổng giá trị checkout, có thể cần tổng hợp attempt **trước khi ghép**, hoặc dùng bảng checkout làm nguồn tính giá trị. Việc dùng drop_duplicates trên bảng JOIN không nên là cách sửa mặc định: nó có thể tùy tiện giữ attempt thất bại thay vì attempt thành công, hoặc xóa các lần thử thực sự cần cho một phân tích khác.

### Chọn chiến lược JOIN theo grain cần phân tích

| Câu hỏi | Grain đích | Cách thực hiện |
| --- | --- | --- |
| Tỷ lệ checkout có thanh toán thành công | checkout | Tổng hợp attempt thành cờ có bất kỳ success **theo checkout_id**, rồi LEFT JOIN |
| Số attempt thất bại | attempt | Phân tích trực tiếp bảng attempt; JOIN với dimension đã bảo đảm không nhân |
| Số lần thử trung bình trên checkout | checkout | COUNT attempt theo checkout, LEFT JOIN, gán 0 khi đã xác nhận không có attempt |
| Giá trị checkout gộp | checkout | SUM từ bảng checkout đủ điều kiện, tránh SUM trên dòng đã bị nhân |
| Tỷ lệ khách có checkout thành công | customer | Tạo cờ thành công trên checkout rồi tổng hợp một dòng/customer |

**Nguyên tắc:** xác định grain đích, sau đó ép các bảng phụ về khóa tương thích **trước khi JOIN** hoặc thực hiện phép tổng hợp có kiểm chứng.

## 8. Bước 4 — Tổng hợp attempt trước, rồi ghép lại đúng grain

Từ bảng attempt, tạo **một dòng cho mỗi checkout_id**:

| Checkout | Số attempt | Có attempt success? |
| --- | ---: | --- |
| K101 | 1 | true |
| K102 | 2 | true |
| K103 | 1 | false |
| K104 | 1 | true |
| K105 | 1 | true |
| K107 | 1 | true |

Tập này có **6 dòng**. K106 không có attempt nên **không xuất hiện** trong bảng tổng hợp. Khi LEFT JOIN vào 7 checkout đủ điều kiện, K106 được giữ lại với attempt_count = 0 và has_success = false **theo hợp đồng nguồn đã đầy đủ**.

~~~python
attempt_summary = (
    attempts.groupby("checkout_id", as_index=False)
    .agg(
        attempt_count=("attempt_id", "size"),
        has_success=("status", lambda s: s.eq("success").any()),
    )
)

assert len(attempt_summary) == 6
assert attempt_summary["checkout_id"].is_unique

final = enriched.merge(
    attempt_summary,
    on="checkout_id",
    how="left",
    validate="one_to_one",
    indicator="_attempt_match",
)

assert len(final) == 7
assert final["checkout_id"].is_unique
assert final["_attempt_match"].eq("left_only").sum() == 1
assert final.loc[
    final["_attempt_match"].eq("left_only"), "checkout_id"
].tolist() == ["K106"]

final["attempt_count"] = final["attempt_count"].fillna(0).astype(int)
final["has_success"] = final["has_success"].fillna(False).astype(bool)

assert final["has_success"].sum() == 5
assert final["amount_vnd"].sum() == 1_200_000
~~~

**Sự khác nhau giữa NULL và 0:** K106 có **0 attempt** vì nguồn đã xác nhận đầy đủ và không có attempt nào liên kết; đó là quy tắc đã được chứng minh trong giả định của bài. Nếu dữ liệu đang PARTIAL hoặc payment webhook chưa về, không được tự biến NULL thành 0 rồi kết luận khách chưa thử thanh toán.

### Kiểm tra khóa mồ côi (orphan keys)

Tại nguồn, một payment attempt có checkout_id không xuất hiện trong bảng checkout có thể phản ánh:

- Chênh lệch thời gian nạp giữa hai nguồn.
- Checkout nằm ngoài khoảng ngày hoặc phạm vi được lọc.
- Lỗi ghi nhận khóa hoặc dữ liệu thiếu.
- Thanh toán không thuộc quy trình checkout đang xét.

Muốn kiểm tra, đối chiếu attempt với **toàn bộ checkout nguồn phù hợp** chứ không chỉ với eligible đã lọc. Một attempt thuộc K108 test không được tự gắn nhãn “orphan nguồn” chỉ vì K108 bị loại khỏi báo cáo kinh doanh.

~~~python
source_orphans = attempts.loc[
    ~attempts["checkout_id"].isin(checkouts["checkout_id"])
]
assert source_orphans.empty  # Giả định đúng với ví dụ học tập.
~~~

## 9. Bước 5 — Kiểm tra phép biến đổi và chỉ số sau cùng

Sau khi có bảng final một dòng/checkout, định nghĩa:

\[
\text{Payment Success Rate}
=\frac{\#\{\text{eligible checkout có ít nhất một success}\}}
{\#\{\text{eligible checkout}\}}\times100\%.
\]

Trong ví dụ: **5/7 = 71,43%**. Đây là tỷ lệ **checkout có attempt thành công**; không gọi là tỷ lệ booking confirmed nếu chưa có chứng cứ tương ứng từ nguồn booking.

Để tính tổng giá trị **checkout có attempt thành công** (không đồng nghĩa tiền thu thực):

\[
\text{Successful Checkout Value}
=\sum_{\text{eligible checkout}}\mathbf{1}(\text{has\_success})
\times\text{amount\_vnd}.
\]

Kết quả: K101 200.000 + K102 300.000 + K104 0 + K105 250.000 + K107 180.000 = **930.000 VND**.

Phân tích theo channel:

| Kênh | Checkout đủ điều kiện | Checkout có attempt success | Tỷ lệ |
| --- | ---: | ---: | ---: |
| App | **4** | **4** | **100%** |
| Web | **3** | **1** | **33,33%** |
| **Tổng** | **7** | **5** | **71,43%** |

Tổng chung phải tính lại từ **5/7**, không lấy trung bình cộng 100% và 33,33%. Nếu đang thử nghiệm một tính năng trên App, sự khác biệt này **chưa chứng minh** tính năng gây chuyển đổi tốt hơn: cơ cấu khách, hành vi và điều kiện thanh toán có thể khác nhau.

### Biến đổi dữ liệu phải có kiểm tra miền giá trị

- **Giá trị số:** ép kiểu không được âm thầm biến chuỗi lỗi thành NaN rồi cộng thiếu; với lỗi không chấp nhận được, dùng chuyển kiểu nghiêm ngặt hoặc cách ly có mã lý do.
- **Trạng thái:** map success/failed đúng định nghĩa; một trạng thái mới như pending không được mặc định thành failed khi chưa rõ nghiệp vụ.
- **Ngày giờ:** chuẩn hóa timezone trước khi lấy ngày nghiệp vụ; không gán sự kiện gần nửa đêm sang sai cohort.
- **Nhóm UNKNOWN:** giữ đối tượng thiếu region trong báo cáo tổng thể; không tự loại nếu KPI không yêu cầu region.
- **Biến dẫn xuất:** nếu dùng quy tắc amount_vnd × has_success, ghi rõ đây là **giá trị checkout có success**, không phải doanh thu thuần.

**Chỉ báo sau bước biến đổi** phải đối soát lại với các bất biến: 7 dòng, 7 checkout_id, tổng amount_vnd = 1.200.000 VND, has_success gồm đúng 5 checkout và không còn giá trị âm/kiểu sai ngoài dự kiến.

## 10. Python pandas tự chứa: một pipeline kèm quality gates

Khối mã sau tái tạo toàn bộ dữ liệu giả định, kiểm tra sau từng bước và báo kết quả. Nó được thiết kế để người học tự chạy với **pandas** và **NumPy**; đây không phải mã đã chạy trên dữ liệu sản xuất.

~~~python
import pandas as pd
import numpy as np

# ---------- Nguồn: 1 dòng/checkout ----------
checkouts = pd.DataFrame(
    [
        ("K101", "U01", "App", 200_000, False, "2026-11-01T09:00:00+07:00"),
        ("K102", "U02", "App", 300_000, False, "2026-11-01T10:00:00+07:00"),
        ("K103", "U03", "Web", 150_000, False, "2026-11-01T11:00:00+07:00"),
        ("K104", "U03", "Web",       0, False, "2026-11-01T12:00:00+07:00"),
        ("K105", "U04", "App", 250_000, False, "2026-11-01T13:00:00+07:00"),
        ("K106", "U05", "Web", 120_000, False, "2026-11-01T14:00:00+07:00"),
        ("K107", "U06", "App", 180_000, False, "2026-11-01T15:00:00+07:00"),
        ("K108", "U07", "Web", 400_000, True,  "2026-11-01T16:00:00+07:00"),
    ],
    columns=[
        "checkout_id", "customer_id", "channel",
        "amount_vnd", "is_test", "started_at"
    ],
)
customers = pd.DataFrame(
    [
        ("U01", "North"), ("U02", "South"), ("U03", "North"),
        ("U04", None), ("U05", "South"), ("U06", "North"),
        ("U07", "South"),
    ],
    columns=["customer_id", "region"],
)
attempts = pd.DataFrame(
    [
        ("P01", "K101", "success"),
        ("P02", "K102", "failed"),
        ("P03", "K102", "success"),
        ("P04", "K103", "failed"),
        ("P05", "K104", "success"),
        ("P06", "K105", "success"),
        ("P07", "K107", "success"),
    ],
    columns=["attempt_id", "checkout_id", "status"],
)

# ---------- Gate 0: hợp đồng nguồn ----------
checkouts["started_at"] = pd.to_datetime(
    checkouts["started_at"], utc=True, errors="raise"
)
checkouts["amount_vnd"] = pd.to_numeric(
    checkouts["amount_vnd"], errors="raise"
)
assert len(checkouts) == 8 and checkouts["checkout_id"].is_unique
assert checkouts["checkout_id"].notna().all()
assert checkouts["customer_id"].notna().all()
assert checkouts["amount_vnd"].ge(0).all()
assert checkouts["amount_vnd"].sum() == 1_600_000
assert customers["customer_id"].is_unique
assert attempts["attempt_id"].is_unique
assert attempts["checkout_id"].notna().all()
assert set(attempts["status"]).issubset({"success", "failed"})
assert len(attempts) == 7
assert attempts["checkout_id"].nunique() == 6
assert not attempts.loc[
    ~attempts["checkout_id"].isin(checkouts["checkout_id"])
].shape[0]

# ---------- Gate 1: lọc test, đối soát cân bằng ----------
eligible = checkouts.loc[~checkouts["is_test"]].copy()
excluded = checkouts.loc[checkouts["is_test"]].copy()
assert len(eligible) == 7 and len(excluded) == 1
assert excluded["checkout_id"].tolist() == ["K108"]
assert eligible["checkout_id"].is_unique
assert eligible["amount_vnd"].sum() == 1_200_000
assert checkouts["amount_vnd"].sum() == (
    eligible["amount_vnd"].sum() + excluded["amount_vnd"].sum()
)

# ---------- Gate 2: ghép customer theo n:1 ----------
enriched = eligible.merge(
    customers, how="left", on="customer_id",
    validate="many_to_one", indicator="_customer_match"
)
assert len(enriched) == 7
assert enriched["checkout_id"].is_unique
assert enriched["_customer_match"].eq("both").all()
assert enriched["amount_vnd"].sum() == 1_200_000
assert enriched["region"].isna().sum() == 1
enriched["region_for_report"] = enriched["region"].fillna("UNKNOWN")

# ---------- Kiểm tra chẩn đoán: JOIN 1:n trực tiếp là sai grain ----------
naive_join = enriched.merge(
    attempts[["checkout_id", "attempt_id", "status"]],
    how="left", on="checkout_id", validate="one_to_many"
)
assert len(naive_join) == 8
assert naive_join["checkout_id"].nunique() == 7
assert naive_join["amount_vnd"].sum() == 1_500_000  # Không công bố!

# ---------- Gate 3: tổng hợp attempt về 1 dòng/checkout ----------
attempt_summary = (
    attempts.groupby("checkout_id", as_index=False)
    .agg(
        attempt_count=("attempt_id", "size"),
        has_success=("status", lambda s: s.eq("success").any()),
    )
)
assert len(attempt_summary) == 6
assert attempt_summary["checkout_id"].is_unique
assert attempt_summary["has_success"].sum() == 5

final = enriched.merge(
    attempt_summary, how="left", on="checkout_id",
    validate="one_to_one", indicator="_attempt_match"
)
assert len(final) == 7 and final["checkout_id"].is_unique
assert final["_attempt_match"].eq("both").sum() == 6
assert final["_attempt_match"].eq("left_only").sum() == 1
assert final.loc[
    final["_attempt_match"].eq("left_only"), "checkout_id"
].tolist() == ["K106"]

final["attempt_count"] = final["attempt_count"].fillna(0).astype(int)
final["has_success"] = final["has_success"].fillna(False).astype(bool)
final["successful_checkout_value_vnd"] = np.where(
    final["has_success"], final["amount_vnd"], 0
)

# ---------- Gate 4: KPI và tính bảo toàn ----------
assert final["amount_vnd"].sum() == 1_200_000
assert final["has_success"].sum() == 5
assert final["successful_checkout_value_vnd"].sum() == 930_000
assert final.loc[
    final["checkout_id"].eq("K104"), "amount_vnd"
].iloc[0] == 0
assert final["attempt_count"].ge(0).all()
assert final.loc[
    final["checkout_id"].eq("K106"), "attempt_count"
].iloc[0] == 0

channel_kpi = final.groupby("channel", dropna=False).agg(
    eligible_checkouts=("checkout_id", "size"),
    successful_checkouts=("has_success", "sum"),
    eligible_amount_vnd=("amount_vnd", "sum"),
)
channel_kpi["success_rate_pct"] = (
    100 * channel_kpi["successful_checkouts"]
    / channel_kpi["eligible_checkouts"]
).round(2)

assert channel_kpi["eligible_checkouts"].sum() == 7
assert channel_kpi["successful_checkouts"].sum() == 5
assert channel_kpi.loc["App", "eligible_checkouts"] == 4
assert channel_kpi.loc["App", "successful_checkouts"] == 4
assert channel_kpi.loc["Web", "eligible_checkouts"] == 3
assert channel_kpi.loc["Web", "successful_checkouts"] == 1

print(channel_kpi)
print("Global checkout payment-success rate:", round(100 * 5 / 7, 2))
print("Missing region after matched customer JOIN:",
      int(final["region"].isna().sum()))

# ---------- Trail: chỉ số kiểm soát sau từng bước chuẩn ----------
def stage_metrics(stage, frame):
    return {
        "stage": stage,
        "rows": len(frame),
        "unique_checkouts": frame["checkout_id"].nunique(),
        "amount_vnd": int(frame["amount_vnd"].sum()),
    }

trail = pd.DataFrame([
    stage_metrics("raw", checkouts),
    stage_metrics("eligible", eligible),
    stage_metrics("enriched", enriched),
    stage_metrics("final", final),
])
print(trail)
~~~

**Kết quả trail dự kiến:** raw = **8 dòng / 8 checkout / 1.600.000 VND**; eligible = **7 / 7 / 1.200.000**; enriched = **7 / 7 / 1.200.000**; final = **7 / 7 / 1.200.000**. Bảng naive_join chỉ được tạo để **chứng minh lỗi**: **8 dòng / 7 checkout / 1.500.000**, không đưa vào báo cáo sản xuất.

Nếu một assert thất bại ở dữ liệu thực, không tự đổi giá trị kỳ vọng thành số vừa quan sát để “cho test xanh”. Phải xem lỗi xuất phát từ thay đổi nghiệp vụ hợp lệ hay vấn đề nguồn và ghi lại quyết định điều chỉnh.

## 11. Chọn kiểm tra theo từng thao tác: một ma trận thực hành

| Bước | Số dòng cần theo dõi | Khóa cần theo dõi | Giá trị cần đối soát | Lỗi thường phát hiện |
| --- | --- | --- | --- | --- |
| **Đọc nguồn** | Tổng dòng và dòng trùng | ID NULL, ID trùng | Miền giá trị, loại dữ liệu, checksum | Dữ liệu thiếu hoặc schema đổi |
| **Lọc** | Dòng giữ, dòng loại theo lý do | Unique key sau lọc | Tổng thuộc tính cộng dồn của hai nhóm | Lọc mất khách thật, bỏ cả cohort |
| **JOIN dimension** | LEFT JOIN không đổi số dòng nếu n:1 | Khóa bên phải duy nhất | Tổng giá trị bên trái giữ nguyên | Nhân dòng do dimension lịch sử |
| **JOIN fact 1:n** | Dòng có thể tăng theo số con | Số khóa mẹ còn lại | Không SUM tiền cha trên dòng bị nhân | Phồng tiền, đếm trùng đối tượng |
| **Aggregate** | Dòng theo số nhóm khóa duy nhất | Group key duy nhất | Tổng chỉ số cộng dồn và định nghĩa ratio | Tổng không khớp, missing group |
| **Map trạng thái** | Dòng thường giữ nguyên | Đối tượng không bị biến mất | Số trạng thái hợp lệ/unknown, miền giá trị | Map trạng thái mới thành false |
| **Impute/chuẩn hóa** | Dòng thường giữ nguyên | Key được bảo toàn | Số missing trước/sau, min/max, đơn vị | Điền sai NULL hoặc biến 0 thành NA |
| **Tạo KPI** | Số đối tượng đủ điều kiện | Một đối tượng tính đúng một lần | Tử, mẫu, tỷ lệ, phân khúc và tổng | Chia trên event thay vì checkout |

**Khi thao tác không yêu cầu thay đổi số dòng**, một điều kiện assert giữ nguyên số dòng là kiểm tra mạnh. Nhưng với phép lọc và JOIN 1:n, phải kiểm tra **số dòng kỳ vọng theo quy tắc**, không ép số hàng sau bằng trước trong mọi tình huống.

### Không đánh đồng count và nunique

Trong ví dụ, bảng payment có **7 attempt rows** nhưng **6 checkout_id phân biệt**. Trên bảng checkout eligible, **7 dòng cũng là 7 checkout duy nhất**, bởi đã xác minh một dòng/checkout. Hai phép đếm chỉ trùng nhau **do grain hiện tại**, không phải luôn thay thế được nhau.

Nếu cột được đếm có NULL, pandas **count()** bỏ giá trị thiếu còn **size()** đếm mọi dòng. Khi đo tỷ lệ bản ghi thiếu, dùng size làm mẫu số của toàn bộ bản ghi đủ điều kiện, không dùng count của chính cột bị thiếu làm mẫu số.

## 12. Kiểm tra sau ghép: anti-join, tỷ lệ khớp và khóa sai

Sau một phép JOIN, có ba tình trạng cần phân biệt:

1. **Matched:** khóa có mặt ở cả hai bên và quan hệ phù hợp.
2. **Left-only:** đối tượng ở bảng chính chưa có dữ liệu tương ứng ở bảng phụ.
3. **Right-only:** bảng phụ có đối tượng không tìm được ở bảng chính trong **phạm vi đối soát**.

Trong pandas, **indicator=True** hoặc indicator có tên giúp giữ dấu vết. Đối với checkout eligible nối customer, tất cả 7 dòng matched. Với payment summary, có **6 matched và 1 left-only (K106)**. Đây là thông tin chất lượng/liên kết cần được phân tích, không phải lý do tự động chuyển LEFT JOIN thành INNER JOIN.

Ví dụ tính tỷ lệ khớp:

\[
\text{Payment Match Coverage}
=\frac{6\ \text{checkout có attempt}}{7\ \text{checkout eligible}}
=85{,}71\%.
\]

**Coverage không phải success rate.** Trong 6 checkout có attempt, có 5 checkout success; nếu tính tỷ lệ trên tập có attempt, **5/6 = 83,33%** là một KPI **khác** với **5/7 = 71,43%** trên mọi checkout đủ điều kiện. Cần giữ đúng mẫu số theo câu hỏi kinh doanh.

### Vì sao phải xác nhận đúng phạm vi khi phát hiện orphan?

Nếu báo cáo chỉ lấy checkout ngày 01/11 nhưng attempt của booking ngày 31/10 đến muộn vào 01/11, việc đối soát attempt theo **ngày nhận dữ liệu** với checkout theo **ngày bắt đầu** có thể tạo nhiều “orphan” giả. Hãy đối chiếu theo **khóa nghiệp vụ và thời gian sự kiện phù hợp**, dùng tập nguồn đủ rộng và chính sách nạp muộn đã thống nhất.

Trong SQL, có thể dùng **LEFT JOIN ... WHERE bên phải.key IS NULL** hoặc **NOT EXISTS** để tìm khóa không khớp. Trong pandas, dùng merge với indicator, hoặc **isin** với lưu ý rằng NaN/NULL và kiểu ID cần được chuẩn hóa trước. Nếu ID hai bảng có một bên chuỗi "00123", một bên số 123, ép kiểu thiếu kiểm soát có thể làm mất ý nghĩa định danh.

## 13. Sau biến đổi: kiểm tra kiểu, NULL, miền và logic nghiệp vụ

Một pipeline có thể giữ nguyên số dòng nhưng vẫn làm sai dữ liệu. Do đó mỗi phép biến đổi phải kiểm tra **tính đúng của giá trị**, không chỉ count:

### 13.1. Kiểu dữ liệu và đơn vị

Biến amount_vnd = 200000 có nghĩa **200.000 đồng**, khác 200000 nghìn đồng. Nếu dữ liệu nguồn thay đổi đơn vị từ VND sang nghìn VND mà phép SUM vẫn thực thi, biểu đồ có thể giảm 1.000 lần dù không có lỗi kỹ thuật. Ghi metadata về **tiền tệ, thang đo và quy tắc làm tròn**; kiểm tra min/max và thống kê phân phối trước/sau.

Nếu chuyển chuỗi thành số:

~~~python
# Chỉ mang tính minh họa; không chạy trên bảng nguồn của ví dụ.
converted = pd.to_numeric(
    pd.Series(["100000", "250000"]), errors="raise"
)
assert converted.tolist() == [100000, 250000]
~~~

errors="raise" buộc analyst xử lý giá trị không hợp lệ thay vì âm thầm tạo NaN. Trong sản xuất có thể chọn **errors="coerce"** khi chính sách là cách ly giá trị lỗi, nhưng phải **đếm số giá trị mới thành NA** và ghi lý do, không bỏ qua.

### 13.2. Chuỗi rỗng, NULL và số 0

**NULL** thường là chưa biết; **0** có thể là giá trị thực; chuỗi rỗng **""** không mặc nhiên được coi là NULL bởi mọi phép xử lý. Cột region có thể dùng UNKNOWN cho nhóm địa lý, nhưng không nên tự điền tên vùng phổ biến nhất nếu sự thiếu liên quan nhóm khách đặc biệt.

Trong ví dụ K104 có amount_vnd = 0 hợp lệ nhờ ưu đãi. Nếu loại mọi dòng có tiền bằng 0, mẫu số giảm 7 xuống 6 và checkout success giảm 5 xuống 4; tỷ lệ sẽ thành **4/6 = 66,67%**, một thay đổi **không hợp lệ theo hợp đồng dữ liệu của bài**.

### 13.3. Giá trị mới và quy tắc ánh xạ

Giả sử payment API bổ sung status **authorized** hoặc **pending**. Một lệnh map kiểu “mọi trạng thái khác success đều là failed” có thể sai nghiêm trọng. Nên:

- Giữ giá trị gốc.
- Kiểm tra tỷ lệ status ngoài danh sách đã phê duyệt.
- Có nhóm **UNKNOWN/UNRESOLVED** nếu quy tắc nghiệp vụ chưa rõ.
- Chỉ tính KPI đã chốt khi nguồn đã đủ dữ liệu và các trạng thái được phân loại đúng.

### 13.4. Thời gian và cửa sổ quan sát

Một checkout chưa đủ 24 giờ quan sát không được coi là **không chuyển đổi trong 24 giờ** chỉ vì chưa thấy success. Điều kiện cohort maturity phải được kiểm tra **trước khi** tính KPI. Tương tự, khi so sánh trước/sau phát hành, thời điểm sự kiện phải được quy về **cùng múi giờ nghiệp vụ**.

## 14. Quality gates: khi nào dừng, khi nào cảnh báo?

Tất cả vấn đề đều đáng ghi nhận, nhưng không phải vấn đề nào cũng có cùng mức độ nghiêm trọng.

| Gate | Điều kiện ví dụ | Mức xử lý đề xuất |
| --- | --- | --- |
| Khóa chính checkout_id trống/trùng | Bảng dự kiến một dòng/checkout nhưng vi phạm | **Dừng** vì mẫu số không còn đáng tin |
| customer profile không duy nhất theo khóa | JOIN n:1 sẽ nhân bản | **Dừng** hoặc chuẩn hóa dimension có phê duyệt |
| Tổng tiền checkout đổi sau JOIN n:1 | Không có quy tắc sửa tiền | **Dừng** và điều tra |
| Dòng bị loại bởi filter khác dự kiến | Excluded tăng không giải thích được | **Dừng/chặn công bố** khi ảnh hưởng KPI trọng yếu |
| Attempt không khớp checkout | Có thể do thiếu nguồn, dữ liệu đến muộn hoặc phạm vi | **Điều tra**, chặn metric phụ thuộc nếu vượt tiêu chí đã duyệt |
| Region thiếu | Có thể giữ nhóm UNKNOWN | **Cảnh báo, báo coverage** nếu KPI tổng không phụ thuộc region |
| Trạng thái payment mới | Chưa có định nghĩa success/failure | **Cách ly hoặc chặn KPI**, không mặc định |
| Sai ngưỡng chất lượng ít quan trọng | Không ảnh hưởng trực tiếp đến KPI trọng yếu | Ghi log, giao chủ sở hữu và theo dõi |

Ngưỡng cảnh báo nên dựa trên **hợp đồng nguồn, mức độ rủi ro và biến động lịch sử**, không dùng duy nhất một tỷ lệ phần trăm cho mọi trường. Với dữ liệu cá nhân, log cần giới hạn truy cập và chỉ lưu ID tham chiếu, số lượng tổng hợp hoặc mẫu đã bảo vệ.

### Cách sử dụng assert

**assert** tiện cho bài học và kiểm tra nội bộ. Trong pipeline sản xuất, có thể dùng kiểm tra rõ ràng rồi **raise exception hoặc phát tín hiệu thất bại** để không phụ thuộc cấu hình Python có vô hiệu hóa assert. Chỉ số chất lượng cần được lưu độc lập với việc một notebook có chạy tới dòng cuối hay không.

Ví dụ:

~~~python
def require_unique_key(frame, key, stage):
    if frame[key].isna().any() or frame[key].duplicated().any():
        raise ValueError(
            f"{stage}: khóa {key} bị thiếu hoặc trùng"
        )

require_unique_key(final, "checkout_id", "after_payment_join")
~~~

Khi gate không đạt, đừng tự đổi kỳ vọng để quy trình tiếp tục: kiểm tra upstream, điều kiện nghiệp vụ và tác động trước khi quyết định cập nhật quy tắc.

## 15. Ghi nhật ký để kết quả có thể kiểm tra lại

Một báo cáo chất lượng hữu ích thường gồm **dòng theo từng bước xử lý**:

| Stage | Input/output | Rows | Unique checkout | Amount VND | Ghi chú |
| --- | --- | ---: | ---: | ---: | --- |
| raw_checkout | nguồn | 8 | 8 | 1.600.000 | K108 test |
| eligible | lọc test | 7 | 7 | 1.200.000 | Loại K108, 400.000 VND |
| with_customer | LEFT JOIN n:1 | 7 | 7 | 1.200.000 | Khớp 7/7; 1 region NULL |
| naive_attempt_join | Chỉ **chẩn đoán lỗi** | **8** | 7 | **1.500.000** | K102 bị lặp |
| final | JOIN attempt đã tổng hợp | 7 | 7 | 1.200.000 | 6 có attempt, 1 chưa có; success 5 |

Không nên chỉ ghi “pipeline chạy thành công”. Nhật ký nên có:

- **run_id**, thời điểm chạy, source snapshot, dữ liệu đã chốt tới mốc nào.
- **Phiên bản code và quy tắc xử lý**, grain/khóa dự kiến, tham số filter, timezone.
- **Số dòng trước/sau**, số ID duy nhất, số unmatched, số bị loại/cách ly và lý do.
- **Tổng kiểm soát** các cột cộng dồn, phân phối những trạng thái quan trọng, số NULL mới phát sinh.
- **Các kiểm tra đã PASS/FAIL**, cảnh báo, chủ sở hữu và quyết định xử lý ngoại lệ.
- **Phiên bản KPI/dashboard** sinh từ đầu ra, để có thể tính lại hoặc hiệu chỉnh khi phát hiện lỗi.

Khi dữ liệu thay đổi sau backfill, cần biết **bản nào đã công bố** và bản nào mới tính lại. Việc chạy lại cùng SQL trên bảng liên tục thay đổi không tự bảo đảm tái tạo được kết quả lịch sử; hãy dùng snapshot hoặc cơ chế phiên bản có kiểm soát.

### Idempotence và tái chạy

Một phép biến đổi nên được thiết kế để **chạy lại cùng input và cùng rule version thì cho cùng output**. Nếu pipeline append thêm dòng sau mỗi lần chạy mà không có khóa chống trùng, số checkout có thể tăng giả sau mỗi retry. Kiểm tra idempotence bằng snapshot/checksum khi phù hợp, khóa nguồn và quy tắc upsert/dedup rõ ràng.

Hash hoặc checksum giúp phát hiện khác biệt giữa hai đầu ra; nó **không chứng minh dữ liệu đúng nghiệp vụ**. Đầu ra sai nhưng nhất quán vẫn có thể có checksum ổn định.

## 16. Liên hệ đến kiểm định, phân khúc và dự báo

**Lỗi JOIN không chỉ làm tăng số dòng.** Nó có thể làm sai kết luận thống kê theo nhiều cách:

1. **Phân khúc:** khách có nhiều payment attempt bị gán trọng số cao hơn trong bảng sau JOIN. So sánh App/Web bị nhiễu nếu số lần thử khác nhau giữa các kênh.
2. **Kiểm định giả thuyết/A-B:** mỗi checkout hoặc người dùng thường là đơn vị phân tích cần xét sự phụ thuộc. Nếu đếm nhiều event của cùng người như nhiều quan sát độc lập, sai số chuẩn có thể bị đánh giá quá thấp.
3. **Dự báo:** việc đưa status hoặc attempt xảy ra **sau thời điểm cần dự báo** làm rò rỉ kết quả. Một feature như “đã từng payment success sau checkout” không dùng được nếu dự báo ngay lúc checkout bắt đầu.
4. **Ước lượng tỷ lệ:** loại checkout thiếu region có thể gây lệch chọn mẫu nếu nhóm thiếu có tỷ lệ thành công khác. Trong ví dụ, K105 thiếu region **nhưng payment thành công**, nên loại dòng này thay đổi cả mẫu số và tử số.
5. **Tổng giá trị:** tiền checkout bị nhân dòng sau JOIN 1:n, khiến kết luận doanh thu hay tiềm năng giỏ hàng cao giả.
6. **Xu hướng:** độ trễ nạp dữ liệu vào các ngày gần hiện tại có thể tạo sụt giảm giả nếu coi chưa nhận dữ liệu là zero.

Vì vậy, khi một KPI thay đổi mạnh sau khi “làm sạch”, cần phân rã sự thay đổi do **lọc phạm vi**, **sửa dữ liệu**, **đổi grain**, **quy tắc kết quả** hay biến động hành vi thật. Đừng quy toàn bộ chênh lệch cho hoạt động kinh doanh chỉ vì biểu đồ cuối thay đổi.

## 17. Bài tập thực hành độc lập

### Đề bài

Một nhóm phân tích nhận dữ liệu **giả định, không cộng với bộ K101–K108**:

**Checkout**

| Checkout | Channel | Amount VND | is_test |
| --- | --- | ---: | --- |
| X1 | App | 100.000 | false |
| X2 | App | 200.000 | false |
| X3 | Web | 300.000 | false |
| X4 | Web | 0 | false |
| X5 | Web | 500.000 | true |

**Payment attempt**

| Attempt | Checkout | Status |
| --- | --- | --- |
| A1 | X1 | success |
| A2 | X2 | failed |
| A3 | X2 | success |
| A4 | X3 | failed |
| A5 | X4 | success |

Giả định toàn bộ nguồn đã đủ dữ liệu; X4 có giá trị 0 hợp lệ vì ưu đãi. X2 có hai attempt nhưng chỉ một checkout.

**Yêu cầu:**

1. Sau lọc is_test = false, còn bao nhiêu checkout? Tổng amount_vnd đúng là bao nhiêu? Hãy nêu **phương trình đối soát** với raw.
2. Nếu LEFT JOIN trực tiếp attempt lên checkout đủ điều kiện, có bao nhiêu dòng? Tổng amount_vnd bị đếm thành bao nhiêu? Tại sao?
3. Sau khi tổng hợp payment attempt theo checkout_id, tính tỷ lệ checkout có success trên toàn bộ và riêng App/Web.
4. Nếu profile khách hàng có **hai dòng cho cùng customer_id** và một khách có hai checkout, phép JOIN n:1 nào cần được kiểm tra và xử lý thế nào?
5. Nêu ít nhất bốn quality gate cần kiểm tra trước khi công bố, gồm **một kiểm tra không chỉ dựa vào số dòng**.

### Tự đối chiếu

- **Raw:** 5 checkout, tổng amount_vnd = **1.100.000 VND**. **Excluded:** X5 = 500.000 VND. **Eligible:** **4 checkout**, tổng **600.000 VND**. Đối soát: \(5=4+1\) và \(1.100.000=600.000+500.000\).
- **JOIN trực tiếp:** X2 có hai attempt, nên có **5 dòng** cho 4 checkout, tổng amount_vnd bị nhân thành **800.000 VND** (thêm 200.000 của X2). Không dùng bảng JOIN này để SUM giá trị checkout.
- **Sau tổng hợp attempt:** các checkout success là X1, X2, X4 → **3/4 = 75%**. App = **2/2 = 100%**; Web = **1/2 = 50%**. Không coi hai attempt của X2 là hai checkout.
- **Dimension trùng:** validate="many_to_one" phải báo lỗi nếu customer profile có nhiều dòng cho cùng ID. Cần xác định profile trùng do lỗi hay có nhiều phiên bản lịch sử; nếu là lịch sử, chọn đúng phiên bản hiệu lực ở thời điểm checkout thay vì loại tùy ý.
- **Gate gợi ý:** checkout_id duy nhất/không NULL, số dòng filtered và số dòng loại khớp, tổng tiền trước/sau cân bằng, after JOIN n:1 không tăng dòng, sau JOIN payment summary không mất checkout, số unmatched có lý do, trạng thái payment hợp lệ, 0 hợp lệ được giữ và KPI tử số không vượt mẫu số.

## 18. Checklist trước khi đưa bảng đã biến đổi vào phân tích

- [ ] Đã xác định **câu hỏi kinh doanh, grain, khóa nghiệp vụ và mẫu số KPI**.
- [ ] Đã kiểm tra nguồn đủ dữ liệu theo thời điểm chốt, timezone và cửa sổ quan sát.
- [ ] Khóa chính không NULL/trùng ngoài ngoại lệ đã được giải thích.
- [ ] Trước/sau **lọc** có số bản ghi giữ/loại, lý do loại và đối soát số lượng.
- [ ] Với cột cộng dồn, tổng **raw = retained + excluded** khi quy tắc cho phép.
- [ ] Trước mỗi **JOIN**, đã biết quan hệ 1:1, n:1 hay 1:n và dùng kiểm tra cardinality phù hợp.
- [ ] Sau JOIN có số hàng, khóa duy nhất, tỷ lệ matched/left-only/right-only, tổng tiền và giá trị thiếu.
- [ ] Không dùng SUM(amount của bảng cha) trên kết quả JOIN 1:n đã nhân dòng.
- [ ] Đã tổng hợp bảng con theo đúng grain trước khi ghép nếu mục tiêu là tính chỉ số của bảng cha.
- [ ] Không dùng INNER JOIN hoặc dropna âm thầm làm mất nhóm khách quan trọng.
- [ ] Trường số, ngày, trạng thái và ID được chuẩn hóa với đơn vị, miền giá trị và quy tắc thời điểm rõ ràng.
- [ ] Số 0 hợp lệ, NULL, UNKNOWN và chưa đủ quan sát không bị nhập làm một.
- [ ] Sau **biến đổi**, có kiểm tra min/max, tỷ lệ NA, tập giá trị, tính nhất quán trạng thái và các tổng kiểm soát.
- [ ] Tử số và mẫu số **cùng grain**, tổng phân khúc đối soát được với tổng toàn bộ theo đúng quy tắc.
- [ ] Gate thất bại ảnh hưởng KPI trọng yếu sẽ chặn công bố hoặc đưa vào vùng cách ly có chủ sở hữu.
- [ ] Có **nhật ký từng bước**, source snapshot, phiên bản code/quy tắc, run_id và khả năng tái lập.
- [ ] Đã đánh giá tác động đến phân khúc, kiểm định giả thuyết, thử nghiệm và dự báo trước khi khuyến nghị.

**Ghi nhớ:** Làm sạch và biến đổi dữ liệu không phải “chạy hết các lệnh rồi xem bảng cuối”. Sau mỗi bước **lọc, ghép và biến đổi**, hãy đặt câu hỏi: **đơn vị quan sát có còn đúng không, dòng nào bị thêm/bớt, khóa nào mất/nhân, giá trị nào đổi và KPI nào bị ảnh hưởng?** Khi mỗi thay đổi đều có đối soát, bằng chứng và giới hạn diễn giải, pipeline mới đủ đáng tin để tạo ra phân tích và khuyến nghị kinh doanh có căn cứ.
