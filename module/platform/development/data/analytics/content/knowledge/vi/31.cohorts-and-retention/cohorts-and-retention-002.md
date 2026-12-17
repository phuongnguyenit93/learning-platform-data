# Xác định sự kiện quay lại và nhịp sử dụng tự nhiên

Một ứng dụng có thể ghi nhận người dùng **không mở lại sản phẩm sau bảy ngày**, nhưng điều đó chưa chắc có nghĩa người dùng **đã rời bỏ**. Người tìm thuê có thể chỉ tìm nhà vài lần trong một tuần rồi hoàn tất mục tiêu; chủ tin đăng có thể chỉ cần kiểm tra tình trạng cho thuê sau hai hoặc bốn tuần. Nếu dùng cùng một sự kiện “mở ứng dụng” và cùng một mốc D7 để đo giữ chân cả hai nhóm, báo cáo có thể **đánh giá sai chất lượng sản phẩm** dù phép chia đúng.

Trong chương **Cohort và giữ chân** của **DATA_ANALYTICS**, mục tiêu là biến câu hỏi kinh doanh thành **định nghĩa retention có thể kiểm toán**: ai thuộc cohort, khi nào họ bắt đầu, hành vi nào thực sự là **quay lại có ý nghĩa**, cửa sổ nào phù hợp với **nhịp sử dụng tự nhiên**, và khi nào việc không quay lại là **thiếu cơ hội, hoàn thành mục tiêu, chưa đủ thời gian hoặc thiếu dữ liệu**. Từ đó, ta có thể dùng Python hoặc R để khám phá dữ liệu, phân khúc, kiểm tra giả định và đưa ra khuyến nghị có căn cứ.

Tất cả số liệu và tình huống trong bài là **dữ liệu học tập giả định của một nền tảng cho thuê**. Chúng không đại diện cho bất kỳ sản phẩm thật nào. Một phép phân tích giữ chân chỉ có ý nghĩa khi **sự kiện, quần thể, quyền sử dụng dữ liệu và quy tắc quan sát** đều được xác định rõ.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **return event**, **activation event**, **mere activity**, **re-engagement** và **business outcome**.
2. Chọn sự kiện quay lại gắn với **giá trị người dùng** thay vì chỉ vì event có sẵn trong SDK.
3. Xác định **đơn vị người dùng/tài khoản/tin đăng**, thời điểm cohort `t_0` và tiêu chí kích hoạt (*activation*).
4. Diễn giải khác biệt giữa **retention ngày chính xác**, **retention trong cửa sổ tuần**, **cumulative return**, **rolling/unbounded retention** và **return frequency**.
5. Chọn nhịp ngày/tuần/tháng từ **job-to-be-done, cơ hội sử dụng, phân phối thời gian giữa các lần sử dụng và tính mùa vụ**.
6. Tính đúng tử số, mẫu số, người đủ thời gian quan sát và trạng thái `PENDING/UNKNOWN`.
7. Giải thích vì sao **exact-period retention không bắt buộc giảm đơn điệu**.
8. Phát hiện thiên lệch do **cohort composition, đo lường chỉ người có log, late events, identity fragmentation và right censoring**.
9. Tách **retention của người tìm thuê**, **retention của chủ nhà** và **chuyển đổi thành công dù không cần quay lại**.
10. Tạo dữ liệu và tính metric bằng **pandas/NumPy**, **base R** và mẫu **PostgreSQL** có thể tái lập.
11. Đánh giá độ bất định và giới hạn khi chọn nhịp quay lại dựa vào dữ liệu đã quan sát.
12. Viết metric contract, dashboard và đề xuất thử nghiệm phù hợp với mục tiêu kinh doanh.

## 2. Đặt câu hỏi trước khi chọn “D7 retention”

Giả sử đội sản phẩm hỏi:

> “Người tìm thuê và chủ tin đăng có tiếp tục nhận giá trị sau lần sử dụng đầu tiên không?”

Từ câu hỏi này phát sinh hai câu hỏi khác nhau:

**Người tìm thuê:** sau một lần tìm kiếm có kết quả hợp lệ, người đó có **chủ động thực hiện một lượt tìm kiếm có ý nghĩa khác** khi nhu cầu chưa được giải quyết không?

**Chủ tin đăng:** sau khi đăng tin thành công, chủ tin có **chủ động kiểm tra/xác nhận tình trạng còn cho thuê** khi tới chu kỳ quản lý tin không?

Hai hành vi có **giá trị nghiệp vụ** và **nhịp quay lại** khác nhau. Nếu chỉ đo `app_open`, một thông báo đẩy khiến ứng dụng tự mở có thể tăng “retention” trong dashboard mà **không mang lại tìm kiếm có chất lượng hoặc quản lý nguồn cung**.

### 2.1. Bốn lớp cần tách riêng

| Lớp | Ví dụ | Cách dùng trong phân tích |
| --- | --- | --- |
| **Eligibility/activation** | Tìm kiếm hợp lệ đầu tiên; tin được đăng thành công | Chọn cohort và `t_0` |
| **Return event có ý nghĩa** | Tìm kiếm hợp lệ mới do người dùng khởi tạo; chủ tin xác nhận còn cho thuê | Tử số của retention theo vai trò |
| **Passive/technical event** | App foreground, heartbeat, token refresh, notification delivered | Chẩn đoán hệ thống, **không tự** là retention |
| **Outcome/hoàn thành mục tiêu** | Tìm được nơi thuê; tin đã được cho thuê | Cần đo riêng, vì hoàn thành tốt có thể làm giảm nhu cầu quay lại |

Một metric giữ chân cần nêu đúng **đại lượng**: “người quay lại mở app”, “người quay lại thực hiện core action” và “người tiếp tục cần sử dụng dịch vụ” **không tương đương**.

## 3. Định nghĩa “quay lại”: có event, có giá trị và có lần sử dụng mới

Một **return event** có thể dùng cho retention khi đáp ứng bốn điều kiện:

1. **Ý nghĩa:** phản ánh hành vi người dùng tự thực hiện và liên quan tới giá trị của sản phẩm.
2. **Tách khỏi activation:** diễn ra **sau `t_0`** và, nếu định nghĩa yêu cầu, thuộc **một lần sử dụng/cửa sổ mới**, không phải event retry của activation.
3. **Đo được nhất quán:** có tên, trigger, timestamp, đối tượng và chính sách deduplicate rõ.
4. **Phù hợp với cohort:** sự kiện có thể xảy ra với **tất cả đơn vị trong mẫu số theo mô hình sản phẩm**, hoặc đã ghi rõ nhóm không có cơ hội.

### 3.1. Đề xuất event contract của tình huống học tập

| Vai trò | Activation tạo cohort | Return event được tính | Không được tính |
| --- | --- | --- | --- |
| **Người tìm thuê** | `qualified_search_completed` đầu tiên | Một `qualified_search_completed` **mới**, do người dùng chủ động, có kết quả hợp lệ trong cửa sổ về sau | Reload tự động, background prefetch, event retry, lượt search khởi tạo ban đầu |
| **Chủ tin đăng** | `listing_published` đầu tiên | `availability_review_confirmed`: chủ tin **chủ động xác nhận tình trạng tin** trong cửa sổ sau đăng | Tự động gia hạn, cron refresh, push delivered, hệ thống thay trạng thái không có người xác nhận |

**Không gộp hai event trên thành cùng loại hành vi**. Nếu cần một chỉ số ở mức toàn nền tảng, có thể định nghĩa “return có ý nghĩa theo vai trò” và tính tỷ lệ người quay lại sau activation; nhưng phải ghi rõ nó là **chỉ số tổng hợp của hai hoạt động khác nhau**, nhạy với tỷ trọng vai trò trong cohort.

### 3.2. Tại sao `app_open` dễ dẫn sai quyết định?

Người dùng có thể mở app vì nhận nhầm thông báo, tìm số điện thoại hỗ trợ rồi rời đi, hoặc app tự khôi phục phiên trong nền. Trong khi đó, người tìm thuê đã tìm được nhà có thể **không cần mở lại**, mặc dù sản phẩm đã thành công.

`app_open` có thể là metric **khả dụng/tiếp xúc/traffic**, nhưng **không tự đại diện cho giá trị quay lại**. Nếu dùng nó, phải đặt tên “app-open retention” và không đánh tráo thành “retained valuable users”.

### 3.3. Một hành động phải thực sự “mới”

Một lệnh tìm kiếm có thể phát nhiều event do retry, phân trang hoặc render lại. Để xác nhận “quay lại”, cần tối thiểu:

- `event_id` hoặc khóa idempotency để loại bản sao kỹ thuật.
- `user_id`/`account_id` phù hợp với đơn vị retention.
- `event_time` để tách khỏi activation và xét đúng cửa sổ.
- `is_user_initiated`/`is_qualified` theo định nghĩa nhất quán.
- `source/app_version` để phát hiện một SDK thay đổi số event.
- Nếu cần tách lần dùng mới, một quy tắc **session/visit boundary** hoặc khoảng cách tối thiểu đã chốt.

**Một người có 10 event trong cùng cửa sổ chỉ đóng góp 1 người vào tử số retention nhị phân.** Số lần hoạt động là metric **frequency/depth** riêng.

## 4. Tập người được đo và sự kiện entry `t_0`

Trong bộ ví dụ, cohort gồm **800 người dùng giả định** đã **đạt activation** vào **00:00 UTC ngày 01/07/2026**:

- **500 người tìm thuê**, lần đầu thực hiện tìm kiếm hợp lệ.
- **300 chủ tin đăng**, lần đầu đăng tin thành công.

Đây là **post-activation cohort**: tập người **đã đạt một mốc giá trị ban đầu**, không phải toàn bộ người cài ứng dụng, người ghé trang hoặc người được phân nhóm A/B trước activation.

| Thành phần | Quy tắc của bài |
| --- | --- |
| **Đơn vị** | `user_id` duy nhất, mỗi người thuộc đúng một vai trò chính tại activation |
| **Tập đầu vào** | 800 người đã qua eligibility và có activation hợp lệ |
| **`t_0`** | `2026-07-01 00:00 UTC` cho toàn bộ cohort học tập |
| **Return action** | Theo vai trò như bảng mục 3 |
| **Cửa sổ** | Tuần tương đối so với `t_0`, không phải tự mặc định tuần lịch |
| **Maturity** | Mọi người đã đủ quan sát hết cửa sổ W4 |
| **Snapshot** | `2026-08-08 00:00 UTC`; giả định watermark và độ trễ được xử lý |
| **Tracking** | Đầy đủ và hợp pháp cho các event cần thiết trong ví dụ |
| **Phân tích** | Descriptive retention; không có randomization hay kết luận nhân quả |

Trên dữ liệu thật, mỗi người thường có `t_0` khác nhau; không được dùng chung một ngày bắt đầu nếu cohort là nhiều người activation ở các thời điểm khác nhau. Nếu một người vừa tìm thuê vừa là chủ tin, cần xác định **primary role at entry** hoặc xây hai **role-user cohorts** riêng, không đếm người ấy hai lần trong mẫu số **unique users toàn sản phẩm**.

### 4.1. Activation cohort khác tất cả người đủ điều kiện

Nếu trải nghiệm onboarding A/B ảnh hưởng **ai đạt activation**, chọn “chỉ người đã activation” để so retention có thể tạo **selection bias**. Vì vậy:

- **Activation retention** theo cohort đã activation trả lời: trong người **đã nhận giá trị ban đầu**, bao nhiêu người quay lại?
- **End-to-end engagement** của mọi người được gán/tham gia trả lời câu hỏi khác, cần mẫu số **đủ điều kiện trước treatment**.
- Trong A/B, primary ITT thường giữ người theo assignment, không loại người vì chưa activation sau can thiệp.

Không tuyên bố “treatment làm tăng retention” chỉ vì retention trong cohort đã activation cao hơn, khi thành phần người activation có thể đã thay đổi.

## 5. Chọn khoảng thời gian: cùng ngày, D7, W1 và W4 không giống nhau

**Retention được định nghĩa bằng cả event lẫn thời gian.** Với `t_0` như trên:

| Nhãn bài | Cửa sổ chính xác | Diễn giải |
| --- | --- | --- |
| **D7 exact** | `[t_0+7d,\ t_0+8d)` | Có ≥1 return action trong **ngày thứ 7**, không yêu cầu đúng giây t0 |
| **W1** | `[t_0+7d,\ t_0+14d)` | Có ≥1 return action trong **ngày 7–13** |
| **W2** | `[t_0+14d,\ t_0+21d)` | Có ≥1 return action trong **ngày 14–20** |
| **W3** | `[t_0+21d,\ t_0+28d)` | Có ≥1 return action trong **ngày 21–27** |
| **W4** | `[t_0+28d,\ t_0+35d)` | Có ≥1 return action trong **ngày 28–34** |
| **Bất kỳ W1–W4** | `[t_0+7d,\ t_0+35d)` | Có ≥1 return action trong **bất kỳ tuần nào từ W1 đến W4** |

**Quy ước quan trọng:** W1 ở đây là **tuần tương đối đầu tiên sau bảy ngày kể từ activation** (ngày 7–13), không phải “tuần lịch đầu tiên” hoặc ngày 0–6. Có hệ thống gọi ngày 0–6 là W0 hoặc “Week 1”; nếu chuyển công cụ, cần **chuyển cả định nghĩa cửa sổ, không chỉ tên nhãn**.

Với `t_0=01/07/2026 00:00 UTC`:

