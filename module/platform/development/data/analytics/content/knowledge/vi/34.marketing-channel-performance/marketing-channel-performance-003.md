# Đối soát chi phí theo tiền tệ, múi giờ và ngày chốt của từng nền tảng

> **Chương:** Hiệu quả kênh marketing  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** giải thích vì sao tổng chi phí quảng cáo theo ngày khác nhau giữa các nguồn; thiết lập hợp đồng dữ liệu về tiền tệ, múi giờ tài khoản, ngày dịch vụ, ngày ghi sổ, ngày khóa số và snapshot; chuyển đúng timestamp sang ngày báo cáo; đối soát khoản điều chỉnh và tỷ giá, phân biệt spend với hóa đơn/dòng tiền; thực hiện kiểm tra bằng bảng, công thức, Python hoặc R, rồi diễn giải chi phí kênh trên cùng cơ sở đo lường.

## 1. Tình huống: “Chi phí ngày 11/12” là ngày nào?

Một doanh nghiệp Việt Nam mua quảng cáo trên hai nền tảng giả định:

- **AlphaAds:** tài khoản quảng cáo dùng múi giờ `America/Los_Angeles` và chi phí bằng **USD**.
- **BetaAds:** tài khoản quảng cáo dùng múi giờ `Asia/Tokyo` và chi phí bằng **JPY**.

Ban điều hành cần tổng **media spend cho ngày kinh doanh 11/12/2026 tại Việt Nam**, quy đổi về **VND**, để so sánh chi phí theo kênh. Analyst tải file “Daily spend 2026-12-11” của mỗi tài khoản rồi cộng sau khi đổi tiền. Kết quả tải về **5.597.000 VND**, trong khi sổ chi phí phân bổ đúng theo ngày Việt Nam là **7.545.000 VND**.

Chênh **1.948.000 VND** không nhất thiết do gian lận hay mất dữ liệu. Hai bản xuất “ngày 11/12” có thể dùng **hai ngày lịch khác nhau** và cùng khác ngày của doanh nghiệp. Ngoài ra, nền tảng có thể điều chỉnh chi phí của ngày đã qua; dữ liệu tải lúc 08:00 và 20:00 có thể không giống nhau.

Trước khi nhận định hiệu quả marketing giảm hay tăng, cần trả lời:

1. **Ngày:** ngày theo múi giờ tài khoản quảng cáo, ngày `UTC`, ngày kinh doanh `Asia/Ho_Chi_Minh`, hay ngày trên hóa đơn?
2. **Tiền:** số gốc là USD, JPY hay VND? Báo cáo dùng **VND trên mỗi đơn vị ngoại tệ** hay tỷ giá đảo chiều?
3. **Khoản chi:** media spend đã phân phối, phí dịch vụ, thuế, adjustment/credit, prepaid balance hay khoản đã thanh toán cho ngân hàng?
4. **Độ chín:** bản export là số tạm tính, đã qua cutoff của nền tảng hay đã đóng cửa sổ điều chỉnh?
5. **Đơn vị:** một dòng chi phí có mã duy nhất hay một snapshot tổng ngày được ghi đè? Chúng có đang bị **cộng trùng** không?
6. **Khả năng kiểm chứng:** có thể lần ngược mỗi đồng VND về `platform + ad_account + source_line_id + effective_at + signed_amount + fx_rate_id` không?

**Bài học không nhằm tìm một “ngày đúng” cho mọi công ty.** Mục tiêu là chọn **một hợp đồng báo cáo**, tính lại được, và giải thích những con số khác nhau do cùng lúc thay đổi thời gian, tỷ giá hoặc trạng thái chốt sổ.

## 2. Khóa bốn hệ quy chiếu trước khi cộng tiền

### 2.1. Ngày dịch vụ, ngày tài khoản, ngày kế toán và ngày snapshot

| Khái niệm | Ý nghĩa | Tình huống ví dụ |
|:--|:--|:--|
| **`effective_at` / service time** | Thời điểm chi phí thuộc về lần phân phối quảng cáo; có thể là ngày gốc của adjustment. | BetaAds điều chỉnh chi phí phân phối 11/12 nhưng đăng correction 14/12. |
| **Account-local day** | Ngày lịch theo **múi giờ cấu hình của tài khoản** quảng cáo. | AlphaAds có ngày 10/12 lúc Việt Nam đã sang 11/12. |
| **Business/reporting day** | Ngày mà doanh nghiệp chọn để phân tích hiệu quả marketing. | `2026-12-11` theo `Asia/Ho_Chi_Minh`. |
| **`posted_at` / ingested_at** | Lúc correction được nền tảng phát hành hoặc lúc pipeline nhận được dữ liệu. | B06 ghi sổ 14/12 nhưng được quy về dịch vụ của 11/12. |
| **Financial invoice/settlement date** | Ngày lập hóa đơn hoặc tiền thực trả từ ngân hàng/ví. | Có thể theo chu kỳ billing, khác mọi ngày ở trên. |
| **`as_of` / snapshot** | Thời điểm ta lấy “bức ảnh” dữ liệu để tái lập báo cáo. | `2026-12-15 12:00 UTC`. |

Không nên chỉ đặt một cột `date` không có mô tả. Hãy giữ **timestamp UTC**, **timezone IANA**, **ngày tài khoản**, **ngày báo cáo**, **posted/ingested timestamp**, **cutoff/finalization** riêng để có thể giải thích các điều chỉnh.

### 2.2. Mục tiêu chi phí trong bài

Chỉ số chính:

> **Net media spend theo thời điểm dịch vụ hiệu lực**, sau các adjustment hợp lệ, **không bao gồm thuế/phí hóa đơn riêng**, phân bổ vào **ngày lịch 11/12/2026 theo `Asia/Ho_Chi_Minh`**, quy đổi VND bằng tỷ giá quản trị cố định cho ngày này, tại snapshot **15/12/2026 12:00 UTC**.

Ký hiệu:

- `L`: tập dòng ledger chi phí **đã chuẩn hóa** sau dedup, mỗi dòng có `source_line_id` duy nhất;
- `t_i`: `effective_at_utc` của dòng `i`;
- `c_i`: đồng tiền gốc của dòng;
- `a_i`: **signed net cost** trong tiền gốc (điều chỉnh hoàn tiền có thể âm);
- `R_{d,c}`: số **VND cho 1 đơn vị tiền c** theo rate table được khóa cho reporting day `d`;
- `d=2026-12-11` là ngày kinh doanh Việt Nam.

Với đầu và cuối ngày UTC tương ứng `T_d` và `T_{d+1}`:

\[
\boxed{\mathrm{SpendVND}(d;\mathrm{as\_of})
=\sum_{i\in L}
\mathbf{1}\{T_d\le t_i<T_{d+1}\}
\mathbf{1}\{\mathrm{posted\_at}_i\le\mathrm{as\_of}\}
a_iR_{d,c_i}}.
\]

**Điều kiện quan trọng:** snapshot đã bao gồm mọi correction hợp lệ theo quy tắc cuối cùng của các source-day liên quan. Nếu nền tảng chưa chốt, chỉ số phải có trạng thái **PROVISIONAL** chứ không tự coi là FINAL.

### 2.3. Các công thức nhầm phổ biến

```text
SAI: 100 USD + 5.000 JPY = 5.100 "tiền".
  → Hai đơn vị không thể cộng trực tiếp.

SAI: SUM(spend WHERE account_date = '2026-12-11')
  → Không phải ngày kinh doanh Việt Nam, nếu account TZ khác.

SAI: ngày có payment/settlement = ngày delivery.
  → Thanh toán hóa đơn khác thời điểm tạo media spend.

SAI: SUM(mọi snapshot đã tải cho cùng daily row).
  → Snapshot 1 và snapshot 2 thường là CÙNG một số được cập nhật.

SAI: B06 adjustment đăng ngày 14/12 → toàn bộ -500 JPY ở 14/12.
  → Nếu mục tiêu là cost by service date, dùng ngày hiệu lực
    của khoản đã sửa, không dùng ngày posted_at để phân bổ.
```

## 3. Múi giờ: chuyển timestamp trước rồi mới lấy ngày

### 3.1. Ngày 11/12 của Việt Nam nằm ở UTC nào?

Việt Nam sử dụng `Asia/Ho_Chi_Minh`, ở ngày ví dụ là **UTC+07:00**. Vì vậy:

```text
Business-day VN:
  2026-12-11 00:00:00 Asia/Ho_Chi_Minh
      = 2026-12-10 17:00:00 UTC.

Business-day VN kế tiếp:
  2026-12-12 00:00:00 Asia/Ho_Chi_Minh
      = 2026-12-11 17:00:00 UTC.

Khoảng phải lọc:
  [2026-12-10T17:00:00Z, 2026-12-11T17:00:00Z).
```

Sự kiện đúng tại **17:00:00 UTC ngày 11/12** đã là **00:00:00 ngày 12/12** ở Việt Nam, nên **ngoài** khoảng ngày 11/12. Chọn khoảng nửa mở `[start,end)` để không trùng một giây giữa hai ngày.

Với quy tắc tổng quát:

\[
\mathrm{business\_date}_i
=\mathrm{DATE}\left(\mathrm{convert\_tz}(t_i,\ \texttt{Asia/Ho\_Chi\_Minh})\right).
\]

Phải **chuyển đổi timestamp với timezone gắn kèm**, rồi mới lấy ngày; không làm `DATE(timestamp_utc)` trước, vì sau khi cắt phần giờ sẽ không thể sửa ngày tại vùng giờ khác bằng phép cộng đơn giản.

### 3.2. Hai account có hai kiểu “ngày hôm nay”

Ở tháng 12/2026 trong ví dụ:

| Account | IANA timezone | UTC offset tại ngày ví dụ | Tiền nguồn |
|:--|:--|:--|:--|
| **AlphaAds** | `America/Los_Angeles` | **UTC−08:00**, giờ chuẩn PST | **USD** |
| **BetaAds** | `Asia/Tokyo` | **UTC+09:00**, JST | **JPY** |
| **Doanh nghiệp** | `Asia/Ho_Chi_Minh` | **UTC+07:00** | **VND** |

Ví dụ:

```text
AlphaAds ở Los Angeles:
  2026-12-10 17:30 PST
    = 2026-12-11 01:30 UTC
    = 2026-12-11 08:30 Việt Nam.
  Account day = 10/12, business day = 11/12.

BetaAds ở Tokyo:
  2026-12-12 00:15 JST
    = 2026-12-11 15:15 UTC
    = 2026-12-11 22:15 Việt Nam.
  Account day = 12/12, business day = 11/12.
```

Do đó, muốn thu đủ chi phí ngày 11/12 Việt Nam, có thể cần dữ liệu account-day **10/12 và 11/12 ở Los Angeles**, cùng account-day **11/12 và 12/12 ở Tokyo**. Nếu chỉ tải file account-day “2026-12-11” từ cả hai nguồn thì **không đủ**.

### 3.3. Không dùng offset cố định thay tên vùng giờ

`America/Los_Angeles` **không luôn bằng UTC−08**: có giai đoạn daylight saving time, offset có thể là **UTC−07**. Ở ngày chuyển DST, một giờ local có thể:

- **Không tồn tại** (đồng hồ nhảy tới);
- **Xảy ra hai lần** (đồng hồ lùi, ví dụ 01:30 có thể ứng với hai UTC instant khác nhau).

