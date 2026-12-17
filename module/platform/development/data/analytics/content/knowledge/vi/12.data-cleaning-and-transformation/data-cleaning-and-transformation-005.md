# Xử lý ngoại lệ bằng kiểm tra nghiệp vụ và phân tích độ nhạy

Trong **DATA_ANALYTICS**, việc dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo chỉ đáng tin khi dữ liệu đầu vào phản ánh đúng hiện tượng cần đo. Một giá trị khác thường có thể là **lỗi ghi nhận**, nhưng cũng có thể là **giao dịch lớn hoàn toàn hợp lệ** hoặc tín hiệu thay đổi quan trọng của hoạt động kinh doanh. Tự động xóa các giá trị “cao bất thường” sẽ khiến phân tích trông ổn định hơn nhưng đôi khi sai lệch xa thực tế.

Bài thuộc chương **Làm sạch và biến đổi** này hướng dẫn một quy trình có bằng chứng: **phát hiện ngoại lệ → kiểm tra quy tắc và nguồn nghiệp vụ → quyết định xử lý → tính lại KPI theo các kịch bản → giải thích độ nhạy và lưu vết**. Điểm trọng tâm không phải chọn một phép lọc để “làm sạch” nhanh, mà là bảo vệ ý nghĩa của số liệu trước khi đưa ra khuyến nghị.

**Toàn bộ bộ dữ liệu, giao dịch, số tiền, hợp đồng và kết quả rà soát nguồn dưới đây đều là tình huống giả định phục vụ học tập**, không phải dữ liệu của một doanh nghiệp thật. Các ngưỡng cảnh báo cũng là ví dụ, không phải chính sách mặc định.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **giá trị cực trị về thống kê** (*statistical outlier*), **giá trị hiếm nhưng hợp lệ**, **lỗi dữ liệu** và **quan sát có ảnh hưởng lớn** (*influential observation*).
2. Thiết kế kiểm tra nghiệp vụ ở cấp bản ghi, liên quan đến đơn vị, khóa, miền giá trị, thời gian và nguồn đối soát.
3. Dùng biểu đồ, phân vị, IQR và so sánh theo phân khúc để **khoanh vùng cần điều tra**, thay vì mặc định xóa.
4. Chọn phương án giữ nguyên, sửa theo chứng cứ, cách ly, loại khỏi một phép phân tích hoặc giới hạn ảnh hưởng theo **mục đích sử dụng cụ thể**.
5. Tính và diễn giải **phân tích độ nhạy** cho tổng giá trị, trung bình, trung vị và từng phân khúc.
6. Thực hành với pandas theo quy tắc không ghi đè dữ liệu thô, có bảng quyết định và các phép đối soát trước/sau.
7. Báo cáo rõ đâu là kết quả quan sát, đâu là kịch bản giả định, đâu là số đã được xác minh và điều kiện cần trước khi công bố.

## 2. Ngoại lệ không đồng nghĩa với lỗi

Một điểm có giá trị cao hơn phần lớn tập dữ liệu cần được **xem xét**, không tự động bị **loại bỏ**.

| Loại tình huống | Đặc trưng | Ví dụ kinh doanh | Phản ứng phù hợp |
| --- | --- | --- | --- |
| **Ngoại lệ thống kê** | Xa phần lớn phân phối theo một quy tắc phát hiện | Lượt đặt 15 triệu VND trong nhóm đa số 1 triệu | Gắn cờ để tìm hiểu; chưa kết luận đúng/sai |
| **Ngoại lệ hợp lệ** | Hiếm nhưng có giao dịch/nguồn chứng minh | Đặt thuê 10 đêm × 1,5 triệu VND | Giữ trong KPI có phạm vi phù hợp; phân tích độ nhạy nếu rất ảnh hưởng |
| **Lỗi đo lường/nhập liệu** | Trái quy tắc hoặc bằng chứng nguồn | Đơn giá gõ 50 triệu thay vì 500 nghìn VND | Sửa **khi có chứng cứ**, có bản gốc và audit log |
| **Trùng bản ghi** | Một thực thể xuất hiện nhiều lần ngoài grain | Một booking bị nhập hai lần sau retry | Kiểm tra khóa và lịch sử; chuẩn hóa theo quy tắc nguồn |
| **Thiếu dữ liệu/ngữ cảnh** | Chưa đủ cơ sở xác minh giá trị | Không có xác nhận từ đối soát thanh toán | Đánh dấu chưa xác minh, cách ly hay báo phạm vi hạn chế |
| **Thay đổi thực sự của quy trình** | Phân phối thay đổi vì chiến dịch, giá, mùa vụ | Xuất hiện gói nghỉ dài ngày mới | Giữ và mô tả thay đổi; cập nhật quy tắc khi được duyệt |
| **Quan sát có ảnh hưởng lớn** | Một điểm làm kết quả/ước lượng thay đổi đáng kể | Một đơn lớn đẩy trung bình hoặc hệ số hồi quy | Đo độ nhạy, kiểm tra giả định, báo kết quả có/không có điểm đó |

**Hai câu hỏi khác nhau:** “Giá trị này có hiếm không?” và “Giá trị này có sai không?”. Các kỹ thuật thống kê chủ yếu hỗ trợ câu hỏi thứ nhất; câu hỏi thứ hai thường cần **kiểm tra nghiệp vụ, provenance và bằng chứng nguồn**.

Một điểm **không bị quy tắc IQR đánh dấu** vẫn có thể sai (ví dụ sai lệch nhỏ, lặp đều đặn). Ngược lại, điểm bị đánh dấu có thể là đơn hàng hợp lệ quan trọng nhất trong kỳ. Không đánh đồng “không được thuật toán gắn cờ” với “đã được xác minh”.

### Định nghĩa ngoại lệ phụ thuộc mục đích

Giá trị 15 triệu VND có thể bình thường đối với lượt thuê dài ngày, nhưng bất thường đối với giá **mỗi đêm** ở cùng loại tài sản. Trước khi xây rule phải làm rõ:

- **Grain:** một dòng là lượt đặt, một dòng hàng hay một giao dịch thanh toán?
- **Đại lượng:** tổng giá trị đặt thuê, giá mỗi đêm, giá sau khuyến mại, tiền thực thu hay doanh thu kế toán?
- **Đơn vị:** VND, nghìn VND, USD, số đêm hay số lượng?
- **Mốc thời gian:** giá đặt ban đầu, giá cuối sau thay đổi, số tiền tại thời điểm chốt nào?
- **Phân khúc:** tài sản cao cấp/phổ thông, kênh web/app, nhóm khách, khu vực và mùa vụ?
- **Quy tắc nghiệp vụ:** giá có thể bằng 0 do ưu đãi, âm do hoàn tiền, hoặc vượt ngưỡng vì số đêm dài?

Chỉ nên dùng một ngưỡng chung cho mọi phân khúc khi đã có bằng chứng rằng các phân khúc thật sự so sánh được.

## 3. Bộ dữ liệu mẫu: hai giá trị lớn có hai bản chất khác nhau

Giả sử có **12 lượt đặt đã được xác nhận** trong ba ngày 01–03/11/2026, từ hai kênh `organic` và `paid`. Mỗi dòng có một `booking_id` duy nhất. Giá trị đặt thuê trong ví dụ được định nghĩa:

\[
\text{booking\_value\_vnd}
=\text{nights}\times\text{nightly\_vnd}.
\]