~~~text
Activation         W1                 W2                 W3                 W4
01/07         08/07–<15/07      15/07–<22/07      22/07–<29/07      29/07–<05/08
    |                 |                  |                  |                |
    +---- 7 ngày ----+------ 7 ngày ----+------ 7 ngày ----+------ 7 ngày --+
~~~

Ký hiệu `[a,b)` có nghĩa **bao gồm a, không bao gồm b**. Một sự kiện đúng lúc `15/07 00:00 UTC` thuộc **W2**, không thuộc W1. Chốt timezone và quy tắc biên tránh đếm trùng.

### 5.1. D7 exact không phải “trong vòng bảy ngày”

Ba định nghĩa sau trả lời các câu hỏi khác nhau:

1. **D7 exact:** hành động quay lại **trong ngày 7** (nếu day0 là ngày activation).
2. **Within first 7 days:** hành động **sau activation và trước ngày 7** theo một cửa sổ đã chốt.
3. **Rolling D7 / on-or-after D7:** một hành động **vào hoặc sau ngày 7** trong phạm vi theo dõi được định nghĩa.

Không thể gọi cả ba là “D7 retention” mà không gây nhầm lẫn. Rolling retention đôi khi tăng tính ổn định với sản phẩm sử dụng thưa nhưng có thể **phụ thuộc thời gian theo dõi sau mốc**, nên cần mốc kết thúc hoặc tính toán survival phù hợp.

### 5.2. Tháng lịch và “30 ngày kể từ activation”

“Quay lại trong tháng tiếp theo” **không tương đương** quay lại **sau 30 ngày**. Tháng có độ dài 28–31 ngày; với activation giữa tháng, chuyển sang **tháng lịch kế** có độ dài exposure khác người activation đầu tháng. Vì vậy chốt:

- **Relative period:** `[t_0+28d,t_0+35d)` hoặc `[t_0+30d,t_0+60d)`.
- **Calendar month:** một tháng lịch trong timezone đã công bố.
- **Anniversary month:** khoảng giữa các mốc cộng một tháng vào `t_0` theo quy tắc ngày cuối tháng.

Không trộn các quy tắc trong cùng một heatmap mà không có chú thích.

## 6. Bộ dữ liệu học tập: hai vai trò, bốn cửa sổ quay lại

Mỗi ô dưới đây là **số người riêng biệt trong đúng vai trò đã thực hiện ít nhất một return action hợp lệ ở cửa sổ đó**. Một người có thể xuất hiện ở **nhiều tuần**, nhưng chỉ được tính **một lần trong mỗi tuần**.

| Vai trò tại activation | Cohort N | W1 (ngày 7–13) | W2 (14–20) | W3 (21–27) | W4 (28–34) |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Người tìm thuê** | **500** | **160** | **110** | **70** | **60** |
| **Chủ tin đăng** | **300** | **45** | **75** | **90** | **95** |
| **Tổng mang tính tổng hợp** | **800** | **205** | **185** | **160** | **155** |

Những con số **không phải** số event, số phiên, số tin, hay số người **mới** ở mỗi tuần. Hai vai trò dùng hai return actions khác nhau, nên hàng tổng chỉ là một **chỉ số pha trộn**, có thể hữu ích để theo dõi hoạt động toàn nền tảng nhưng **không thay thế retention riêng cho từng vai trò**.

### 6.1. Tỷ lệ retention đúng mẫu số

| Vai trò | W1 | W2 | W3 | W4 |
| --- | ---: | ---: | ---: | ---: |
| **Người tìm thuê** (`N=500`) | **32,0%** | **22,0%** | **14,0%** | **12,0%** |
| **Chủ tin đăng** (`N=300`) | **15,0%** | **25,0%** | **30,0%** | **31,67%** |
| **Tổng (`N=800`)** | **25,625%** | **23,125%** | **20,0%** | **19,375%** |

Ví dụ:

\[
R_{\mathrm{renter},W1}=\frac{160}{500}=32\%,
\qquad
R_{\mathrm{host},W4}=\frac{95}{300}\approx31{,}67\%.
\]

\[
R_{\mathrm{all},W1}=\frac{205}{800}=25{,}625\%,
\qquad
R_{\mathrm{all},W4}=\frac{155}{800}=19{,}375\%.
\]

**Nhận xét mô tả:** người tìm thuê quay lại mạnh hơn ở W1, còn chủ tin đăng có nhiều hành động xác nhận tình trạng tin hơn ở W3–W4. Điều này **phù hợp với giả thuyết về nhịp sử dụng khác nhau**, nhưng **bốn điểm dữ liệu không đủ chứng minh “nhịp tự nhiên” thật hay nguyên nhân của hành vi**. Cần quan sát nhiều cohort và cơ hội sử dụng trong môi trường thật.

### 6.2. Exact-period retention có thể tăng ở tuần sau

Retention của chủ tin đăng tăng từ **15% ở W1** lên **31,67% ở W4**. Điều này **không sai** và không mâu thuẫn toán học vì người xuất hiện ở W4 **không bắt buộc** đã xuất hiện ở W1.

Khác với funnel strict lồng nhau, **các tập người quay lại theo từng tuần không phải tập con bắt buộc của nhau**:

\[
U_{W1}\not\supseteq U_{W2}\not\supseteq U_{W3}\not\supseteq U_{W4}.
\]

Do đó **không được ép đường retention exact-week luôn giảm** hoặc gọi các giá trị tăng là lỗi dữ liệu nếu chưa kiểm tra định nghĩa.

### 6.3. Vì sao không lấy trung bình hai vai trò?

Trung bình không trọng số của tỷ lệ W1 là:

\[
\frac{32\%+15\%}{2}=23{,}5\%,
\]

khác tỷ lệ gộp theo người:

\[
\frac{160+45}{500+300}=25{,}625\%.
\]

Nếu một dashboard tính 23,5% rồi gọi “retention của 800 người”, đó là **trung bình hai tỷ lệ nhóm**, không phải tỷ lệ người trong toàn cohort. Khi tỷ trọng 500/300 biến động theo thời gian, tỷ lệ pha trộn cũng có thể đổi **dù tỷ lệ của từng vai trò không đổi**.

## 7. Công thức của một chỉ số retention chính xác

Ký hiệu:

- `g`: vai trò hoặc nhóm được định nghĩa tại activation.
- `E_g`: tập người đủ điều kiện trong cohort của vai trò `g`.
- `N_g=|E_g|`: số người đầu vào, với **điều kiện đủ độ trưởng thành** cho kỳ báo cáo.
- `A_i(t)`: tồn tại ≥1 return action hợp lệ của người `i` ở thời điểm `t`.
- `W_k(i)=[t_{0,i}+7k\,\mathrm d,\ t_{0,i}+7(k+1)\,\mathrm d)` với `k=1,2,3,4`.
- `I_{i,k}=1` nếu tồn tại return action `A_i` trong `W_k(i)`, ngược lại là 0 **chỉ khi tracking/follow-up đủ**.

Exact-week retention:

\[
\boxed{
R_{g,k}
=\frac{\sum_{i\in E_g} I_{i,k}}
{N_g}
}
\quad\text{khi mọi người trong `E_g` đủ quan sát W_k.}
\]

Với cohort có độ tuổi khác nhau, đặt `M_{i,k}=1` khi **đã kết thúc W_k và qua độ trễ dữ liệu cho phép**. Một ước lượng mô tả trên tập matured:

\[
\widehat R_{g,k}^{\,\mathrm{matured}}
=
\frac{\sum_{i\in E_g}M_{i,k} I_{i,k}}
{\sum_{i\in E_g}M_{i,k}},
\]

**với điều kiện `I_{i,k}` đáng tin cho người có `M_{i,k}=1`**. Lọc matured cohort có thể đổi phạm vi phân tích theo thời gian activation; nếu người chưa trưởng thành khác người đã trưởng thành, không được suy kết quả sang mọi cohort mà không xem **calendar-time effects và selection**.

### 7.1. Vì sao `I=0` cần điều kiện completeness?

Người không có return event trong log có thể:

- Thật sự không quay lại trong cửa sổ.
- Quay lại nhưng event thiếu vì SDK/consent/network.
- Chưa tới cuối cửa sổ (right-censored).
- Event đến sau `data_as_of`.
- Đổi thiết bị/ID, không ghép được đúng người.
- Không có cơ hội hoạt động vì listing đã đóng hoặc quyền truy cập thay đổi.

**Không mặc định tất cả là zero.** Cần lưu các trạng thái như `RETURNED`, `VERIFIED_NO_RETURN`, `PENDING_WINDOW`, `UNKNOWN_COVERAGE`, `NOT_AT_RISK` và quy tắc đưa vào từng metric.

### 7.2. Tập at-risk và mẫu số cơ hội

Retention theo cohort activation ban đầu trả lời **“người đã activation có quay lại theo event này không?”**. Nhưng nếu mục tiêu chỉ có ý nghĩa khi người đó **có cơ hội** quay lại, có thể cần metric **opportunity-adjusted return**.

Ví dụ chủ tin đã cho thuê thành công trong W2 và tin không còn hoạt động ở W4. Người ấy có thể **không cần xác nhận tình trạng tin**; việc không thấy `availability_review_confirmed` không nhất thiết là churn.

Hai metric cần ghi riêng:

1. **Original-cohort retention:** giữ `N_g` cố định nếu còn dữ liệu quan sát và không đổi định nghĩa, phản ánh khả năng tái sử dụng sau activation.
2. **Opportunity-based engagement:** số người còn cơ hội hợp lệ tại **đầu cửa sổ** làm mẫu số, có quy tắc rõ cho dừng cơ hội và các sự kiện cạnh tranh.

Không đổi mẫu số của dashboard sau khi nhìn thấy tỷ lệ thấp, và không tự loại người có outcome tốt ra khỏi mẫu số nếu mục tiêu vẫn là giữ chân toàn cohort activation.

## 8. Exact W4, “bất kỳ W1–W4”, và rolling retention khác nhau

Để phân biệt các định nghĩa, xét ba câu hỏi:

**Exact W4:** “Có hành động quay lại trong **ngày 28–34** không?”

**Bất kỳ W1–W4:** “Có **ít nhất một lần** quay lại trong **ngày 7–34** không?”

**On-or-after W4:** “Có quay lại **từ ngày 28 trở đi** trong một kỳ theo dõi có điểm kết thúc rõ không?”

Đại lượng thứ hai là **cumulative return trong đoạn [7,35)**; nó **không** đồng nghĩa với exact W4. Đại lượng thứ ba thường được gọi rolling/unbounded retention trong một số công cụ; nếu người cũ được theo dõi nhiều tháng mà người mới chỉ vài tuần, nó dễ bị so lệch **do khác thời gian quan sát**.

### 8.1. Phần overlap của bộ dữ liệu học tập

Để có thể tái lập, giả sử những người được ghi W1–W4 theo các tập chỉ số trong **mỗi vai trò riêng**:

| Vai trò | W1 IDs (chỉ số bắt đầu từ 0) | W2 IDs | W3 IDs | W4 IDs |
| --- | --- | --- | --- | --- |
| Người tìm thuê (0–499) | `[0,160)` | `[100,210)` | `[160,230)` | `[190,250)` |
| Chủ tin (0–299) | `[0,45)` | `[30,105)` | `[65,155)` | `[80,175)` |

Các khoảng là **chỉ số ID giả định**, không phải ngày. Chúng biểu diễn các tập người có thể **chồng lấn qua tuần**, nhưng vẫn đảm bảo **đúng số người** trong bảng mục 6. Vì hợp bốn tập là:

- Người tìm thuê: `[0,250)` → **250 người** có ít nhất một lần quay lại W1–W4.
- Chủ tin đăng: `[0,175)` → **175 người** có ít nhất một lần quay lại W1–W4.

Ta có:

\[
R_{\mathrm{renter,any\ W1-W4}}
=250/500=50\%,
\]
\[
R_{\mathrm{host,any\ W1-W4}}
=175/300\approx58{,}33\%,
\]
\[
R_{\mathrm{all,any\ W1-W4}}
=425/800=53{,}125\%.
\]

Trong khi đó **exact W4** chỉ là `60/500=12\%` ở người tìm thuê và `95/300\approx31,67\%` ở chủ tin. **Không được cộng 160+110+70+60 và gọi đó là 400 người tìm thuê quay lại**, vì một người có thể nằm ở nhiều tuần.

### 8.2. Vì sao cumulative return tăng nhưng exact-week không nhất thiết tăng?

Tập “đã quay lại ít nhất một lần tới hết Wk” được xây bằng **hợp các tập tuần**, nên khi tăng `k`, tử số chỉ **giữ nguyên hoặc tăng**. Ngược lại, các tập W1, W2, W3, W4 độc lập về điều kiện hiện diện trong tuần, nên kích thước có thể tăng/giảm.

Do đó, khi thấy biểu đồ retention **luôn giảm**, phải kiểm tra dashboard đang vẽ **continuous retention, rolling retention, survival** hay có **áp đặt tính lồng nhau**; không tự suy đó là exact-week retention.

## 9. D7 exact có thể bỏ sót sản phẩm sử dụng thưa

Trong bộ dữ liệu giả định, để dễ tái lập mã, mỗi return action trong Wk được gắn vào một trong bảy ngày của tuần theo chỉ số người:

\[
\mathrm{day\ offset}=7k+(\mathrm{user\ index}\bmod 7).
\]

Vì vậy với **W1**, action rơi vào ngày 7, 8,...,13. Trong các tập người:

- Người tìm thuê W1: chỉ số bội của 7 từ 0 tới 154 → **23 người** có action đúng ngày 7.
- Chủ tin W1: chỉ số bội của 7 từ 0 tới 42 → **7 người** đúng ngày 7.