Vì vậy dữ liệu chuẩn nên có **UTC timestamp hoặc ISO 8601 với offset** và **IANA timezone** của tài khoản. Không tự suy ra UTC từ chuỗi `2026-11-01 01:30` Los Angeles khi thiếu offset/sequence. Trong ví dụ tháng 12, offset minh họa cố định **chỉ cho đúng các dòng ví dụ**.

### 3.4. Native account day không phải UTC day

Một nền tảng quảng cáo có thể phát hành báo cáo theo **account local day**, một endpoint API khác theo **UTC**, và báo cáo billing theo **invoice date**. Phải lưu `source_date_definition`/`report_timezone` ở cấp **endpoint và tài khoản**, không suy từ tên vendor một cách máy móc.

Nếu API chỉ trả **tổng chi phí theo ngày tài khoản**, không kèm giờ hoặc phân bổ nhỏ hơn ngày, **không thể tái phân bổ chính xác** thành ngày Việt Nam. Không lấy `1/24` mỗi giờ hoặc “dịch nguyên một ngày” như thể đã có bằng chứng chi phí phân phối đều. Có thể:

- Yêu cầu export theo giờ, event-level cost ledger hoặc breakdown UTC hợp lệ;
- Đổi hợp đồng KPI sang **account-local calendar day**, báo các nền tảng có ngày khác nhau;
- Nếu buộc phải ước lượng, gắn nhãn **ESTIMATED** với phân phối trong ngày đã được kiểm chứng và độ bất định.

## 4. Khóa quy tắc “ngày chốt” cho từng nền tảng

**Các chính sách dưới đây hoàn toàn giả định cho bài học; không phải lịch chốt thật của Meta, Google, TikTok hay một nền tảng cụ thể.**

| Nền tảng giả định | Cơ sở ngày nguồn | Quy tắc chốt sổ giả định | Nghĩa khi báo cáo |
|:--|:--|:--|:--|
| **AlphaAds** | Ngày của account `America/Los_Angeles` | **D+2, 09:00 local** | Account-day D chỉ được coi FINAL sau 09:00 của ngày D+2 ở Los Angeles. |
| **BetaAds** | Ngày của account `Asia/Tokyo` | **D+3, 12:00 local** | Account-day D FINAL sau 12:00 của ngày D+3 tại Tokyo; correction về D trước mốc này phải được phản ánh. |

Thời điểm chốt là **instant timezone-aware**, không chỉ chuỗi “D+2”. Cần chuyển instant chốt ấy sang UTC để so với `as_of`:

\[
\text{source\_day\_final}
=\mathbf{1}\{\mathrm{as\_of}\ge\mathrm{close\_at\_utc}\}.
\]

**Snapshot chính:** `2026-12-15 12:00:00 UTC`. Trong bộ ví dụ, các source-day liên quan là:

| Source day và nền tảng | Thời điểm close local | Close UTC | Đã chốt tại snapshot? |
|:--|:--|:--|:--|
| AlphaAds **10/12** | 12/12 09:00 PST | **12/12 17:00 UTC** | **Có** |
| AlphaAds **11/12** | 13/12 09:00 PST | **13/12 17:00 UTC** | **Có** |
| BetaAds **11/12** | 14/12 12:00 JST | **14/12 03:00 UTC** | **Có** |
| BetaAds **12/12** | 15/12 12:00 JST | **15/12 03:00 UTC** | **Có** |

Đối với **business day VN 11/12**, chỉ được công bố **FINAL** khi **mọi source-day có thể đóng góp vào ngày này đã chốt** và dữ liệu đã hoàn tất tại snapshot. **Đừng suy rằng mỗi nền tảng luôn chốt muộn giống bảng**; cấu hình phải được version hóa và kiểm theo tài liệu/account setup thực tế.

### 4.1. Vì sao chọn “lấy mọi khoản đã post trước snapshot” chưa đủ?

Giả sử lúc snapshot `2026-12-13 12:00 UTC`, BetaAds có thể còn adjustment về ngày 11/12 hoặc 12/12 theo chính sách. Tổng đã post **chưa bảo đảm cuối cùng**. Kết quả lúc đó phải có:

```text
SpendVND as_of = 2026-12-13 12:00 UTC: PROVISIONAL.
SpendVND as_of = 2026-12-15 12:00 UTC: FINAL,
  nếu mọi nguồn đã đáp ứng chính sách completeness/close.
```

Sau close vẫn có thể có correction bất thường (refund/chargeback, audit). Quy trình phải xác định chính sách **restatement/versioning**: thay giá trị lịch sử với báo cáo “as corrected” hoặc giữ original và phát hành bản điều chỉnh mới, chứ không lặng lẽ đổi số mà không lưu lịch sử.

## 5. Dữ liệu minh họa: 11 dòng chi phí và correction

**Mọi số liệu, nền tảng và tỷ giá ở mục này là giả định.** Hai account phân phối chi phí theo các dòng **signed ledger** đã chuẩn hóa, không phải daily snapshot tổng. `effective_at` là thời điểm phân phối gốc; nguồn thực có thể chỉ hỗ trợ theo giờ/daily, khi đó phải áp dụng giới hạn mục 3.4.

Quy ước: thời gian ở cột “local + offset” đã mang **offset cụ thể**, còn cột “giờ VN” dùng `Asia/Ho_Chi_Minh`. Bảng xếp theo ID để tiện kiểm toán, **không** theo thứ tự thời gian. Các dòng thông thường được nạp sau sự kiện 15 phút; **B06** là adjustment đến muộn.

| ID | Nền tảng | Effective time local có offset | Giờ Việt Nam tương ứng | Account day | Signed cost gốc | Ngày VN **11/12**? |
|:--|:--|:--|:--|:--|--:|:--|
| **A01** | AlphaAds | 10/12 17:30 **−08:00** | **11/12 08:30** | **10/12** | **+100 USD** | **Có** |
| **A02** | AlphaAds | 11/12 01:00 **−08:00** | **11/12 16:00** | 11/12 | **+60 USD** | **Có** |
| **A03** | AlphaAds | 11/12 03:00 **−08:00** | **11/12 18:00** | 11/12 | **+40 USD** | **Có** |
| **A04** | AlphaAds | 11/12 11:00 **−08:00** | **12/12 02:00** | 11/12 | **+30 USD** | **Không** |
| **A05** | AlphaAds | 10/12 08:00 **−08:00** | **10/12 23:00** | 10/12 | **+20 USD** | **Không** |
| **B01** | BetaAds | 11/12 01:00 **+09:00** | **10/12 23:00** | 11/12 | **+1.000 JPY** | **Không** |
| **B02** | BetaAds | 11/12 10:00 **+09:00** | **11/12 08:00** | 11/12 | **+5.000 JPY** | **Có** |
| **B03** | BetaAds | 11/12 23:30 **+09:00** | **11/12 21:30** | 11/12 | **+8.000 JPY** | **Có** |
| **B04** | BetaAds | 12/12 00:15 **+09:00** | **11/12 22:15** | **12/12** | **+2.000 JPY** | **Có** |
| **B05** | BetaAds | 12/12 02:00 **+09:00** | **12/12 00:00** | 12/12 | **+3.000 JPY** | **Không — đúng biên cuối** |
| **B06** | BetaAds | 11/12 23:30 **+09:00**, hiệu lực của **B03** | **11/12 21:30** | **11/12** | **−500 JPY** | **Có** |

**B06** là **một bản điều chỉnh incremental âm** tham chiếu `adjustment_of=B03`, không phải một daily snapshot mới. `posted_at_utc(B06)=2026-12-14 02:00:00Z`, tức **14/12 11:00 JST** — trước close source day 11/12 của BetaAds lúc **14/12 12:00 JST**.

### 5.1. Timestamp UTC để kiểm lại từng dòng

| ID | `effective_at_utc` | `business_date` |
|:--|:--|:--|
| A01 | `2026-12-11T01:30:00Z` | 11/12 |
| A02 | `2026-12-11T09:00:00Z` | 11/12 |
| A03 | `2026-12-11T11:00:00Z` | 11/12 |
| A04 | `2026-12-11T19:00:00Z` | 12/12 |
| A05 | `2026-12-10T16:00:00Z` | 10/12 |
| B01 | `2026-12-10T16:00:00Z` | 10/12 |
| B02 | `2026-12-11T01:00:00Z` | 11/12 |
| B03 | `2026-12-11T14:30:00Z` | 11/12 |
| B04 | `2026-12-11T15:15:00Z` | 11/12 |
| B05 | `2026-12-11T17:00:00Z` | **12/12** |
| B06 | `2026-12-11T14:30:00Z` | 11/12 |

**B06** có **effective time giống B03** là đúng chủ đích: correction sửa giá trị gốc. Muốn kiểm lịch sử “ta biết gì lúc 12/12”, phải lọc thêm `posted_at≤as_of`; muốn biết tiền thuộc ngày dịch vụ nào, xét `effective_at`.

### 5.2. Số tiền của ngày kinh doanh Việt Nam trong từng currency

Chỉ lấy các dòng “Có”:

```text
AlphaAds USD:
  A01 + A02 + A03
  = 100 + 60 + 40
  = 200 USD.

BetaAds JPY:
  B02 + B03 + B04 + B06
  = 5.000 + 8.000 + 2.000 − 500
  = 14.500 JPY.

Số dòng thuộc business day 11/12:
  3 AlphaAds + 4 BetaAds = 7 dòng.
Số dòng ngoài business day:
  A04, A05, B01, B05 = 4 dòng.
Toàn bộ tập kiểm thử: 11 dòng.
```

**Không cộng `200+14.500=14.700` rồi gắn nhãn chi phí.** Hai con số thuộc hai đơn vị tiền khác nhau.

### 5.3. Vì sao “daily spend platform 11/12” bị thiếu?

Cộng **theo native account day**, gồm cả adjustment B06 đã post:

| Nền tảng | Native account day | Dòng được gộp | Tổng tiền nguồn |
|:--|:--|:--|--:|
| AlphaAds | **10/12** | A05, A01 | **120 USD** |
| AlphaAds | **11/12** | A02, A03, A04 | **130 USD** |
| BetaAds | **11/12** | B01, B02, B03, B06 | **13.500 JPY** |
| BetaAds | **12/12** | B04, B05 | **5.000 JPY** |

Nếu analyst chỉ lấy ngày 11/12 của **từng account** thì lấy **130 USD** và **13.500 JPY**, không phải **200 USD** và **14.500 JPY** của ngày 11/12 Việt Nam. Lý do là phải thêm **A01/B04** từ native day khác và loại **A04/B01** nằm ngoài business day.

## 6. Tỷ giá: quy đổi đúng currency, rate date và số học

### 6.1. Hợp đồng tỷ giá quản trị giả định

Doanh nghiệp quyết định dùng một **bảng tỷ giá VND trên một đơn vị nguyên tệ** cho **ngày báo cáo Việt Nam 11/12/2026**, được khóa theo `fx_rate_id=FX-2026-12-11-V1`:

| Reporting day VN | Currency source | Quote direction | Tỷ giá giả định | Ý nghĩa |
|:--|:--|:--|--:|:--|
| **11/12/2026** | **USD** | **VND / 1 USD** | **25.400** | `1 USD = 25.400 VND` trong bộ bài. |
| **11/12/2026** | **JPY** | **VND / 1 JPY** | **170** | `1 JPY = 170 VND` trong bộ bài. |
| **11/12/2026** | **VND** | **VND / 1 VND** | **1** | Tiền báo cáo cơ sở. |