Giả định số đêm là số nguyên dương, đơn giá mỗi đêm không âm, cùng đơn vị VND và không có giảm giá/thuế/phí. Tập dữ liệu **chỉ bao gồm lượt đã xác nhận**, nên không thể dùng số dòng này làm mẫu số tính tỷ lệ chuyển đổi hoặc tỷ lệ xác nhận.

| booking_id | Ngày | Kênh | Số đêm | Đơn giá/đêm (VND) | Giá trị ghi nhận (VND) |
| --- | --- | --- | ---: | ---: | ---: |
| B001 | 01/11 | organic | 2 | 500.000 | 1.000.000 |
| B002 | 01/11 | organic | 1 | 700.000 | 700.000 |
| B003 | 01/11 | organic | 3 | 400.000 | 1.200.000 |
| B004 | 01/11 | organic | 2 | 600.000 | 1.200.000 |
| B005 | 02/11 | organic | 1 | 900.000 | 900.000 |
| B006 | 02/11 | paid | 2 | 550.000 | 1.100.000 |
| B007 | 02/11 | paid | 1 | 800.000 | 800.000 |
| B008 | 02/11 | paid | 4 | 450.000 | 1.800.000 |
| **B009** | 03/11 | paid | **10** | **1.500.000** | **15.000.000** |
| B010 | 03/11 | paid | 1 | 650.000 | 650.000 |
| B011 | 03/11 | paid | 2 | 500.000 | 1.000.000 |
| **B012** | 03/11 | paid | **2** | **50.000.000** | **100.000.000** |

**B009** và **B012** đều có tổng giá trị vượt đáng kể phần còn lại. Nhưng theo hồ sơ kiểm tra giả định của bài:

- **B009 — hợp lệ:** có hợp đồng đã xác minh cho kỳ lưu trú 10 đêm, giá 1.500.000 VND/đêm, giá trị thực **15.000.000 VND**. Đây là đơn lớn **cần giữ**, không phải lỗi.
- **B012 — lỗi đơn giá đã xác minh:** trường `nightly_vnd` trong bảng phân tích bị ghi **50.000.000 VND/đêm** do sai đơn vị/nhập liệu. Đối chiếu hồ sơ đặt thuê gốc và chứng từ giả định xác nhận đúng là **500.000 VND/đêm**. Giá trị đúng phải là **1.000.000 VND**, không phải 100.000.000 VND.
- Mười lượt còn lại được **giả định hợp lệ** để tập trung vào bài toán ngoại lệ.

Không nên coi kết luận của B012 là hiển nhiên chỉ vì số cao: **chỉ được sửa sau bước đối soát được mô tả trong tình huống**. Nếu chưa có bằng chứng, B012 phải mang trạng thái `UNVERIFIED`; không được tự thay 500.000 chỉ vì con số này trông hợp lý.

### Số tổng ban đầu để đối chiếu

| Nhóm | Số booking | Tổng giá trị theo dữ liệu thô |
| --- | ---: | ---: |
| Organic | 5 | **5.000.000 VND** |
| Paid | 7 | **120.350.000 VND** |
| **Tất cả** | **12** | **125.350.000 VND** |

Sau khi sửa **duy nhất** giá mỗi đêm của B012 theo chứng từ giả định, tổng paid giảm còn **21.350.000 VND**, tổng toàn bộ giảm còn **26.350.000 VND**; 12 booking vẫn được giữ nguyên. Chênh lệch giữa hai tổng toàn bộ là **99.000.000 VND**, bằng chênh lệch giá trị B012 trước và sau sửa.

## 4. Nhận diện: dùng tín hiệu thống kê để mở điều tra

Quy trình nên có hai tầng bổ trợ:

1. **Kiểm tra nghiệp vụ (hard/soft rules):** khóa hợp lệ, số đêm dương, đơn vị tiền, thời gian, công thức giá trị, giá theo loại tài sản, điều kiện thanh toán và đối soát nguồn.
2. **Tín hiệu phân phối (anomaly screening):** phân vị, IQR, log-scale, phân phối theo nhóm, biến động theo thời gian, mức độ ảnh hưởng lên KPI hoặc mô hình.

### 4.1. Các ngưỡng thống kê phổ biến

Với tứ phân vị \(Q_1\) và \(Q_3\):

\[
IQR=Q_3-Q_1.
\]

Một quy tắc sàng lọc thường dùng là đánh dấu giá trị ngoài:

\[
[Q_1-1{,}5\times IQR,\ Q_3+1{,}5\times IQR].
\]

Đây là **quy tắc khám phá**, không phải xác suất điểm đó sai. Nó có thể đánh dấu các lượt thuê dài ngày vốn hợp lệ; với cỡ mẫu nhỏ, nhiều giá trị bằng nhau hoặc phân phối lệch phải, ngưỡng IQR có thể thiếu ổn định. Các phương án như robust z-score dựa trên median/MAD, log transformation, phân vị theo phân khúc hoặc mô hình chuỗi thời gian cũng cần đánh giá bối cảnh; MAD bằng 0 cần xử lý riêng.

**Lưu ý:** tính IQR trên **tổng giá trị booking** thường trộn hai cơ chế khác nhau: số đêm và giá mỗi đêm. Nếu muốn kiểm tra lỗi đơn giá, phải xem **đơn giá theo loại tài sản, thời điểm và tiền tệ**, không chỉ tổng giao dịch.

### 4.2. Ngưỡng nghiệp vụ và mức ưu tiên

Một bảng rule thực tế có thể thiết kế như sau:

| Rule minh họa | Loại | Khi không đạt |
| --- | --- | --- |
| `booking_id` không null, không trùng ở snapshot một booking/dòng | Hard | Chặn tính KPI mức booking, truy nguyên nguồn |
| `nights` là số nguyên dương | Hard nếu định nghĩa nguồn yêu cầu | Cách ly hàng lỗi trước khi tính tiền |
| `nightly_vnd` cùng đơn vị VND, giá trị hợp lệ | Hard về đơn vị/kiểu; soft về mức giá | Đối chiếu bảng giá/hợp đồng; không sửa theo suy đoán |
| Giá trị = số đêm × đơn giá sau quy tắc giá được duyệt | Consistency | Điều tra sai công thức hoặc thiếu điều chỉnh |
| Tổng booking vượt **10.000.000 VND** | **Soft flag** của ví dụ | Đưa vào hàng chờ rà soát, **không tự xóa** |
| Đơn giá/đêm vượt **3.000.000 VND** | **Soft flag** của ví dụ | Xem loại tài sản, hợp đồng, giảm giá và tiền tệ |
| Giá trị rất lớn làm thay đổi KPI tổng hoặc trung bình | Influence check | Chạy độ nhạy và quyết định phạm vi công bố |

Các ngưỡng **10 triệu** và **3 triệu** chỉ để minh họa cơ chế sàng lọc. Không nên áp dụng chung cho một doanh nghiệp thật nếu chưa xem bảng giá, nhóm tài sản và phân phối lịch sử.

### 4.3. Kết hợp tín hiệu: điểm nào nên được kiểm tra?

Trong tình huống:

| booking_id | Giá trị trên 10 triệu? | Đơn giá trên 3 triệu/đêm? | Kết quả rà soát giả định |
| --- | --- | --- | --- |
| B009 | Có | Không | **Hợp lệ:** 10 đêm, hợp đồng đã xác minh |
| B012 | Có | Có | **Lỗi đã xác minh:** 50 triệu/đêm phải là 500 nghìn/đêm |

**Một cờ kiểm tra không phải một quyết định xử lý.** B009 vẫn có thể làm trung bình biến động mạnh và cần nêu ảnh hưởng, nhưng không có căn cứ để xóa giao dịch hợp lệ. Với B012, chính **bằng chứng nguồn** — chứ không phải việc vượt ngưỡng — quyết định sửa.

## 5. Thực hành Python: tạo dữ liệu và kiểm tra trước xử lý

Ví dụ sử dụng pandas và NumPy. Mỗi ô có thể đưa vào notebook theo thứ tự; dữ liệu được tạo ngay trong mã nên không cần tải file hoặc gọi API. **Theo hướng dẫn worker, phần mã chỉ được soạn vào bài, không được thực thi trong lần tạo tài liệu này**; người học cần tự chạy và xác minh kết quả trong môi trường của mình.

### Ô 1 — Khai báo dữ liệu thô bất biến về mặt nghiệp vụ

~~~python
import numpy as np
import pandas as pd

data = [
    # booking_id, booking_date, channel, nights, nightly_vnd
    ("B001", "2026-11-01", "organic",  2,    500_000),
    ("B002", "2026-11-01", "organic",  1,    700_000),
    ("B003", "2026-11-01", "organic",  3,    400_000),
    ("B004", "2026-11-01", "organic",  2,    600_000),
    ("B005", "2026-11-02", "organic",  1,    900_000),
    ("B006", "2026-11-02", "paid",     2,    550_000),
    ("B007", "2026-11-02", "paid",     1,    800_000),
    ("B008", "2026-11-02", "paid",     4,    450_000),
    ("B009", "2026-11-03", "paid",    10,  1_500_000),
    ("B010", "2026-11-03", "paid",     1,    650_000),
    ("B011", "2026-11-03", "paid",     2,    500_000),
    ("B012", "2026-11-03", "paid",     2, 50_000_000),
]

raw = pd.DataFrame(
    data,
    columns=[
        "booking_id", "booking_date", "channel",
        "nights", "nightly_vnd",
    ],
)
raw["booking_date"] = pd.to_datetime(
    raw["booking_date"], format="%Y-%m-%d"
)
raw["booking_value_vnd"] = (
    raw["nights"] * raw["nightly_vnd"]
)

# Không chỉnh sửa raw ở các ô tiếp theo.
print(raw.to_string(index=False))
assert raw.shape == (12, 6)
assert raw["booking_id"].is_unique
assert raw["booking_id"].notna().all()
assert raw["booking_date"].notna().all()
assert raw["channel"].isin(["organic", "paid"]).all()
assert raw["nights"].gt(0).all()
assert raw["nightly_vnd"].ge(0).all()
assert raw["booking_value_vnd"].ge(0).all()

assert int(raw["booking_value_vnd"].sum()) == 125_350_000
~~~

Tại sao cần lưu `raw`? Nếu ghi đè giá gốc rồi sau đó chạy lại báo cáo, người kiểm tra có thể không phân biệt được **giá trị nào từ hệ thống đầu vào** và **giá trị nào đã sửa**. Trong luồng thực, cần snapshot/phiên bản nguồn và quyền truy cập được kiểm soát; trong ví dụ, dùng các bản sao DataFrame riêng.

### Ô 2 — Sàng lọc trước khi điều tra

~~~python
screened = raw.assign(
    flag_high_booking=lambda d:
        d["booking_value_vnd"].gt(10_000_000),
    flag_high_nightly=lambda d:
        d["nightly_vnd"].gt(3_000_000),
)

candidate_ids = screened.loc[
    screened["flag_high_booking"] |
    screened["flag_high_nightly"],
    "booking_id",
].tolist()

print(candidate_ids)
assert candidate_ids == ["B009", "B012"]

# IQR để tham khảo, KHÔNG coi là nhãn lỗi.
q1 = raw["booking_value_vnd"].quantile(0.25)
q3 = raw["booking_value_vnd"].quantile(0.75)
iqr = q3 - q1
upper_fence = q3 + 1.5 * iqr

screened["flag_iqr_high"] = (
    screened["booking_value_vnd"] > upper_fence
)
print(
    screened[[
        "booking_id", "booking_value_vnd",
        "flag_high_booking", "flag_high_nightly",
        "flag_iqr_high",
    ]].to_string(index=False)
)
~~~

Một ngưỡng cao về tổng giao dịch đánh dấu cả B009 và B012. Còn ngưỡng đơn giá gắn cờ B012. Nhiều rule cùng gắn cờ cho một điểm có thể tăng độ ưu tiên kiểm tra nhưng **không đủ chứng minh lỗi**.

Cần nhìn thêm phân phối theo kênh hoặc loại tài sản, độ dài lưu trú, biến động theo ngày, và sự có mặt của các chiến dịch đặc biệt. Trong bộ 12 lượt nhỏ này, **không dùng phân vị hay z-score làm kết luận xác suất**.

### Ô 3 — Phân rã để hiểu vì sao giá trị lớn

~~~python
review_candidates = (
    screened.loc[
        screened["booking_id"].isin(["B009", "B012"]),
        [
            "booking_id", "channel", "nights",
            "nightly_vnd", "booking_value_vnd",
        ],
    ]
    .sort_values("booking_id")
)

print(review_candidates.to_string(index=False))
assert review_candidates.shape == (2, 5)
assert review_candidates["booking_value_vnd"].tolist() == [
    15_000_000, 100_000_000
]
~~~

B009 có tổng lớn chủ yếu vì **10 đêm**; B012 có tổng lớn vì **đơn giá/đêm cao bất thường** dù chỉ có hai đêm. Phân rã tổng thành các thành phần giải thích là bước bắt buộc trước khi quyết định sử dụng phương án nào.

## 6. Xác minh nghiệp vụ và lưu bằng chứng xử lý

Một quy trình rà soát ngoại lệ nên có **bảng quyết định** để tách bằng chứng khỏi giả thuyết:

| Thành phần | Cần lưu gì? |
| --- | --- |
| Khóa và phạm vi | Booking ID, ngày nghiệp vụ, nguồn, phiên bản snapshot |
| Dấu hiệu | Rule ID, giá trị đo được, ngưỡng, nhóm, thời điểm phát hiện |
| Giả thuyết | Sai đơn vị, thay đổi giá, trùng ID, giữ lâu ngày, hoàn tiền, lỗi join |
| Bằng chứng | Hợp đồng, hóa đơn, bảng giá đúng phiên bản, log sự kiện, đối soát thanh toán |
| Kết luận | `VALID_EXTREME`, `CONFIRMED_ERROR`, `UNVERIFIED` hoặc không áp dụng |
| Hành động | Giữ, sửa có chứng cứ, cách ly, đưa vào kịch bản nhạy cảm, hoặc chuyển owner |
| Dữ liệu trước/sau | Giá trị gốc, giá trị thay đổi, trường sửa, đơn vị, thời điểm và người duyệt |
| Xác minh | Tính lại công thức, đối soát KPI/nhóm và điều kiện đóng vấn đề |

**Ví dụ audit giả định:**