Do đó:

\[
D7_{\mathrm{exact,all}}=(23+7)/800
=\boxed{3{,}75\%},
\]

trong khi:

\[
W1_{\mathrm{all}}=205/800
=\boxed{25{,}625\%}.
\]

Hai con số rất khác vì **cửa sổ khác nhau**, không phải dữ liệu mâu thuẫn. Đây là **cách phân lịch sự kiện nhân tạo** của bộ học tập, không phải bằng chứng thực tế rằng người dùng thích ngày thứ 8 hay 9 hơn ngày thứ 7.

**Thông điệp:** với hoạt động không diễn ra hằng ngày, D7 exact có thể đo **xác suất trùng đúng một ngày** nhiều hơn đo **khả năng quay lại khi có nhu cầu**. Một cửa sổ tuần hoặc tháng có thể phù hợp hơn, nhưng cần biện hộ bằng dữ liệu và nhịp hoạt động thực tế.

## 10. “Nhịp sử dụng tự nhiên” là gì?

**Nhịp sử dụng tự nhiên** là khoảng thời gian, tần suất và quy luật mà một người **có lý do chính đáng** để quay lại thực hiện hành động có giá trị, xét theo công việc họ muốn hoàn thành và điều kiện cơ hội. Nó không đơn giản là tần suất do đội sản phẩm **mong muốn** hoặc do công cụ analytics mặc định.

Ví dụ về các nhịp có thể khác nhau:

| Loại nhu cầu | Giả thuyết nhịp cần kiểm tra | Return action cần xem | Cạm bẫy nếu áp D1/D7 giống nhau |
| --- | --- | --- | --- |
| Tin tức/hội thoại hằng ngày | Có giá trị lặp lại mỗi ngày | Đọc nội dung có chủ đích, gửi/trả lời tin | D7 một ngày bỏ qua cường độ hằng ngày |
| Tìm nhà/thuê nhà | Vài ngày đến vài tuần **khi còn nhu cầu** | Tìm tin phù hợp, lưu tin, liên hệ hợp lệ | Người hoàn tất thuê có thể không cần quay lại |
| Quản lý tin đăng | Theo nhu cầu kiểm tra tin/nguồn cung, có thể nhiều tuần | Xác nhận availability, cập nhật giá có chủ đích | Đo mỗi ngày làm chủ tin năng suất trông “churn” |
| Thanh toán định kỳ | Gần ngày đến hạn/tháng | Hoàn thành nghĩa vụ thanh toán hợp lệ | Nhầm trả đúng hạn hằng tháng với daily inactivity |
| Dịch vụ sự kiện hiếm | Khi xuất hiện nhu cầu cụ thể | Một giao dịch mới thành công | Không quay lại trong 30 ngày có thể hoàn toàn bình thường |

Các khoảng thời gian trong bảng là **giả thuyết ban đầu cần được xác minh**, không phải tiêu chuẩn ngành chung. Đối với nền tảng cho thuê, hành vi của người tìm thuê đang tìm nhà có thể dày hơn chủ nhà chỉ cần duyệt tình trạng tin theo kỳ.

### 10.1. Câu hỏi cần hỏi người dùng và sản phẩm

1. **Job-to-be-done:** hành động có giá trị nào khiến người đó quay lại?
2. **Opportunity:** họ có lý do và khả năng lặp lại hành động bao lâu một lần?
3. **Success/exit:** khi hoàn thành nhu cầu thì nên rời sản phẩm hay tái sử dụng?
4. **Reminder:** có thông báo/chính sách sản phẩm nào tác động đến thời điểm hành động?
5. **External cadence:** kỳ nhận lương, lịch chuyển nhà, lịch hợp đồng, mùa vụ hay lịch kiểm tra tin?
6. **Event semantics:** hệ thống đo chính xác hành vi tự khởi tạo hay đang đếm hoạt động tự động?
7. **Relevance:** việc lặp lại action thật sự là dấu hiệu nhận giá trị hay có thể là **khó khăn chưa giải quyết**?

Một return action tốt có thể khác nhau theo **vai trò và giai đoạn vòng đời**. Không nên chọn duy nhất một event nếu sản phẩm có nhiều công việc sử dụng không cùng bản chất.

## 11. Dùng dữ liệu để khám phá chu kỳ giữa các lần dùng

Sau khi định nghĩa return event hợp lệ, ta có thể xem **khoảng thời gian giữa hai lần hành động có ý nghĩa**:

\[
\Delta_{i,j}=t_{i,j}-t_{i,j-1},
\]

trong đó `t_{i,j}` là thời gian hành động thứ `j` của đơn vị `i` sau khi khử bản sao, loại hành động tự động và tuân cùng event contract.

Ví dụ đơn giản: một người có hành động hợp lệ ở ngày 0, ngày 8, ngày 15 và ngày 31 thì các khoảng liên tiếp là **8, 7 và 16 ngày**. Từ những khoảng này có thể khảo sát **trung vị, P25/P75/P90**, mật độ quanh 7 hoặc 28 ngày, và sự khác biệt giữa nhóm người. Đây là **ví dụ diễn giải khoảng cách**, không được cộng vào số đếm 800 người của bảng chính.

### 11.1. Một quy trình khảo sát cadence

1. Chọn **một hành động quay lại có ý nghĩa** cho từng role/product job.
2. Chỉ lấy events **được phép dùng, có `event_time` và định danh hợp lệ**.
3. Deduplicate retry, phân biệt user-initiated với automatic events.
4. Sắp theo người và thời gian; tính `\Delta` giữa các lượt **thực sự khác nhau**.
5. Phân tích phân phối `\Delta`, không chỉ trung bình; xem các đỉnh quanh **7 ngày, 14 ngày, 28–31 ngày** nếu có.
6. Phân tầng theo **vai trò, giai đoạn nhu cầu, lịch sử sản phẩm** được xác định phù hợp.
7. So các cohort activation ở những thời điểm khác nhau để nhận diện **calendar seasonality**.
8. Kiểm tra người **không có lần dùng kế tiếp** bằng phân tích kiểm duyệt/cơ hội, không đơn giản xóa họ khỏi phân phối.
9. Chọn **cửa sổ chính thức trước khi đánh giá thay đổi sản phẩm**, rồi kiểm tra độ nhạy với các cửa sổ lân cận.

### 11.2. Vì sao median inter-event gap có thể quá lạc quan?

Chỉ những người **đã quay lại** mới có khoảng cách **giữa hai event** quan sát được. Người không quay lại trong kỳ theo dõi **không có `\Delta` hoàn chỉnh**; nếu loại họ, mẫu được dùng chỉ là tập tự chọn có hành vi lặp lại. Median trong tập này **không phải** median thời gian quay lại của toàn cohort.

Với người chưa có lần dùng kế tiếp, ta thường chỉ biết:

\[
T_i>\text{thời gian đã theo dõi tới snapshot},
\]

chứ không biết `T_i=\infty` hay người đó sẽ quay lại sau vài tuần. Đây là **right censoring**. Nếu thời gian theo dõi khác nhau, nên xem xét **time-to-next-meaningful-action** bằng các công cụ survival/cumulative incidence phù hợp với giả định, hoặc giới hạn phân tích trên những cohort đã đủ độ tuổi.

### 11.3. Cẩn thận với “khoảng cách 0 giây”

Hai event cùng giây có thể là retry, thao tác khác nhau thật, hoặc do timestamp chỉ có độ phân giải một giây. Không suy nhiều phiên quay lại độc lập từ nhiều event sát nhau. Nếu dùng session boundary, cần **định nghĩa session theo mục tiêu** (ví dụ gap 30 phút), và kiểm tra độ nhạy; quy tắc 30 phút không phải định luật chung.

## 12. Trở lại theo ngày, theo tuần hay theo cơ hội?

Một cửa sổ retention tốt cân bằng ba mục tiêu:

- **Không quá hẹp** đến mức phần lớn người dùng có nhịp tự nhiên bị gắn nhãn inactive.
- **Không quá rộng** đến mức số liệu phản ứng quá chậm với thay đổi sản phẩm.
- **Có ý nghĩa hành động:** người được đếm có thật sự nhận lại giá trị hay chỉ tình cờ tương tác?

### 12.1. Lựa chọn đề xuất cho hai vai trò

**Người tìm thuê:** W1/W2 theo **7 ngày tương đối** có thể là điểm khởi đầu nếu nhu cầu tìm thuê còn kéo dài. Nên bổ sung **search quality**, lưu tin, liên hệ hợp lệ và **kết quả tìm được nhà** để tránh khuyến khích tìm kiếm lặp lại vô ích.

**Chủ tin đăng:** W4 hoặc một cửa sổ **cơ hội xác nhận tin** có thể hữu ích hơn D7 nếu chủ nhà không cần kiểm tra hằng ngày. Nên phân biệt **tin còn hoạt động**, **tin đã cho thuê**, **tin hết hạn** và lời nhắc chính thức, vì mỗi trạng thái thay đổi nhu cầu quay lại.

**Trên toàn nền tảng:** giữ **hai chuỗi retention theo vai trò** làm chuẩn chính. Một KPI gộp có thể cho tổng quan vận hành nhưng phải được báo kèm **tỷ trọng nhóm** và tên hành động trả về.

### 12.2. Có nên chọn cửa sổ có retention cao nhất?

Không. Nếu thử D1, D3, D7, W1, W2, W4 và chỉ giữ một cửa sổ cho tỷ lệ đẹp, đó là **metric selection after seeing outcome**. Cách làm tốt hơn:

1. Chốt sơ bộ theo **công việc và nhịp sử dụng dự kiến**.
2. Khảo sát dữ liệu lịch sử/cohort pilot để hiệu chỉnh khoảng theo mục tiêu đo lường.
3. Ghi **metric version, event contract, window**.
4. Dùng một khoảng **primary** đã chốt và một số khoảng **diagnostic/sensitivity**.
5. Khi thay đổi định nghĩa, **đổi version, ghi lý do và không vẽ nối chuỗi cũ–mới như cùng một metric**.

## 13. Retention, reactivation, resurrection và frequency

Các thuật ngữ nghe giống nhau nhưng đo những điều khác nhau.

| Khái niệm | Định nghĩa minh họa | Cần nêu rõ |
| --- | --- | --- |
| **Exact-period retention** | Có return action ở W4 trong cohort gốc | W4=[28,35), mẫu số người đủ tuổi |
| **Cumulative return** | Có ít nhất một action ở bất kỳ W1–W4 | Bắt đầu/kết thúc khoảng, không đếm lặp |
| **Continuous retention** | Có action ở **mọi cửa sổ** W1, W2, W3, W4 | Điều kiện lồng nhau do metric, **khác exact W4** |
| **Rolling/on-or-after retention** | Có action ở hoặc sau mốc W4 tới một hạn quan sát | Hạn kết thúc và cơ hội follow-up phải tương đương |
| **Reactivation/resurrection** | Quay lại sau một giai đoạn được định nghĩa inactive | Định nghĩa inactive, không chỉ một tuần ngẫu nhiên |
| **Frequency** | Số lần hành động hợp lệ/người trong một kỳ | Đếm events/visits, tách khỏi tỷ lệ người |
| **Stickiness** | Ví dụ DAU/MAU theo cùng một định nghĩa active | Không phải retention cohort, dễ bị nhầm |
| **Churn** | Ngừng sử dụng theo điều kiện/horizon đã chốt | Không tự suy churn vĩnh viễn từ thiếu event W4 |

### 13.1. Một ví dụ về reactivation

Giả sử người A có search hợp lệ ở W1, **không có hành động đủ điều kiện ở W2/W3**, rồi search ở W4. Người ấy là **retained tại W4 theo exact-period**, đồng thời có thể là **reactivated** nếu quy tắc kinh doanh xác định **hai tuần liên tiếp không dùng** là trạng thái inactive.

Nếu sản phẩm sử dụng theo tháng, hai tuần không thao tác có thể **hoàn toàn bình thường**; gắn nhãn “resurrected” có thể thiếu ý nghĩa. Cần xây ngưỡng inactive từ **nhịp dự kiến và cơ hội sử dụng**, không copy nguyên ngưỡng từ một ứng dụng hoạt động hằng ngày.

### 13.2. Tính chất tập hợp của continuous retention

Với `U_{Wk}` là tập người có action ở tuần `k`:

\[
U_{\mathrm{continuous},W4}
=U_{W1}\cap U_{W2}\cap U_{W3}\cap U_{W4}.
\]

Tập này **không thể lớn hơn** bất cứ một tuần thành phần nào. Nhưng exact W4 chỉ là `U_{W4}` và có thể gồm người **không có W1**. Nếu công cụ hiển thị biểu đồ retention luôn giảm, hãy kiểm tra nó có dùng **continuous retention** thay vì exact-period hay không.

## 14. Hoàn thành nhu cầu là kết quả tốt, không mặc định là churn

Đặc biệt với **marketplace và sản phẩm giao dịch không thường xuyên**, giảm tần suất sử dụng không nhất thiết là thất bại:

- Người tìm thuê đã ký hợp đồng phù hợp có thể **không cần tìm thêm**.
- Chủ tin đăng đã cho thuê thành công có thể **không cần cập nhật availability** cho tin đó.
- Một người sử dụng dịch vụ hai năm một lần nhưng luôn hoàn thành tốt công việc vẫn có thể có **giá trị vòng đời cao**.

Vì vậy, nên đọc retention bên cạnh **job completion, outcome quality và cơ hội tái sử dụng**.

### 14.1. Các kết cục cạnh tranh

Đặt các trạng thái có thể xảy ra sau activation:

~~~mermaid
flowchart TD
    A["Đã activation, còn nhu cầu/cơ hội"] --> B["Quay lại thực hiện core action"]
    A --> C["Hoàn thành mục tiêu (thuê/cho thuê thành công)"]
    A --> D["Hết cơ hội / tin hết hạn"]
    A --> E["Chưa có return trong cửa sổ"]
    E --> F["Có thể quay lại sau cửa sổ"]
    E --> G["Có thể ngừng sử dụng dài hạn"]
~~~

Trong dữ liệu thật, các trạng thái có thể chuyển đổi và có đường nhánh phức tạp. Nhưng sơ đồ nhắc rằng **không nhìn thấy return action** có thể do **thành công, thay đổi opportunity, right censoring, thiếu tracking hoặc không muốn dùng nữa**. Một tỷ lệ retention đơn độc không phân biệt hết các lý do.

### 14.2. Báo gì bên cạnh retention?

- **Tỷ lệ người tìm thuê tìm được nơi ở phù hợp** theo outcome đo được/hợp pháp.
- **Tỷ lệ tin cho thuê thành công**, thời gian từ đăng tới thuê, chất lượng yêu cầu.
- **Tỷ lệ còn cơ hội quay lại**: còn tìm thuê, tin còn active, có hàng hóa/nguồn cung cần quản lý.
- **Repeat value** trong người còn nhu cầu, nhưng không xóa nhóm hoàn thành khỏi original-cohort metric một cách lặng lẽ.
- **Reactivation sau nhu cầu mới** hoặc repeat transaction ở horizon dài hơn khi phù hợp.

Không tối ưu “để người dùng phải quay lại nhiều lần” nếu điều đó đồng nghĩa **không giải quyết được công việc của họ**.

## 15. Maturity, right censoring và dữ liệu đến muộn

Một người activation vào `t_0` chỉ có thể được đánh giá W4 khi hệ thống có đủ khả năng quan sát tới:

\[
t_0+35\text{ ngày}+\text{ingestion/watermark lag}.
\]

Trong bộ học tập, `t_0` là 01/07/2026 và `data_as_of` là 08/08/2026, nên W4 đã kết thúc ngày **05/08/2026** và được giả định đã đủ dữ liệu.

### 15.1. Không tính người chưa đủ ngày là không quay lại

**Ví dụ độc lập, không cộng vào cohort 800 người:** có 600 người activation, trong đó **400 đã đủ tuổi W4**, còn **200 chưa tới hết W4**. Trong 400 người matured có **100 người** quay lại W4.

- Đúng cho **matured cohort**: `100/400=25\%`.
- Nếu gán 200 người pending thành không quay lại: `100/600\approx16,67\%` — **bị kéo thấp giả** vì thiếu thời gian.

Ngay cả khi dùng 400 matured, nên báo họ activation ở thời điểm nào, vì cohort mới có thể khác về sản phẩm/traffic/seasonality. Không gọi kết quả của 400 người là tỷ lệ toàn bộ 600 người mà không có giả định suy rộng.

### 15.2. “Không có event” cần ít nhất ba trạng thái

| Trạng thái tại cửa sổ | Có thể dùng như retention=0? | Ghi chú |
| --- | --- | --- |
| **`RETURNED`** | Không; giá trị là 1 | Đã thấy action hợp lệ đúng cửa sổ |
| **`VERIFIED_NO_RETURN`** | **Có**, nếu coverage đủ và cửa sổ đã đóng | Không thấy action **trong giới hạn đo đã xác minh** |
| **`PENDING_WINDOW`** | **Không** | Chưa đủ tuổi để xét Wk |
| **`UNKNOWN_COVERAGE`** | **Không** | Thiếu telemetry/quyền đo/identity |
| **`LATE_UNRESOLVED`** | **Chưa** | Event thuộc kỳ cũ có thể còn đến |
| **`NOT_AT_RISK`** | Phụ thuộc định nghĩa metric | Mất cơ hội, đã hoàn thành mục tiêu hoặc đóng listing |

Nếu mọi người có trạng thái đầy đủ, retention exact-week theo cohort là phép chia đơn giản. Nếu thiếu có chọn lọc theo app version, vai trò hoặc mức độ sử dụng, chỉ dùng người có event nhìn thấy có thể tạo **selection bias**; cần báo coverage, cân nhắc cận/sensitivity và nguồn bổ sung hợp lệ.

## 16. Seasonality và “ngày có lý do quay lại”

Hai người có cùng nhu cầu nhưng khác **ngày activation** có thể có xác suất quay lại khác vì:

- Cuối tuần/ngày làm việc, ngày lễ, lịch chuyển nhà.
- Đầu/tháng cuối tháng, kỳ lương, mùa cao điểm chuyển chỗ ở.
- Chu kỳ nhắc chủ tin cập nhật availability, hết hạn hoặc chính sách sản phẩm.
- Chiến dịch quảng cáo thay đổi thành phần người dùng trong cohort.
- Thay đổi nguồn cung, thị trường hoặc thời điểm niêm yết.

### 16.1. Relative age vs calendar time

**Cohort age:** ngày/tuần kể từ `t_0` của mỗi người. Dùng để so **retention tại cùng tuổi sử dụng**.

**Calendar time:** ngày/tuần/tháng thật khi action xảy ra. Dùng để kiểm tra **mùa vụ, chiến dịch hoặc sự cố tracking**.

Một cohort heatmap nên giữ cả hai tọa độ: **hàng là thời điểm activation**, **cột là tuổi cohort**, và chỉ hiện ô đã **matured**. Nếu W4 của cohort tháng mới chưa tới hạn, phải hiển thị **NA/pending**, không tô màu 0%.

### 16.2. Đánh giá chu kỳ trước khi làm thay đổi metric

Không chọn nhịp tuần chỉ vì đỉnh retention ở thứ Ba. Hãy xem nhiều tháng, kiểm tra tác động lịch nhắc/notification và cơ cấu người. Nếu một chính sách nhắc tin được triển khai, peak hành vi sau thông báo có thể là **policy-induced cadence** chứ không phải tự nhiên. Nhịp sử dụng cần xem cả **cơ chế sản phẩm lẫn nhu cầu ngoài sản phẩm**.

## 17. Phân khúc retention và nguy cơ so sai cohort

Ngay trong dữ liệu minh họa, W1 ở người tìm thuê là **32%**, chủ tin **15%**; nhưng W4 ở người tìm thuê **12%**, chủ tin **31,67%**. Một biểu đồ gộp bỏ hai vai trò có thể **che hai nhịp sử dụng trái chiều**.

Nếu mỗi tháng tỷ lệ người tìm thuê/chủ tin thay đổi, tổng `R_{all,k}` có thể đổi do **mix**, không phải do hiệu suất từng nhóm tăng/giảm. Với một metric gộp:

\[
R_{all,k}
=\frac{N_rR_{r,k}+N_hR_{h,k}}{N_r+N_h}.
\]

Trong đó `N_r,N_h` là số người trong cohort từng vai trò. Đây là **trung bình có trọng số theo người**, không phải trung bình đơn giản hai tỷ lệ.

### 17.1. Phân khúc nào có thể hữu ích?

- **Vai trò trước activation:** người tìm thuê, chủ tin.
- **Nguồn tham gia/thiết bị** đo trước hoặc tại `t_0`.
- **Nhu cầu ban đầu** có chứng cứ hợp lệ, không suy từ hậu quả sau return.
- **Cohort theo tháng/tuần activation** để xem thay đổi theo phiên bản sản phẩm.
- **Mức cơ hội sử dụng** tại entry, nếu có tiêu chí rõ và dữ liệu hợp lệ.

Không tùy tiện chia theo **“người đã quay lại nhiều”** rồi kết luận họ có retention cao; đó là **định nghĩa theo chính outcome**. Nếu dùng hành vi hậu activation làm segmentation, ghi đây là phân tích mô tả/khám phá, không là bằng chứng nhân quả.

### 17.2. Vì sao không so W1 renter với W4 host để kết luận vai trò nào “tốt hơn”?

Hai điểm ở **khác tuổi cohort** và **khác event**. Một role-specific metric trả lời: hành vi có ý nghĩa cho vai trò ấy có xuất hiện trong cửa sổ mong đợi không? Chưa có cơ sở coi **32% renter W1** và **31,67% host W4** là hai đại lượng đo cùng giá trị kinh doanh.

So sánh giữa vai trò nên diễn giải **theo công việc, opportunity, kết quả và nguồn lực**, không chỉ xếp thứ tự theo retention số học.

## 18. Chọn nhịp làm primary và lập phân tích độ nhạy

Một quy tắc thực hành:

1. **Primary retention theo vai trò**: một event contract và cửa sổ phản ánh công việc cần hoàn thành.
2. **Diagnostic windows**: W1, W2, W3, W4 cùng định nghĩa để thấy hình dạng hoạt động theo thời gian.
3. **Cumulative-return view**: có ai quay lại ít nhất một lần trong [7,35)?
4. **Frequency view**: mỗi người có bao nhiêu lượt hợp lệ khi đã có opportunity?
5. **Outcome view**: tìm/cho thuê thành công, không ép người hoàn thành phải quay lại.
6. **Completeness view**: denominator matured, unknown, late events, tracking version.

Nếu phải đặt giả thuyết ban đầu:

- Với **người tìm thuê còn nhu cầu**, W1 hoặc W2 có thể là cửa sổ khả dụng, nhưng nên xác minh bằng gaps/cơ hội.
- Với **chủ tin còn active**, W4 hoặc kỳ kiểm tra availability có thể phù hợp, nhưng cần biết lịch quy trình thực tế.

**Đừng áp cùng một cửa sổ làm “điểm số giữ chân chung” nếu hai nhóm không có cùng cơ hội và tần suất nhận giá trị.**

### 18.1. Tác dụng của sensitivity theo cửa sổ

Nếu kết luận “retention cải thiện” chỉ đúng ở D7 exact mà không đúng ở W1 hoặc W2, cần xem:

- Chỉ là **dịch thời điểm hành vi** từ ngày này sang ngày khác?
- Push hoặc thông báo có tạo **ngày đỉnh nhân tạo**?
- Người quay lại có tạo **giá trị bền vững** hay chỉ mở app?
- Cohort đã **cùng thời gian quan sát** chưa?
- Có kiểm soát **nhiều phép thử** nếu liên tục chọn cửa sổ có p nhỏ?

Sự ổn định qua các cửa sổ không tự chứng minh nhân quả, nhưng giúp tránh phụ thuộc vào một timestamp hẹp.

## 19. Hình thức báo cáo retention dễ kiểm tra

Một bảng hoặc heatmap retention tốt có:

| Thành phần | Cần thể hiện |
| --- | --- |
| **Tên metric** | `qualified_search_return_weekly` hay `host_availability_review_return` |
| **Đối tượng** | Cohort kích hoạt, role, nguồn và tiêu chí eligibility |
| **Age window** | W1 [7,14), W4 [28,35) kể từ `t_0` |
| **Tử số/mẫu số** | Ví dụ **160/500**, không chỉ “32%” |
| **Matured N** | Số người thực sự đủ thời gian/có coverage |
| **Unknown/pending** | Số và lý do, không chuyển thành 0 |
| **Sample size/CI** | Nếu suy rộng thống kê, dùng mô hình/khoảng phù hợp |
| **Source/version** | Event dictionary, data_as_of, code/metric version |
| **Caveat** | Vai trò khác nhau có nhịp và outcome khác nhau |

Không nên ghép màu heatmap theo **D7 exact**, một ô khác theo **bất kỳ trong tuần**, ô thứ ba theo **on-or-after 28 ngày** rồi cho rằng đó là một dãy retention cùng định nghĩa.

### 19.1. Cách mô tả kết quả mẫu

> “Trong cohort giả định **500 người tìm thuê** đã hoàn thành tìm kiếm đầu tiên, **160 người (32%)** có ít nhất một tìm kiếm mới hợp lệ ở ngày 7–13, giảm xuống **60 người (12%)** ở ngày 28–34. Trong **300 chủ tin đăng**, tỷ lệ xác nhận availability thủ công ở cùng hai cửa sổ là **15%** và **31,67%**. Hai role sử dụng **return events khác nhau**; sự khác biệt phù hợp với khả năng nhịp dùng khác nhau nhưng không chứng minh vai trò nào mang lại giá trị cao hơn hoặc vì sao một người không quay lại.”

### 19.2. Khi báo cáo cho quản lý

Không viết: “Chủ tin W1 chỉ 15%, nên phải gửi push hằng ngày.” Tỷ lệ thấp trước một cơ hội sử dụng tự nhiên không nhất thiết là vấn đề.

Viết: “Cần xác minh **chu kỳ chủ tin có nhu cầu kiểm tra tin**, tỷ lệ tin còn active, tác động của nhắc lịch và kết quả cuối như thuê thành công; sau đó chọn cửa sổ retention theo cơ hội có ý nghĩa.”

## 20. Python/pandas: tạo cohort và event log có thể tái lập

Ví dụ tự chứa sau dùng **pandas và NumPy**, tái tạo đúng các tập chỉ số ở mục 8. Mỗi người có một `t_0` và một vai trò. Trong mỗi tuần được đánh dấu quay lại, người ấy sinh **một return action hợp lệ** vào một ngày từ đầu tuần đến hết ngày thứ sáu. Đây là **cách tạo dữ liệu học tập**, không phải một mô hình sinh hành vi thật.

~~~python
import numpy as np
import pandas as pd