**Đây không phải tỷ giá thị trường thực hoặc tỷ giá kế toán có hiệu lực pháp lý.** Cần chọn nguồn (tài chính, treasury, hợp đồng, nền tảng...), frequency (ngày/tháng), time fixing, business-day/holiday fallback, version và ngày hiệu lực trong dữ liệu thật. Một báo cáo quản trị có thể dùng tỷ giá cố định để so performance, trong khi sổ kế toán dùng tỷ giá giao dịch khác — phải **bridge** khi đối soát, không ép hai hệ thống bằng nhau.

### 6.2. Công thức chuẩn

\[
\mathrm{amount\_vnd}_i
=\mathrm{signed\_amount\_source}_i
\times\mathrm{fx\_vnd\_per\_source\_unit}(d,c_i).
\]

Ở ngày 11/12 Việt Nam:

\[
\begin{aligned}
\mathrm{AlphaVND}
&=200\,\mathrm{USD}\times25.400
=5.080.000\,\mathrm{VND},\\
\mathrm{BetaVND}
&=14.500\,\mathrm{JPY}\times170
=2.465.000\,\mathrm{VND},\\
\mathrm{TotalVND}
&=5.080.000+2.465.000
=\boxed{7.545.000\,\mathrm{VND}}.
\end{aligned}
\]

**Quy tắc tính tiền:** nhân chính xác theo decimal/rate gốc, cộng theo cùng đơn vị **rồi mới làm tròn theo policy**. Nếu làm tròn từng row hoặc từng currency trước khi tổng, chênh vài đồng có thể xuất hiện. Giữ thêm `amount_source`, `amount_vnd_unrounded`, `amount_vnd_reported` và `rounding_policy_version` để biết chênh từ đâu.

### 6.3. “1 JPY = 170 VND” không phải “170 JPY = 1 VND”

Cách ghi quote phải máy kiểm được, không đặt cột chung chung `fx_rate`. Nên có:

```text
base_currency      = VND
source_currency    = JPY
quote_direction    = VND_PER_1_JPY
rate               = 170
rate_day_vn        = 2026-12-11
fx_rate_id         = FX-2026-12-11-V1
status             = LOCKED
```

Nếu nguồn báo `JPY per VND`, trước khi dùng phải đảo đúng:

\[
\mathrm{VND/JPY}=\frac{1}{\mathrm{JPY/VND}}.
\]

Không nhân cả hai chiều hoặc dùng quote theo 100 JPY khi bảng thực dùng 1 JPY. Với đồng tiền có ký hiệu giống nhau (USD/SGD/AUD “$”), chỉ nhận mã ISO 4217 đáng tin — không suy mã từ ký tự tiền tệ trên UI.

## 7. Bridge đối soát: từ “ngày nguồn” sang ngày Việt Nam

### 7.1. Số sai khi lấy cùng nhãn date ở từng platform

Nếu cùng khóa tỷ giá `FX-2026-12-11-V1` để **cô lập sai khác ngày**, phép cộng native account-day **11/12** là:

\[
\begin{aligned}
\mathrm{NaiveNativeDay}_{11/12}
&=130(25.400)+13.500(170)\\
&=3.302.000+2.295.000\\
&=\boxed{5.597.000\ \mathrm{VND}}.
\end{aligned}
\]

**Không được giải thích số 5.597.000 VND thành “doanh nghiệp chi ít hơn”**. Nó được lấy từ **hai tập account-day khác nhau** với tập cần báo theo VN.

### 7.2. Bảng bridge từng khoản

| Bước | Diễn giải | Giá trị điều chỉnh VND | Số dư VND |
|:--|:--|--:|--:|
| 0 | Native day 11/12 cả hai account, đã áp adjustment B06 và cùng FX | — | **5.597.000** |
| 1 | **+A01**: thuộc 10/12 LA nhưng 11/12 VN: `100 USD×25.400` | **+2.540.000** | **8.137.000** |
| 2 | **+B04**: thuộc 12/12 Tokyo nhưng 11/12 VN: `2.000 JPY×170` | **+340.000** | **8.477.000** |
| 3 | **−A04**: thuộc 11/12 LA nhưng 12/12 VN: `30 USD×25.400` | **−762.000** | **7.715.000** |
| 4 | **−B01**: thuộc 11/12 Tokyo nhưng 10/12 VN: `1.000 JPY×170` | **−170.000** | **7.545.000** |

\[
5.597.000+2.540.000+340.000-762.000-170.000
=\boxed{7.545.000}.
\]

**Chênh lệch từ date boundary = +1.948.000 VND**, không phải một “lỗi FX” hoặc chi phí marketing phát sinh thêm.

Ở bridge này, **B06 −500 JPY** đã có trong tổng native day 11/12 **và** business day 11/12, nên **không bị cộng/trừ lần nữa**. Nếu analyst tải bản BetaAds trước correction, sẽ có thêm một sai khác **85.000 VND = 500×170** bên cạnh sai khác múi giờ. Cần tách nguyên nhân thay vì sửa bù thủ công vào một con số chung.

### 7.3. Cross-check toàn bộ 11 dòng trong phạm vi kiểm thử

Tính theo cùng tỷ giá VND để kiểm thử ledger:

| Tập dòng | AlphaAds USD | BetaAds JPY | Tổng VND theo hai currency |
|:--|--:|--:|--:|
| **Tất cả 11 dòng** | **250 USD** | **18.500 JPY** | **9.495.000 VND** |
| **Bốn dòng ngoài 11/12 VN** | **50 USD** | **4.000 JPY** | **1.950.000 VND** |
| **Bảy dòng thuộc 11/12 VN** | **200 USD** | **14.500 JPY** | **7.545.000 VND** |

Điều kiện audit:

\[
9.495.000-1.950.000=7.545.000.
\]

Nhắc lại: đây là **dòng ledger được tạo để kiểm số học**, không phải “chi phí tất cả các ngày” của nền tảng trong thế giới thực.

## 8. Adjustment, refund và daily snapshot: chống cộng trùng

### 8.1. Hai loại nguồn thường bị lẫn

**Incremental ledger** có dòng delta độc lập:

```text
B03  effective_day=11/12 Tokyo  +8.000 JPY
B06  adjustment_of=B03          −500 JPY
Net cost cho phần B03 tại snapshot = 7.500 JPY.
```

**Daily snapshot dạng “new total”** có thể là:

```text
Snapshot 1: day=11/12 Tokyo  total=14.000 JPY (chưa adjustment).
Snapshot 2: day=11/12 Tokyo  total=13.500 JPY (đã adjustment).
```

**Sai:** cộng hai snapshot thành `27.500 JPY`. **Đúng:** chọn snapshot đã chốt theo `account_id + account_day + metric + currency + source_version` hoặc lưu hai **revision** để so chênh `−500 JPY`; **không** coi mỗi snapshot là khoản chi mới.

Khi một API chỉ hỗ trợ daily total, cần lưu `retrieved_at`, `source_as_of`, `finalized_flag`, `revision_id` và khóa duy nhất theo hợp đồng. Nếu muốn tái diễn báo cáo cũ, phải có **bản đã xuất** hoặc lịch sử snapshot, không chỉ ghi đè hiện trạng.

### 8.2. Hai đồng hồ cho một correction

Đối với B06:

```text
effective_at = 2026-12-11T14:30:00Z
  → Chi phí hiệu lực tại business day 11/12 Việt Nam.

posted_at = 2026-12-14T02:00:00Z
  → Hệ thống mới biết correction vào 14/12.

source_close_at = 2026-12-14T03:00:00Z
  → Đến ngay trước giờ khóa ngày 11/12 Tokyo.

snapshot = 2026-12-15T12:00:00Z
  → Bao gồm correction và trạng thái đóng.
```

Nếu báo cáo **`as_of=2026-12-13`**, không có B06 và trạng thái còn **PROVISIONAL**. Nếu báo **as_of 15/12**, có B06. **Chênh theo snapshot không phải chỉ số tăng/giảm chi tiêu của người dùng vào ngày 14/12**.

### 8.3. Adjustment có thể thuộc những lớp khác nhau

| Adjustment | Cách xử lý hợp lý | Điều cần xác minh |
|:--|:--|:--|
| **Refund/invalid traffic credit** | Dòng âm trả về ngày phân phối bị sửa, nếu hợp đồng là spend by service date. | Có `adjustment_of` hoặc service period đáng tin không? |
| **Billing-only credit** | Có thể chỉ ở sổ thanh toán/billing, không giảm `delivered spend`. | Chính sách KPI: media cost before/after credit? |
| **FX revaluation** | Bridge tỷ giá riêng; không sửa currency amount gốc. | Nguồn tỷ giá và thời điểm định giá. |
| **Tax/fee invoice** | Lớp hóa đơn/finance, không tự gộp vào media spend. | Thuế/phí được hoàn hay tính vào chi phí theo policy? |
| **Currency correction** | Thay thế có phiên bản hoặc bút toán signed reversal đúng currency. | Không tạo gấp đôi cùng giao dịch. |

Nếu không xác định được `effective_at` của adjustment, **không tự gán ngược** vào ngày doanh thu mong muốn. Đánh dấu `UNALLOCATED_ADJUSTMENT`, đưa vào bridge kiểm soát và yêu cầu nguồn dữ liệu giải thích.

## 9. Trạng thái báo cáo: FINAL, PROVISIONAL, DATA_ISSUE

### 9.1. Bốn điều kiện để gọi FINAL

Ngày doanh nghiệp `d` có thể được khóa khi:

1. **Đủ phạm vi thời gian**: có mọi dòng ledger có `effective_at_utc` thuộc `[T_d,T_{d+1})`, kể cả account-day của các ngày kế bên.
2. **Source-day liên quan đã chốt**: các ngày account-local cắt qua cửa sổ doanh nghiệp đã qua cutoff theo version của từng account.
3. **Adjustment/completeness đạt**: tất cả bản sửa hợp lệ được tiếp nhận tới snapshot và watermark từ các nguồn đã đạt chính sách.
4. **FX rate đã khóa và QA thông qua**: chỉ dùng currency/rate version xác định, không null/multiple rates và chênh bridge được giải thích.

**FINAL chỉ là định nghĩa vận hành**, không đảm bảo sổ sẽ không bao giờ có retrospective adjustment. Nếu sau FINAL xuất hiện correction được chấp nhận, phải làm **restatement có version** hoặc điều chỉnh tại kỳ kế toán, theo chính sách và thông báo cho người dùng dashboard.

### 9.2. Một logic điều khiển thực hành

```text
Source incomplete / chưa qua close:
  status=PROVISIONAL.
  Vẫn có thể hiển thị spend as-of, nhưng gắn nhãn.

Source complete + FX locked + kiểm QA đạt:
  status=FINAL.
  Lưu snapshot_id, metric_version, fx_rate_id.

Phát hiện thiếu account/currency, xung đột ID,
  dữ liệu âm không có lý do, hoặc source API lỗi:
  status=DATA_ISSUE.
  Không dùng con số cho quyết định tăng/giảm ngân sách
  cho tới khi giải quyết hoặc công bố giới hạn.
```

### 9.3. Khóa theo nguồn và ngày nào?