| booking_id | Evidence ID minh họa | Trạng thái | Quyết định |
| --- | --- | --- | --- |
| B009 | CONTRACT-EXAMPLE-009 | `VALID_EXTREME` | Giữ nguyên 10 đêm × 1,5 triệu/đêm |
| B012 | INVOICE-EXAMPLE-012 | `CONFIRMED_ERROR` | Sửa **chỉ nightly_vnd** từ 50.000.000 về 500.000, rồi tính lại tổng |

Đây là **chứng từ được giả định tồn tại trong tình huống học**. Nếu làm việc với dữ liệu thực mà không truy cập được bằng chứng, ghi `UNVERIFIED` và báo rõ người ra quyết định. Không thay một trường chỉ vì muốn trung bình thấp hơn hoặc vì kết quả có vẻ phù hợp kỳ vọng.

### Ô 4 — Tạo bản đã sửa mà không ghi đè raw

~~~python
corrected = raw.copy(deep=True)

mask_b012 = corrected["booking_id"].eq("B012")
assert int(mask_b012.sum()) == 1

# Chỉ thực hiện sau khi nguồn chứng từ giả định xác minh giá đúng.
corrected.loc[mask_b012, "nightly_vnd"] = 500_000
corrected["booking_value_vnd"] = (
    corrected["nights"] * corrected["nightly_vnd"]
)

# Chỉ B012 thay đổi; không xóa booking hợp lệ B009.
changed_ids = set(
    raw.loc[
        raw["nightly_vnd"].ne(corrected["nightly_vnd"]),
        "booking_id",
    ]
)
assert changed_ids == {"B012"}
assert corrected["booking_id"].equals(raw["booking_id"])
assert corrected["booking_id"].is_unique
assert int(corrected.loc[
    corrected["booking_id"].eq("B009"),
    "booking_value_vnd",
].iloc[0]) == 15_000_000
assert int(corrected.loc[
    corrected["booking_id"].eq("B012"),
    "booking_value_vnd",
].iloc[0]) == 1_000_000

assert int(corrected["booking_value_vnd"].sum()) == 26_350_000
assert int(
    (raw["booking_value_vnd"] -
     corrected["booking_value_vnd"]).sum()
) == 99_000_000
~~~

### Ô 5 — Bản ghi audit có thể đối soát

~~~python
audit = pd.DataFrame([
    {
        "booking_id": "B009",
        "review_status": "VALID_EXTREME",
        "evidence_ref": "CONTRACT-EXAMPLE-009",
        "raw_nightly_vnd": 1_500_000,
        "approved_nightly_vnd": 1_500_000,
        "decision": "KEEP",
    },
    {
        "booking_id": "B012",
        "review_status": "CONFIRMED_ERROR",
        "evidence_ref": "INVOICE-EXAMPLE-012",
        "raw_nightly_vnd": 50_000_000,
        "approved_nightly_vnd": 500_000,
        "decision": "CORRECT",
    },
])

assert audit["booking_id"].is_unique
assert set(audit["booking_id"]) == {"B009", "B012"}
assert audit.loc[
    audit["booking_id"].eq("B012"),
    "approved_nightly_vnd",
].iloc[0] == 500_000
print(audit.to_string(index=False))
~~~

Trong hệ thống thật, audit log còn cần timestamp, người xem xét, ticket/issue ID, phiên bản code, số dòng bị ảnh hưởng và cách khôi phục. **Không nên đưa chứng từ có thông tin cá nhân vào báo cáo mở rộng**; dùng tham chiếu đến kho bằng chứng có phân quyền.

## 7. Phân tích độ nhạy: nếu xử lý ngoại lệ khác nhau thì KPI đổi bao nhiêu?

**Phân tích độ nhạy (sensitivity analysis)** là kiểm tra kết luận khi thay đổi một hoặc nhiều **giả định/phương án xử lý có lý do**. Nó không tự quyết định phương án nào đúng; nó giúp nhận ra kết quả phụ thuộc mạnh vào dữ liệu nào.

Ở đây cần giữ rõ **đích đo**: tổng giá trị và giá trị trung bình **trên các lượt đặt confirmed thuộc tập gốc**. Phương án **loại B012** làm thay đổi mẫu số thành 11; vì thế đó là kết quả trên **tập đã giới hạn**, không phải cùng một ước lượng cho đúng 12 booking. Phương án **capping** chỉ dùng như kịch bản giả định, không phải sửa dữ liệu giao dịch.

### 7.1. Bốn kịch bản minh họa

| Kịch bản | Cách xử lý B012 | Số booking | Tổng giá trị (VND) | Trung bình/booking (VND) | Trung vị (VND) |
| --- | --- | ---: | ---: | ---: | ---: |
| **RAW_AS_RECORDED** | Giữ 100 triệu theo dữ liệu thô | 12 | **125.350.000** | **10.445.833** | 1.050.000 |
| **SOURCE_CORRECTED** | Sửa có bằng chứng thành 1 triệu | 12 | **26.350.000** | **2.195.833** | 1.000.000 |
| **EXCLUDE_PENDING** | Tạm bỏ B012 vì chưa có kết luận | 11 | **25.350.000** | **2.304.545** | 1.000.000 |
| **CAP_AT_15M** | Chỉ giới hạn giá trị phân tích của B012 ở 15 triệu | 12 | **40.350.000** | **3.362.500** | 1.050.000 |

Các số trung bình được làm tròn đến VND gần nhất để trình bày; mã giữ độ chính xác trước khi định dạng. **Capping ở 15 triệu hoàn toàn là giả định minh họa** (dựa trên giá trị lớn nhất còn lại), không có chứng cứ B012 thực sự trị giá 15 triệu, và không được dùng để sửa hồ sơ giao dịch.

**Độ nhạy rất lớn:** tổng thô cao hơn tổng đã sửa **99.000.000 VND**; tính trên tổng đã sửa, số thô **cao hơn khoảng 375,7%**. Trung bình thô khoảng **10,45 triệu VND**, còn trung bình đã xác minh khoảng **2,20 triệu VND**. Trung vị chỉ thay từ 1,05 triệu xuống 1 triệu, minh họa trung vị ít nhạy hơn với một giá trị cực lớn trong bộ dữ liệu này.

Nhưng **trung vị không thay thế mọi KPI**: nếu câu hỏi cần tổng giá trị hợp đồng hoặc dự báo nhu cầu lưu trú cao cấp, loại một giao dịch hợp lệ lớn như B009 có thể làm sai quyết định. Lựa chọn thước đo phụ thuộc câu hỏi.

### Ô 6 — Tạo bảng kịch bản mà không ghi đè số gốc

~~~python
raw_scenario = raw.assign(
    analysis_value_vnd=raw["booking_value_vnd"]
)

corrected_scenario = corrected.assign(
    analysis_value_vnd=corrected["booking_value_vnd"]
)

# Trong trường hợp chưa xác minh, có thể báo riêng
# 11 booking còn lại, kèm 1 booking đang chờ đối soát.
pending_excluded = raw.loc[
    raw["booking_id"].ne("B012")
].copy()
pending_excluded["analysis_value_vnd"] = (
    pending_excluded["booking_value_vnd"]
)

# Giới hạn một giá trị chỉ trong CỘT PHÂN TÍCH của kịch bản.
# Giữ nguyên nightly_vnd và booking_value_vnd của raw.
capped_scenario = raw.copy(deep=True)
capped_scenario["analysis_value_vnd"] = np.where(
    capped_scenario["booking_id"].eq("B012"),
    15_000_000,
    capped_scenario["booking_value_vnd"],
)