T0 = pd.Timestamp("2026-07-01T00:00:00Z")
AS_OF = pd.Timestamp("2026-08-08T00:00:00Z")
INGESTION_LAG = pd.Timedelta(days=2)
WEEKS = ["W1", "W2", "W3", "W4"]

ROLE_SPEC = {
    "renter": {
        "n": 500,
        "activation": "qualified_search_completed",
        "return_event": "qualified_search_completed",
        "ranges": {
            "W1": (0, 160),
            "W2": (100, 210),
            "W3": (160, 230),
            "W4": (190, 250),
        },
    },
    "host": {
        "n": 300,
        "activation": "listing_published",
        "return_event": "availability_review_confirmed",
        "ranges": {
            "W1": (0, 45),
            "W2": (30, 105),
            "W3": (65, 155),
            "W4": (80, 175),
        },
    },
}

cohort_rows = []
event_rows = []
for role, cfg in ROLE_SPEC.items():
    for user_index in range(cfg["n"]):
        user_id = f"{role}_{user_index:04d}"
        cohort_rows.append({
            "user_id": user_id,
            "role_at_activation": role,
            "t0": T0,
            "activation_event": cfg["activation"],
            "full_return_coverage": True,
        })

        for week_index, week in enumerate(WEEKS, start=1):
            low, high = cfg["ranges"][week]
            if low <= user_index < high:
                day_offset = 7*week_index + (user_index % 7)
                event_rows.append({
                    "event_id": f"{user_id}:{week}",
                    "user_id": user_id,
                    "event_name": cfg["return_event"],
                    "event_time": (
                        T0 + pd.Timedelta(days=day_offset)
                    ),
                    "user_initiated": True,
                    "qualified": True,
                })

cohort = pd.DataFrame(cohort_rows)
event_log = pd.DataFrame(event_rows)
assert len(cohort) == 800
assert cohort["user_id"].is_unique
assert cohort.groupby("role_at_activation").size().to_dict() == {
    "renter": 500, "host": 300
}
assert len(event_log) == 705  # 400 renter + 305 host events.
assert event_log["event_id"].is_unique
assert event_log["event_time"].ge(T0 + pd.Timedelta(days=7)).all()
assert event_log["event_time"].lt(T0 + pd.Timedelta(days=35)).all()

# W4 kết thúc tại t0+35d và cần watermark trễ 2 ngày.
assert (
    AS_OF >= T0 + pd.Timedelta(days=35) + INGESTION_LAG
)
print("Cohort users:", len(cohort))
print("Synthetic return events:", len(event_log))
~~~

### 20.1. Vì sao không sinh event activation vào bảng return?

Với renter, tên event activation và return **giống nhau** (`qualified_search_completed`), nhưng return chỉ tính nếu **sau `t_0`** trong cửa sổ được công bố. Mã minh họa **không tạo event activation ở t0** trong `event_log`; activation đã được lưu trong `cohort`. Nếu dữ liệu thật chứa cả event ở `t_0`, bộ lọc cửa sổ **từ ngày 7 trở đi** sẽ loại activation khỏi W1–W4.

Đối với các chỉ số “quay lại trong 24 giờ”, phải thêm quy tắc tách **một lần sử dụng mới** thay vì mặc định bất cứ event vài giây sau activation là quay lại. Điều này đặc biệt quan trọng với event có thể bắn nhiều lần trong một session.

### 20.2. Vì sao 705 events khác 425 người duy nhất?

Trong bộ dữ liệu:

- Tổng số **user-week returns** (mỗi người có action trong một tuần) là `205+185+160+155=705`.
- Số **người duy nhất có ít nhất một return W1–W4** là `250+175=425`.

705 là số **lượt người–tuần** trong mô hình này; 425 là số **người duy nhất** trong cửa sổ gộp. Cả hai đúng trong ngữ cảnh riêng, nhưng **không thể thay mẫu số hoặc nhãn**.

## 21. Python: khử event lặp, gán tuần tương đối và tính exact retention

Chạy tiếp sau mục 20. Để thấy nguy cơ đếm trùng, ta mô phỏng một lần **gửi lại đúng cùng `event_id`** rồi khử bản sao kỹ thuật. Các event khác `event_id` nhưng nằm trong cùng tuần vẫn có thể là hành động hợp lệ; chúng sẽ được đếm **một người** trong tử số tuần.

~~~python
# Thêm một bản sao kỹ thuật (RETRY) của event đầu.
raw_events = pd.concat(
    [event_log, event_log.iloc[[0]].copy()],
    ignore_index=True,
)
assert len(raw_events) == 706
assert raw_events["event_id"].duplicated().sum() == 1

events_clean = (
    raw_events.sort_values(["event_time", "event_id"])
    .drop_duplicates(subset=["event_id"], keep="first")
    .copy()
)
assert len(events_clean) == 705

# Join MANY_TO_ONE: mỗi event thuộc đúng một user cohort.
returned = events_clean.merge(
    cohort[["user_id", "role_at_activation", "t0"]],
    on="user_id",
    how="inner",
    validate="many_to_one",
)
assert len(returned) == 705
returned["age_day"] = (
    (returned["event_time"] - returned["t0"])
    .dt.total_seconds() / 86400
)
assert returned["age_day"].between(7, 35, inclusive="left").all()

expected_event = {
    role: cfg["return_event"]
    for role, cfg in ROLE_SPEC.items()
}
assert (
    returned["event_name"] ==
    returned["role_at_activation"].map(expected_event)
).all()
assert returned["user_initiated"].all()
assert returned["qualified"].all()

# W1 là [day7,day14); W4 là [day28,day35).
returned["relative_week"] = (
    "W" + (returned["age_day"] // 7).astype(int).astype(str)
)
assert set(returned["relative_week"]) == set(WEEKS)

# Mỗi người đếm tối đa một lần/tuần dù nhiều event hợp lệ.
weekly = (
    returned.groupby(
        ["role_at_activation", "relative_week"]
    )["user_id"].nunique()
    .unstack(fill_value=0)
    .reindex(index=["renter", "host"],
             columns=WEEKS, fill_value=0)
)
assert weekly.loc["renter"].tolist() == [160, 110, 70, 60]
assert weekly.loc["host"].tolist() == [45, 75, 90, 95]

cohort_size = (
    cohort.groupby("role_at_activation")["user_id"]
    .nunique()
    .reindex(["renter", "host"])
)
retention_rate = weekly.div(cohort_size, axis=0)
assert np.allclose(
    retention_rate.loc["renter"].to_numpy(),
    [0.32, 0.22, 0.14, 0.12]
)
assert np.allclose(
    retention_rate.loc["host"].to_numpy(),
    [0.15, 0.25, 0.30, 95/300]
)

overall_counts = weekly.sum(axis=0)
assert overall_counts.tolist() == [205, 185, 160, 155]
assert np.allclose(
    (overall_counts/len(cohort)).to_numpy(),
    [0.25625, 0.23125, 0.20, 0.19375]
)
print("Number returning, exact week:")
print(weekly)
print("Retention rates:")
print(retention_rate.round(4))
~~~

### 21.1. Cẩn thận khi so UTC với ngày địa phương

Các tuần trong bài là **7×24 giờ từ `t_0` ở UTC**. Nếu sản phẩm định nghĩa hoạt động theo **ngày địa phương của người dùng**, ngày có chuyển giờ mùa hè (*DST*) hoặc timezone không được quản lý có thể đổi nhãn ngày của action gần nửa đêm.

Trong dữ liệu thật, phải chọn quy tắc **calendar day in user timezone** hoặc **elapsed 24-hour periods**, rồi thực hiện nhất quán. Không lặng lẽ đổi giữa hai loại khi migration từ một công cụ analytics sang công cụ khác.

## 22. Python: D7 exact, cumulative return và người xuất hiện nhiều tuần

Chạy tiếp với bảng `returned` và `cohort`:

~~~python
# D7: đúng ngày t0+7d đến trước t0+8d.
d7_users = returned.loc[
    returned["age_day"].between(7, 8, inclusive="left"),
    "user_id",
].nunique()
assert d7_users == 30  # 23 renter + 7 host.
assert np.isclose(d7_users/len(cohort), 0.0375)

# Bất kỳ hành động nào trong [day7,day35) là một user.
unique_returners = (
    returned.groupby("role_at_activation")["user_id"]
    .nunique()
    .reindex(["renter", "host"])
)
assert unique_returners.to_dict() == {
    "renter": 250,
    "host": 175,
}
assert unique_returners.sum() == 425
assert np.isclose(unique_returners["renter"]/500, 0.50)
assert np.isclose(unique_returners["host"]/300, 175/300)
assert np.isclose(unique_returners.sum()/800, 0.53125)

# Cumulative return từng mốc: hợp W1..Wk,
# chỉ tăng hoặc giữ nguyên theo k.
cumulative = {}
for role in ["renter", "host"]:
    cumulative_counts = []
    for k in range(1, 5):
        n_returned = returned.loc[
            (returned["role_at_activation"] == role)
            & (returned["age_day"] >= 7)
            & (returned["age_day"] < 7*(k+1)),
            "user_id",
        ].nunique()
        cumulative_counts.append(n_returned)
    assert all(
        a <= b
        for a, b in zip(
            cumulative_counts[:-1], cumulative_counts[1:]
        )
    )
    cumulative[role] = cumulative_counts

assert cumulative["renter"] == [160, 210, 230, 250]
assert cumulative["host"] == [45, 105, 155, 175]
print({
    "exact_D7_retention_all": d7_users/len(cohort),
    "exact_W1_retention_all": overall_counts["W1"]/len(cohort),
    "ever_returned_W1_W4": unique_returners.sum()/len(cohort),
    "cumulative_counts": cumulative,
})

# Cảnh báo: không cộng bốn tuần để tính unique returners.
assert overall_counts.sum() == 705
assert overall_counts.sum() != unique_returners.sum()
~~~

### 22.1. Vì sao cumulative counts minh họa có thể tính chính xác?

Vì dữ liệu học tập có **ID ổn định**, danh sách event đầy đủ, cùng `t_0` và các tập tuần đã cho. Trong thực tế, nếu có identity fragmentation, người có hai thiết bị có thể bị đếm thành hai người; nếu một ID dùng chung, có thể gộp sai hành vi hai người. Không dùng định danh vượt quyền riêng tư để “đạt đủ” mẫu số.

### 22.2. Chỉ có tổng từng tuần thì tính union được không?

**Không.** Nếu chỉ biết W1=160 và W2=110 của renter mà không có thông tin ai trùng nhau, số người xuất hiện ở **ít nhất một trong hai tuần** có thể nằm giữa **160** và **270** (còn bị chặn bởi cohort 500). Chỉ có bảng tổng tuần **không đủ** để kết luận chính xác số người unique W1–W2. Cần dữ liệu người–tuần được phép dùng hoặc một nguồn tổng hợp đã tính union với cùng ID/grain.

## 23. Python: phân phối khoảng cách giữa những lần dùng có ý nghĩa

Nếu muốn khám phá cadence, dùng **event-time gaps** giữa những return actions khác nhau. Mã sau tính trên `returned`; lưu ý đây **chỉ là những người có ≥2 events** trong phần dữ liệu được cung cấp, không đại diện cho toàn bộ 800 người.

~~~python
events_sorted = returned.sort_values(
    ["user_id", "event_time", "event_id"]
).copy()
events_sorted["previous_event_time"] = (
    events_sorted.groupby("user_id")["event_time"].shift(1)
)
events_sorted["gap_days"] = (
    (events_sorted["event_time"] -
     events_sorted["previous_event_time"])
    .dt.total_seconds() / 86400
)

gaps = events_sorted.dropna(
    subset=["gap_days"]
).copy()
assert gaps["gap_days"].gt(0).all()
assert gaps["gap_days"].between(7, 28).all()

gap_summary = (
    gaps.groupby("role_at_activation")["gap_days"]
    .agg(
        n_observed_gaps="count",
        median_gap_days="median",
        mean_gap_days="mean",
    )
)
print(gap_summary.round(2))

# Không gán 'gap = 0' cho người không có lần quay lại thứ hai.
# Nếu muốn nghiên cứu time-to-next-return cho toàn cohort,
# cần phương pháp quản lý censoring/cơ hội theo thiết kế.
~~~

**Giới hạn quan trọng:** dữ liệu này chỉ tạo event trong W1–W4, không mô phỏng đầy đủ hành vi ngày 1–6 hoặc sau ngày 34. Phân phối gaps được tính **có điều kiện trên người có nhiều return actions được ghi**, không ước lượng nhịp sử dụng tự nhiên của toàn bộ quần thể. Ngoài ra, do event được đặt tại ngày `7k+(index\bmod7)`, đỉnh gaps một phần do **cơ chế dựng dữ liệu**, không phải quy luật hành vi ngoài thực tế.

### 23.1. Survival/time-to-return khi có người chưa quay lại

Với mỗi người, nếu cần thời gian từ activation đến **return đầu tiên**, định nghĩa:

\[
T_i=\min\{t_{ij}-t_{0,i}:\text{return action hợp lệ}\}.
\]

Nếu người đó chưa có action trước `data_as_of`, quan sát chỉ cho biết **`T_i` lớn hơn thời gian được theo dõi**, không phải `T_i=0` hoặc `T_i=\infty`. Với **independent censoring** và các điều kiện phù hợp, có thể dùng **Kaplan–Meier** hoặc mô hình hazard để mô tả time-to-event. Nếu **hoàn thành nhu cầu** khiến người đó không cần quay lại, cần cân nhắc **competing events** thay vì coi mọi trường hợp hoàn thành mục tiêu là censored độc lập.

## 24. Python/matplotlib: vẽ hai đường retention đúng ngữ nghĩa

Biểu đồ dưới đây đặt **hai vai trò trên cùng trục tuổi cohort** và dùng nhãn trực tiếp. Các tỷ lệ có chung đơn vị “% người của cohort role đã thực hiện return action hợp lệ trong cửa sổ”, nhưng **return action của hai vai trò khác nhau**, vì vậy hình chỉ giúp xem **hình dạng theo tuổi**, không chấm điểm vai trò nào tốt hơn.

~~~python
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(9, 5))
x = [1, 2, 3, 4]