**Business day 11/12 VN** bao trùm nhiều native day. Ở ví dụ:

- AlphaAds cần **native 10/12 và 11/12**;
- BetaAds cần **native 11/12 và 12/12**.

Ngày báo cáo chỉ FINAL khi **tập ngày nguồn có khả năng giao nhau với cửa sổ VN** đạt chốt. **Không chỉ kiểm source-day 11/12** vì có A01 và B04 đến từ hai native day kế bên.

Nếu ngày chốt nền tảng có DST hoặc cutoffs ngày lễ, tính **close_at** từ lịch zone-aware chính xác; không cộng cứng `2×24h` từ UTC đầu source-day rồi mặc định bằng “D+2 09:00 local”.

## 10. Media spend, invoice, cash và hiệu quả kênh không phải một chỉ số

### 10.1. Chi phí phát sinh khác tiền đã trả

Nền tảng có thể xuất:

| Lớp | Ví dụ | Phù hợp cho câu hỏi nào? |
|:--|:--|:--|
| **Delivery media cost** | Cost phục vụ quảng cáo theo service/effective date | Đánh giá hiệu quả quảng cáo theo ngày. |
| **Platform billing adjustment** | Refund/credit theo chính sách | Đối soát cost thực phải chịu hoặc quyết toán. |
| **Invoice amount** | Media cost + fee − discount + tax tùy hợp đồng | Đối chiếu hóa đơn và công nợ. |
| **Cash payment** | Khoản debit từ ngân hàng/ví, có thể trả trước hoặc theo ngưỡng | Cash flow và phải trả, không đo cost delivery từng ngày. |

Một phép cộng **minh họa thuần số học**, không hàm ý quy định thuế thực tế:

```text
Media spend theo ngày VN (net, trước invoice-only tax):
  7.545.000 VND.

Nếu giả định hóa đơn có 10% phụ thu/thuế minh họa
trên đúng cơ sở 7.545.000 VND và không có fee khác:
  754.500 VND.

Invoice-like total giả định:
  7.545.000 + 754.500 = 8.299.500 VND.
```

**Không coi 754.500 VND là VAT thực tế của một nền tảng tại Việt Nam.** Cơ sở chịu thuế, bản chất có được khấu trừ, tỷ giá hóa đơn, kỳ hóa đơn và phí pháp lý cần lấy từ hợp đồng/chính sách kế toán/tư vấn phù hợp. Ngay cả khi số hóa đơn khác media spend, cả hai có thể **đúng** cho **hai thước đo khác nhau**.

### 10.2. Khi báo CPA, CPC, ROAS phải đồng nhất quần thể

Với `SpendVND=7.545.000` đã đối soát, nếu **giả sử** trong cùng hợp đồng chiến dịch và cửa sổ attribution đủ hạn có **150 lead hợp lệ được phân bổ cho đúng tập kênh này**, thì:

\[
\mathrm{CPL}=\frac{7.545.000}{150}
=50.300\ \mathrm{VND/lead}.
\]

**Nhưng** con số 150 chỉ là một tình huống bổ sung, không nằm trong 11 dòng ledger và **chưa được kiểm chứng**. Nếu lead được ghi theo **ngày conversion** còn spend theo **ngày delivery**, hoặc một người bị hai nền tảng gán cùng một conversion, CPL/ROAS có thể không so sánh được.

Để liên kết với hiệu quả:

- Lưu **đúng attribution window/model/version**, cross-device identity và conversion lag;
- Không cộng gộp conversion mỗi vendor rồi mặc định de-duplicated trên toàn hệ thống;
- Tách ROAS theo **gross revenue** khỏi profitability theo contribution margin, refunds, costs;
- Với thử nghiệm tăng ngân sách, đo **incremental outcome/lift** thay vì chỉ dùng attributed ROAS;
- Khóa FX policy và time basis của cả cost và revenue hoặc trình bày bridge nếu khác.

**Chênh lệch spend do timezone có thể làm CPA/ROAS biến động giả** ngay cả khi traffic và hành vi người dùng không đổi. Vì vậy đối soát cost **đi trước** kết luận kênh hiệu quả hơn/kém đi.

## 11. Thiết kế bảng dữ liệu để mỗi đồng chi phí có thể truy vết

### 11.1. Bảng ledger chuẩn theo chi phí nguồn

Một dòng nên có:

| Nhóm | Trường | Ý nghĩa và điều kiện |
|:--|:--|:--|
| **Định danh** | `platform_id, ad_account_id, source_line_id` | Khóa nghiệp vụ để chống duplicate, không dùng duy nhất campaign name. |
| **Khoản chi** | `signed_amount_source, source_currency` | Signed incremental amount, ISO 4217, độ chính xác gốc. |
| **Thời gian nguồn** | `effective_at_utc, account_timezone, native_account_date` | Thời điểm chi phí thuộc dịch vụ nào; account timezone có version. |
| **Thời gian ghi sổ** | `posted_at_utc, ingested_at_utc, source_as_of` | Có thể biết khoản sửa từ lúc nào, kiểm late arrival. |
| **Adjustment** | `adjustment_of, adjustment_type, ledger_version` | Phân biệt correction với daily total thay thế. |
| **Phạm vi** | `campaign_id, ad_group_id, cost_type` | Để gộp đúng channel và loại phí, tránh join nhân dòng. |
| **Ngày chuẩn** | `business_date, reporting_timezone` | Ngày phân tích doanh nghiệp, tính **sau** chuyển timestamp. |
| **FX** | `fx_rate_id, quote_direction, fx_rate_day, vnd_per_unit` | Rate có nguồn, được khóa và không dùng sai chiều. |
| **Trạng thái** | `source_close_at_utc, finalization_status, qa_flags` | Biết bản số liệu có đủ trưởng thành để ra quyết định hay không. |

**Không tạo một bảng wide có mỗi tháng một cột “spend” từ nhiều nền tảng nhưng không kèm nguồn và đơn vị.** Một quan hệ cấp ledger dễ kiểm toán hơn vì có thể gom lại theo ngày/kênh và cũng có thể giải thích dòng correction.

### 11.2. Thứ tự xử lý đáng tin

```mermaid
flowchart TD
    A["Tải nguồn và lưu raw snapshot có version"] --> B["Đối chiếu schema, account TZ, currency"]
    B --> C["Chuẩn hóa effective_at_utc, posted_at"]
    C --> D["Dedup line ID và xử lý revision/adjustment"]
    D --> E["Tính native day và VN business day từ UTC"]
    E --> F["Lọc business-day window [start,end)"]
    F --> G["Join FX locked theo date + currency + rate version"]
    G --> H["Tính signed VND bằng decimal và tổng hợp"]
    H --> I["Bridge native daily và kiểm close/completeness"]
    I --> J["Gắn FINAL/PROVISIONAL/DATA_ISSUE và lưu snapshot"]
```

Tại mỗi bước, giữ một bảng **control totals**:

```text
1) RAW: số dòng, native currency totals, extract_at.
2) CANONICAL: số dòng sau dedup, IDs trùng/xung đột.
3) INCLUDED: rows thuộc business day và đủ as-of.
4) EXCLUDED: rows khác business day với lý do thời gian.
5) FX: số rate missing/multiple, đúng quote direction.
6) FINANCE BRIDGE: media cost → invoice/settlement,
   nếu cần, KHÔNG ép khác loại metric bằng nhau.
7) FINALIZATION: source days cần đóng; max close_at_utc.
```

### 11.3. Invariant cần kiểm

Khi cùng **currency và đúng tập dòng**:

\[
\text{All source amount}
=\text{Included source amount}
+\text{Excluded source amount}.
\]

Khi đã quy VND bằng **cùng rate policy**:

\[
\mathrm{VND}_{\mathrm{all}}
=\mathrm{VND}_{\mathrm{included}}
+\mathrm{VND}_{\mathrm{excluded}}.
\]

Với bảng trong bài:

```text
11 dòng nguồn, 7 dòng thuộc 11/12 VN, 4 dòng ngoài.

USD: all 250 = included 200 + excluded 50.
JPY: all 18.500 = included 14.500 + excluded 4.000.

VND all      = 9.495.000.
VND included = 7.545.000.
VND excluded = 1.950.000.
```

**Lỗi dấu âm:** nếu cộng tuyệt đối mọi khoản, `B06=-500 JPY` sẽ bị biến thành chi phí dương và tổng BetaAds thành **15.500 JPY** thay vì **14.500 JPY**. Hãy giữ dấu và `adjustment_type`; không dùng `ABS(amount)` để “làm sạch” dữ liệu.

## 12. Python/pandas: đối soát 11 dòng theo hai múi giờ, FX và close

Đoạn Python dưới đây **tự chứa**, tạo đúng bảng giả định ở mục 5, dùng:

- `zoneinfo.ZoneInfo` để kiểm offset IANA so với ISO timestamp có offset;
- `Decimal` cho giá trị tiền, tránh các sai khác dấu phẩy động khi đối soát;
- `pandas.Timestamp` aware UTC để đưa sự kiện về **ngày Việt Nam**;
- Một bảng cấu hình **nền tảng → currency, timezone, close schedule**;
- Một bảng `fx_rate_id` đã khóa cho ngày báo cáo;
- Kiểm native day và close theo **ngày lịch của từng timezone**, không cộng cứng số giờ UTC;
- `assert` cho các tổng và bridge.

**Mã chỉ để người học tự chạy, chưa được thực thi trong giai đoạn biên soạn Worker.** Cần môi trường Python có `pandas`, và cơ sở dữ liệu timezone IANA đầy đủ (`tzdata` nếu hệ điều hành yêu cầu).