def make_sensitivity_row(name, frame):
    values = frame["analysis_value_vnd"]
    assert len(values) > 0
    assert values.notna().all()
    return {
        "scenario": name,
        "n_bookings": int(len(frame)),
        "total_vnd": int(values.sum()),
        "mean_vnd": float(values.mean()),
        "median_vnd": float(values.median()),
    }

sensitivity = pd.DataFrame([
    make_sensitivity_row(
        "RAW_AS_RECORDED", raw_scenario
    ),
    make_sensitivity_row(
        "SOURCE_CORRECTED", corrected_scenario
    ),
    make_sensitivity_row(
        "EXCLUDE_PENDING", pending_excluded
    ),
    make_sensitivity_row(
        "CAP_AT_15M", capped_scenario
    ),
])

print(
    sensitivity.round({
        "mean_vnd": 2, "median_vnd": 2
    }).to_string(index=False)
)

expected_totals = {
    "RAW_AS_RECORDED": 125_350_000,
    "SOURCE_CORRECTED": 26_350_000,
    "EXCLUDE_PENDING": 25_350_000,
    "CAP_AT_15M": 40_350_000,
}

assert sensitivity.set_index("scenario")[
    "total_vnd"
].to_dict() == expected_totals

assert sensitivity.set_index("scenario")[
    "n_bookings"
].to_dict() == {
    "RAW_AS_RECORDED": 12,
    "SOURCE_CORRECTED": 12,
    "EXCLUDE_PENDING": 11,
    "CAP_AT_15M": 12,
}
~~~

**Vì sao tạo `analysis_value_vnd` riêng?** Dữ liệu giao dịch gốc và giá mỗi đêm phải giữ nguyên để có thể kiểm tra công thức. Một giá trị được cap chỉ là **biến phân tích của kịch bản**, không phải giá trị hóa đơn đã sửa. Không nên tạo bản “sạch” giả bằng cách đổi amount mà vẫn giữ unit price cũ rồi cho đó là dữ liệu chuẩn.

### 7.2. Mức thay đổi tương đối

Với KPI \(K_{\text{raw}}\) và KPI theo phương án đã xác minh \(K_{\text{corrected}}>0\), phần chênh tương đối khi dùng giá trị đã sửa làm mốc là:

\[
\text{Relative overstatement}
=\frac{K_{\text{raw}}-K_{\text{corrected}}}
       {K_{\text{corrected}}}\times100\%.
\]

Áp dụng cho **tổng giá trị**:

\[
\frac{125{,}35-26{,}35}{26{,}35}\times100\%
\approx375{,}7\%.
\]

Đơn vị trong phép tính cuối là **triệu VND**, nên có thể triệt tiêu để so sánh. Nếu mốc so sánh bằng 0 hoặc âm, không được báo một tỷ lệ phần trăm kiểu này mà không giải thích; có thể dùng **chênh tuyệt đối** hoặc một thước đo khác phù hợp.

### Ô 7 — Lượng hóa mức ảnh hưởng

~~~python
raw_total = int(raw_scenario["analysis_value_vnd"].sum())
verified_total = int(
    corrected_scenario["analysis_value_vnd"].sum()
)

absolute_difference = raw_total - verified_total
relative_overstatement_pct = (
    100 * absolute_difference / verified_total
)

assert absolute_difference == 99_000_000
assert np.isclose(
    relative_overstatement_pct,
    100 * 99_000_000 / 26_350_000
)

print(f"Chenh lech tuyet doi: {absolute_difference:,} VND")
print(f"Cao hon so da xac minh: {relative_overstatement_pct:.1f}%")
~~~

Số **375,7%** ở đây là chênh lệch **giữa hai cách đo trên cùng tập dữ liệu giả định**, không phải khoảng tin cậy thống kê và không phản ánh mức độ chắc chắn của phép suy rộng.

## 8. Phân tích theo kênh và theo thời gian để thấy kết luận nào thay đổi

Một ngoại lệ có thể chỉ ảnh hưởng một phân khúc. Nếu chỉ xem KPI toàn bộ, sẽ khó phát hiện nguồn sai lệch và có thể đề xuất nhầm ngân sách.

### 8.1. Đối soát theo kênh

| Kênh | Số booking | Tổng thô | Tổng sau sửa có bằng chứng | Trung bình sau sửa |
| --- | ---: | ---: | ---: | ---: |
| Organic | 5 | 5.000.000 | 5.000.000 | 1.000.000 |
| Paid | 7 | 120.350.000 | 21.350.000 | 3.050.000 |
| **Tổng** | **12** | **125.350.000** | **26.350.000** | **2.195.833** trên toàn bộ |

Tất cả giá trị tiền ở bảng tính bằng VND. **Organic không bị ảnh hưởng bởi phép sửa B012**, trong khi paid thay đổi rất lớn. Nếu chỉ nhìn số thô, có thể nghĩ paid đem về **hơn 120 triệu VND** dù phần lớn đến từ một giá trị nhập sai; nếu xóa cả B009 vì nó quá cao, lại làm thấp đi đóng góp có thật của paid.

**Cẩn trọng về phân khúc:** hai kênh không được phân bổ ngẫu nhiên và có thành phần booking khác nhau. Chênh lệch trung bình **không chứng minh** paid gây ra đơn cao hơn hoặc hiệu quả thu hút tốt hơn. Chưa có chi phí quảng cáo, số lượt truy cập, khách đủ điều kiện hay rủi ro hoàn tiền.

### Ô 8 — So sánh cùng một metric, cùng grain

~~~python
def channel_totals(frame, value_column):
    return (
        frame.groupby("channel", as_index=False)
        .agg(
            n_bookings=("booking_id", "nunique"),
            total_vnd=(value_column, "sum"),
            mean_vnd=(value_column, "mean"),
            median_vnd=(value_column, "median"),
        )
        .sort_values("channel")
        .reset_index(drop=True)
    )

raw_by_channel = channel_totals(
    raw, "booking_value_vnd"
)
corrected_by_channel = channel_totals(
    corrected, "booking_value_vnd"
)

print("Raw:")
print(raw_by_channel.to_string(index=False))
print("Corrected:")
print(corrected_by_channel.to_string(index=False))

assert raw_by_channel["total_vnd"].tolist() == [
    5_000_000, 120_350_000
]
assert corrected_by_channel["total_vnd"].tolist() == [
    5_000_000, 21_350_000
]
assert corrected_by_channel["n_bookings"].tolist() == [5, 7]
assert corrected_by_channel["total_vnd"].sum() == (
    corrected["booking_value_vnd"].sum()
)
~~~

**Vì sao kiểm tra cùng số booking?** Bản sửa chính thống **không loại B012**, nên số booking theo kênh phải không đổi. Phương án loại tạm thời chỉ có sáu booking paid; nếu so trung bình paid giữa hai phương án mà quên số mẫu đã thay đổi, diễn giải sẽ thiếu thông tin.

### 8.2. Độ nhạy theo ngày