for role, linestyle, marker in [
    ("renter", "-", "o"),
    ("host", "--", "s"),
]:
    vals = 100*retention_rate.loc[role, WEEKS].to_numpy()
    ax.plot(
        x, vals,
        linestyle=linestyle,
        marker=marker,
        linewidth=2,
        markersize=6,
    )
    ax.text(
        4.12, vals[-1],
        f"{role}: {vals[-1]:.1f}%",
        va="center",
    )

ax.set_xlim(0.8, 5.0)
ax.set_ylim(0, 40)
ax.set_xticks(x, WEEKS)
ax.set_yticks([0, 10, 20, 30, 40],
              ["0%", "10%", "20%", "30%", "40%"])
ax.set_xlabel(
    "Tuần tương đối sau activation: W1=day7–13, W4=day28–34"
)
ax.set_ylabel("Người có ≥1 return action đúng cửa sổ (%)")
ax.set_title("Nhịp quay lại quan sát khác nhau theo vai trò")
ax.grid(axis="y", alpha=0.2)
ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)
fig.tight_layout()
plt.show()
~~~

### 24.1. Cách đọc biểu đồ mà không phóng đại

- **Renter W1=32% → W4=12%**: exact-window return action xuất hiện ít hơn ở tuần muộn.
- **Host W1=15% → W4≈31,67%**: exact-window return action xuất hiện nhiều hơn ở tuần muộn.
- Không gọi đường host đi lên là “retention được cải thiện do chiến dịch” nếu không có thay đổi chính sách/thiết kế kiểm định.
- Không nối cứng các điểm giữa W1–W4 để nói người dùng mỗi ngày đều tăng/giảm; đường chỉ nối **bốn ước lượng theo cửa sổ**.
- Nếu chia cohort thành tháng khác nhau, **không vẽ W4 chưa matured thành 0**.

## 25. Base R: dựng dữ liệu theo cùng tập ID và tính tỷ lệ

Đoạn **base R tự chứa** sau tái tạo **800 người và 705 return events** theo đúng bộ chỉ số. Không cần package khác, không đọc file, không dùng dữ liệu thực.

~~~r
t0 <- as.POSIXct(
  "2026-07-01 00:00:00", tz = "UTC"
)
data_as_of <- as.POSIXct(
  "2026-08-08 00:00:00", tz = "UTC"
)
stopifnot(data_as_of >= t0 + 37*86400)

spec <- list(
  renter = list(
    n = 500L,
    event = "qualified_search_completed",
    ranges = matrix(c(
      0, 160,
      100, 210,
      160, 230,
      190, 250
    ), ncol = 2, byrow = TRUE)
  ),
  host = list(
    n = 300L,
    event = "availability_review_confirmed",
    ranges = matrix(c(
      0, 45,
      30, 105,
      65, 155,
      80, 175
    ), ncol = 2, byrow = TRUE)
  )
)

make_people <- function(role) {
  cfg <- spec[[role]]
  idx <- 0:(cfg$n-1L)
  data.frame(
    user_id = sprintf("%s_%04d", role, idx),
    role = role,
    t0 = rep(t0, cfg$n),
    stringsAsFactors = FALSE
  )
}

make_events <- function(role) {
  cfg <- spec[[role]]
  pieces <- lapply(1:4, function(k) {
    low <- cfg$ranges[k, 1]
    high <- cfg$ranges[k, 2]
    idx <- low:(high-1L)
    data.frame(
      event_id = sprintf("%s_%04d:W%d", role, idx, k),
      user_id = sprintf("%s_%04d", role, idx),
      event_name = cfg$event,
      event_time = t0 + 86400*(7*k + (idx %% 7)),
      week = paste0("W", k),
      stringsAsFactors = FALSE
    )
  })
  do.call(rbind, pieces)
}

cohort <- do.call(
  rbind, lapply(names(spec), make_people)
)
events <- do.call(
  rbind, lapply(names(spec), make_events)
)
rownames(cohort) <- NULL
rownames(events) <- NULL

stopifnot(
  nrow(cohort) == 800L,
  nrow(events) == 705L,
  !anyDuplicated(cohort$user_id),
  !anyDuplicated(events$event_id),
  all(events$event_time >= t0 + 7*86400),
  all(events$event_time < t0 + 35*86400)
)

weekly <- xtabs(~ user_id + week, data = events)
# Mỗi user có nhiều nhất một event/tuần trong bộ ví dụ.
stopifnot(all(weekly <= 1))

role_counts <- xtabs(
  ~ role + week,
  data = transform(
    events,
    role = sub("_.*$", "", user_id)
  )
)
stopifnot(
  identical(
    unname(as.numeric(role_counts["renter", ])),
    c(160, 110, 70, 60)
  ),
  identical(
    unname(as.numeric(role_counts["host", ])),
    c(45, 75, 90, 95)
  )
)

rate_renter <- unname(role_counts["renter", ])/500
rate_host <- unname(role_counts["host", ])/300
rate_overall <- colSums(role_counts)/800
stopifnot(
  isTRUE(all.equal(rate_renter, c(.32, .22, .14, .12))),
  isTRUE(all.equal(rate_host, c(.15, .25, .30, 95/300))),
  isTRUE(all.equal(
    unname(rate_overall),
    c(.25625, .23125, .20, .19375)
  ))
)

ever_returned <- tapply(
  events$user_id,
  sub("_.*$", "", events$user_id),
  function(ids) length(unique(ids))
)
stopifnot(
  ever_returned["renter"] == 250,
  ever_returned["host"] == 175,
  sum(ever_returned) == 425
)

d7_count <- sum(
  as.numeric(
    difftime(events$event_time, t0, units = "days")
  ) == 7
)
stopifnot(d7_count == 30)

print(role_counts)
cat("Retention W4 renter:", 100*rate_renter[4], "%\n")
cat("Retention W4 host:", 100*rate_host[4], "%\n")
cat("D7 exact all:", 100*d7_count/800, "%\n")
cat("Any W1-W4 all:", 100*sum(ever_returned)/800, "%\n")
~~~

### 25.1. Chú ý về `xtabs` và đơn vị

`xtabs(~user_id+week)` ở đây tạo một bảng **người×tuần**; mục đích là kiểm tra có bản ghi trùng **người trong một tuần** hay không. Trong dữ liệu thật, nếu một người thực hiện nhiều action hợp lệ trong W1, ô bảng có thể **lớn hơn 1** nhưng **retention vẫn đếm người đó một lần**. Vì vậy khi áp dụng trên raw logs thật, cần **deduplicate thành (user_id,week) có ít nhất một qualified return**, không dùng `sum(event_count)` làm tử số retention.

### 25.2. Nếu dùng R cho ngày theo lịch thay vì ngày 24 giờ

Mã trên dùng `86400` giây/ngày để mô phỏng UTC không có DST. Khi định nghĩa kỳ theo **ngày/tuần lịch địa phương**, cần dùng phép toán ngày theo timezone/cutoff phù hợp, kiểm tra DST và ngày cuối tháng. Không mặc định một tháng có `30×86400` giây.

## 26. PostgreSQL: tạo cohort và exact-week retention từ raw event

Mẫu SQL dưới đây là **schema minh họa**, không khẳng định các bảng tồn tại:

- `activation_cohort(user_id, role_at_activation, activated_at, eligible_flag, allowed_for_analysis)`: **một dòng/người**.
- `return_event_quality(user_id, verified_complete_through, capture_allowed)`: **một dòng/người**, phạm vi có thể xác minh event client được thu đầy đủ.
- `product_events(user_id, event_id, event_name, event_time, user_initiated, qualified)`: nhiều dòng/người, có thể có retry; giả định event schema và nguồn đã qua QA.

Tại sản phẩm thật, cần kiểm tra một **server-side source được phép dùng** và logic consent/retention policy trước khi tạo cohort. Không đọc raw event từ người không có quyền phân tích chỉ để lấp missingness.

~~~sql
-- PostgreSQL: tuổi cohort W1=[t0+7d,t0+14d), ... W4=[28d,35d).
-- Snapshot minh họa: 2026-08-08 00:00 UTC.
WITH params AS (
  SELECT
    TIMESTAMPTZ '2026-08-08 00:00:00+00' AS data_as_of,
    INTERVAL '2 days' AS allowed_lag
),
cohort AS (
  SELECT
    a.user_id,
    a.role_at_activation AS role,
    a.activated_at AS t0,
    q.verified_complete_through,
    COALESCE(q.capture_allowed, FALSE) AS capture_allowed
  FROM activation_cohort AS a
  LEFT JOIN return_event_quality AS q
    ON q.user_id = a.user_id
  WHERE a.eligible_flag = TRUE
    AND a.allowed_for_analysis = TRUE
    AND a.role_at_activation IN ('renter', 'host')
),
windows AS (
  SELECT 1 AS k, 7 AS low_days, 14 AS high_days
  UNION ALL SELECT 2, 14, 21
  UNION ALL SELECT 3, 21, 28
  UNION ALL SELECT 4, 28, 35
),
user_week AS (
  SELECT
    c.user_id, c.role, c.t0, w.k,
    CASE
      WHEN p.data_as_of < (
        c.t0 + w.high_days*INTERVAL '1 day'
        + p.allowed_lag
      ) THEN 'PENDING_WINDOW'
      WHEN c.capture_allowed IS NOT TRUE
        OR c.verified_complete_through IS NULL
        OR c.verified_complete_through <
           c.t0 + w.high_days*INTERVAL '1 day'
      THEN 'UNKNOWN_COVERAGE'
      ELSE 'MATURED_COMPLETE'
    END AS observation_status,
    EXISTS (
      SELECT 1
      FROM product_events AS e
      WHERE e.user_id = c.user_id
        AND e.event_name = CASE
          WHEN c.role = 'renter'
            THEN 'qualified_search_completed'
          WHEN c.role = 'host'
            THEN 'availability_review_confirmed'
        END
        AND e.user_initiated = TRUE
        AND e.qualified = TRUE
        AND e.event_time >= (
          c.t0 + w.low_days*INTERVAL '1 day'
        )
        AND e.event_time < (
          c.t0 + w.high_days*INTERVAL '1 day'
        )
    ) AS seen_return
  FROM cohort AS c
  CROSS JOIN windows AS w
  CROSS JOIN params AS p
)
SELECT
  role,
  k AS week_index,
  COUNT(*) AS cohort_users,
  COUNT(*) FILTER (
    WHERE observation_status = 'MATURED_COMPLETE'
  ) AS matured_users,
  COUNT(*) FILTER (
    WHERE observation_status = 'PENDING_WINDOW'
  ) AS pending_users,
  COUNT(*) FILTER (
    WHERE observation_status = 'UNKNOWN_COVERAGE'
  ) AS unknown_users,
  COUNT(*) FILTER (
    WHERE observation_status = 'MATURED_COMPLETE'
      AND seen_return
  ) AS known_returned_users,
  CASE
    WHEN COUNT(*) = COUNT(*) FILTER (
      WHERE observation_status = 'MATURED_COMPLETE'
    )
    THEN (
      COUNT(*) FILTER (WHERE seen_return)
    )::NUMERIC / NULLIF(COUNT(*), 0)
    ELSE NULL
  END AS original_cohort_retention_if_complete
FROM user_week
GROUP BY role, k
ORDER BY role, k;
~~~

### 26.1. Những điều SQL mẫu cố ý bảo vệ

- **Cohort lấy từ activation**, không lấy từ `product_events`; người không quay lại không biến mất.
- **CROSS JOIN bốn cửa sổ** tạo **một dòng/người/tuần**, giữ mẫu số gốc nhất quán.
- **EXISTS** chỉ hỏi có ≥1 event đúng vai trò/cửa sổ hay không; event retry không làm tăng số người.
- **PENDING_WINDOW** và **UNKNOWN_COVERAGE** tách khỏi **VERIFIED_NO_RETURN**.
- Tỷ lệ `original_cohort_retention_if_complete` trả **NULL** nếu bất kỳ người nào trong cohort/role/week chưa đủ điều kiện biết kết quả theo mẫu này.
- **Mọi cửa sổ theo từng `t0`**, không ép người activation ngày khác vào cùng ranh giới lịch.

Trên dữ liệu thật, một snapshot có missing thường nên có báo cáo **matured subset** riêng, coverage rate, phân tích sensitivity và quy tắc suy rộng được ghi; không tự xóa những người thiếu rồi gọi là retention đại diện **toàn bộ cohort**.

### 26.2. Các tiền đề query chưa chứng minh

1. `activation_cohort` có đúng **một bản ghi/người** ở mốc activation đã chọn và không chứa hai vai trò trùng denominator.
2. `return_event_quality` có đúng **một dòng/người**, coverage được xác minh theo event/phiên bản, không chỉ có heartbeat.
3. `activated_at` và `event_time` có **cùng timezone/semantics**, không dùng ingestion time thay hành vi.
4. `verified_complete_through` bao phủ **cửa sổ thật**, không chỉ là timestamp cuối cùng thấy event.
5. `event_name` có trigger đúng, `user_initiated` và `qualified` không tự bịa từ việc event tồn tại.
6. Nếu activation event và return event cùng tên, **event tại `t0`** không được tính vào return nhờ bộ lọc thời gian.
7. Nếu host không còn listing active hoặc renter đã hoàn thành nhu cầu, cần metric **opportunity/completion** riêng, không âm thầm loại họ khỏi original cohort.
8. Các trường `allowed_for_analysis` và `capture_allowed` là **ví dụ logic governance**, phải dùng quy tắc thực tế đã phê duyệt; không coi SQL là căn cứ pháp lý.