```python
from datetime import date, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import pandas as pd

TARGET_DAY = date(2026, 12, 11)
REPORT_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
SNAPSHOT = pd.Timestamp("2026-12-15T12:00:00Z")
FX_VERSION = "FX-2026-12-11-V1"

# Tất cả tên và close schedules đều giả định, KHÔNG phải
# thông tin về quy tắc chính thức của vendor nào.
PLATFORMS = {
    "AlphaAds": {
        "tz": "America/Los_Angeles",
        "currency": "USD", "lag_days": 2, "close_hour": 9,
    },
    "BetaAds": {
        "tz": "Asia/Tokyo",
        "currency": "JPY", "lag_days": 3, "close_hour": 12,
    },
}
FX_VND_PER_UNIT = {
    "USD": Decimal("25400"),
    "JPY": Decimal("170"),
}

# Ledger các khoản tăng/giảm thực; mỗi dòng có ID riêng.
# Cột thứ 3 là ISO-8601 có UTC offset cụ thể.
source = [
    ("A01", "AlphaAds", "2026-12-10T17:30:00-08:00",
     "100.00", None),
    ("A02", "AlphaAds", "2026-12-11T01:00:00-08:00",
     "60.00", None),
    ("A03", "AlphaAds", "2026-12-11T03:00:00-08:00",
     "40.00", None),
    ("A04", "AlphaAds", "2026-12-11T11:00:00-08:00",
     "30.00", None),
    ("A05", "AlphaAds", "2026-12-10T08:00:00-08:00",
     "20.00", None),
    ("B01", "BetaAds", "2026-12-11T01:00:00+09:00",
     "1000", None),
    ("B02", "BetaAds", "2026-12-11T10:00:00+09:00",
     "5000", None),
    ("B03", "BetaAds", "2026-12-11T23:30:00+09:00",
     "8000", None),
    ("B04", "BetaAds", "2026-12-12T00:15:00+09:00",
     "2000", None),
    ("B05", "BetaAds", "2026-12-12T02:00:00+09:00",
     "3000", None),
    ("B06", "BetaAds", "2026-12-11T23:30:00+09:00",
     "-500", "B03"),
]
rows = []
for line_id, platform, effective_iso, amount_text, adjustment_of in source:
    policy = PLATFORMS[platform]
    local_with_offset = pd.Timestamp(effective_iso)
    effective_utc = local_with_offset.tz_convert("UTC")
    local_iana = effective_utc.tz_convert(ZoneInfo(policy["tz"]))

    # Chặn lỗi mùa DST: offset ISO phải khớp zone IANA tại instant.
    assert local_with_offset.utcoffset() == local_iana.utcoffset()
    native_day = local_iana.date()
    business_day = effective_utc.tz_convert(REPORT_TZ).date()
    assert str(native_day) == effective_iso[:10]

    # posted_at khác effective_at ở correction B06.
    posted_utc = (
        pd.Timestamp("2026-12-14T02:00:00Z")
        if line_id == "B06"
        else effective_utc + pd.Timedelta(minutes=15)
    )

    # D+N tính bằng NGÀY LỊCH local, sau đó mới localize.
    close_day = native_day + timedelta(days=policy["lag_days"])
    close_naive = pd.Timestamp(
        f"{close_day.isoformat()} "
        f"{policy['close_hour']:02d}:00:00"
    )
    close_utc = close_naive.tz_localize(
        ZoneInfo(policy["tz"])
    ).tz_convert("UTC")

    amount_source = Decimal(amount_text)
    currency = policy["currency"]
    amount_vnd = amount_source * FX_VND_PER_UNIT[currency]
    rows.append({
        "line_id": line_id,
        "platform": platform,
        "currency": currency,
        "effective_at_utc": effective_utc,
        "posted_at_utc": posted_utc,
        "native_day": native_day,
        "business_day": business_day,
        "close_at_utc": close_utc,
        "adjustment_of": adjustment_of,
        "amount_source": amount_source,
        "fx_rate_id": FX_VERSION,
        "vnd_per_unit": FX_VND_PER_UNIT[currency],
        "amount_vnd": amount_vnd,
    })

ledger = pd.DataFrame(rows)
assert len(ledger) == 11
assert ledger["line_id"].is_unique
assert set(ledger["platform"]) == set(PLATFORMS)
assert set(ledger["currency"]) == {"USD", "JPY"}
assert ledger.loc[
    ledger["line_id"].eq("B06"), "adjustment_of"
].iloc[0] == "B03"

# Một source ngày chưa chốt → phải báo PROVISIONAL, không
# lờ đi vì đã có một số dòng được nạp.
assert ledger["posted_at_utc"].le(SNAPSHOT).all()
assert ledger["close_at_utc"].le(SNAPSHOT).all()
assert ledger["fx_rate_id"].eq(FX_VERSION).all()

# Dùng một hàm cộng Decimal, không bắt pandas float hóa tiền.
def total_decimal(values):
    return sum(values, Decimal("0"))

included = ledger.loc[
    ledger["business_day"].eq(TARGET_DAY)
    & ledger["posted_at_utc"].le(SNAPSHOT)
].copy()
excluded = ledger.loc[
    ~ledger["business_day"].eq(TARGET_DAY)
].copy()

assert len(included) == 7
assert len(excluded) == 4
assert set(included["line_id"]) == {
    "A01", "A02", "A03", "B02", "B03", "B04", "B06"
}
assert set(excluded["line_id"]) == {
    "A04", "A05", "B01", "B05"
}

usd = total_decimal(
    included.loc[included.currency.eq("USD"), "amount_source"]
)
jpy = total_decimal(
    included.loc[included.currency.eq("JPY"), "amount_source"]
)
total_vnd = total_decimal(included["amount_vnd"])
assert usd == Decimal("200.00")
assert jpy == Decimal("14500")
assert total_vnd == Decimal("7545000")

# Native 11/12 nhưng KHÔNG phải business 11/12.
native_11 = ledger.loc[
    ledger["native_day"].eq(TARGET_DAY)
].copy()
native_usd = total_decimal(
    native_11.loc[native_11.currency.eq("USD"), "amount_source"]
)
native_jpy = total_decimal(
    native_11.loc[native_11.currency.eq("JPY"), "amount_source"]
)
naive_vnd = total_decimal(native_11["amount_vnd"])
assert native_usd == Decimal("130.00")
assert native_jpy == Decimal("13500")
assert naive_vnd == Decimal("5597000")

# Bridge theo source_line_id, giữ nguyên FX version.
by_id = ledger.set_index("line_id")["amount_vnd"]
bridge = (
    naive_vnd + by_id["A01"] + by_id["B04"]
    - by_id["A04"] - by_id["B01"]
)
assert bridge == Decimal("7545000")
assert bridge-naive_vnd == Decimal("1948000")

# Cross-check all ledger vs included/excluded.
all_vnd = total_decimal(ledger["amount_vnd"])
excluded_vnd = total_decimal(excluded["amount_vnd"])
assert all_vnd == Decimal("9495000")
assert excluded_vnd == Decimal("1950000")
assert all_vnd-excluded_vnd == total_vnd
assert total_decimal(
    ledger.loc[ledger.currency.eq("USD"), "amount_source"]
) == Decimal("250.00")
assert total_decimal(
    ledger.loc[ledger.currency.eq("JPY"), "amount_source"]
) == Decimal("18500")

print("Source/native 11/12:", native_usd, "USD +",
      native_jpy, "JPY =", naive_vnd, "VND")
print("VN business 11/12:", usd, "USD +", jpy,
      "JPY =", total_vnd, "VND")
print("Bridge difference:", bridge-naive_vnd, "VND")
print("Finalization: FINAL, as_of", SNAPSHOT)
print(included[[
    "line_id", "effective_at_utc", "native_day",
    "business_day", "amount_source", "currency", "amount_vnd"
]].to_string(index=False))
```

### 12.1. Những gì code trên có thể và không thể chứng minh

**Có thể xác minh bằng mẫu giả định:** chuyển UTC/timezone đúng, source-day khác business-day, chốt D+2/D+3 theo local, correction B06 đã post, chuyển USD/JPY sang VND, signed sums và bridge đủ số.

**Chưa xác minh nguồn thật:** tên endpoint, format currency/FX, late adjustments sau cutoff, mức độ chi tiết theo giờ, phí hóa đơn, mức độ đầy đủ giao dịch, trạng thái tài khoản bị khóa hoặc chiến dịch trùng ID. Chỉ dùng kết quả khi **source contract** và control totals thực đã được duyệt.

**Tác động của làm tròn:** `Decimal` có ý nghĩa vì tiền tài chính cần kiểm toán. Nếu dữ liệu input vốn đã bị API làm tròn số tiền nguồn theo ngày, dùng Decimal không khôi phục được độ chính xác đã mất; phải công bố tolerances và đối chiếu với nguồn cao hơn.

### 12.2. Test biên được khuyến nghị bổ sung

Trước khi đưa code vào sản xuất, thêm unit tests:

- Event **đúng đầu ngày** VN: `2026-12-10T17:00:00Z` **phải được tính** cho 11/12.
- Event **đúng cuối ngày** VN: `2026-12-11T17:00:00Z` **không được tính** cho 11/12.
- Event local 01:30 xảy ra hai lần khi Los Angeles **fall-back DST** có offset rõ ràng.
- Correction có `posted_at>as_of` **không được tính** trong snapshot cũ, dù effective day thuộc kỳ.
- Hai revision của cùng **daily snapshot** phải chọn bản mới theo version, không cộng hai total.
- Dòng currency không có FX rate hoặc FX quote trái chiều phải **fail**, không điền 1 tùy tiện.
- Source-day có close ở tương lai hoặc watermark chưa đạt phải **PROVISIONAL**.
- Tỷ giá có nhiều phiên bản cùng `date+currency` phải chọn `fx_rate_id`, không many-to-many join làm nhân tiền.

## 13. R cơ bản: kiểm bản ghi UTC, quy đổi local day và cộng VND

Trong R, cách đơn giản và an toàn là đưa nguồn vào **UTC chuẩn** trước (như bảng `effective_at_utc` ở mục 5.1), rồi dùng **timezone IANA** để lấy ngày native và ngày Việt Nam. Đoạn code sau dùng **base R** và bảng cố định giả định; không cần kết nối API hay chạy truy vấn.

```r
snapshot <- as.POSIXct(
  "2026-12-15 12:00:00",
  format="%Y-%m-%d %H:%M:%S", tz="UTC"
)
target <- "2026-12-11"

ledger <- data.frame(
  id=c(
    "A01","A02","A03","A04","A05",
    "B01","B02","B03","B04","B05","B06"
  ),
  platform=c(rep("AlphaAds",5),rep("BetaAds",6)),
  utc_text=c(
    "2026-12-11 01:30:00",
    "2026-12-11 09:00:00",
    "2026-12-11 11:00:00",
    "2026-12-11 19:00:00",
    "2026-12-10 16:00:00",
    "2026-12-10 16:00:00",
    "2026-12-11 01:00:00",
    "2026-12-11 14:30:00",
    "2026-12-11 15:15:00",
    "2026-12-11 17:00:00",
    "2026-12-11 14:30:00"
  ),
  source_amount=c(
    100,60,40,30,20,
    1000,5000,8000,2000,3000,-500
  ),
  stringsAsFactors=FALSE
)
ledger$effective_utc <- as.POSIXct(
  ledger$utc_text,
  format="%Y-%m-%d %H:%M:%S",
  tz="UTC"
)
stopifnot(
  nrow(ledger)==11,
  !anyDuplicated(ledger$id),
  !anyNA(ledger$effective_utc)
)

# Tên IANA và chính sách chốt là GIẢ ĐỊNH BÀI HỌC.
platform_tz <- c(
  AlphaAds="America/Los_Angeles",
  BetaAds="Asia/Tokyo"
)
currency <- c(AlphaAds="USD",BetaAds="JPY")
vnd_per_unit <- c(USD=25400,JPY=170)
close_lag <- c(AlphaAds=2L,BetaAds=3L)
close_hour <- c(AlphaAds=9L,BetaAds=12L)

ledger$currency <- unname(currency[ledger$platform])
ledger$business_day <- format(
  ledger$effective_utc, format="%Y-%m-%d",
  tz="Asia/Ho_Chi_Minh"
)
ledger$native_day <- vapply(
  seq_len(nrow(ledger)), function(i) {
    format(
      ledger$effective_utc[i],
      format="%Y-%m-%d",
      tz=unname(platform_tz[ledger$platform[i]])
    )
  }, character(1)
)

# Đóng nguồn D+N theo ngày local, không theo 2*24h từ UTC.
close_seconds <- vapply(
  seq_len(nrow(ledger)), function(i) {
    p <- ledger$platform[i]
    next_day <- as.Date(ledger$native_day[i]) +
      unname(close_lag[p])
    local_close <- sprintf(
      "%s %02d:00:00", as.character(next_day),
      unname(close_hour[p])
    )
    as.numeric(as.POSIXct(
      local_close, format="%Y-%m-%d %H:%M:%S",
      tz=unname(platform_tz[p])
    ))
  }, numeric(1)
)
ledger$close_at_utc <- as.POSIXct(
  close_seconds, origin="1970-01-01", tz="UTC"
)

# B06 posted muộn, mọi dòng khác được post sau 15 phút.
ledger$posted_at_utc <- ledger$effective_utc + 15*60
ledger$posted_at_utc[ledger$id=="B06"] <- as.POSIXct(
  "2026-12-14 02:00:00",
  format="%Y-%m-%d %H:%M:%S", tz="UTC"
)
stopifnot(
  all(ledger$posted_at_utc <= snapshot),
  all(ledger$close_at_utc <= snapshot)
)

# Đơn vị VND/1 source currency, rate chung của business day.
ledger$amount_vnd <- ledger$source_amount *
  unname(vnd_per_unit[ledger$currency])
stopifnot(!anyNA(ledger$amount_vnd))

included <- ledger[
  ledger$business_day==target &
  ledger$posted_at_utc <= snapshot, ]
excluded <- ledger[ledger$business_day!=target, ]
native11 <- ledger[ledger$native_day==target, ]
stopifnot(
  nrow(included)==7,
  nrow(excluded)==4,
  setequal(included$id,
           c("A01","A02","A03","B02","B03","B04","B06")),
  setequal(excluded$id,
           c("A04","A05","B01","B05"))
)

# Những con số là số nguyên VND, đủ chính xác ở bộ ví dụ.
usd <- sum(included$source_amount[included$currency=="USD"])
jpy <- sum(included$source_amount[included$currency=="JPY"])
net_vnd <- sum(included$amount_vnd)
native_usd <- sum(
  native11$source_amount[native11$currency=="USD"]
)
native_jpy <- sum(
  native11$source_amount[native11$currency=="JPY"]
)
naive_vnd <- sum(native11$amount_vnd)
stopifnot(
  usd==200, jpy==14500, net_vnd==7545000,
  native_usd==130, native_jpy==13500,
  naive_vnd==5597000
)

val <- setNames(ledger$amount_vnd, ledger$id)
bridge <- naive_vnd +
  val[["A01"]] + val[["B04"]] -
  val[["A04"]] - val[["B01"]]
stopifnot(
  bridge==7545000,
  bridge-naive_vnd==1948000,
  sum(ledger$amount_vnd)==9495000,
  sum(excluded$amount_vnd)==1950000,
  sum(ledger$amount_vnd)==
    sum(included$amount_vnd)+sum(excluded$amount_vnd)
)
cat("Native 11/12 VND:",naive_vnd,"\n")
cat("Business VN 11/12 VND:",net_vnd,"\n")
cat("Bridge diff:",bridge-naive_vnd,"\n")
print(included[,c(
  "id","platform","native_day","business_day",
  "source_amount","currency","amount_vnd"
)])
```