| Ngày | Số booking | Tổng thô | Tổng đã sửa |
| --- | ---: | ---: | ---: |
| 01/11/2026 | 4 | 4.100.000 | 4.100.000 |
| 02/11/2026 | 4 | 4.600.000 | 4.600.000 |
| 03/11/2026 | 4 | **116.650.000** | **17.650.000** |
| **Tổng** | **12** | **125.350.000** | **26.350.000** |

Một lỗi đơn giá tạo ra “đỉnh tăng trưởng” giả vào 03/11. Nhưng sau khi sửa, ngày đó vẫn cao hơn ngày trước do **B009 hợp lệ trị giá 15 triệu VND**. Nếu tự động loại mọi ngày có giá trị cao, ta sẽ xóa cả tín hiệu kinh doanh thật.

### Ô 9 — Đối soát các tổng theo ngày

~~~python
by_day_raw = (
    raw.groupby("booking_date")["booking_value_vnd"]
    .sum()
)
by_day_corrected = (
    corrected.groupby("booking_date")["booking_value_vnd"]
    .sum()
)

assert by_day_raw.tolist() == [
    4_100_000, 4_600_000, 116_650_000
]
assert by_day_corrected.tolist() == [
    4_100_000, 4_600_000, 17_650_000
]
assert by_day_corrected.sum() == 26_350_000

daily_impact = pd.DataFrame({
    "raw_total_vnd": by_day_raw,
    "corrected_total_vnd": by_day_corrected,
})
daily_impact["difference_vnd"] = (
    daily_impact["raw_total_vnd"] -
    daily_impact["corrected_total_vnd"]
)
print(daily_impact)
~~~

Một chuỗi chỉ có ba ngày không đủ để dự báo xu hướng, đánh giá mùa vụ hoặc đưa ra khuyến nghị kinh doanh. Đây là minh họa **ảnh hưởng của sửa lỗi lên đặc điểm chuỗi**, không phải phân tích dự báo hoàn chỉnh.

## 9. Điều gì xảy ra nếu xóa tất cả điểm bị gắn cờ?

Nếu đặt quy tắc cứng `booking_value_vnd > 10_000_000` thì **B009 và B012 đều bị loại**:

- Tập dữ liệu còn **10 booking**, mất một booking hợp lệ B009.
- Tổng giá trị còn **10.350.000 VND**.
- Trung bình của tập còn lại bằng **1.035.000 VND/booking**.
- So với tập **12 booking đã được sửa đúng** có tổng **26.350.000 VND**, tổng giá trị bị thiếu **16.000.000 VND**. Trong đó 15 triệu VND là đơn hợp lệ B009, còn 1 triệu VND là giá trị đúng của B012 cũng bị loại.

Đây là minh họa vì sao một bước “xóa ngoại lệ” có thể làm sai số liệu theo hướng **giảm giả**, dù đã loại được bản ghi sai. Đặc biệt, lọc tất cả giá trị cao còn có thể gây **selection bias** nếu các booking giá trị cao tập trung ở một kênh hoặc phân khúc.

### Ô 10 — Kiểm tra tác động của quy tắc xóa máy móc

~~~python
filtered_by_threshold = raw.loc[
    raw["booking_value_vnd"] <= 10_000_000
].copy()

assert len(filtered_by_threshold) == 10
assert set(raw["booking_id"]) - set(
    filtered_by_threshold["booking_id"]
) == {"B009", "B012"}

assert int(
    filtered_by_threshold["booking_value_vnd"].sum()
) == 10_350_000

assert int(
    filtered_by_threshold["booking_value_vnd"].mean()
) == 1_035_000

print(
    "Total after blind removal:",
    int(filtered_by_threshold["booking_value_vnd"].sum()),
)
~~~

Cần phân biệt **loại tạm B012 khi chờ xác minh** với **loại cả hai booking theo ngưỡng tổng**. Đây là hai câu hỏi và hai mẫu số khác nhau; không thể gộp hai kết quả thành một kết luận duy nhất.

## 10. Chọn phương án xử lý theo trạng thái chứng cứ và mục tiêu

Có thể dùng ma trận quyết định sau:

| Trạng thái | Xử lý dữ liệu | Khi báo KPI | Rủi ro cần nêu |
| --- | --- | --- | --- |
| **Giá trị lớn đã xác minh hợp lệ** | Giữ trong bộ dữ liệu đúng phạm vi | Báo thống kê đầy đủ; kèm median/phân khúc/độ nhạy nếu cần | Điểm hợp lệ có thể chi phối tổng hoặc mô hình |
| **Lỗi đã xác minh và biết giá đúng** | Sửa ở phiên bản dẫn xuất; lưu gốc và audit | Dùng bản sửa được phê duyệt, đối soát lại KPI | Chứng cứ sai hoặc logic sửa không tái lập |
| **Lỗi đã xác minh nhưng chưa biết giá đúng** | Gắn cờ thiếu/không hợp lệ, cách ly trường/bản ghi theo chính sách | Có thể chặn KPI hoặc báo khoảng/kịch bản có điều kiện | Điền đại giá trị có thể đưa thêm thiên lệch |
| **Chưa xác minh, ảnh hưởng lớn** | Không tự gán đúng/sai; lập issue, theo dõi owner | Báo kết quả raw và kịch bản nhạy cảm; không công bố số “đã xác nhận” | KPI phụ thuộc mạnh vào một dòng chưa rõ |
| **Lỗi có hệ thống** | Điều tra ở nguồn và các kỳ liên quan | Đánh giá toàn bộ phạm vi, có thể phải phát hành lại | Sửa một điểm không chữa được sai lệch toàn hệ thống |
| **Giá trị hợp lệ nhưng gây vấn đề mô hình** | Chọn mô hình/biến đổi robust có giải thích | So kết quả full-sample và phân tích nhạy cảm | Winsorization/biến đổi có thể thay đổi đại lượng ước lượng |

Các kỹ thuật như **winsorization**, trimming hoặc log-transform có thể phù hợp với một **mô hình dự báo/ước lượng** đã định trước, nhưng không nên thay thế sổ giao dịch hay được dùng để bóp các booking hợp lệ theo ý muốn. Phải nói rõ kết quả là “trung bình sau giới hạn” chứ không dùng nhãn “tổng giá trị thực”.

### Trường hợp phải ra quyết định trước khi nguồn xác minh

Nếu B012 đang ở trạng thái `UNVERIFIED` và có nhu cầu ra quyết định cấp bách, có thể:

- **Tạm dừng công bố KPI** nếu giá trị quá ảnh hưởng hoặc nguồn dữ liệu mang tính trọng yếu.
- Báo **RAW_AS_RECORDED** kèm cảnh báo rõ, và **EXCLUDE_PENDING** như một kịch bản giới hạn với **11 booking**.
- Xây các kịch bản **thấp/cơ sở/cao có căn cứ nghiệp vụ** nếu có khoảng giá hợp lệ được chủ sở hữu nguồn chứng minh. Khoảng kịch bản **không phải** khoảng tin cậy xác suất.
- Đặt người xử lý và thời điểm xem lại; khi có kết quả đối soát, phát hành phiên bản KPI đã sửa và lưu đường dẫn tới bản cũ.

Chỉ sau khi có bằng chứng như `INVOICE-EXAMPLE-012` trong tình huống học thì bản `SOURCE_CORRECTED` mới được gọi là **đã sửa theo nguồn**.

## 11. Liên hệ với phân tích thống kê, phân khúc và dự báo

### 11.1. Trung bình, trung vị và tổng không có mức nhạy như nhau