## 27. Độ bất định và kiểm định retention: đừng coi mọi tuần độc lập

Các tỷ lệ ở bảng 6 là **tỷ lệ quan sát trong dữ liệu giả định**, không tự đòi hỏi p-value để mô tả. Nếu dữ liệu là mẫu của một quần thể rộng hơn hoặc muốn ước lượng ảnh hưởng của một thay đổi, cần xác định:

- **Estimand:** retention của toàn cohort thực đã biết, hay tỷ lệ kỳ vọng ở các cohort trong tương lai?
- **Sampling unit:** người dùng, tài khoản, listing hay cluster thị trường?
- **Repeated measures:** cùng người có thể đóng góp W1, W2, W3, W4, nên các quan sát **tương quan theo người**.
- **Maturity/missingness:** đối tượng được coi là không quay lại chỉ khi đã đủ thời gian/coverage.
- **Selection:** so renter với host là so các nhóm **không ngẫu nhiên** và hai return events khác nhau.
- **Multiplicity:** nhiều tuần, phân khúc, định nghĩa event/chiều nhìn tạo nhiều cơ hội thấy kết quả “đẹp”.

### 27.1. Một khoảng bất định minh họa cho một tỷ lệ

Ví dụ **renter W1**: `\hat p=160/500=0,32`. Nếu xem đây là 500 quan sát nhị phân độc lập lấy theo một cơ chế phù hợp, sai số chuẩn **xấp xỉ**:

\[
\widehat{SE}(\hat p)
=\sqrt{\frac{0{,}32(1-0{,}32)}{500}}
\approx0{,}02086.
\]

Khoảng **Wald 95%** minh họa:

\[
\hat p\pm1{,}96\widehat{SE}
\approx0{,}32\pm0{,}0409
\approx[\mathbf{27{,}9\%},\mathbf{36{,}1\%}].
\]

**Không diễn giải** đây là xác suất hậu nghiệm 95% rằng retention của người cụ thể nằm trong khoảng. Khoảng chỉ có ý nghĩa theo **giả định lấy mẫu/mô hình, định nghĩa cohort và coverage**. Khi mẫu nhỏ hoặc tỷ lệ gần 0/1, **Wilson interval** hoặc phương pháp thích hợp thường đáng cân nhắc hơn Wald.

### 27.2. W1 và W4 của cùng người không phải hai mẫu độc lập

Nếu muốn kiểm tra retention renter W1 **32%** so W4 **12%**, cả hai ước lượng đến từ **cùng 500 người**. Một kiểm định giả sử “hai mẫu độc lập, n=500 mỗi nhóm” có thể sai sai số chuẩn; nên dùng dữ liệu **user-level paired**, thiết kế phù hợp với câu hỏi như **McNemar** cho hai mốc nhị phân đã xác định trước, **GEE/cluster-robust** cho nhiều mốc, hoặc bootstrap **resample theo user/cluster**.

Với bảng aggregate **chỉ biết 160 và 60**, ta **không biết** bao nhiêu người xuất hiện ở cả W1 và W4 nếu thiếu thông tin overlap. Vì vậy không thể suy chính xác covariance của hai ước lượng chỉ từ hai tỷ lệ. Bộ dữ liệu học tập cung cấp tập ID ở mục 8 để người học xem overlap, nhưng một bảng tổng tuần thông thường thì **không đủ**.

### 27.3. Không biến câu hỏi retention thành cuộc săn p-value

Nếu thử hàng chục metric “D7 mở app”, “W1 tìm kiếm”, “W4 xác nhận”, “W3 có click” rồi chọn metric có p nhỏ nhất, kết luận confirmatory không còn đúng kế hoạch. Khi dùng retention làm primary outcome trong A/B, cần **đăng ký trước event, cohort, cửa sổ, family kiểm định, power và cách giám sát interim**; các lựa chọn bổ sung nên ghi nhãn exploratory/sensitivity.

## 28. Từ retention tới quyết định kinh doanh

Giả sử nhóm sản phẩm muốn đưa ra một đề xuất thực dụng cho từng vai trò.

### 28.1. Với người tìm thuê

**Quan sát:** W1 có **160/500=32%** quay lại tìm kiếm hợp lệ, W4 **60/500=12%**. Điều này có thể tương thích với việc nhu cầu tìm kiếm tập trung vào giai đoạn đầu.

**Chưa biết:** những người không quay lại có **tìm được nhà**, rời sản phẩm vì trải nghiệm kém, chuyển sang nơi khác hay đơn giản chưa có nhu cầu tiếp tục? Hai kết cục hoàn toàn khác nhau đều có thể tạo một tuần không return event.

**Kiểm tra tiếp theo:** liên kết dữ liệu outcome được phép dùng, nghiên cứu lý do hoàn thành/không hoàn thành, phân đoạn theo trạng thái nhu cầu; kiểm tra độ trễ và event tracking trước khi gửi thông báo kích hoạt lại.

### 28.2. Với chủ tin đăng

**Quan sát:** W1 có **45/300=15%** xác nhận availability, W4 **95/300≈31,67%**. Đây có thể là dấu hiệu vai trò này có nhu cầu kiểm tra theo kỳ dài hơn.

**Chưa biết:** các tin có còn đang nhận liên hệ không? Có lời nhắc W4 không? Hành động xác nhận có thật sự do chủ tin thực hiện, hay do job tự động/nhân viên hỗ trợ? Một hành động được đếm có tạo giá trị (tin chính xác hơn, giảm tin không còn cho thuê) không?

**Kiểm tra tiếp theo:** xác nhận event contract, lịch nhắc/chu kỳ quản lý tin, trạng thái active/closed và chất lượng thông tin tin đăng; đánh giá nhịp kỳ 4 tuần và alternative windows trên nhiều cohort.

### 28.3. Khi nào có thể thử nghiệm tăng retention?

Một giả thuyết có căn cứ:

> “Đối với chủ tin còn active và đến hạn kiểm tra availability, nhắc lịch phù hợp có thể tăng tỷ lệ **xác nhận thủ công đúng hạn** mà không làm tăng thông báo gây phiền hoặc tạo thao tác không có giá trị.”

Để đánh giá tác động:

- Chốt **đối tượng có cơ hội**, eligibility **trước assignment**, không chỉ người đã mở push.
- Randomize ở đơn vị phù hợp, giữ **assignment-based ITT** cho primary.
- Chốt **return action**, cửa sổ phù hợp với kỳ kiểm tra tin và **server-side outcome** nếu có.
- Theo dõi guardrails: opt-out notifications, spam, tin bị cập nhật sai, số contact không hợp lệ.
- Không lấy **app_open** làm thành công chính nếu mục tiêu là **availability được xác nhận chính xác**.
- Dự kiến **power và độ trễ đánh giá**: kỳ tự nhiên dài làm việc đọc kết quả quá sớm dễ sai.

Không dùng một biểu đồ retention mô tả để tuyên bố thông báo là nguyên nhân tăng giữ chân.

## 29. Những lỗi phổ biến khi định nghĩa quay lại

| Lỗi | Vì sao gây hiểu nhầm | Cách sửa |
| --- | --- | --- |
| Dùng `app_open` cho mọi vai trò | Open không chứng minh tạo giá trị | Chọn core return action theo job/role |
| Tính event activation là return | Tăng giả retention ngay ngày đầu | Tách `t_0` và yêu cầu lần mới/cửa sổ mới |
| Đếm retry hoặc event tự động | Bot/SDK tạo “active users” giả | Event ID, user-initiated, qualification |
| Dùng session count làm unique users | Một người nhiều session bị nhân | Chốt unit và distinct ID hợp lệ |
| Ghép owner và renter thành một return action mà không ghi | Hai hành vi khác và nhịp khác | Role-specific metrics và weighted mix được nêu rõ |
| Lấy trung bình tỷ lệ hai vai trò bằng nhau | Phớt lờ `500/300` làm mẫu số | Tỷ lệ tổng `sum(returners)/sum(cohort)` |
| Gọi W1 ngày 7–13 là “7 ngày đầu” | Sai cửa sổ: 7 ngày đầu thường ngày 0–6 | Ghi rõ khoảng `[t0+7,t0+14)` |
| Gọi D7 exact là rolling D7 | Khác định nghĩa “đúng ngày” và “sau ngày” | Nêu cả mốc bắt đầu/kết thúc |
| Dùng ngày lịch như số giây 24h bất chấp DST | Có thể phân tuần/ngày sai | Timezone và cách cộng ngày nhất quán |
| Cộng W1+W2+W3+W4 thành unique returners | Một người có thể ở nhiều tuần | Union theo user_id hoặc distinct user |
| Ép exact-week retention phải giảm | Các tập tuần không lồng nhau | Để số tăng/giảm đúng dữ liệu, so đúng metric |
| Gọi không quay lại là “churn vĩnh viễn” | Có thể đến muộn, thành công hoặc chưa có nhu cầu | Horizon, success/opportunity, censoring |
| Người chưa đủ tuổi W4 = 0 | Right censoring kéo tỷ lệ thấp | Matured N và PENDING rõ |
| Chỉ có heartbeat là coi đủ coverage | Có thể mất event core | Verify event-specific capture quality |
| Coi opt-out analytics là “không dùng” | Thiếu thu thập ≠ hành vi không xảy ra | Unknown và tôn trọng quyền riêng tư |
| Suy tự nhiên từ một peak W4 | Có thể do push/chính sách/mùa vụ | Nhiều cohort, lịch sản phẩm, nghiên cứu user |
| Median gap chỉ tính returners rồi suy toàn cohort | Selection/censoring bias | Time-to-event và right censoring phù hợp |
| Loại người thuê được nhà khỏi mẫu số mà không nói | Tráo estimand sau outcome | Original-cohort và opportunity-adjusted riêng |
| Dùng trigger sau assignment để so A/B như random | Post-treatment selection | Primary ITT, trigger protocol predeclared |
| So W1 và W4 bằng z-test hai mẫu độc lập | Cùng người lặp lại, covariance không bằng 0 | Paired/cluster-aware analysis |
| Chọn cửa sổ có p-value đẹp nhất | Multiple testing/metric fishing | Primary metric và analysis plan chốt trước |
| Không lưu version của return action | Đổi schema làm retention “tăng” giả | Metric contract, snapshot, code version |
| Đánh giá chỉ click lặp, không có outcome | Có thể khuyến khích người dùng tìm mãi | Job completion, guardrails, value |

## 30. Bài tập thực hành

Các bài sau dùng **đúng bộ dữ liệu giả định 800 người** gồm 500 người tìm thuê và 300 chủ tin ở mục 6–9, trừ khi ghi rõ **tình huống độc lập**. Không cộng các tình huống phụ vào cohort chính. Hãy tự làm trước, rồi mở đáp án.

### Bài 1 — Chọn return event

Vì sao `app_open` không nên là KPI giữ chân cốt lõi của cả người tìm thuê và chủ tin? Đề xuất **một return event có ý nghĩa** cho mỗi vai trò, nêu ít nhất hai loại event cần loại.

### Bài 2 — Cohort và activation

Nêu `unit`, `t_0`, số người từng vai trò và vì sao mẫu số 800 là **cohort đã activation**, không phải toàn bộ người xem sản phẩm.

### Bài 3 — D7 exact hay W1?

W1 được định nghĩa `[t_0+7d,t_0+14d)`. Sự kiện ở ngày 7, ngày 13, đúng ngày 14 thuộc kỳ nào? D7 exact khác W1 thế nào?

### Bài 4 — Tỷ lệ W1 theo vai trò

Tính W1 retention của người tìm thuê (**160/500**), chủ tin (**45/300**) và toàn cohort (**205/800**). Có nên nói toàn bộ sản phẩm có “retention 23,5%” chỉ bằng trung bình hai role?

### Bài 5 — Tỷ lệ W4 theo vai trò

Tính W4 retention của người tìm thuê (**60/500**) và chủ tin (**95/300**). Việc chủ tin W4 cao hơn W1 có phải lỗi vì “đường retention phải giảm” không?

### Bài 6 — Tính D7 exact trong bộ giả định

Với công thức ngày return `7k+(user\ index\bmod7)`, người tìm thuê W1 có 23 người đúng ngày 7, chủ tin 7 người. Tính D7 exact toàn cohort và so với W1.

### Bài 7 — Cumulative return

Theo tập ID ở mục 8, người tìm thuê có **250** người unique từng quay lại W1–W4 và chủ tin **175**. Tính cumulative-return rate theo từng vai trò và toàn cohort.

### Bài 8 — Cộng số lượng có đúng không?

Tổng các cột W1..W4 là bao nhiêu **lượt người–tuần**? Tại sao số này **không bằng** số người quay lại ít nhất một lần?

### Bài 9 — Hợp của hai tuần chỉ từ aggregate

Chỉ biết trong 500 người tìm thuê, W1 có 160, W2 có 110; **không biết** overlap. Số unique trong hợp W1∪W2 có thể ít nhất và nhiều nhất là bao nhiêu? Trong dữ liệu có tập ID đã cho, kết quả thực là bao nhiêu?

### Bài 10 — Continuous khác exact