**R là minh họa logic**: trên Windows cần cài môi trường xử lý timezone có IANA zone database phù hợp. Với dữ liệu tiền có phần thập phân nhỏ, dùng package hỗ trợ decimal hoặc đơn vị nhỏ nhất đã định; **không** xem phép tính số thực double trong bài có thể thay thế hệ thống kế toán precision cao.

## 14. SQL/PostgreSQL: một truy vấn đối soát có thể tự tái tạo

Khi hệ thống có chi phí theo dòng hoặc theo giờ với `effective_at_utc`, SQL có thể triển khai quy tắc ngay tại kho dữ liệu. Ví dụ sau **tự chứa bảng giả định qua `VALUES`** và cần PostgreSQL hỗ trợ `timestamptz` cùng IANA time zones. Mục đích là minh họa **ngày dịch vụ, ngày account, ngày VN, FX và close** cùng một lần kiểm.

Với dữ liệu sản xuất, thay CTE `cost_ledger` bằng bảng canonical ledger được kiểm toán, và `fx_rates` bằng bảng đã khóa. Giữ **một dòng mỗi ID chi phí**; không dùng `ROW_NUMBER` tùy tiện để ẩn xung đột cost ID.

```sql
-- Dữ liệu và tỷ giá đều GIẢ ĐỊNH cho bài học.
-- SQL giữ timezone instant dưới dạng TIMESTAMPTZ.
-- Rate áp theo report_day VN 2026-12-11 để đối soát bridge.
WITH report_params AS (
    SELECT
        DATE '2026-12-11' AS report_day,
        TIMESTAMPTZ '2026-12-15 12:00:00+00' AS as_of_utc
),
platform_cfg(
    platform, tz_iana, source_currency, close_lag_days, close_hour
) AS (
    VALUES
    ('AlphaAds', 'America/Los_Angeles', 'USD', 2, 9),
    ('BetaAds',  'Asia/Tokyo',         'JPY', 3, 12)
),
fx_rates(report_day, currency, vnd_per_unit, fx_rate_id) AS (
    VALUES
    (DATE '2026-12-11', 'USD', 25400::numeric,
        'FX-2026-12-11-V1'),
    (DATE '2026-12-11', 'JPY',   170::numeric,
        'FX-2026-12-11-V1')
),
cost_ledger(
    source_line_id, platform, effective_at_utc, posted_at_utc,
    signed_source_cost, adjustment_of
) AS (
    VALUES
    (
        'A01','AlphaAds',
        TIMESTAMPTZ '2026-12-11 01:30:00+00',
        TIMESTAMPTZ '2026-12-11 01:45:00+00',
        100.00::numeric, NULL::text
    ),
    (
        'A02','AlphaAds',
        TIMESTAMPTZ '2026-12-11 09:00:00+00',
        TIMESTAMPTZ '2026-12-11 09:15:00+00',
        60.00::numeric, NULL::text
    ),
    (
        'A03','AlphaAds',
        TIMESTAMPTZ '2026-12-11 11:00:00+00',
        TIMESTAMPTZ '2026-12-11 11:15:00+00',
        40.00::numeric, NULL::text
    ),
    (
        'A04','AlphaAds',
        TIMESTAMPTZ '2026-12-11 19:00:00+00',
        TIMESTAMPTZ '2026-12-11 19:15:00+00',
        30.00::numeric, NULL::text
    ),
    (
        'A05','AlphaAds',
        TIMESTAMPTZ '2026-12-10 16:00:00+00',
        TIMESTAMPTZ '2026-12-10 16:15:00+00',
        20.00::numeric, NULL::text
    ),
    (
        'B01','BetaAds',
        TIMESTAMPTZ '2026-12-10 16:00:00+00',
        TIMESTAMPTZ '2026-12-10 16:15:00+00',
        1000::numeric, NULL::text
    ),
    (
        'B02','BetaAds',
        TIMESTAMPTZ '2026-12-11 01:00:00+00',
        TIMESTAMPTZ '2026-12-11 01:15:00+00',
        5000::numeric, NULL::text
    ),
    (
        'B03','BetaAds',
        TIMESTAMPTZ '2026-12-11 14:30:00+00',
        TIMESTAMPTZ '2026-12-11 14:45:00+00',
        8000::numeric, NULL::text
    ),
    (
        'B04','BetaAds',
        TIMESTAMPTZ '2026-12-11 15:15:00+00',
        TIMESTAMPTZ '2026-12-11 15:30:00+00',
        2000::numeric, NULL::text
    ),
    (
        'B05','BetaAds',
        TIMESTAMPTZ '2026-12-11 17:00:00+00',
        TIMESTAMPTZ '2026-12-11 17:15:00+00',
        3000::numeric, NULL::text
    ),
    (
        'B06','BetaAds',
        TIMESTAMPTZ '2026-12-11 14:30:00+00',
        TIMESTAMPTZ '2026-12-14 02:00:00+00',
        -500::numeric, 'B03'::text
    )
),
dates_and_currency AS (
    SELECT
        l.*, p.tz_iana, p.source_currency AS currency,
        p.close_lag_days, p.close_hour,
        (l.effective_at_utc AT TIME ZONE p.tz_iana)::date
            AS native_account_day,
        (l.effective_at_utc AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
            AS vietnam_business_day
    FROM cost_ledger l
    JOIN platform_cfg p ON p.platform=l.platform
),
valued AS (
    SELECT
        x.*,
        f.vnd_per_unit, f.fx_rate_id,
        x.signed_source_cost * f.vnd_per_unit AS signed_vnd,
        (
            (
                (x.native_account_day + x.close_lag_days)::timestamp
                + x.close_hour * INTERVAL '1 hour'
            ) AT TIME ZONE x.tz_iana
        ) AS source_close_at_utc
    FROM dates_and_currency x
    CROSS JOIN report_params a
    JOIN fx_rates f
      ON f.report_day=a.report_day
     AND f.currency=x.currency
),
snapshot_rows AS (
    SELECT v.*
    FROM valued v
    CROSS JOIN report_params a
    WHERE v.posted_at_utc <= a.as_of_utc
)
SELECT
    COUNT(*) AS source_lines_as_of,
    COUNT(*) FILTER (
        WHERE vietnam_business_day = a.report_day
    ) AS business_lines,
    SUM(signed_vnd) FILTER (
        WHERE vietnam_business_day = a.report_day
    ) AS business_spend_vnd,
    SUM(signed_vnd) FILTER (
        WHERE native_account_day = a.report_day
    ) AS naive_native_day_spend_vnd,
    SUM(signed_vnd) AS all_lines_vnd,
    SUM(signed_vnd) FILTER (
        WHERE vietnam_business_day <> a.report_day
    ) AS outside_business_day_vnd,
    BOOL_AND(source_close_at_utc <= a.as_of_utc)
        AS all_referenced_native_days_closed
FROM snapshot_rows
CROSS JOIN report_params a
GROUP BY a.report_day, a.as_of_utc;
```

**Kết quả kỳ vọng từ dữ liệu giả định:**

```text
source_lines_as_of                = 11
business_lines                   = 7
business_spend_vnd               = 7.545.000
naive_native_day_spend_vnd       = 5.597.000
all_lines_vnd                    = 9.495.000
outside_business_day_vnd         = 1.950.000
all_referenced_native_days_closed = true
```

### 14.1. Truy vấn SQL không tự chứng minh nguồn đủ dữ liệu

Một phép `COUNT(*)` đúng trên dữ liệu đã ingest **không chứng minh** API không bỏ sót cost line. Trong sản xuất:

- Kiểm **row count và native currency totals** với báo cáo nguyên gốc có version/snapshot.
- Kiểm `source_line_id` là khóa duy nhất trong đúng phạm vi `platform+ad_account`; cần thêm `ad_account_id` khi có nhiều tài khoản. Nếu một ID được tái sử dụng giữa account, nối sai sẽ gây mất dữ liệu.
- Với nền tảng chỉ cung cấp **daily total snapshot**, cần nhánh pipeline versioned snapshot; **không** áp logic “tổng mọi cost ledger row” lên hai snapshot khác nhau.
- Kiểm `FX_rates` chỉ có **một** rate cho `rate_day+currency+version`; nếu có hai rate, join sẽ **nhân tiền**.
- Đảm bảo timestamp lưu thật sự là `timestamptz`; lưu text local date không đủ giải quyết DST.
- Lưu `account_timezone` từ **tài khoản khi chi phí phát sinh**; nếu tài khoản đổi timezone giữa năm, bảng config cần `valid_from/valid_to` chứ không dùng timezone hiện tại để phân bổ mọi giao dịch lịch sử.
- Khi tính ngày có **không có dòng chi phí**, báo 0 **chỉ khi nguồn đã xác nhận complete**; không điền 0 khi nguồn chưa được tải hoặc chưa đóng.