- **Tổng:** thay đổi theo đúng giá trị của một quan sát; phù hợp với tổng hợp kinh doanh nhưng dễ bị điểm ghi sai làm biến dạng.
- **Trung bình:** chịu ảnh hưởng của cả độ lớn quan sát và mẫu số; một quan sát cực lớn có thể làm dịch chuyển mạnh.
- **Trung vị:** thường ít chịu ảnh hưởng hơn từ một hoặc vài giá trị cực lớn, nhưng không trả lời cùng câu hỏi với tổng/mean và không loại bỏ được lỗi đo lường có hệ thống.
- **Phân vị cao:** có thể rất nhạy khi tập dữ liệu nhỏ, nhiều giá trị trùng hoặc có một điểm cực trị; nêu phương pháp nội suy và số mẫu nếu dùng.

Trong ví dụ, trung bình thô hơn 10 triệu, trung bình sau sửa khoảng 2,20 triệu; trung vị chỉ đổi từ 1,05 triệu thành 1 triệu. Điều đó **không chứng minh median luôn đúng hơn mean** — chúng là hai đại lượng khác nhau.

### 11.2. Kiểm định giả thuyết và so sánh nhóm

Nếu so giá trị booking giữa organic và paid, cần trả lời:

- Khác biệt đến từ **B012 lỗi**, **B009 hợp lệ**, hay cơ cấu sản phẩm/khách/ngày?
- Các booking có độc lập không? Một khách có thể nhiều booking.
- Có cần xử lý dữ liệu theo **nhóm phù hợp trước khi xem outcome** hay không?
- Phương án kiểm định có giả định phù hợp với phân phối lệch phải và cỡ mẫu không?
- Có báo cả **hiệu ứng**, **khoảng bất định** và độ nhạy với điểm ảnh hưởng mạnh không?

Không chạy kiểm định nhiều phương án rồi chỉ báo phương án cho p-value hấp dẫn. Cần ghi trước định nghĩa phân tích chính và các kịch bản kiểm tra độ bền.

### 11.3. Phân tích thử nghiệm

Khi dữ liệu thí nghiệm có ngoại lệ, phải đặc biệt tránh **xóa theo outcome sau khi biết nhánh thử nghiệm**. Nếu loại một giá trị chi tiêu lớn ở nhánh treatment nhưng giữ quy tắc khác ở control, kết quả có thể thiên lệch. Hãy kiểm tra log, định nghĩa outcome, đơn vị ngẫu nhiên hóa, tỷ lệ thiếu theo nhánh, quy tắc xử lý được chốt trước và phân tích robust/sensitivity nhất quán giữa các nhánh.

### 11.4. Phân khúc

Một ngưỡng IQR toàn cục có thể gắn cờ phần lớn booking cao cấp hoặc mùa cao điểm, làm tỷ trọng phân khúc giá cao bị giảm. Nếu cần threshold theo nhóm, nhóm phải được xác định **bằng thuộc tính biết trước và có ý nghĩa nghiệp vụ**, không được chia nhóm tùy tiện để giữ hoặc loại các điểm theo kết quả mong muốn. Cần báo thêm mẫu số và tỷ lệ bị gắn cờ ở từng nhóm.

### 11.5. Dự báo

Một giá trị nhập sai vào chuỗi ngày có thể tạo đột biến giả và làm mô hình dự báo dự đoán quá cao. Một ngày thật sự có nhiều booking lớn **không nên bị tự động thay bằng giá trị bình thường**. Đánh giá dự báo cần:

- Xác định **ngày mà thông tin có sẵn** và **ngày chốt dữ liệu**.
- Sửa lỗi nguồn trước khi chia train/validation/test theo thời gian.
- Nếu dùng ngưỡng outlier học từ dữ liệu, **fit ngưỡng trên tập train** và áp dụng nhất quán ở validation/test để tránh rò rỉ thông tin.
- So sai số trên các kỳ, phân khúc và kịch bản có/không có giá trị ảnh hưởng mạnh.
- Giữ thông tin về ngoại lệ hợp lệ có thể tái diễn, thay vì làm mất tín hiệu nhu cầu thực.

Một bộ dữ liệu 12 booking trong ba ngày chỉ thích hợp để **minh họa**, không đủ để xây dự báo kinh doanh đáng tin.

## 12. Báo cáo kết quả có thể kiểm toán

Một báo cáo ngoại lệ nên ngắn ở phần quyết định nhưng đủ chi tiết để tái lập.

### 12.1. Mẫu báo cáo

~~~text
DATASET / PURPOSE / GRAIN:
SNAPSHOT / BUSINESS WINDOW / TIMEZONE:
METRIC / UNIT / DEFINITION:
OUTLIER_RULE_ID / VERSION / THRESHOLD:
SỐ BẢN GHI ĐƯỢC QUÉT / SỐ BẢN GHI GẮN CỜ:
BOOKING_ID / PHÂN KHÚC / CHỈ SỐ GÂY BẤT THƯỜNG:
CƠ SỞ ĐỐI SOÁT: nguồn gốc, chứng từ, người kiểm tra
KẾT LUẬN THEO BẢN GHI:
    VALID_EXTREME / CONFIRMED_ERROR / UNVERIFIED
PHƯƠNG ÁN CHÍNH:
    GIỮ / SỬA CÓ BẰNG CHỨNG / CÁCH LY
KỊCH BẢN ĐỘ NHẠY:
    định nghĩa, tử số/mẫu số, số hàng, giá trị KPI
TÁC ĐỘNG:
    chênh tuyệt đối/tương đối; phân khúc/ngày bị ảnh hưởng
QUYẾT ĐỊNH CÔNG BỐ:
    chấp thuận / công bố có điều kiện / chặn
OWNER / NGÀY XEM LẠI / PHIÊN BẢN ĐÍNH CHÍNH:
CÁC GIỚI HẠN VÀ ĐIỀU KIỆN CHƯA XÁC MINH:
~~~

### 12.2. Kết luận mẫu cho tình huống

> Trên 12 booking giả định đã xác nhận, bộ dữ liệu thô ghi tổng giá trị 125,35 triệu VND. Rà soát nguồn giả định cho thấy B009 là booking 15 triệu VND hợp lệ; B012 bị sai đơn giá, khiến giá trị ghi nhận cao hơn đúng 99 triệu VND. Sau khi sửa duy nhất B012 theo chứng từ, tổng giá trị còn **26,35 triệu VND**, trung bình **2,196 triệu VND/booking**. Bỏ mọi booking trên 10 triệu làm mất cả một booking hợp lệ, khiến tổng giảm xuống **10,35 triệu VND**; do đó không chấp nhận quy tắc xóa máy móc. Đây chỉ là ví dụ kỹ thuật, không dùng để suy ra hiệu quả kênh hay tác động nhân quả.

Trong công việc thật, phần trên chỉ được phát hành sau khi **truy vấn, snapshot, chứng cứ và các phép đối soát** hoàn tất, có người có thẩm quyền chấp thuận. Nếu chưa xác minh B012, phải đổi cụm “sau khi sửa theo chứng từ” thành **kịch bản giả định** và nói rõ KPI chưa được xác nhận.

## 13. Checklist trước khi chốt dữ liệu đã xử lý