Viết điều kiện cho **continuous W4 retention** và giải thích vì sao nó không nhất thiết bằng exact W4. Vì sao continuous-retained count không thể lớn hơn W1-retained count?

### Bài 11 — Nhịp dùng tự nhiên

Nhìn W1–W4 của renter và host, đề xuất **một giả thuyết về cadence** cho mỗi vai trò. Cần thêm ba loại dữ liệu/thông tin nào để kiểm tra thay vì mặc định tỷ lệ trong ví dụ là quy luật thật?

### Bài 12 — Người hoàn thành mục tiêu

Một người tìm thuê đã thuê được nhà ở W1, không có search mới ở W4. Có thể gọi họ “churn do sản phẩm thất bại” không? Nên báo kết quả nào bên cạnh retention?

### Bài 13 — Right censoring

Trong **tình huống độc lập**, 600 người activation, chỉ 400 người đã đủ ngày để đo W4 và 100 trong 400 quay lại. Tính retention trên matured cohort, rồi tính sai lầm nếu 200 pending bị gán 0.

### Bài 14 — Return event hay hoạt động tự động?

Một host có 4 event `availability_review_confirmed` trong W4 nhưng ba event do cron gửi và một do chủ tin tự xác nhận. Với contract trong bài, host ấy có được tính retained W4 không? Count bằng 1 hay 4?

### Bài 15 — Median gap

Một người có return actions cách nhau 8, 7 và 16 ngày; tính trung vị của ba khoảng. Vì sao trung vị chỉ của người có nhiều lần quay lại **không đại diện** cho toàn cohort?

### Bài 16 — So hai tuần cùng người

Một đồng nghiệp chạy z-test hai tỷ lệ **độc lập** để so renter W1=32% và W4=12%. Nêu vấn đề và đề xuất một phương pháp kiểm định/phân tích phù hợp với **same-user repeated observations**.

### Bài 17 — A/B và post-activation selection

Một UI mới giúp nhiều người đạt activation, nhưng đội phân tích chỉ giữ người **đã activation** rồi so retention giữa A/B như thể hai nhóm vẫn có cùng phân bố ban đầu. Nguy cơ là gì? Primary theo assignment nên được định nghĩa ra sao?

### Bài 18 — Viết khuyến nghị

Viết 4–6 câu gồm cohort N, hai role-specific return actions, W1/W4 của hai vai trò, cảnh báo nhịp dùng/hoàn thành nhu cầu và đề xuất kiểm tra tiếp trước khi thay đổi thông báo.

<details>
<summary>Đáp án và hướng tự đối chiếu</summary>

**Bài 1:** `app_open` có thể là mở nền/nhấn nhầm, không đo giá trị thực. Renter: **`qualified_search_completed` mới, do người dùng chủ động**, có kết quả hợp lệ. Host: **`availability_review_confirmed` thủ công**. Loại background prefetch, cron auto-refresh, notification delivered, retry/duplicate, hành động activation gốc.

**Bài 2:** Unit **`user_id` duy nhất** theo vai trò tại activation; `t_0=01/07/2026 00:00 UTC` trong ví dụ; **500 renter + 300 host = 800**. Tất cả đã đạt activation (tìm kiếm hợp lệ đầu tiên hoặc đăng tin đầu tiên), nên không phải mọi người từng ghé ứng dụng, và không đại diện quần thể người chưa activation.

**Bài 3:** Ngày **7–13** thuộc W1, đúng ngày **14** thuộc W2. D7 exact chỉ ngày `[7,8)`; W1 gồm cả `[7,14)`, nên W1 có thể lớn hơn D7. Cần ghi rõ day0 và timezone.

**Bài 4:** Renter `160/500=32\%`; host `45/300=15\%`; tổng `205/800=25,625\%`. Trung bình tỷ lệ không trọng số `(32+15)/2=23,5\%`, không phải số người quay lại chia cho 800. Hơn nữa, KPI tổng trộn **hai loại hành vi** nên phải ghi vai trò.

**Bài 5:** Renter `60/500=12\%`; host `95/300≈31,67\%`. **Không sai** vì exact W4 không yêu cầu người W4 cũng xuất hiện W1. Các tập exact-week không lồng nhau bắt buộc, nên đường có thể tăng.

**Bài 6:** D7 exact `(23+7)/800=30/800=3,75\%`, trong khi W1 `205/800=25,625\%`. Hai cửa sổ khác nhau; không có mâu thuẫn.

**Bài 7:** Renter `250/500=50\%`; host `175/300≈58,33\%`; tổng `425/800=53,125\%`. Đây là **có ≥1 return bất kỳ W1–W4**, không phải exact W4.

**Bài 8:** `205+185+160+155=705` **lượt người–tuần**, nhưng chỉ **425 người unique** trong hợp W1–W4 do trùng người qua tuần. Không dùng 705 làm số người giữ chân.

**Bài 9:** Với `|A|=160`, `|B|=110`, `N=500`, cận hợp là `\max(160,110)=160` đến `\min(500,160+110)=270`. Trong dữ liệu có ID: `[0,160)\cup[100,210)=[0,210)` → **210 người**.

**Bài 10:** Continuous W4 yêu cầu action hợp lệ trong **cả W1, W2, W3, W4**: `U_{W1}\cap U_{W2}\cap U_{W3}\cap U_{W4}`. Exact W4 chỉ yêu cầu `U_{W4}`. Giao tập là tập con của W1, nên số người continuous ≤ W1.

**Bài 11:** Giả thuyết renter cần tìm nhà chủ động trong **giai đoạn đầu**; host có cơ hội **kiểm tra tin ở kỳ muộn**. Cần kiểm tra **(1)** phân phối thời gian giữa các return actions với censoring, **(2)** tình trạng nhu cầu/listing và kết quả hoàn thành mục tiêu, **(3)** lịch nhắc, ngày trong tuần/tháng, seasonality và độ chính xác tracking. Không suy nguyên nhân từ bốn ô.

**Bài 12:** **Không.** Có thể người đó thành công và không còn nhu cầu search. Nên báo **tỷ lệ tìm được nhà, chất lượng contact, thời gian hoàn thành nhu cầu, cơ hội còn hoạt động** cùng retention; phân tích nhóm đã hoàn thành riêng khi phù hợp.

**Bài 13:** Matured W4 `100/400=25\%`. Nếu nhầm 200 pending thành không quay lại, `100/600≈16,67\%`, bị kéo thấp; phải ghi **matured denominator** và không suy ngay ra toàn bộ 600.

**Bài 14:** **Có**, nếu một event là xác nhận thực sự do host chủ động và hợp lệ. Host được tính **một người retained W4**, không phải bốn. Ba cron events **không được tính** theo contract; duplicate event cũng phải được loại.

**Bài 15:** Sắp `7,8,16` → trung vị **8 ngày**. Người không có lần quay lại kế tiếp bị right-censored/không có gap hoàn chỉnh; chỉ lấy người có nhiều hành động là **selection on returners**, dễ làm cadence trông ngắn hơn so với toàn cohort.

**Bài 16:** Hai tỷ lệ đến từ **cùng 500 người** nên có covariance, không phải hai mẫu độc lập. Có thể dùng **McNemar** cho hai chỉ báo W1/W4 với bảng cặp, hoặc **GEE/cluster-by-user bootstrap** cho nhiều tuần theo thiết kế. Chỉ có hai tổng 160 và 60 thì không có đủ overlap để tính sai số chuẩn cặp chính xác.

**Bài 17:** Activation là hành vi sau assignment và có thể bị treatment ảnh hưởng. Chỉ giữ người activation khiến A/B **không còn là hai tập tương đương theo randomization**. Primary ITT nên đo kết quả đã chốt **trên mọi người eligible/assigned từ trước can thiệp**, đồng thời activation và post-activation retention là các chẩn đoán riêng có nhãn, hoặc dùng triggered design có giả định phù hợp đã đăng ký trước.

**Bài 18:** Ví dụ: “Trong cohort giả định **800 người** activation, gồm **500 người tìm thuê** và **300 chủ tin**, sự kiện quay lại có giá trị được định nghĩa riêng: tìm kiếm mới hợp lệ do renter chủ động và xác nhận availability thủ công của host. Renter W1 **32%** và W4 **12%**, trong khi host W1 **15%** và W4 **31,67%**. Hai đường có thể phản ánh cơ hội và nhịp sử dụng khác nhau; chúng không tự chứng minh vai trò nào mang giá trị hơn. Người hoàn thành mục tiêu thuê/cho thuê có thể không cần tiếp tục dùng, nên không mặc định thiếu event là thất bại. Đề xuất kiểm tra phân phối thời gian quay lại, trạng thái còn cơ hội, tracking, lịch nhắc và kết quả hoàn thành trước khi thiết kế thử nghiệm thông báo theo vai trò.”

</details>

## 31. Checklist xác định return event và cadence

- [ ] **Câu hỏi kinh doanh** rõ: retention để hiểu giá trị gì và quyết định nào?
- [ ] Đã chốt **đơn vị**: user/account/listing/journey, không đếm số event như số người.
- [ ] **Cohort eligibility, activation và `t_0`** được định nghĩa, phiên bản hóa và có nguồn hợp lệ.
- [ ] Activation event **không** được tự tính thành return.
- [ ] **Return event** phản ánh hành động có giá trị do người dùng chủ động, không chỉ foreground/heartbeat.
- [ ] Có event dictionary cho **trigger, `event_id`, `user_id`, event_time, source, version**.
- [ ] Đã loại retry, auto-refresh, background prefetch và hoạt động kỹ thuật không liên quan.
- [ ] Đã định nghĩa **một lần quay lại mới**, session boundary nếu cần và cách xử lý nhiều event.
- [ ] Khi hai role có công việc khác nhau, có **return action theo role** và không so trực tiếp giá trị chỉ bằng %.
- [ ] Đã chọn **exact day**, **exact week**, **cumulative**, **rolling** hay **continuous** đúng câu hỏi.
- [ ] Các cửa sổ có **mốc bắt đầu/kết thúc `[a,b)`**, timezone, day0 và đơn vị thời gian rõ.
- [ ] Phân biệt **elapsed 24-hour periods** với ngày/tuần/tháng theo lịch địa phương.
- [ ] `N_g` là **đúng cohort gốc đã đủ tuổi**, không lọc chỉ người có return event.
- [ ] Chỉ người **matured và verified coverage** mới được coi là không quay lại.
- [ ] Có số lượng và lý do **PENDING_WINDOW, UNKNOWN_COVERAGE, LATE_UNRESOLVED**.
- [ ] Nếu listing đóng hoặc nhu cầu hoàn tất, có **opportunity/completion outcome** riêng.
- [ ] Không gọi mọi nonreturn là **churn vĩnh viễn**.
- [ ] Có kiểm tra **calendar seasonality, campaign, reminders, role mix, cohort age**.
- [ ] Nếu dùng inter-event gaps, đã nêu **selection/censoring** của người chưa có event kế.
- [ ] Nếu tính unique W1–W4, dùng **hợp ID** thay vì cộng các tuần.
- [ ] Không ép **exact W4** thành tập con W1; không nhầm với continuous retention.
- [ ] Tỷ lệ pha trộn được tính **theo người**, không trung bình các role tùy ý.
- [ ] Đã tách **observed return**, **frequency**, **job completion** và **business value**.
- [ ] Khi so W1 với W4 của cùng người, có xử lý **paired dependence** nếu suy luận thống kê.
- [ ] Khi so A/B, **primary cohort theo assignment/eligibility trước treatment**; không lọc hậu nghiệm chỉ người activated.
- [ ] Nếu đổi cửa sổ hoặc event, có **metric version** mới; không ghép chuỗi cũ–mới thiếu chú thích.
- [ ] Dashboard ghi **tử số/mẫu số, role, thời gian, snapshot và giới hạn diễn giải**.
- [ ] Có **quyền xử lý dữ liệu, minimization, access control** và không vượt consent để ghép danh tính.

## 32. Ghi nhớ

**Retention không phải “người dùng có quay lại mở ứng dụng không”, mà là “một đơn vị trong cohort có lặp lại hành động tạo giá trị khi phù hợp với nhịp nhu cầu của họ không?”** Cần xác định **activation, return event, unit, `t_0`, cửa sổ, trạng thái opportunity và độ đầy đủ dữ liệu** trước khi tính tỷ lệ.

Trong bộ dữ liệu học tập **800 người activation**, người tìm thuê có **W1=160/500=32%** và **W4=60/500=12%**, chủ tin có **W1=45/300=15%** và **W4=95/300≈31,67%**. **Exact W4** không bắt buộc nhỏ hơn W1. **D7 exact** của toàn cohort chỉ **30/800=3,75%**, còn **W1=205/800=25,625%** vì cửa sổ khác nhau. Cộng bốn tuần cho **705 lượt người–tuần** nhưng chỉ có **425 người unique** từng quay lại trong W1–W4; đó là hai đại lượng riêng.

Trong **DATA_ANALYTICS**, quy trình đáng tin là **đặt câu hỏi kinh doanh → hiểu job-to-be-done và cơ hội sử dụng → định nghĩa event quay lại có giá trị → khóa cohort/`t_0`/window → kiểm tra identity và coverage → tính retention đúng mẫu số → khảo sát gaps có xem censoring → so cadence theo role/cohort → đánh giá job completion, seasonality và độ bất định → thiết kế thử nghiệm khi cần kết luận nhân quả**. Một chỉ số giữ chân tốt giúp phân biệt **giá trị sử dụng lặp lại** với **tần suất thao tác không cần thiết**, đồng thời nói rõ những trường hợp chưa thể kết luận.