### 14.2. Quan hệ giữa ngày nguồn và ngày Việt Nam có thể đổi theo mùa

Nếu đội nhìn mã SQL và quyết định luôn “lấy hai ngày nguồn quanh ngày Việt Nam”, điều đó mới chỉ là **khung phạm vi thường gặp**, không thay việc **tính intersection theo timezone thực**.

Với tài khoản tại châu Mỹ có DST, ngày Việt Nam có thể giao với những khung account-local khác nhau theo mùa. Nếu nguồn có giờ chi tiết, lấy UTC và quy về business day là cách chính xác nhất. Nếu chỉ có bản tổng ngày, không tạo ra độ chính xác giả từ việc tách ngày theo tỷ lệ thời gian.

## 15. Quy trình tìm nguyên nhân chênh giữa dashboard và export

Nên xử lý theo thứ tự sau, để không dùng một khoản bù ngẫu nhiên che nhiều lỗi.

### Bước 1 — So cùng “loại chi phí”

Đối chiếu:

```text
Vendor export A: delivered spend hay billed spend?
Warehouse metric B: gross media cost hay net of credits?
Finance metric C: invoice/bank settlement hay expenses accrued?

Nếu ba khái niệm khác nhau, không yêu cầu ba tổng phải bằng
nhau trước khi dựng một bridge định nghĩa rõ từng dòng.
```

### Bước 2 — Đóng băng thời điểm as-of

Lưu chính xác:

- Report ID, API endpoint, ad account, source timezone, source currency.
- `retrieved_at_utc`, `source_as_of_utc` và `is_final` nếu có.
- Tỷ giá `fx_rate_id` và version của công thức.
- Kỳ chốt của mỗi source-day liên quan.

Nếu hai người tải vào hai thời điểm khác nhau, so chênh theo **revision** trước khi nói có lỗi.

### Bước 3 — Đối soát từng currency trước khi đổi VND

Đừng bắt đầu từ tổng VND nếu số liệu gốc chưa đúng. Kiểm:

```text
AlphaAds:
  Native 10/12 = 120 USD.
  Native 11/12 = 130 USD.
  Business VN 11/12 = 200 USD.

BetaAds:
  Native 11/12 = 13.500 JPY đã gồm -500 correction.
  Native 12/12 =  5.000 JPY.
  Business VN 11/12 = 14.500 JPY.
```

Nếu sai khác **trước khi FX**: tìm timezone, missing line, version, dedup và adjustment. Nếu tiền gốc khớp nhưng VND khác: kiểm `fx_rate_day`, chiều tỷ giá, độ chính xác, rounding và FX nguồn invoice.

### Bước 4 — Kiểm ranh giới đầu/cuối ngày

Đối với 11/12 VN, áp chính xác:

\[
\texttt{2026-12-10T17:00Z}
\le t
<\texttt{2026-12-11T17:00Z}.
\]

Kiểm B05 đúng `17:00Z` bị loại. Một phép `BETWEEN start AND end` ở SQL có thể **bao gồm cả end**, gây đếm trùng sang 12/12 nếu báo mỗi ngày.

### Bước 5 — Kiểm rate và adjustment

Kiểm **B06 = −500 JPY**, `effective_at` của B03, `posted_at` 14/12, không cộng trùng bản mới của daily snapshot. Đặt:

```text
FX_DATE       = 2026-12-11 (VN).
FX_VERSION    = FX-2026-12-11-V1.
FX_QUOTE_USD  = 25400 VND/USD.
FX_QUOTE_JPY  = 170 VND/JPY.
MONEY_POLICY  = signed Decimal, làm tròn sau cộng.
```

Nếu cùng nguồn nhưng dùng tỷ giá một ngày khác, hãy tạo **FX bridge riêng**. Không quy chênh FX thành “thêm chi phí phân phối”.

### Bước 6 — Kiểm deadline của từng nguồn

Khi AlphaAds đã close nhưng BetaAds chưa close, báo **PROVISIONAL**. Một biểu đồ có thể hiển thị số tạm và tần suất cập nhật, nhưng không được đặt cạnh số FINAL của ngày khác rồi kết luận CPA tăng thật mà không đánh dấu độ chín.

### Bước 7 — Kết luận theo “các khoản chênh có thể giải thích”

Ví dụ một đoạn report:

> “Chi phí net media theo **ngày 11/12/2026 tại Việt Nam**, tỷ giá quản trị khóa `FX-2026-12-11-V1` và snapshot 15/12 12:00 UTC là **7.545.000 VND**, gồm AlphaAds **200 USD** và BetaAds **14.500 JPY**. Bản cộng daily 11/12 theo timezone account chỉ có **5.597.000 VND**. Chênh **1.948.000 VND** được đối soát bằng bốn dòng nằm khác ngày giữa account và Việt Nam: +A01, +B04, −A04, −B01. Correction **B06 −500 JPY** đã được áp một lần theo ngày hiệu lực; source-day liên quan đã qua quy tắc chốt giả định. Đây là **sự khác nhau về cơ sở báo cáo ngày**, không phải bằng chứng chi tiêu marketing thực phát sinh thêm.”

Nếu chưa có dữ liệu theo giờ, đoạn báo cáo phải nói **“chưa thể đối soát chính xác business-day VN từ daily totals nguồn”** thay vì dựng một bridge bằng suy đoán.

## 16. Bài tập tự kiểm tra: hai nền tảng khác và ngày Việt Nam 12/12

**Tình huống mới, độc lập với 11 dòng của ví dụ chính.** Một doanh nghiệp cần báo **net media spend theo ngày kinh doanh 12/12/2026 tại Việt Nam**. Có hai account giả định:

- **WestMedia:** account `America/New_York` (tháng 12 là **UTC−05:00**), tiền **USD**. Nguồn chốt **D+2 lúc 10:00 New York**.
- **EastMedia:** account `Asia/Singapore` (**UTC+08:00**), tiền **SGD**. Nguồn chốt **D+2 lúc 12:00 Singapore**.

Snapshot là `2026-12-15 12:00 UTC`. Tất cả source lines và adjustment đã post đúng quy tắc trước snapshot. Tỷ giá **chỉ là giả định** của ngày VN 12/12, cùng ID `FX-2026-12-12-V1`:

```text
1 USD = 25.000 VND.
1 SGD = 19.000 VND.
Tất cả là VND cho 1 đơn vị nguyên tệ.
```

Các dòng là **signed incremental ledger entries**, không phải bản daily total thay thế. Riêng **E04** là điều chỉnh `−5 SGD` tham chiếu **E02**, có `effective_at` của E02 nhưng được ghi vào `posted_at_utc=2026-12-14 02:00:00Z`.

| ID | Account | `effective_at` local có offset | Signed source cost |
|:--|:--|:--|--:|
| **W01** | WestMedia | **11/12 14:00 −05:00** | **+25 USD** |
| **W02** | WestMedia | **12/12 09:00 −05:00** | **+35 USD** |
| **W03** | WestMedia | **12/12 11:00 −05:00** | **+10 USD** |
| **W04** | WestMedia | **12/12 12:00 −05:00** | **+15 USD** |
| **E01** | EastMedia | **12/12 00:30 +08:00** | **+20 SGD** |
| **E02** | EastMedia | **12/12 11:00 +08:00** | **+40 SGD** |
| **E03** | EastMedia | **13/12 00:30 +08:00** | **+30 SGD** |
| **E04** | EastMedia | **12/12 11:00 +08:00**, correction E02 | **−5 SGD** |

**Yêu cầu:**

1. Viết khoảng `[UTC start, UTC end)` cho **business day 12/12/2026 tại Việt Nam**.
2. Đổi thời gian của tám dòng sang UTC hoặc giờ Việt Nam; đánh dấu **thuộc/không thuộc** business day. Chú ý event đúng **cuối ngày**.
3. Tính tổng chi phí **theo từng currency nguồn** và tổng **VND ngày Việt Nam**, đã áp correction E04 đúng một lần.
4. Nếu lấy **native account day 12/12** của cả hai nền tảng rồi quy cùng tỷ giá, kết quả bao nhiêu VND? Sai khác so với câu 3 bao nhiêu?
5. Viết bảng bridge theo **bốn dòng** phải đưa vào/loại ra khi chuyển từ native day sang ngày Việt Nam.
6. Tính ngày/giờ UTC chốt sổ cho **native day 12/12 của WestMedia** và **native day 13/12 của EastMedia**. Tại snapshot 15/12 12UTC, số liệu có đủ điều kiện chốt theo chính sách giả định không?
7. Nếu báo cáo as-of ở **14/12 00UTC**, E04 chưa được post. Được gọi kết quả `FINAL` không? Có nên gán E04 cho ngày 14/12 chỉ vì lúc ấy adjustment xuất hiện?
8. Hãy nêu hai nguyên nhân khiến số trên **hóa đơn thanh toán** vẫn khác số net media spend ở câu 3 dù currency và business day đã đối soát đúng.
9. Viết hai đến bốn câu kết luận cho stakeholder, ghi rõ **ngày, timezone, tỷ giá, correction, snapshot, trạng thái và nguyên nhân chênh**.

## 17. Đáp án và tự kiểm tra bài tập

### 17.1. Cửa sổ ngày và chuyển từng sự kiện

Ngày 12/12 Việt Nam:

```text
2026-12-12 00:00:00 Asia/Ho_Chi_Minh
  = 2026-12-11 17:00:00 UTC.

2026-12-13 00:00:00 Asia/Ho_Chi_Minh
  = 2026-12-12 17:00:00 UTC.

Interval: [2026-12-11T17:00:00Z, 2026-12-12T17:00:00Z).
```

| ID | UTC của effective time | Giờ Việt Nam | Ngày nguồn account | Thuộc 12/12 VN? |
|:--|:--|:--|:--|:--|
| **W01** | **11/12 19:00 UTC** | **12/12 02:00** | 11/12 NY | **Có** |
| **W02** | **12/12 14:00 UTC** | **12/12 21:00** | 12/12 NY | **Có** |
| **W03** | **12/12 16:00 UTC** | **12/12 23:00** | 12/12 NY | **Có** |
| **W04** | **12/12 17:00 UTC** | **13/12 00:00** | 12/12 NY | **Không** |
| **E01** | **11/12 16:30 UTC** | **11/12 23:30** | 12/12 Singapore | **Không** |
| **E02** | **12/12 03:00 UTC** | **12/12 10:00** | 12/12 Singapore | **Có** |
| **E03** | **12/12 16:30 UTC** | **12/12 23:30** | 13/12 Singapore | **Có** |
| **E04** | **12/12 03:00 UTC** | **12/12 10:00** | 12/12 Singapore | **Có** |

**W04** nằm đúng tại **cuối khoảng nửa mở** ngày 12/12 nên phải bị loại, không dùng `BETWEEN start AND end` dạng hai đầu bao gồm.

### 17.2. Tổng tiền ngày VN đã điều chỉnh

Có **6 dòng** thuộc 12/12 Việt Nam (`W01,W02,W03,E02,E03,E04`) và **2 dòng** ngoài ngày (`W04,E01`):