- [ ] Đã xác định **grain, đơn vị, phạm vi, định nghĩa KPI và thời điểm chốt**.
- [ ] Đã kiểm tra khóa, null, số đêm, đơn giá, kiểu dữ liệu và công thức liên quan.
- [ ] Ngưỡng thống kê chỉ dùng làm **cờ rà soát**, không mặc nhiên là bằng chứng lỗi.
- [ ] Các điểm giá trị lớn được phân rã theo số đêm, giá/đêm, loại tài sản và ngày.
- [ ] Mỗi bản ghi gắn cờ có trạng thái **VALID_EXTREME / CONFIRMED_ERROR / UNVERIFIED** rõ.
- [ ] Bất kỳ sửa dữ liệu nào cũng có **bằng chứng nguồn, bản gốc, người phê duyệt và audit log**.
- [ ] Đã tính lại KPI trên cùng tập và đối soát số booking, tổng và phân khúc.
- [ ] Phân tích độ nhạy thể hiện cả **số hàng, tổng, trung bình, trung vị và đơn vị**.
- [ ] Đã phân biệt phương án **sửa theo nguồn**, **loại tạm** và **capping giả định**.
- [ ] Không dùng kỹ thuật làm sạch để thay đổi định nghĩa KPI sau khi xem kết quả.
- [ ] Các biến đổi dùng trong mô hình/thí nghiệm không làm rò rỉ thông tin và có quy tắc nhất quán.
- [ ] Báo cáo công bố ghi giới hạn, phần chưa xác minh và ảnh hưởng của ngoại lệ hợp lệ.

## 14. Bài tập thực hành

**Bài 1 — Phân loại ngoại lệ.** B009 và B012 đều vượt ngưỡng tổng 10 triệu VND. Có được gọi cả hai là lỗi và loại khỏi KPI không? Nêu bằng chứng cần có và quyết định hợp lý cho từng booking.

**Bài 2 — Kiểm tra công thức.** Tính giá trị thô của B012 và giá trị sau khi đơn giá được xác minh là 500.000 VND/đêm. Tính chênh tuyệt đối và giải thích vì sao kiểm tra `booking_value = nights * nightly_vnd` trên dữ liệu thô **không tự phát hiện** lỗi đơn giá.

**Bài 3 — Đối chiếu các kịch bản.** Tính số booking, tổng và giá trị trung bình cho bốn kịch bản: raw, đã sửa theo nguồn, loại tạm B012, cap B012 ở 15 triệu. Kịch bản nào được phép coi là dữ liệu **đã sửa đúng theo nguồn** trong tình huống?

**Bài 4 — Phân khúc.** Tính tổng organic/paid trước và sau khi sửa B012. Có thể kết luận paid có hiệu quả quảng cáo tốt hơn từ số tổng đó không? Vì sao?

**Bài 5 — Lọc ngoại lệ máy móc.** Nếu dùng `value <= 10_000_000` trên dữ liệu thô, còn bao nhiêu booking và tổng bao nhiêu? Dữ liệu hợp lệ nào bị mất? Điều này tạo thiên lệch theo hướng nào đối với tổng giá trị?

**Bài 6 — Độ nhạy thời gian.** Tính tổng giá trị booking ngày 03/11 trước và sau sửa. Nếu đưa số thô ngày đó vào mô hình dự báo, mô hình có thể học nhầm điều gì? Có được xóa luôn B009 để biểu đồ trông phẳng hơn không?

**Bài 7 — Thiếu chứng cứ.** Giả sử B012 chưa truy xuất được chứng từ và người quản lý cần số ngay. Hãy viết một đoạn báo cáo phân biệt số raw, kịch bản loại tạm và hành động cần làm để chốt số chính thức.

### Gợi ý tự đối chiếu

1. **Bài 1:** Không. B009 được **giữ** vì có hợp đồng giả định xác minh 10 đêm × 1,5 triệu. B012 chỉ được **sửa** sau khi có hồ sơ xác minh 500 nghìn/đêm; nếu thiếu chứng cứ, đánh dấu chưa xác minh.
2. **Bài 2:** Giá trị thô \(2\times50\,000\,000=100\,000\,000\) VND; đúng \(2\times500\,000=1\,000\,000\) VND; chênh **99 triệu VND**. Cả hai vẫn thỏa công thức nhân; sai nằm ở **đầu vào đơn giá**, cần đối soát nguồn độc lập.
3. **Bài 3:** Raw **12 / 125,35 triệu / 10,4458 triệu**; sửa **12 / 26,35 triệu / 2,1958 triệu**; loại B012 **11 / 25,35 triệu / 2,3045 triệu**; cap **12 / 40,35 triệu / 3,3625 triệu**. Chỉ `SOURCE_CORRECTED` là bản sửa có chứng cứ trong tình huống.
4. **Bài 4:** Organic giữ **5 triệu VND**, paid từ **120,35 triệu** về **21,35 triệu VND**. Không thể suy ra hiệu quả quảng cáo vì thiếu số phiên tiếp cận, chi phí, cơ cấu booking, hoàn tiền, thiết kế so sánh và dữ liệu đại diện.
5. **Bài 5:** Còn **10 booking**, tổng **10,35 triệu VND**. B009 hợp lệ 15 triệu bị loại (và giá trị đúng 1 triệu của B012 cũng không có trong tập), nên tổng thấp hơn **16 triệu VND** so với bản sửa có chứng cứ.
6. **Bài 6:** Ngày 03/11 từ **116,65 triệu** xuống **17,65 triệu VND**. Giá trị sai có thể tạo xu hướng/đỉnh giả; B009 hợp lệ vẫn phải được giữ, rồi phân tích tác động của booking lớn theo mục đích dự báo.
7. **Bài 7:** Nêu rõ raw là **125,35 triệu VND trên 12 booking**, kết quả loại tạm là **25,35 triệu VND trên 11 booking** và **không thay cho kết quả chính thức**. Giao owner đối soát B012, ghi thời hạn, khóa hoặc gắn cảnh báo KPI cho tới khi có bằng chứng.

## Ghi nhớ

- **Outlier không đồng nghĩa với lỗi.** Thống kê giúp sàng lọc, còn chứng cứ nghiệp vụ giúp quyết định.
- **Giữ dữ liệu gốc và audit log.** Chỉ sửa khi có bằng chứng; không che sai lệch bằng xóa hàng hoặc capping vô căn cứ.
- **Phân tích độ nhạy phải công khai kịch bản, mẫu số và giá trị KPI**; phương án loại điểm làm thay đổi tập đối tượng đang đo.
- **Đối chiếu theo phân khúc và thời gian** để thấy kết luận bị ảnh hưởng ở đâu; một điểm hợp lệ lớn cũng có thể quan trọng.
- **Không nhầm phân tích kịch bản với khoảng tin cậy**, và không dùng làm sạch dữ liệu như công cụ tạo ra kết luận mong muốn.
- **Quyết định kinh doanh cần dữ liệu đã xác minh** hoặc hạn chế được nêu tường minh, nhất là với kiểm định, thí nghiệm và dự báo.

Thói quen **“phát hiện → kiểm tra nghiệp vụ → giữ/sửa/cách ly có chứng cứ → chạy độ nhạy → đối soát → báo giới hạn”** giúp đội DATA_ANALYTICS biến dữ liệu bất thường thành thông tin có thể kiểm chứng, thay vì để một quy tắc làm sạch máy móc quyết định câu trả lời kinh doanh.