```text
WestMedia USD:
  25 + 35 + 10 = 70 USD.
  70 × 25.000 = 1.750.000 VND.

EastMedia SGD:
  40 + 30 − 5 = 65 SGD.
  65 × 19.000 = 1.235.000 VND.

Tổng ngày VN:
  1.750.000 + 1.235.000
  = 2.985.000 VND.
```

Giá trị **−5 SGD** không được đổi thành `+5` hoặc gán như khoản chi mới của ngày 14/12, vì bài đã xác định đây là correction gắn với service time E02.

### 17.3. Native day và bridge

Nếu chọn **12/12 theo ngày account**:

```text
WestMedia native 12/12:
  W02 + W03 + W04
  = 35 + 10 + 15 = 60 USD
  = 1.500.000 VND.

EastMedia native 12/12:
  E01 + E02 + E04
  = 20 + 40 − 5 = 55 SGD
  = 1.045.000 VND.

Native label 12/12 total = 2.545.000 VND.
Business VN 12/12 total = 2.985.000 VND.
Chênh = +440.000 VND.
```

| Bước bridge | Vì sao? | VND |
|:--|:--|--:|
| Số cộng native 12/12 | `60 USD×25.000 + 55 SGD×19.000` | **2.545.000** |
| **+W01** | Native New York 11/12 nhưng Việt Nam 12/12 | **+625.000** |
| **+E03** | Native Singapore 13/12 nhưng Việt Nam 12/12 | **+570.000** |
| **−W04** | Native New York 12/12 nhưng Việt Nam 13/12 | **−375.000** |
| **−E01** | Native Singapore 12/12 nhưng Việt Nam 11/12 | **−380.000** |
| **Tổng đúng** | Sau bridge | **2.985.000** |

\[
2.545.000+625.000+570.000-375.000-380.000
=\boxed{2.985.000\ \mathrm{VND}}.
\]

**E04** đã có trong cả nguồn native 12/12 và business VN 12/12, nên **không** đi qua bridge thêm lần nữa.

Kiểm thêm toàn bộ tám dòng:

```text
Tất cả WestMedia: 25+35+10+15 = 85 USD.
Tất cả EastMedia: 20+40+30−5 = 85 SGD.

VND all = 85×25.000 + 85×19.000 = 3.740.000.
Hai dòng excluded:
  W04 15 USD = 375.000 VND.
  E01 20 SGD = 380.000 VND.
  Excluded total = 755.000 VND.

Included = 3.740.000 − 755.000
         = 2.985.000 VND. PASS.
```

### 17.4. Close và snapshot

**WestMedia native 12/12**, close **D+2 10:00 New York**:

```text
Close local = 2026-12-14 10:00 EST (UTC−05).
Close UTC   = 2026-12-14 15:00 UTC.
```

**EastMedia native 13/12**, close **D+2 12:00 Singapore**:

```text
Close local = 2026-12-15 12:00 SGT (UTC+08).
Close UTC   = 2026-12-15 04:00 UTC.
```

Hai native day còn lại giao với business 12/12 cũng đã chốt tại snapshot `2026-12-15 12UTC`: WestMedia native **11/12** close **13/12 15UTC**, EastMedia native **12/12** close **14/12 04UTC**. E04 được post **14/12 02UTC**, trước close native 12/12 của EastMedia.

Vì vậy tại snapshot cuối, với giả định nguồn hoàn tất và FX đã khóa, **có thể đánh dấu FINAL**.

Nếu as-of **14/12 00UTC**, ít nhất **WestMedia native 12/12** và **EastMedia native 13/12** vẫn chưa chốt; **E04** cũng chưa xuất hiện. Do đó trạng thái phải là **PROVISIONAL**, không công bố số đó làm FINAL. Sau khi E04 xuất hiện, dùng `effective_at` của E02 để phân bổ về **business 12/12**, không gán chi phí về 14/12 chỉ vì `posted_at` ngày 14/12.

### 17.5. Vì sao hóa đơn khác chi phí ngày 12/12?

Hai ví dụ hợp lệ:

1. **Invoice có lịch billing riêng**, có thể gom nhiều account-day hoặc nhiều ngày và có phí/thuế/credit khác với chỉ số media spend net.
2. **Tỷ giá hóa đơn hoặc payment FX** có thể khác tỷ giá quản trị `FX-2026-12-12-V1` và thời điểm settlement; thanh toán có thể dùng prepaid balance hoặc ngưỡng billing.

Không coi một trong hai là sai trước khi **đồng nhất đối tượng, kỳ, currency, FX, fee/tax, posted vs effective date**.

### 17.6. Mẫu kết luận cho stakeholder

> “Net media spend cho **ngày 12/12/2026 theo `Asia/Ho_Chi_Minh`**, tại snapshot **15/12 12:00 UTC**, dùng tỷ giá quản trị giả định **25.000 VND/USD** và **19.000 VND/SGD**, là **2.985.000 VND** sau correction **E04 −5 SGD**. Cộng cùng nhãn ngày 12/12 theo timezone account chỉ ra **2.545.000 VND**. Khoản chênh **440.000 VND** được đối soát hoàn toàn bằng chuyển ranh giới ngày +W01, +E03, −W04, −E01, không phải bằng chứng phát sinh chi phí mới. Các source-day liên quan đã qua close giả định nên số báo **FINAL** theo hợp đồng và snapshot của bài.”

### 17.7. Python ngắn để tự kiểm câu 1–5

Đoạn dưới dùng timestamp ISO có offset, không cần pandas, và chỉ để **tự xác minh số học**:

```python
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

vn = ZoneInfo("Asia/Ho_Chi_Minh")
target = "2026-12-12"
events = [
    ("W01","2026-12-11T14:00:00-05:00","USD",25),
    ("W02","2026-12-12T09:00:00-05:00","USD",35),
    ("W03","2026-12-12T11:00:00-05:00","USD",10),
    ("W04","2026-12-12T12:00:00-05:00","USD",15),
    ("E01","2026-12-12T00:30:00+08:00","SGD",20),
    ("E02","2026-12-12T11:00:00+08:00","SGD",40),
    ("E03","2026-12-13T00:30:00+08:00","SGD",30),
    ("E04","2026-12-12T11:00:00+08:00","SGD",-5),
]
rates = {"USD":25000, "SGD":19000}
included, native = [], []
for line_id, local_iso, currency, amount in events:
    moment = datetime.fromisoformat(local_iso)
    utc = moment.astimezone(timezone.utc)
    vn_day = utc.astimezone(vn).date().isoformat()
    native_day = moment.date().isoformat()
    vnd = amount * rates[currency]
    if vn_day == target:
        included.append((line_id, currency, amount, vnd))
    if native_day == target:
        native.append((line_id, currency, amount, vnd))

by_currency = {
    code: sum(r[2] for r in included if r[1] == code)
    for code in rates
}
real_vnd = sum(r[3] for r in included)
native_vnd = sum(r[3] for r in native)

assert by_currency == {"USD":70,"SGD":65}
assert len(included) == 6
assert {r[0] for r in included} == {
    "W01","W02","W03","E02","E03","E04"
}
assert real_vnd == 2985000
assert native_vnd == 2545000
assert real_vnd-native_vnd == 440000
print("Business spend VND:",real_vnd)
print("Native same-label spend VND:",native_vnd)
print("Bridge difference:",real_vnd-native_vnd)
```

## 18. Checklist trước khi công bố chi phí kênh

- [ ] **Chỉ số nguồn** đã chốt: delivery cost, billed media spend, net of credit, invoice amount hay cash settlement; không trộn.
- [ ] Có **ad_account_id, platform_id, source_line_id**, không chỉ tên chiến dịch/kênh có thể đổi.
- [ ] Lưu **currency ISO 4217** cho từng source line và chính sách ghi nhận signed cost/credit.
- [ ] Có **effective timestamp** và **posted/ingested timestamp** riêng; amendment không bị gán nhầm ngày dịch vụ.
- [ ] Xác minh **account timezone IANA** theo version có hiệu lực, không tự gán timezone mặc định của vendor.
- [ ] Business/reporting timezone đã chốt (ví dụ `Asia/Ho_Chi_Minh`) và **UTC window [start,end)** được lưu.
- [ ] Chuyển timestamp timezone-aware **trước** khi lấy ngày; có test cho đúng biên 00:00, DST và ambiguous local time.
- [ ] Nếu chỉ có **daily source totals**, nhận diện **không thể tái phân bổ chính xác** sang business day khác nếu không có giờ/phân bổ hợp lệ.
- [ ] Đã xác định **source close rule** theo **account + endpoint + ngày**, gồm D+N, giờ local, holiday, exception/version.
- [ ] Tính close instant ở timezone local rồi chuyển UTC, không dùng `D+N×24h` máy móc qua DST.
- [ ] Chỉ báo **FINAL** khi **mọi native account-day giao business interval** đã chốt và watermark/completeness đạt.
- [ ] Ngày chưa đủ hoặc dữ liệu lỗi có trạng thái **PROVISIONAL/DATA_ISSUE**, không bị điền 0 hoặc coi như FINAL.
- [ ] Ledger đã dedup `source_line_id` trong đúng phạm vi; daily snapshot mới **thay thế** snapshot cũ, không được cộng như delta.
- [ ] Adjustment âm có `adjustment_of` và policy effective vs posting date; không dùng `ABS(amount)`.
- [ ] Có **FX rate_id**, rate day, quote direction **VND per one source unit**, rate source, method chốt và fallback khi ngày nghỉ.
- [ ] Mỗi currency/date/version chỉ join đúng **một rate**, không có null rate hoặc many-to-many làm nhân chi phí.
- [ ] Tính tiền đúng precision và rounding policy, không đảo tỷ giá và không cộng USD/JPY/SGD trước quy đổi.
- [ ] Bridge được làm theo thứ tự **native currency → date boundary → adjustment → FX → finance** để phân biệt nguyên nhân.
- [ ] Có test **all = included + excluded**, số dòng đúng, tổng theo currency đúng và số chênh bridge được giải thích.
- [ ] Nếu đối chiếu hóa đơn, đã tách **tax, fee, credit, payment date, invoice FX, prepaid/balance** khỏi delivery spend.
- [ ] CPA, CPL, ROAS và conversion đã dùng **đúng attribution model/window**, không đếm trùng conversion từ nhiều kênh.
- [ ] Snapshot, version, truy vấn/code, source manifest, timezone policy, FX và QA đều được lưu để tái lập.
- [ ] Khi thay đổi chính sách source hoặc phát hiện correction sau close, có **restatement/versioning** và thông báo rõ.

**Ghi nhớ:** Chi phí marketing chỉ so sánh được khi thống nhất **đồng tiền, múi giờ, ý nghĩa của ngày, loại chi phí và thời điểm dữ liệu đã chốt**. Trong ví dụ, cùng nhãn “11/12” của hai tài khoản quảng cáo đưa ra **5.597.000 VND**, nhưng chi phí đúng theo **ngày kinh doanh Việt Nam** là **7.545.000 VND** sau một adjustment −500 JPY, với tỷ giá và snapshot đã nêu. Sai khác **1.948.000 VND** xuất phát từ những dòng rơi vào ngày lịch khác nhau, **không phải một chi phí mới phát sinh**. Một quy trình DATA_ANALYTICS đáng tin phải giữ **số nguồn, timestamp, rate version, adjustment, close time và bảng bridge** để giải thích chênh trước khi kết luận hiệu quả kênh hoặc khuyến nghị thay đổi ngân sách.


