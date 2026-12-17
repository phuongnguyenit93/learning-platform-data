# Phân tích funnel theo kênh, thiết bị, khách hàng và giai đoạn

Một đội sản phẩm cho thuê thiết bị đặt câu hỏi: **“Tại sao nhiều người đã xem thiết bị nhưng chưa hoàn tất đơn thuê? Vấn đề tập trung ở kênh quảng cáo, thiết bị di động, khách mới hay một bước cụ thể?”**

Bảng tổng hợp đầu tiên cho thấy **800 người** đi vào luồng tìm thuê, **591 người** xem chi tiết thiết bị, **347 người** bắt đầu checkout và **233 người** có đơn được xác nhận trong bảy ngày. Nếu chỉ nhìn tỷ lệ đầu–cuối **29,125%**, ta biết quy mô chuyển đổi nhưng **chưa biết bước nào thất thoát nhiều, nhóm nào bị ảnh hưởng hoặc vì sao**. Nếu chia nhỏ sai, chẳng hạn nhóm người ở mỗi bước theo **thiết bị họ đang dùng tại đúng bước đó**, thay vì thiết bị tại thời điểm vào funnel, số liệu còn có thể cho ra một funnel bị “đứt”, tăng số người vô lý ở một bước hoặc gán nhầm sự chuyển đổi sang nhóm khác.

Bài **“Phân tích funnel theo kênh, thiết bị, khách hàng và giai đoạn”** thuộc chương **Funnel và chuyển đổi**, học phần **DATA_ANALYTICS**. Phạm vi học phần là chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đề xuất khuyến nghị có căn cứ. Bài này hướng dẫn **định nghĩa funnel đúng đơn vị, xây chuỗi sự kiện theo thứ tự và cửa sổ thời gian, phân rã theo các chiều phân khúc ổn định và đánh giá độ tin cậy trước khi khuyến nghị**.

**Toàn bộ dữ liệu, ID, thời gian, số đếm, tỷ lệ và tình huống trong bài đều là giả định dành cho học tập**, không phải kết quả kinh doanh hay chính sách đo lường thực tế của Rental App. Các ngưỡng phân tích, ví dụ `7 ngày`, cần được quyết định dựa trên vòng đời thuê và câu hỏi kinh doanh thật khi ứng dụng.

**Quy tắc cốt lõi:** trong một **strict user-level funnel**, người được tính ở bước sau phải thuộc **tập người đã đi qua tất cả bước trước theo đúng thứ tự, trong đúng cửa sổ**. Khi phân nhóm, giữ **cùng đơn vị, cùng quần thể đầu vào và thuộc tính phân nhóm đã chốt tại thời điểm vào funnel**.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Viết **funnel contract** với quần thể đầu vào, khóa người dùng, event của từng bước, điều kiện thứ tự và cửa sổ theo dõi.
2. Phân biệt funnel theo **người dùng, session, checkout attempt và đơn hàng**, tránh đổi mẫu số trong lúc phân tích.
3. Tính **số người ở từng bước**, **tỷ lệ qua bước**, **tỷ lệ từ đầu funnel**, **drop-off count** và **drop-off rate**.
4. Phân biệt **strict/ordered funnel** với **loose/unordered funnel** và khi nào cần **attempt-level path**.
5. Phân tích cùng funnel theo **kênh có nguồn gốc rõ, thiết bị lúc vào phễu, khách mới/khách quay lại và giai đoạn trong phễu**.
6. Đọc kết quả theo **tổ hợp chiều** `channel × device × customer_type` mà không cộng trùng user hoặc suy khác biệt phân nhóm thành nhân quả.
7. Phân biệt **cohort theo tuần bắt đầu** với số conversion theo tuần xảy ra; dùng outcome window và snapshot đủ trưởng thành.
8. Tạo dữ liệu sự kiện tự chứa bằng Python/pandas, khử retry, lọc environment/bot, xây đường đi hợp lệ và kiểm số liệu bằng assertion.
9. Viết SQL khung tính strict funnel dựa trên `user_id`, timestamp, thứ tự và khóa `checkout_id`.
10. Phát hiện lỗi **identity, event semantics, cross-device, event time, attribution, missing data, denominator và join fanout**.
11. Dùng CI, mức mẫu nhỏ và cảnh báo **multiple comparisons/confounding** khi chọn nhóm cần ưu tiên.
12. Viết **decision memo và dashboard specification** cho funnel đa phân khúc, nêu đủ phát hiện, giới hạn và bước kiểm tra tiếp theo.

## 2. Từ câu hỏi kinh doanh đến funnel contract

Một funnel không phải dãy cột tự động sinh từ tên sự kiện. Nó là **một estimand có quy tắc**: ta đang đếm **ai, từ điểm xuất phát nào, trong bao lâu, với các bước nào và dưới những điều kiện nào**.

### 2.1. Hợp đồng funnel mô phỏng

| Thành phần | Đặc tả trong bài |
|---|---|
| **Mục tiêu** | Đo tỷ lệ người bắt đầu hành trình tìm thuê rồi có booking được xác nhận |
| **Đơn vị đếm** | **`user_id` duy nhất** — một người được ghi nhận tối đa một lần trong cohort |
| **Điểm vào** | `rental_landing_viewed`: người dùng đủ điều kiện chủ động truy cập trang tìm thuê |
| **Bước 1** | `rental_listing_viewed`: trang chi tiết thiết bị thật sự được hiển thị |
| **Bước 2** | `rental_checkout_started`: checkout state được tạo thành công |
| **Bước 3** | `rental_booking_confirmed`: backend xác nhận booking theo trạng thái đã chốt |
| **Thứ tự** | `landing ≤ listing < checkout < confirmation` theo event time thực tế |
| **Cửa sổ** | Các bước sau phải xảy ra **không muộn hơn 7 ngày tính từ landing đầu tiên của user** |
| **Cohort** | Tuần thứ Hai–Chủ nhật của **landing đầu tiên** trong giai đoạn tuyển người |
| **Enrollment** | Bốn tuần từ **05/10 đến 01/11/2026** theo giờ Việt Nam |
| **Snapshot** | Dữ liệu được giả định đã đủ và đối soát tại **05/11/2026** **cho các landing thực sự có trong bộ mô phỏng (chỉ ở bốn ngày thứ Hai)**; không áp dụng mặc định cho mọi landing có thể xảy ra tới 01/11 |
| **Timezone** | `Asia/Ho_Chi_Minh`, chốt từ `occurred_at` có timezone |
| **Điều kiện dữ liệu** | `production`, không internal/bot, có ID hợp lệ, event đúng semantic |
| **Kênh** | `organic` hoặc `paid`, chốt tại **landing** |
| **Thiết bị** | `mobile` hoặc `desktop`, chốt tại **landing** |
| **Loại khách** | `new` hoặc `returning`, dựa trên lịch sử **trước landing** |
| **Phạm vi kết luận** | Mô tả conversion của người **đã vào funnel**, không phải tỷ lệ trên mọi visitor/all registered users |

**Quy ước quan trọng:** mỗi `user_id` chỉ vào **một cohort** trong bộ dữ liệu minh họa. Trong sản phẩm thật, một người có thể thử nhiều lần; khi ấy cần chọn **first-entry user funnel**, **mỗi session**, hoặc **mỗi checkout attempt** và thay hợp đồng tương ứng. Không ép một người có ba checkout về một phép ghép mơ hồ rồi gọi đó là funnel theo lượt checkout.

### 2.2. Vì sao chọn `user_id` thay vì session hoặc đơn?

Một user có thể:

- Xem hai listing khác nhau trong cùng buổi.
- Bắt đầu checkout trên mobile rồi xác nhận trên desktop.
- Có nhiều session trong bảy ngày.
- Tạo hai checkout attempts nhưng chỉ một booking.
- Quay lại trang chi tiết sau khi đã bắt đầu checkout.

Nếu mục tiêu là **“bao nhiêu người vào hành trình có booking được xác nhận?”**, cần **đếm distinct `user_id`** theo cohort đã chốt. Nếu mục tiêu là **“checkout attempt nào được xác nhận?”**, cần dùng **`checkout_id`**, không dùng `user_id` làm khóa duy nhất.

| Câu hỏi | Grain đúng | Ví dụ mẫu số |
|---|---|---|
| Bao nhiêu người đến trang tìm thuê đã có booking? | User/cohort | Unique landing users |
| Bao nhiêu phiên tìm kiếm có checkout? | Session | Eligible sessions |
| Bao nhiêu lần thử checkout được xác nhận? | Checkout attempt | Unique checkout IDs |
| Bao nhiêu booking bị hủy? | Booking | Unique booking IDs |
| Bao nhiêu người có ít nhất một lỗi thanh toán? | User | Unique eligible users |

**Đổi grain là đổi câu hỏi.** Chỉ được so các tỷ lệ khi biết rõ numerator, denominator và identity của từng số.

### 2.3. Một số định nghĩa cần có trước khi phân tích

- **`rental_landing_viewed`**: phải là một lần người dùng có chủ đích truy cập hành trình, không phải prefetch của crawler. Với bài này, landing là mốc đủ điều kiện tuyển cohort.
- **`rental_listing_viewed`**: chi tiết listing được render; không chỉ nhận response API mà màn hình chưa hiển thị.
- **`rental_checkout_started`**: checkout state được tạo thành công; click nút nhưng backend lỗi chưa đủ.
- **`rental_booking_confirmed`**: trạng thái booking confirmed từ nguồn server authoritative; không chỉ màn hình “đang xử lý”.
- **`channel`**: nguồn đưa người dùng vào funnel, không phải kênh của event cuối.
- **`device`**: thiết bị khi landing, không thay đổi giữa các hàng stage của một người.
- **`customer_type`**: `new`/ `returning` được chốt **trước outcome** để tránh phân nhóm bằng kết quả.

Các quy tắc trên là **đề xuất học tập**. Nếu trong thực tế booking được xác nhận bởi host sau nhiều ngày, cần cửa sổ/horizon khác cho câu hỏi đó; không tự cắt mọi giao dịch ở ngày thứ bảy chỉ vì ví dụ dùng bảy ngày.

## 3. Sơ đồ funnel theo hành trình và kết quả

~~~mermaid
flowchart TD
    A["S0: Landing đủ điều kiện\n800 người"] --> B["S1: Xem listing\n591 người"]
    B --> C["S2: Bắt đầu checkout\n347 người"]
    C --> D["S3: Booking confirmed\n233 người"]
    A --> X["Không xem listing\n209 người"]
    B --> Y["Không bắt đầu checkout\n244 người"]
    C --> Z["Không xác nhận đúng hạn\n114 người"]
~~~

**Mỗi mũi tên chỉ sự tiến triển trong cùng tập người và cùng quy tắc thời gian.** Con số “không xác nhận đúng hạn” không nói tất cả 114 người đã bỏ hẳn việc thuê. Họ có thể xác nhận **sau 7 ngày**, dùng checkout mới, đặt qua kênh khác, gặp lỗi, hoặc đơn bị từ chối. Funnel mô tả **không đạt bước theo contract**, không tự giải thích nguyên nhân.

### 3.1. Phễu “đóng” và “mở”

- **Strict/ordered funnel**: cần đạt các bước theo thứ tự `S0→S1→S2→S3`. Người chỉ xem trang chi tiết nhưng không có landing hợp lệ theo rule không vào mẫu; booking không nối đúng checkout không được tính là đã qua cả bốn bước.
- **Loose/unordered funnel**: đếm người từng làm từng hành động trong kỳ, **không bắt buộc cùng đường đi/thứ tự**. Điều này có thể hữu ích cho báo cáo mức độ sử dụng tính năng, nhưng **không phải tỷ lệ tiến triển tuần tự**.
- **Open funnel**: cho phép người tham gia ở bước bất kỳ; mỗi bước có thể có mẫu số riêng và số bước sau **lớn hơn** bước trước. Không hiển thị nó như strict funnel giảm dần nếu business question yêu cầu tiến trình đầy đủ.
- **Attempt-level funnel**: một người có nhiều checkout, mỗi attempt có đường đi và outcome riêng; khi đó user-level kết quả “có ít nhất một booking” và attempt-level conversion khác nhau.

Trong bài thực hành, chúng ta dùng **strict, closed, user-level, first-entry funnel** với **một checkout khả dĩ mỗi người** trong dữ liệu sinh. Đây là lý do các tập người qua bước lồng nhau và số lượng giảm dần.

## 4. Số liệu tổng hợp mô phỏng của funnel

### 4.1. Tám tổ hợp phân khúc ban đầu

Bảng này là một bộ số duy nhất dùng xuyên suốt bài; **mỗi người chỉ thuộc một hàng**, vì kênh, thiết bị và loại khách đều được chốt tại landing.

| Kênh | Thiết bị vào funnel | Loại khách tại landing | S0 Landing | S1 Listing | S2 Checkout | S3 Confirmed |
|---|---|---|---:|---:|---:|---:|
| organic | mobile | new | 120 | 84 | 42 | 24 |
| organic | mobile | returning | 80 | 64 | 40 | 28 |
| organic | desktop | new | 100 | 80 | 50 | 35 |
| organic | desktop | returning | 60 | 54 | 42 | 36 |
| paid | mobile | new | 150 | 90 | 36 | 18 |
| paid | mobile | returning | 90 | 72 | 45 | 30 |
| paid | desktop | new | 130 | 91 | 52 | 32 |
| paid | desktop | returning | 70 | 56 | 40 | 30 |
| **Tổng** | **—** | **—** | **800** | **591** | **347** | **233** |

Ở mỗi hàng:

\[
S_0\ge S_1\ge S_2\ge S_3\ge 0.
\]

Điều này đúng vì đây là **strict funnel** và các nhóm **không chồng lấn** ở đầu vào. Trong một funnel khác cho phép skip stage, nhiều entry hay các nhóm chồng lấn, quan hệ có thể khác; không dùng công thức của bài khi các điều kiện ấy không còn.

### 4.2. Định nghĩa số người mỗi bước

Gọi \(U_0\) là tập 800 user vào funnel hợp lệ. Với \(k=1,2,3\), \(U_k\) là tập user đã đạt **mọi bước 0..k theo thứ tự trong bảy ngày**.

\[
U_3\subseteq U_2\subseteq U_1\subseteq U_0.
\]

Số người ở bước \(k\):

\[
\boxed{N_k=|U_k|}.
\]

Trong ví dụ:

\[
(N_0,N_1,N_2,N_3)=(800,591,347,233).
\]

**Không coi `COUNT(event_name='rental_listing_viewed')` bằng \(N_1\)**: một người có thể xem nhiều listing, và log có retry. Phải đếm **người duy nhất đã qua chuỗi bước đúng contract**.

## 5. Ba loại tỷ lệ cần đọc riêng

### 5.1. Tỷ lệ qua bước (*step-to-step conversion*)

\[
\boxed{
r_{k-1\to k}=\frac{N_k}{N_{k-1}}
}\quad\text{khi }N_{k-1}>0.
\]

| Chuyển bước | Tử số / mẫu số | Tỷ lệ qua bước | Rơi tại bước này |
|---|---|---:|---:|
| Landing → Listing | 591/800 | **73,875%** | 209 người |
| Listing → Checkout | 347/591 | **58,714%** | 244 người |
| Checkout → Confirmed | 233/347 | **67,147%** | 114 người |

Tỷ lệ **Listing → Checkout** thấp nhất trong ba bước, nhưng không đủ để kết luận đây là **nguyên nhân có chi phí cơ hội lớn nhất**. Chi phí cải thiện một bước, chất lượng người qua bước, giá trị đơn, supply constraints và rủi ro guardrail đều ảnh hưởng mức ưu tiên.

### 5.2. Tỷ lệ chuyển đổi từ đầu phễu (*cumulative conversion*)

\[
\boxed{
c_k=\frac{N_k}{N_0}
}\quad\text{khi }N_0>0.
\]

| Mốc tính từ landing | Tử số / 800 | Tỷ lệ từ đầu |
|---|---|---:|
| Xem listing | 591/800 | **73,875%** |
| Bắt đầu checkout | 347/800 | **43,375%** |
| Booking confirmed trong 7 ngày | 233/800 | **29,125%** |

**Đừng gắn nhãn 67,147% là “conversion từ landing”** — đó là tỷ lệ **trong số đã bắt đầu checkout**. Một dashboard dùng từ “conversion” mà không nói mẫu số sẽ khiến người xem so sai.

### 5.3. Drop-off: số người rơi và tỷ lệ rơi

Ở bước \(k-1\to k\):

\[
\boxed{
D_k=N_{k-1}-N_k
},\qquad
\boxed{
d_k=\frac{D_k}{N_{k-1}}=1-r_{k-1\to k}
}.
\]

Kết quả:

- Landing → Listing: **209** người, tỷ lệ rơi **26,125%**.
- Listing → Checkout: **244** người, tỷ lệ rơi khoảng **41,286%**.
- Checkout → Confirmed: **114** người, tỷ lệ rơi khoảng **32,853%**.

Tổng số người không đến bước cuối:

\[
209+244+114=567=800-233.
\]

Phép cộng trên đúng vì **mỗi user chỉ được xếp vào một điểm rơi sớm nhất** của strict funnel. Nếu người dùng có nhiều attempt, hoặc cohort phân nhóm khác nhau theo từng bước, không được cộng drop-off theo cách này mà không làm rõ tập người.

### 5.4. Không lẫn tỷ lệ rơi và “không mua hàng”

Người không đến bước cuối **trong bảy ngày** có thể hoàn tất ngày thứ tám. Trong dữ liệu mô phỏng có **một booking xác nhận sau tám ngày** để minh họa điều này. Nó không được tính trong S3 theo contract, nhưng không có nghĩa người ấy không bao giờ xác nhận.

Nếu một sản phẩm thường cần chấp thuận qua nhiều ngày, nên xem thêm:

- Tỷ lệ theo các horizon khác nhau (1/3/7/14 ngày) đã định trước.
- **Time to conversion** và phân phối thời gian chờ.
- Trạng thái pending/rejected/cancelled, phân biệt với chưa quan sát đủ.
- Quy tắc censoring cho cohort còn mới.

Không được kéo dài horizon sau khi nhìn dữ liệu chỉ để làm tỷ lệ đẹp mà vẫn gọi hai báo cáo cùng một metric.

## 6. Phân tích theo kênh: đúng nguồn traffic và đúng mẫu số

### 6.1. Phân bổ người từ landing

Trong ví dụ, `channel` là nguồn tuyển vào funnel:

- **organic**: 360 người.
- **paid**: 440 người.

Một người có thể xem nhiều quảng cáo hoặc quay lại trực tiếp, nhưng ta chọn **một kênh cho first-entry cohort**. Với dữ liệu thật phải chốt attribution rule như first-touch/last eligible touch theo lookback hợp lệ; **không đổi nguồn attribution ở bước sau**.

### 6.2. Funnel theo kênh

| Kênh tại landing | Landing | Listing | Checkout | Confirmed | Đầu→cuối |
|---|---:|---:|---:|---:|---:|
| **organic** | 360 | 282 | 174 | 123 | **34,17%** |
| **paid** | 440 | 309 | 173 | 110 | **25,00%** |
| **Tổng** | 800 | 591 | 347 | 233 | **29,125%** |

Theo ví dụ, `organic` có **tỷ lệ đầu–cuối cao hơn paid khoảng 9,17 điểm phần trăm**:

\[
123/360-110/440
\approx0.091667.
\]

**Không thể kết luận chuyển một người từ paid sang organic sẽ tăng xác suất đặt thuê 9,17 điểm.** Các nhóm có thể khác nhau về nhu cầu, độ quen thuộc, giá thuê, thiết bị, thời điểm truy cập hoặc đối tượng chiến dịch. Kênh **không được randomize**.

### 6.3. So từng bước để biết nơi đặt giả thuyết

| Chuyển bước | Organic | Paid |
|---|---:|---:|
| Landing → Listing | 282/360 = **78,33%** | 309/440 = **70,23%** |
| Listing → Checkout | 174/282 = **61,70%** | 173/309 = **55,99%** |
| Checkout → Confirmed | 123/174 = **70,69%** | 110/173 = **63,58%** |
| Landing → Confirmed | **34,17%** | **25,00%** |

Trong dữ liệu này paid có tỷ lệ thấp hơn ở **cả ba chuyển bước**, nhưng các con số **mô tả** không cho biết nguyên nhân. Những giả thuyết cần kiểm:

- Paid campaign có đưa người chưa có nhu cầu vào landing?
- Trang listing có chậm hơn trên traffic paid hoặc tracking có khác?
- Mix thiết bị/khách mới khác?
- Có listing hết hàng hoặc khác giá trong nhóm paid?
- Khâu thanh toán có lỗi tập trung ở một source?

**Điều tra trước, thay đổi sau**. Không tự “tắt kênh paid” chỉ vì conversion thấp nếu paid đem lại volume bổ sung, giá trị khách cao hoặc chi phí/giá trị ròng khác organic.

## 7. Phân tích theo thiết bị: mobile vs desktop

### 7.1. Giữ thiết bị tại điểm vào

Trong bảng, `device` được chốt tại **landing đầu tiên**:

| Thiết bị tại landing | Landing | Listing | Checkout | Confirmed | Đầu→cuối |
|---|---:|---:|---:|---:|---:|
| **mobile** | 440 | 310 | 163 | 100 | **22,73%** |
| **desktop** | 360 | 281 | 184 | 133 | **36,94%** |
| **Tổng** | 800 | 591 | 347 | 233 | **29,125%** |

Chênh desktop−mobile khoảng **+14,22 điểm phần trăm** về conversion đầu–cuối. Nhưng đừng kết luận desktop **gây ra** conversion cao hơn. Có thể khách chuyển sang desktop khi đơn lớn, thao tác xác nhận vốn lâu hơn, hoặc mix khách quay lại khác.

### 7.2. Điểm khác biệt theo bước

| Chuyển bước | Mobile | Desktop |
|---|---:|---:|
| Landing → Listing | 310/440 = **70,45%** | 281/360 = **78,06%** |
| Listing → Checkout | 163/310 = **52,58%** | 184/281 = **65,48%** |
| Checkout → Confirmed | 100/163 = **61,35%** | 133/184 = **72,28%** |

**Giả thuyết có căn cứ để điều tra:** mobile có thể đang gặp khó tại bước **Listing → Checkout**, nhưng cần kiểm:

- Tốc độ tải trang và các thiết bị/OS.
- Kích thước màn hình, nội dung nút, vấn đề chọn ngày.
- Số lỗi và retry của checkout.
- Lượng traffic theo chiến dịch và danh mục sản phẩm.
- Tỷ lệ khách quay lại, vùng địa lý, loại đơn.
- Chính sách xác nhận hoặc phương thức thanh toán khác nhau.

Một khoảng cách mô tả **không tương đương** bằng chứng UI mobile là nguyên nhân.

### 7.3. Cross-device: đừng đổi thuộc tính phân khúc giữa các bước

Giả định U001 bắt đầu trên mobile và xác nhận trên desktop. Trong **landing-device funnel**:

- U001 thuộc **mobile** ở tất cả bước nếu đạt chuỗi hợp lệ.
- U001 không được chuyển sang nhóm **desktop** ở S3.
- Nếu cần nghiên cứu cross-device, tạo **một dimension riêng** như `switched_device_before_confirm`, không âm thầm sửa giá trị `device_at_entry`.

Nếu nhóm theo **device của từng event**, 440 người ở mobile landing và 100 mobile confirmed **không còn cùng cohort**. Khi đó phân số `100/440` có thể không mang nghĩa “người vào mobile xác nhận”, vì numerator và denominator chứa hai tập khác nhau.

## 8. Phân tích khách mới và khách quay lại

### 8.1. Chốt định nghĩa trước landing

Một `customer_type` có thể được định nghĩa theo:

- **New account:** chưa từng có tài khoản trước landing.
- **First-time renter:** tài khoản có thể lâu năm nhưng chưa từng có booking trước landing.
- **Returning renter:** đã từng có booking được xác nhận trước landing.
- **Returning visitor:** có session trước đó dù chưa đặt thuê.

Đây là **bốn cách phân khúc khác nhau**. Bài dùng nhãn `new`/ `returning` từ nguồn tiền funnel được giả định đã phân loại thống nhất theo lịch sử trước landing, **không khẳng định nhãn nào là chính sách thật**. Nếu áp dụng thực tế, cần chọn một định nghĩa duy nhất, thường ưu tiên **first-time vs returning renter** khi câu hỏi liên quan hoàn tất đơn.

**Tuyệt đối không dùng việc đã xác nhận booking trong chính funnel để quyết định `customer_type=returning` của người đó**. Khi dùng outcome để tạo segment, so sánh bị circular/post-outcome.

### 8.2. Funnel theo loại khách

| Loại khách tại landing | Landing | Listing | Checkout | Confirmed | Đầu→cuối |
|---|---:|---:|---:|---:|---:|
| **new** | 500 | 345 | 180 | 109 | **21,80%** |
| **returning** | 300 | 246 | 167 | 124 | **41,33%** |
| **Tổng** | 800 | 591 | 347 | 233 | **29,125%** |

Chênh `returning − new` là **19,53 điểm phần trăm** (làm tròn). Đây là một mức khác biệt **đáng điều tra**, nhưng khách quay lại có lịch sử, nhu cầu, sự tin tưởng hoặc cách sử dụng sản phẩm khác khách mới.

### 8.3. Bước nào khó hơn với khách mới?

| Chuyển bước | New | Returning |
|---|---:|---:|
| Landing → Listing | 345/500 = **69,00%** | 246/300 = **82,00%** |
| Listing → Checkout | 180/345 = **52,17%** | 167/246 = **67,89%** |
| Checkout → Confirmed | 109/180 = **60,56%** | 124/167 = **74,25%** |

Những câu hỏi chẩn đoán:

- Khách mới có hiểu quy trình, chính sách đặt cọc và điều kiện thuê không?
- Có bước đăng nhập/xác minh danh tính làm giảm khả năng đi tiếp?
- Lỗi thanh toán có tăng ở khách mới?
- Khách mới tới từ kênh paid với intent thấp hơn?
- Có sản phẩm hoặc vùng giao nhận nào chỉ khách quay lại dùng nhiều?
- Có tỷ lệ booking bị host từ chối khác?

Đừng lấy ưu thế returning để tự kết luận “onboarding là vấn đề duy nhất”. Phân tích phải kiểm dữ liệu, phân khúc kết hợp và cơ chế nghiệp vụ.

## 9. Khi phải xem `channel × device × customer_type`

Tổng theo một chiều có thể che nhóm quan trọng. Bảng đủ tám tổ hợp ban đầu cho phép xem **mức độ dị biệt**:

| Kênh | Thiết bị | Khách | Confirmed / Landing | Đầu→cuối |
|---|---|---|---|---:|
| organic | mobile | new | 24/120 | **20,00%** |
| organic | mobile | returning | 28/80 | **35,00%** |
| organic | desktop | new | 35/100 | **35,00%** |
| organic | desktop | returning | 36/60 | **60,00%** |
| paid | mobile | new | 18/150 | **12,00%** |
| paid | mobile | returning | 30/90 | **33,33%** |
| paid | desktop | new | 32/130 | **24,62%** |
| paid | desktop | returning | 30/70 | **42,86%** |

**Giả thuyết cần ưu tiên điều tra:** paid × mobile × new có tỷ lệ đầu–cuối thấp (**18/150=12%**) và volume landing lớn nhất của một cell (**150 người**) trong bảng. Nhưng:

- **12% không chứng minh lỗi riêng của paid mobile new**.
- Chưa có CI, thử nghiệm hoặc kiểm nhiều phân khúc.
- Có thể các khách này vào funnel để tham khảo, không có nhu cầu thuê ngay.
- Phần thấp đến từ **bước nào** cần xem tỷ lệ riêng từng bước.
- Một nhóm có tỷ lệ cao nhưng chỉ vài chục người cũng không bảo đảm hiệu quả bền vững.

### 9.1. Không so một cell với toàn hệ thống mà quên nó nằm trong tổng

Cell `paid/mobile/new` là **một phần của tổng 800**. So cell với **toàn hệ thống** có thể tạo phụ thuộc giữa hai ước lượng (cell cũng nằm trong total). Nếu cần kiểm định khác biệt với một nhóm tham chiếu, nên so cell với **phần còn lại hoặc nhóm tương ứng đã định trước** và dùng phương pháp phù hợp, không coi hai tỷ lệ là độc lập một cách máy móc.

### 9.2. Đọc tập lồng nhau thay vì vẽ quá nhiều đường

Với tám nhóm, có thể dùng:

- **Small multiples**: mỗi panel một device, cột theo channel × customer type.
- **Heatmap**: hàng là `channel × device`, cột là customer type, ô là tỷ lệ, **in kèm n**.
- **Dot plot**: trục X conversion rate, trục Y nhóm, kèm ước lượng/CI nếu đủ dữ liệu.
- **Funnel table**: hiển thị S0..S3 và tỷ lệ qua bước của một nhóm được chọn.
- **Bar chart**: so absolute confirmed count nếu câu hỏi là volume, không dùng tỷ lệ thay cho volume.

Không nên nhồi tám nhóm × bốn stage thành một biểu đồ 32 màu khó đọc. Một bảng với **numerator/denominator** thường rõ hơn khi cần điều tra chính xác.

## 10. Kênh, thiết bị, khách hàng và giai đoạn tạo nên các câu hỏi khác nhau

### 10.1. Câu hỏi theo kênh

**“Nguồn người dùng nào tạo nhiều booking được xác nhận?”** Cần số tuyệt đối: organic 123, paid 110.

**“Trong nguồn nào, người vào funnel dễ hoàn tất hơn?”** Cần tỷ lệ: organic **34,17%**, paid **25,00%**.

**“Có nên tăng ngân sách paid?”** Cần thêm **giá trị đơn, contribution margin, chi phí thu hút, incrementality và chất lượng khách**, không chỉ conversion.

### 10.2. Câu hỏi theo thiết bị

**“Mobile có lỗi gì?”** Cần step-level conversion, crash, latency, payment error, traffic mix và log completeness theo device/OS. **Khoảng cách mobile–desktop chưa phải causal UI effect**.

### 10.3. Câu hỏi theo khách hàng

**“Khách mới vướng ở đâu?”** Cần biết khách mới được định nghĩa thế nào trước landing; xem tương tác `new × device × channel`, thời gian đến checkout và lý do từ chối/abandonment nếu có log đúng.

### 10.4. Câu hỏi theo stage của funnel

**“Công đoạn nào rơi nhiều?”** Đọc **tỷ lệ qua bước và số người rơi**. Tập người ở S2 chỉ là những người đã đạt S1, nên so `checkout→confirmed` của hai kênh là so **một quần thể đã được chọn bởi các bước trước**. Sự khác biệt ở bước cuối có thể bị ảnh hưởng bởi **thành phần người đã qua hai bước đầu**.

### 10.5. Câu hỏi theo giai đoạn thời gian

**“Sau chiến dịch tuần 3, funnel có cải thiện không?”** Cần phân tích **entry cohort theo tuần**, mỗi cohort được theo dõi **đủ bảy ngày** rồi mới so. Không so booking có `confirmed_at` ở tuần 3 với landing của tuần 3 như thể chúng luôn thuộc cùng người.

## 11. Phân tích cohort theo giai đoạn thời gian

### 11.1. Cohort gắn tại landing, không gắn tại booking

Trong bộ sinh dữ liệu, 800 người được phân vào **bốn tuần tuyển cohort**, mỗi user chốt một `cohort_week` theo thứ Hai của landing. Mọi stage được quy về **tuần bắt đầu của user đó**, kể cả booking được xác nhận vào tuần sau.

| Tuần landing | Landing | Listing | Checkout | Confirmed trong 7 ngày | Đầu→cuối |
|---|---:|---:|---:|---:|---:|
| 05/10/2026 | 202 | 149 | 89 | 60 | **29,70%** |
| 12/10/2026 | 202 | 149 | 88 | 60 | **29,70%** |
| 19/10/2026 | 198 | 147 | 85 | 57 | **28,79%** |
| 26/10/2026 | 198 | 146 | 85 | 56 | **28,28%** |
| **Tổng** | **800** | **591** | **347** | **233** | **29,125%** |

Đây là **một phân bổ mô phỏng**, được tạo bằng cách gán cohort theo chỉ số người trong từng segment. Sự giảm nhẹ từ 29,70% về 28,28% **không phải bằng chứng của xu hướng thật**, cũng không chứng minh thay đổi sản phẩm làm conversion giảm.

### 11.2. Vì sao cần chờ cohort trưởng thành?

Với horizon bảy ngày từ landing:

- User vào lúc 26/10 có thể xác nhận tới 02/11.
- Nếu trích dữ liệu 27/10, người mới chỉ có **một ngày theo dõi** và dễ bị gán thất bại sai.
- Sau ngày kết thúc bảy ngày vẫn cần chờ **ingestion/backfill lag** đủ mức.
- Một booking xác nhận sau tám ngày **không nằm** trong funnel conversion bảy ngày, nhưng có thể nằm trong metric `14-day`.

Trong **bộ dữ liệu sinh của bài**, mọi landing chỉ xảy ra vào **bốn ngày thứ Hai 05/10, 12/10, 19/10, 26/10**, nên snapshot giả định **05/11/2026** đủ horizon bảy ngày cho **tất cả landing đã quan sát**. **Nếu có người vào ngày 01/11** (ngày cuối enrollment) thì phải theo dõi tới **08/11 và thêm ingest lag**; snapshot 05/11 khi ấy **chưa đủ**, dù cohort tuần 26/10 đã có nhiều người hoàn tất. Với dữ liệu thật, phải kiểm *từng landing, từng cohort, từng nguồn* chứ không chỉ lấy giờ hiện tại của máy.

### 11.3. Snapshot theo booking date có thể gây hiểu lầm

Nếu báo cáo đếm:

\[
\frac{\text{booking confirmed trong tuần}}
{\text{landing trong tuần}},
\]

numerator có thể đến từ **cohort tuần trước**, còn denominator đến từ **cohort tuần này**. Đây **không phải** funnel cohort conversion.

Muốn tính conversion của **cohort landing tuần W**, phải nối booking về **chính những người vào tuần W**, giữ order và window. Booking phát sinh trong tuần W có thể được báo riêng để vận hành, nhưng không dùng như numerator của cohort W nếu không đối chiếu.

## 12. Phân rã funnel có thể mắc Simpson's paradox

### 12.1. Vì sao mix làm thay đổi tỷ lệ gộp?

Tỷ lệ chuyển đổi toàn kênh là **trung bình có trọng số theo số người vào funnel** của các phân khúc:

\[
r_{\mathrm{channel}}
=\sum_{s}
\frac{N_{0,s}}{\sum_sN_{0,s}}
\cdot \frac{N_{3,s}}{N_{0,s}}.
\]

Đây **không phải** trung bình đơn giản của tám tỷ lệ trong bảng, vì mỗi cell có cỡ mẫu khác nhau.

Trong bảng chính, tỷ lệ **paid/mobile/new 12%** và **organic/desktop/returning 60%** nằm ở những nhóm rất khác về cơ cấu. Sự khác nhau gộp theo kênh có thể phản ánh **cả conversion trong từng nhóm lẫn tỷ trọng các nhóm**.

### 12.2. Một ví dụ Simpson riêng, KHÔNG cộng vào bảng chính

Để hiểu khả năng đảo chiều, xét **một bộ dữ liệu giả định độc lập khác**:

| Thiết bị | Kênh | Confirmed / Landing | Tỷ lệ |
|---|---|---:|---:|
| Mobile | Organic | 120/400 | **30%** |
| Mobile | Paid | 10/50 | **20%** |
| Desktop | Organic | 18/20 | **90%** |
| Desktop | Paid | 400/500 | **80%** |

Trong **cả mobile và desktop**, organic **cao hơn paid 10 điểm phần trăm**. Nhưng gộp lại:

- Organic: \((120+18)/(400+20)=138/420\approx32,86\%\).
- Paid: \((10+400)/(50+500)=410/550\approx74,55\%\).

**Tỷ lệ gộp paid cao hơn**, vì paid có phần lớn traffic ở desktop (nhóm có baseline cao); organic có phần lớn traffic ở mobile. Đây là ví dụ **đảo chiều do trọng số phân khúc**, không phải bằng chứng paid tốt hơn trong từng nhóm.

**Không cộng bốn hàng Simpson với 800 user của bộ dữ liệu chính.** Chúng là **hai tình huống độc lập** để giảng giải một hiện tượng thống kê.

### 12.3. Chuẩn hóa cơ cấu khi câu hỏi yêu cầu

Nếu muốn so **hiệu quả trong cùng cơ cấu thiết bị/khách**, có thể:

1. Chọn **quần thể mục tiêu** và tỷ trọng tham chiếu trước khi so.
2. Tính tỷ lệ từng segment cho mỗi kênh.
3. Nhân với **cùng bộ trọng số** để ước lượng tỷ lệ chuẩn hóa.
4. Nêu rõ đó là **mô tả đã điều chỉnh mix** dưới các giả định, không tự thành tác động nhân quả.
5. Với nhiều segment rỗng/ít mẫu, báo giới hạn, dùng mô hình phù hợp hoặc tăng dữ liệu.

Không “cứu” một kết luận mong muốn bằng cách đổi trọng số sau khi thấy bảng. Cơ cấu mục tiêu phải có lý do kinh doanh rõ.

## 13. Cấu trúc dữ liệu: event grain, user grain và cohort grain

### 13.1. Event grain ban đầu

Một hàng raw log:

| Trường | Vai trò |
|---|---|
| `event_id` | Khử delivery retry của **một logical event** |
| `user_id` | Khóa người dùng để ghép các bước |
| `event_name` | Nhận diện stage theo event contract |
| `occurred_at` | Thời điểm hành vi/trạng thái thật sự xảy ra |
| `received_at` | Thời điểm pipeline nhận, phục vụ lag và dedupe |
| `channel` | Thuộc tính nguồn, **được chốt từ landing** |
| `device` | Thiết bị event; không tự dùng làm `device_at_entry` ở mọi stage |
| `customer_type` | Thuộc tính tiền outcome theo quy tắc đã được duyệt |
| `listing_id` | Khóa listing nếu cần ghép các bước |
| `checkout_id` | Khóa **attempt** nối checkout và confirmation |
| `environment` | Tách production/staging |
| `is_internal` | Loại internal/test traffic theo policy |

Event grain có thể có **nhiều hàng cho một người hoặc một bước**. Không dùng `.size()` trên event-grain để suy số người.

### 13.2. User funnel grain sau xử lý

Một hàng đầu ra đúng hợp đồng:

| Trường | Ý nghĩa |
|---|---|
| `user_id` | Một user duy nhất trong first-entry cohort |
| `landed_at` | Mốc gốc tính cửa sổ bảy ngày |
| `cohort_week` | Tuần bắt đầu của landing theo giờ Việt Nam |
| `channel_at_entry` | Kênh đã khóa tại landing |
| `device_at_entry` | Thiết bị đã khóa tại landing |
| `customer_type_at_entry` | Phân loại khách trước outcome |
| `entry` | 1 nếu user đủ điều kiện vào funnel |
| `view` | 1 nếu đã qua listing hợp lệ sau entry |
| `checkout` | 1 nếu đã qua checkout sau view |
| `confirm` | 1 nếu đã có booking confirmed nối đúng checkout, trong bảy ngày |

Khi phân nhóm bằng **các thuộc tính at-entry**, `groupby().sum()` trên các cột 0/1 cho số người từng bước. Nếu trong cùng một user có hai attempts và ta muốn đo **theo attempt**, phải xây bảng attempt-grain riêng.

### 13.3. Hình dung bảng dữ liệu sau xử lý

~~~mermaid
flowchart TD
    A["Raw event deliveries"] --> B["Kiểm payload conflict và dedupe event_id"]
    B --> C["Lọc event hợp lệ, production, identity, bot"]
    C --> D["Anchor user tại landing đầu tiên"]
    D --> E["Chọn view sau landing, trong 7 ngày"]
    E --> F["Chọn checkout sau view, có checkout_id"]
    F --> G["Chọn confirm sau checkout, match checkout_id"]
    G --> H["Một hàng / user với các cờ 0-1"]
    H --> I["Group theo channel/device/customer_type at entry"]
    H --> J["Group theo landing cohort_week"]
    I --> K["Step conversion, end-to-end, drop-off"]
    J --> K
    K --> L["Data QA → giả thuyết → kế hoạch kiểm chứng"]
~~~

## 14. Thực hành Python: tạo bảng segment và kiểm tổng

Đoạn code chạy trên **pandas và NumPy** với dữ liệu tự dựng, không cần CSV/API. Mọi số lượng là **giả định**, không phải số sản phẩm thật.

### 14.1. Bảng kế hoạch cohort tổng hợp

~~~python
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

TZ = "Asia/Ho_Chi_Minh"
HORIZON = pd.Timedelta(days=7)

STAGES = ["entry", "view", "checkout", "confirm"]

plan = pd.DataFrame(
    [
        ("organic", "mobile", "new", 120, 84, 42, 24),
        ("organic", "mobile", "returning", 80, 64, 40, 28),
        ("organic", "desktop", "new", 100, 80, 50, 35),
        ("organic", "desktop", "returning", 60, 54, 42, 36),
        ("paid", "mobile", "new", 150, 90, 36, 18),
        ("paid", "mobile", "returning", 90, 72, 45, 30),
        ("paid", "desktop", "new", 130, 91, 52, 32),
        ("paid", "desktop", "returning", 70, 56, 40, 30),
    ],
    columns=[
        "channel", "device", "customer_type",
        "entry", "view", "checkout", "confirm",
    ],
)

assert len(plan) == 8
assert not plan.duplicated(
    ["channel", "device", "customer_type"]
).any()

assert (
    (plan["entry"] >= plan["view"])
    & (plan["view"] >= plan["checkout"])
    & (plan["checkout"] >= plan["confirm"])
).all()

assert plan[STAGES].sum().to_dict() == {
    "entry": 800,
    "view": 591,
    "checkout": 347,
    "confirm": 233,
}

print(plan.to_string(index=False))
~~~

Đây là bảng **aggregate được dùng để kiểm đáp án**. Trong thực tế, muốn phân tích sự kiện theo thứ tự và horizon, không nên chỉ có bảng aggregate: phải lưu **event-level timestamps, IDs và nguồn**, sau đó xây lại user funnel rồi đối soát với bảng tổng.

### 14.2. Tính ba tỷ lệ từ bảng aggregate

~~~python
totals = plan[STAGES].sum()

step_rates = {
    "entry_to_view":
        totals["view"] / totals["entry"],
    "view_to_checkout":
        totals["checkout"] / totals["view"],
    "checkout_to_confirm":
        totals["confirm"] / totals["checkout"],
}

overall_conversion = (
    totals["confirm"] / totals["entry"]
)

assert np.isclose(
    step_rates["entry_to_view"], 0.73875
)
assert np.isclose(
    step_rates["view_to_checkout"], 347/591
)
assert np.isclose(
    step_rates["checkout_to_confirm"], 233/347
)
assert np.isclose(overall_conversion, 0.29125)

print("Step rates:", step_rates)
print("End-to-end:", overall_conversion)
~~~

**Tỷ lệ thành phần nhân lại đúng đầu–cuối** khi mẫu số lồng nhau và mọi bước theo cùng cohort:

\[
\frac{N_1}{N_0}
\cdot\frac{N_2}{N_1}
\cdot\frac{N_3}{N_2}
=\frac{N_3}{N_0}.
\]

Nếu trong báo cáo các tỷ lệ thành phần nhân lại **không ra tỷ lệ đầu–cuối** (ngoài sai khác làm tròn), có thể denominator/window/grouping không đồng nhất.

## 15. Tạo event stream mô phỏng: thứ tự, retry và late booking

### 15.1. Sinh các sự kiện có timestamp

Mỗi user được gắn một tuần landing bằng `i % 4`; mọi stage đủ điều kiện sau đó lần lượt xảy ra sau **1 giờ**, **3 giờ** và **27 giờ** từ landing. Một số user không có stage tiếp theo. Đây là cách sinh dữ liệu **cố định, không có random sampling**, giúp tái lập chính xác 800→591→347→233.

~~~python
records = []

STAGE_EVENTS = [
    "rental_landing_viewed",
    "rental_listing_viewed",
    "rental_checkout_started",
    "rental_booking_confirmed",
]

ENTRY_BASE = pd.Timestamp(
    "2026-10-05T08:00:00+07:00"
)


def emit(
    user_id,
    event_name,
    happened_at,
    channel,
    device,
    customer_type,
    checkout_id=None,
    listing_id=None,
    environment="production",
    is_internal=False,
):
    """Một logical event mô phỏng, không phải production SDK."""
    event = {
        "event_id": f"ev_{len(records)+1:06d}",
        "user_id": user_id,
        "event_name": event_name,
        "occurred_at": happened_at,
        "received_at": happened_at + pd.Timedelta(minutes=2),
        "source": (
            "server"
            if event_name == "rental_booking_confirmed"
            else "client"
        ),
        "channel": channel,
        "device": device,
        "customer_type": customer_type,
        "checkout_id": checkout_id,
        "listing_id": listing_id,
        "environment": environment,
        "is_internal": is_internal,
    }
    records.append(event)
    return event


for row in plan.itertuples(index=False):
    for i in range(row.entry):
        uid = (
            f"u_{row.channel}_{row.device}_"
            f"{row.customer_type}_{i:03d}"
        )
        checkout_id = "c_" + uid
        listing_id = f"listing_{i % 10:03d}"

        entry_at = (
            ENTRY_BASE
            + pd.Timedelta(days=7*(i % 4))
            + pd.Timedelta(minutes=(i//4) % 5)
        )

        emit(
            uid, "rental_landing_viewed", entry_at,
            row.channel, row.device, row.customer_type,
        )

        if i < row.view:
            emit(
                uid, "rental_listing_viewed",
                entry_at + pd.Timedelta(hours=1),
                row.channel, row.device, row.customer_type,
                listing_id=listing_id,
            )

        if i < row.checkout:
            emit(
                uid, "rental_checkout_started",
                entry_at + pd.Timedelta(hours=3),
                row.channel, row.device, row.customer_type,
                checkout_id=checkout_id,
                listing_id=listing_id,
            )

        if i < row.confirm:
            # Một khách mobile hoàn tất trên desktop để
            # minh họa: segment theo device_at_entry.
            confirm_device = (
                "desktop"
                if uid == "u_organic_mobile_new_000"
                else row.device
            )
            emit(
                uid, "rental_booking_confirmed",
                entry_at + pd.Timedelta(hours=27),
                row.channel, confirm_device,
                row.customer_type,
                checkout_id=checkout_id,
                listing_id=listing_id,
            )

# Tổng logical stage events chính trước khi thêm edge cases.
assert len(records) == 800 + 591 + 347 + 233
assert len(records) == 1971
~~~

Cùng một user có thể chuyển thiết bị ở stage cuối, nhưng **`device_at_entry` được lấy từ landing**. Trong dữ liệu thật, có thể cần identity stitching được phê duyệt để nối cross-device; không suy hai anonymous cookies là cùng một người khi chưa có cơ chế phù hợp.

### 15.2. Thêm các tình huống dễ làm đếm sai

~~~python
# Lượt xem listing THỨ HAI, cùng một user,
# là logical event khác, không phải người mới.
first_view = next(
    e for e in records
    if e["user_id"] == "u_organic_mobile_new_000"
    and e["event_name"] == "rental_listing_viewed"
)

emit(
    first_view["user_id"],
    "rental_listing_viewed",
    first_view["occurred_at"] + pd.Timedelta(hours=4),
    first_view["channel"],
    first_view["device"],
    first_view["customer_type"],
    listing_id=first_view["listing_id"],
)

# Booking sau TÁM ngày: có checkout, nhưng
# nằm NGOÀI horizon bảy ngày.
late_uid = "u_paid_mobile_new_018"

late_checkout = next(
    e for e in records
    if e["user_id"] == late_uid
    and e["event_name"] == "rental_checkout_started"
)

emit(
    late_uid,
    "rental_booking_confirmed",
    late_checkout["occurred_at"] + pd.Timedelta(days=8),
    late_checkout["channel"],
    late_checkout["device"],
    late_checkout["customer_type"],
    checkout_id=late_checkout["checkout_id"],
    listing_id=late_checkout["listing_id"],
)

# Network retry: CÙNG event_id, chỉ received_at khác.
retry = first_view.copy()
retry["received_at"] = (
    retry["received_at"] + pd.Timedelta(minutes=10)
)
records.append(retry)

# Sự kiện không thuộc funnel contract.
emit(
    "u_organic_mobile_new_000",
    "app_opened",
    ENTRY_BASE + pd.Timedelta(days=1),
    "organic", "mobile", "new",
)

# Hai event landing không thuộc population production.
emit(
    "qa_staging_001",
    "rental_landing_viewed",
    ENTRY_BASE + pd.Timedelta(days=1),
    "paid", "mobile", "new",
    environment="staging",
)
emit(
    "staff_001",
    "rental_landing_viewed",
    ENTRY_BASE + pd.Timedelta(days=1),
    "organic", "desktop", "returning",
    is_internal=True,
)

raw = pd.DataFrame(records)

raw["occurred_at"] = pd.to_datetime(
    raw["occurred_at"], utc=True
)
raw["received_at"] = pd.to_datetime(
    raw["received_at"], utc=True
)

assert len(raw) == 1977
assert raw["event_id"].nunique() == 1976
assert raw["event_id"].duplicated().sum() == 1
~~~

**Một retry khác một hành động lặp thật:** retry dùng **cùng `event_id`**, còn lượt xem thứ hai có `event_id` mới nhưng vẫn cùng `user_id` và cùng stage. Cả hai đều không làm tăng **unique funnel users** của stage.

### 15.3. Dedupe có kiểm tra payload conflict

Trước khi giữ lượt delivery sớm nhất, cần kiểm **cùng event ID không mang hai payload nghiệp vụ khác nhau**:

~~~python
stable_fields = [
    "user_id", "event_name", "occurred_at",
    "channel", "device", "customer_type",
    "checkout_id", "listing_id",
    "environment", "is_internal",
]

conflicting_event_ids = (
    raw.groupby("event_id")[stable_fields]
       .nunique(dropna=False)
       .gt(1)
       .any(axis=1)
)

assert not conflicting_event_ids.any(), (
    "Event ID conflict: phải điều tra/quarantine"
)

logical = (
    raw.sort_values(["received_at", "event_id"])
       .drop_duplicates("event_id", keep="first")
       .copy()
)

assert len(logical) == 1976
assert logical["event_id"].is_unique
~~~

**Không chỉ dựa vào `COUNT(DISTINCT event_id)`** nếu nguồn đã mất event ID hoặc ID bị tái sử dụng. Cần đảm bảo phạm vi uniqueness/idempotency trong event contract.

### 15.4. Lọc đúng nguồn và danh sách stage

~~~python
clean = logical.loc[
    logical["event_name"].isin(STAGE_EVENTS)
    & logical["environment"].eq("production")
    & ~logical["is_internal"]
    & logical["user_id"].notna()
    & logical["user_id"].ne("")
].copy()

assert len(clean) == 1973

# Booking confirmed phải là event backend có thẩm quyền.
assert (
    clean.loc[
        clean["event_name"].eq("rental_booking_confirmed"),
        "source",
    ].eq("server")
).all()

# Các event còn lại của ví dụ là client-trigger.
assert (
    clean.loc[
        ~clean["event_name"].eq("rental_booking_confirmed"),
        "source",
    ].eq("client")
).all()
~~~

Sau lọc vẫn còn **booking muộn ngoài bảy ngày**. Nó là **logical event hợp lệ** về mặt nguồn nhưng **không đủ điều kiện qua stage S3 của funnel bảy ngày**. Không loại nó khỏi dữ liệu gốc; chỉ loại khỏi **tập được tính trong metric cụ thể**.

## 16. Xây strict user funnel đúng thứ tự và horizon

### 16.1. Quy tắc thuật toán

Với mỗi user có landing:

1. Chọn **landing đầu tiên** trong kỳ tuyển cohort.
2. Khóa `channel_at_entry`, `device_at_entry`, `customer_type_at_entry` từ landing.
3. Đặt `deadline = landed_at + 7 ngày`.
4. Tìm **view sớm nhất** sau landing, không vượt deadline.
5. Chỉ nếu có view, tìm **checkout sớm nhất** sau view, không vượt deadline.
6. Chỉ nếu có checkout, tìm **confirmation sớm nhất** sau checkout, **cùng `checkout_id`**, không vượt deadline.
7. Ghi một hàng/user với các cờ 1/0 và cohort tuần bắt đầu.
8. Nếu user thiếu bước ở giữa, **dừng chuỗi**; một booking tự do sau đó không tự làm người ấy vượt qua các bước thiếu.

**Điểm cần hiểu về nhiều đường đi:** thuật toán “first ordered match” minh họa phù hợp với **mỗi user một attempt** của dữ liệu sinh. Trong sản phẩm thật, một user có thể xem nhiều listing và mở nhiều checkout; chọn view đầu tiên và checkout đầu tiên có thể bỏ lỡ một **đường đi hợp lệ khác**. Khi ấy cần thuật toán state machine tìm **bất kỳ chuỗi hợp lệ cùng attempt/listing**, hoặc chuyển sang **checkout_id-grain**, không tự áp đoạn code giản lược mà không kiểm.

### 16.2. Code dựng một hàng cho mỗi user

~~~python
as_of = pd.Timestamp(
    "2026-11-05T00:00:00+07:00"
).tz_convert("UTC")

paths = []

for uid, g in clean.groupby("user_id", sort=False):
    g = g.sort_values(
        ["occurred_at", "event_id"]
    )

    landings = g.loc[
        g["event_name"].eq("rental_landing_viewed")
    ]
    if landings.empty:
        continue

    landing = landings.iloc[0]
    started_at = landing["occurred_at"]

    # Bài giả định tất cả cohort đều đủ thời gian quan sát.
    assert started_at + HORIZON <= as_of

    cursor = started_at
    deadline = started_at + HORIZON
    chosen_checkout_id = None

    reached = {
        "entry": 1,
        "view": 0,
        "checkout": 0,
        "confirm": 0,
    }

    for stage_name, flag_name in [
        ("rental_listing_viewed", "view"),
        ("rental_checkout_started", "checkout"),
        ("rental_booking_confirmed", "confirm"),
    ]:
        candidates = g.loc[
            g["event_name"].eq(stage_name)
            & g["occurred_at"].ge(cursor)
            & g["occurred_at"].le(deadline)
        ].copy()

        if flag_name == "confirm":
            candidates = candidates.loc[
                candidates["checkout_id"].eq(
                    chosen_checkout_id
                )
            ]

        if candidates.empty:
            break

        selected = candidates.iloc[0]
        reached[flag_name] = 1
        cursor = selected["occurred_at"]

        if flag_name == "checkout":
            chosen_checkout_id = selected["checkout_id"]
            assert pd.notna(chosen_checkout_id)
            assert chosen_checkout_id != ""

    local_entry_day = (
        started_at.tz_convert(TZ).normalize()
    )
    cohort_week = (
        local_entry_day
        - pd.Timedelta(days=local_entry_day.weekday())
    )

    paths.append({
        "user_id": uid,
        "landed_at": started_at,
        "cohort_week": cohort_week,
        "channel_at_entry": landing["channel"],
        "device_at_entry": landing["device"],
        "customer_type_at_entry": landing["customer_type"],
        **reached,
    })

funnel = pd.DataFrame(paths)

assert len(funnel) == 800
assert funnel["user_id"].is_unique
assert funnel[STAGES].sum().to_dict() == {
    "entry": 800,
    "view": 591,
    "checkout": 347,
    "confirm": 233,
}

assert (
    (funnel["entry"] >= funnel["view"])
    & (funnel["view"] >= funnel["checkout"])
    & (funnel["checkout"] >= funnel["confirm"])
).all()

print(funnel.head(8).to_string(index=False))
~~~

**Quan trọng về thời gian:** ví dụ kiểm `>=cursor` cho phép hai event có cùng timestamp theo độ chính xác log, trong khi định nghĩa hợp đồng yêu cầu tiến triển hợp lý. Nếu nghiệp vụ đòi **strictly later**, đổi `>=` thành `>` và chốt cách xử lý sự kiện cùng timestamp; không âm thầm chọn một rule khác trong dashboard và SQL.

### 16.3. Đối chiếu tác động của các edge cases

- **Duplicate delivery:** được loại bằng `event_id`.
- **Xem listing lặp:** người ấy vẫn chỉ có `view=1`.
- **Booking sau tám ngày:** có trong `clean` nhưng `confirm=0` vì quá deadline.
- **Staging/internal landing:** bị loại trước khi tạo user cohort.
- **`app_opened`:** không nằm trong danh sách stage; không tạo entry.
- **Cross-device confirmation:** vẫn được tính cho `device_at_entry=mobile` nhờ khóa user/checkout.

Với người dùng thực, phải thêm validation của **listing liên quan, checkout ownership, booking state, event ID conflict, clock skew và nhiều attempts**, không chỉ thỏa timestamp.

## 17. Tổng hợp funnel theo nhóm bằng pandas

### 17.1. Một hàm chung trả count và tỷ lệ

~~~python
def summarize_funnel(frame, group_cols=None):
    """
    frame có một dòng/user, stage flags 0-1,
    các dimension group chốt tại entry.
    """
    group_cols = list(group_cols or [])

    if group_cols:
        out = (
            frame.groupby(
                group_cols,
                dropna=False,
                as_index=False,
            )[STAGES]
            .sum()
        )
    else:
        out = pd.DataFrame([
            frame[STAGES].sum().to_dict()
        ])

    for prev, next_step in [
        ("entry", "view"),
        ("view", "checkout"),
        ("checkout", "confirm"),
    ]:
        denom = out[prev].to_numpy()
        numer = out[next_step].to_numpy()
        out[f"rate_{prev}_to_{next_step}"] = (
            np.divide(
                numer,
                denom,
                out=np.full(len(out), np.nan, dtype=float),
                where=denom > 0,
            )
        )
        out[f"lost_{prev}_to_{next_step}"] = (
            out[prev] - out[next_step]
        )

    out["end_to_end"] = np.divide(
        out["confirm"].to_numpy(),
        out["entry"].to_numpy(),
        out=np.full(len(out), np.nan, dtype=float),
        where=out["entry"].to_numpy() > 0,
    )

    return out


overall = summarize_funnel(funnel)
by_channel = summarize_funnel(
    funnel, ["channel_at_entry"]
)
by_device = summarize_funnel(
    funnel, ["device_at_entry"]
)
by_customer = summarize_funnel(
    funnel, ["customer_type_at_entry"]
)
by_combo = summarize_funnel(
    funnel,
    [
        "channel_at_entry",
        "device_at_entry",
        "customer_type_at_entry",
    ],
)

assert overall.loc[0, STAGES].to_dict() == {
    "entry": 800,
    "view": 591,
    "checkout": 347,
    "confirm": 233,
}
assert np.isclose(overall.loc[0, "end_to_end"], 0.29125)

print(by_channel.to_string(index=False))
print(by_device.to_string(index=False))
print(by_customer.to_string(index=False))
~~~

**Vì sao `np.divide(..., where=denom>0)`?** Với một phân khúc không có người ở bước trước, tỷ lệ bước đó là **không xác định**, không phải 0%. Trong report, nên hiển thị **NA, n=0** để tránh kết luận kênh đó “không chuyển đổi” khi thực ra không có người đủ điều kiện.

### 17.2. Đối soát từng chiều về tổng 800/591/347/233

~~~python
expected_counts = {
    stage: int(overall.loc[0, stage])
    for stage in STAGES
}

for table in [
    by_channel, by_device, by_customer, by_combo
]:
    assert (
        table[STAGES].sum().astype(int).to_dict()
        == expected_counts
    )

assert by_combo.shape[0] == 8

assert np.isclose(
    by_channel.set_index("channel_at_entry")
              .loc["organic", "end_to_end"],
    123/360,
)
assert np.isclose(
    by_channel.set_index("channel_at_entry")
              .loc["paid", "end_to_end"],
    110/440,
)
~~~

Tổng qua các nhóm bằng tổng hệ thống là một **kiểm tra cần** vì trong mô hình này mỗi user chỉ có **một channel, một entry-device và một customer type**. Nếu tổng theo device lớn hơn total, có thể bạn đã dùng **device của từng event**, dẫn tới user xuất hiện ở nhiều nhóm.

**Nhưng một phép tổng khớp không chứng minh attribution đúng**: nếu bạn gán nhầm organic thành paid cho 30 người và đồng thời ngược lại 30 người, tổng vẫn đúng. Cần kiểm source-of-truth và semantic nữa.

### 17.3. Bảng kiểm cell đáng điều tra

~~~python
focus = by_combo.loc[
    by_combo["channel_at_entry"].eq("paid")
    & by_combo["device_at_entry"].eq("mobile")
    & by_combo["customer_type_at_entry"].eq("new")
].iloc[0]

assert focus[STAGES].to_dict() == {
    "entry": 150,
    "view": 90,
    "checkout": 36,
    "confirm": 18,
}
assert np.isclose(focus["end_to_end"], .12)
assert np.isclose(
    focus["rate_view_to_checkout"], 36/90
)

print("Paid mobile new:", focus.to_dict())
~~~

Với cell này:

- Landing → Listing: **90/150=60%**.
- Listing → Checkout: **36/90=40%**.
- Checkout → Confirmed: **18/36=50%**.
- Đầu → Cuối: **18/150=12%**.

Một kế hoạch điều tra nên phân biệt rõ **sự thiếu hứng thú ở listing** với **lỗi ở checkout/payment**; hai hiện tượng có thể tạo số funnel tương tự mà giải pháp khác hẳn.

## 18. Đối soát cohort theo tuần landing

~~~python
by_week = summarize_funnel(
    funnel, ["cohort_week"]
).sort_values("cohort_week")

assert by_week[STAGES].values.tolist() == [
    [202, 149, 89, 60],
    [202, 149, 88, 60],
    [198, 147, 85, 57],
    [198, 146, 85, 56],
]

print(by_week[[
    "cohort_week", "entry", "view",
    "checkout", "confirm", "end_to_end",
]].to_string(index=False))
~~~

**Kết luận được phép đưa ra:** trong dữ liệu sinh, những người có landing thuộc cohort tuần 05/10 có **60/202≈29,70%** confirmation trong bảy ngày. Điều này **không phải** số booking được confirmed **vào tuần 05/10**, bởi một số booking có thể xác nhận đầu tuần tiếp theo.

### 18.1. Cửa sổ và maturity trong code

~~~python
assert (
    funnel["landed_at"] + HORIZON <= as_of
).all()

# Có thể kiểm theo user và cohort:
maturity = (
    funnel.assign(
        has_full_window=(
            funnel["landed_at"] + HORIZON <= as_of
        )
    )
    .groupby("cohort_week")["has_full_window"]
    .all()
)

assert maturity.all()
~~~

Trong production, còn cần **ingestion lag**: `as_of >= landed_at + 7 ngày` chưa bảo đảm collector đã nhận mọi event, nhất là khi offline hoặc nguồn booking xác nhận trễ. Phải có **watermark, reconciliation hoặc SLA dữ liệu** theo từng source.

## 19. Vẽ funnel theo bước và phân nhóm

### 19.1. Biểu đồ số người qua bước, đơn vị nhất quán

~~~python
stage_labels = [
    "Landing", "Listing", "Checkout", "Confirmed"
]
stage_counts = [
    int(overall.loc[0, s]) for s in STAGES
]

fig, ax = plt.subplots(figsize=(8, 4.5))

bars = ax.bar(
    stage_labels,
    stage_counts,
    color="#006D77",
)

ax.set_ylim(0, 900)
ax.set_ylabel("Người dùng duy nhất (người)")
ax.set_xlabel("Bước trong strict funnel")
ax.set_title(
    "800 → 591 → 347 → 233 (dữ liệu mô phỏng)"
)

for bar, count in zip(bars, stage_counts):
    ax.text(
        bar.get_x() + bar.get_width()/2,
        bar.get_height() + 8,
        str(count),
        ha="center",
    )

plt.tight_layout()
plt.show()
~~~

Trục cột bắt đầu từ **0** vì chiều dài mã hóa lượng người. Biểu đồ cột thường dễ so số lượng hơn một funnel hình phễu 3D, có thể bóp méo trực giác về diện tích. Nếu vẽ phần trăm, cần ghi rõ **% so với đầu funnel hay % so bước trước**.

### 19.2. So tỷ lệ đầu–cuối theo một chiều

~~~python
chart_data = (
    by_channel
    .sort_values("end_to_end")
)

fig, ax = plt.subplots(figsize=(8, 3.6))

bars = ax.barh(
    chart_data["channel_at_entry"],
    100*chart_data["end_to_end"],
    color="#663399",
)

ax.set_xlim(0, 50)
ax.set_xlabel(
    "Confirmed / Landing trong 7 ngày (%)"
)
ax.set_ylabel("Kênh tại landing")
ax.set_title(
    "Conversion mô tả theo nguồn vào funnel"
)

for bar, row in zip(bars, chart_data.itertuples()):
    ax.text(
        bar.get_width()+0.6,
        bar.get_y()+bar.get_height()/2,
        f"{100*row.end_to_end:.2f}% (n={row.entry})",
        va="center",
    )

plt.tight_layout()
plt.show()
~~~

**Không dùng màu xanh cho organic để ngầm nói “tốt”**: category là kênh traffic, không phải trạng thái tốt/xấu. Nhãn `n` và tỷ lệ quan trọng hơn màu.

### 19.3. Khi vẽ theo nhiều tổ hợp

~~~python
combo_chart = by_combo.copy()

combo_chart["group_label"] = (
    combo_chart["channel_at_entry"]
    + " / "
    + combo_chart["device_at_entry"]
    + " / "
    + combo_chart["customer_type_at_entry"]
)

combo_chart = combo_chart.sort_values(
    "end_to_end"
)

fig, ax = plt.subplots(figsize=(10, 5.8))

ax.scatter(
    100*combo_chart["end_to_end"],
    combo_chart["group_label"],
    s=65,
)

for row in combo_chart.itertuples():
    ax.text(
        100*row.end_to_end + 0.6,
        row.group_label,
        f"{row.confirm}/{row.entry}",
        va="center",
    )

ax.set_xlim(0, 72)
ax.set_xlabel("Đầu→cuối trong 7 ngày (%)")
ax.set_ylabel("Channel / device / customer_type")
ax.set_title("Tỷ lệ mô tả và n của từng phân khúc")
ax.grid(axis="x", alpha=0.25)

plt.tight_layout()
plt.show()
~~~

Một dot plot như trên cho phép so **vị trí tỷ lệ** và thấy **n** trực tiếp. Nếu muốn khẳng định khác biệt thống kê, cần CI và kế hoạch suy luận phù hợp, không chỉ sắp xếp từ thấp đến cao.

## 20. SQL minh họa: funnel có thứ tự và khóa checkout

Ví dụ sau dùng **cú pháp PostgreSQL**, với bảng `analytics.product_events_clean` đã được **validate, loại retry, chuẩn hóa timestamp UTC, lọc traffic hợp lệ và đảm bảo ID**. Đây là **SQL khung để học**, không phải query áp dụng thẳng lên dữ liệu production.

### 20.1. Cấu trúc truy vấn

Ý tưởng:

1. Lấy landing hợp lệ đầu tiên cho mỗi user trong enrollment.
2. Lấy view sớm nhất sau landing, trước deadline.
3. Lấy checkout sớm nhất sau view và trước deadline.
4. Lấy confirmation sớm nhất **cùng checkout_id** sau checkout, trước deadline.
5. Tổng hợp theo **context từ landing**, không theo context của stage sau.

~~~sql
WITH eligible_events AS (
    SELECT
        user_id,
        event_name,
        occurred_at,
        checkout_id,
        channel,
        device,
        customer_type
    FROM analytics.product_events_clean
    WHERE environment = 'production'
      AND is_internal IS FALSE
      AND user_id IS NOT NULL
      AND user_id <> ''
      AND event_name IN (
          'rental_landing_viewed',
          'rental_listing_viewed',
          'rental_checkout_started',
          'rental_booking_confirmed'
      )
),
landings AS (
    SELECT DISTINCT ON (user_id)
        user_id,
        occurred_at AS landed_at,
        channel AS channel_at_entry,
        device AS device_at_entry,
        customer_type AS customer_type_at_entry
    FROM eligible_events
    WHERE event_name = 'rental_landing_viewed'
      AND occurred_at >= TIMESTAMPTZ '2026-10-04 17:00:00+00'
      AND occurred_at <  TIMESTAMPTZ '2026-11-01 17:00:00+00'
    ORDER BY user_id, occurred_at ASC
),
paths AS (
    SELECT
        l.user_id,
        l.landed_at,
        l.channel_at_entry,
        l.device_at_entry,
        l.customer_type_at_entry,
        v.view_at,
        c.checkout_at,
        c.checkout_id,
        b.confirmed_at
    FROM landings l

    LEFT JOIN LATERAL (
        SELECT e.occurred_at AS view_at
        FROM eligible_events e
        WHERE e.user_id = l.user_id
          AND e.event_name = 'rental_listing_viewed'
          AND e.occurred_at >= l.landed_at
          AND e.occurred_at <= l.landed_at
              + INTERVAL '7 days'
        ORDER BY e.occurred_at
        LIMIT 1
    ) v ON TRUE

    LEFT JOIN LATERAL (
        SELECT
            e.occurred_at AS checkout_at,
            e.checkout_id
        FROM eligible_events e
        WHERE e.user_id = l.user_id
          AND e.event_name = 'rental_checkout_started'
          AND v.view_at IS NOT NULL
          AND e.occurred_at >= v.view_at
          AND e.occurred_at <= l.landed_at
              + INTERVAL '7 days'
        ORDER BY e.occurred_at
        LIMIT 1
    ) c ON TRUE

    LEFT JOIN LATERAL (
        SELECT e.occurred_at AS confirmed_at
        FROM eligible_events e
        WHERE e.user_id = l.user_id
          AND e.event_name = 'rental_booking_confirmed'
          AND c.checkout_at IS NOT NULL
          AND e.checkout_id = c.checkout_id
          AND e.occurred_at >= c.checkout_at
          AND e.occurred_at <= l.landed_at
              + INTERVAL '7 days'
        ORDER BY e.occurred_at
        LIMIT 1
    ) b ON TRUE
)
SELECT
    channel_at_entry,
    device_at_entry,
    customer_type_at_entry,
    COUNT(*) AS n_landing,
    COUNT(view_at) AS n_listing,
    COUNT(checkout_at) AS n_checkout,
    COUNT(confirmed_at) AS n_confirmed
FROM paths
GROUP BY
    channel_at_entry,
    device_at_entry,
    customer_type_at_entry
ORDER BY
    channel_at_entry,
    device_at_entry,
    customer_type_at_entry;
~~~

**Phạm vi SQL:** chỉ nên dùng khi đã kiểm **một first-entry user có đường đi đơn giản** hoặc chấp nhận quy tắc chọn first path. Với nhiều checkout attempts, thuật toán `LIMIT 1` trên mỗi stage có thể lấy sai path; cần join bằng `checkout_id`/listing và xác định **bất kỳ chuỗi hợp lệ** hoặc phân tích attempt-grain. SQL ở đây cũng không thực hiện identity stitching hay tự xử lý event/source không chính xác.

### 20.2. Những vấn đề phải sửa khi dùng trong hệ thống thật

- **Dedupe** trên logical `event_id` trước khi vào `product_events_clean`.
- Kiểm `checkout_id` khác null/rỗng và thuộc cùng booking/attempt.
- Có trường hợp **booking được tạo trước checkout event vì timestamp client sai**: cần quy tắc clock skew, không mặc định sửa.
- Event `landing` có thể có nhiều occurrences trong bốn tuần; cần chọn first-entry đúng eligibility và scope.
- Nếu nguồn cấp `customer_type` thay đổi sau booking, phải có snapshot **as-of landed_at**.
- SQL ở đây lọc theo `occurred_at` tại landing, nhưng cần kết quả hậu landing tới tối đa bảy ngày **ngoài enrollment**.
- Phân biệt event time và received time; kiểm late ingest.
- Query trả kỳ có người, không tự lấp tháng/tuần thiếu bằng 0.
- `TIMESTAMPTZ` literal UTC đã biểu diễn giới hạn **05/10 00:00 tới 02/11 00:00 giờ Việt Nam**; cần kiểm timezone lại khi đổi thị trường.

**Không lấy `COUNT(*)` trên raw events rồi gọi là n_user.** Trong ví dụ, raw có **1.977 deliveries** nhưng funnel chỉ có **800 unique landing users**.

## 21. Chênh lệch phân khúc: bất định và giá trị thực tế

### 21.1. Phân biệt tỷ lệ mô tả và suy luận thống kê

Trong bảng giả định, organic **123/360≈34,17%**, paid **110/440=25%**. Số liệu có thể được coi như ước lượng từ hai nhóm user độc lập nếu thỏa một thiết kế lấy mẫu thích hợp, nhưng **không phải thí nghiệm ngẫu nhiên theo kênh**.

Để minh họa mức bất định của **một tỷ lệ nhị phân** trên user, có thể tính **Wilson CI**. Với \(x\) confirmed trên \(n\) landing:

\[
\hat p=x/n,\quad
z=z_{0.975},
\]

\[
\mathrm{center}=
\frac{\hat p+z^2/(2n)}{1+z^2/n},
\]

\[
\mathrm{halfwidth}=
\frac{z\sqrt{\hat p(1-\hat p)/n+z^2/(4n^2)}}
{1+z^2/n}.
\]

Đó là CI cho một **tỷ lệ trong mô hình nhị thức phù hợp**, không khắc phục **bias chọn kênh, confounding, người dùng lặp across cohorts hoặc lỗi tracking**.

### 21.2. Python tính Wilson CI theo phân khúc

~~~python
from scipy.stats import norm

def wilson_interval(x, n, alpha=0.05):
    if n <= 0 or not (0 <= x <= n):
        return (np.nan, np.nan)
    z = norm.ppf(1-alpha/2)
    p = x/n
    denom = 1 + z**2/n
    center = (p + z**2/(2*n))/denom
    radius = (
        z*np.sqrt(
            p*(1-p)/n + z**2/(4*n*n)
        ) / denom
    )
    return center-radius, center+radius


overall_lo, overall_hi = wilson_interval(233, 800)

assert np.isclose(overall_lo, 0.2608236)
assert np.isclose(overall_hi, 0.3236716)

print(
    "Overall point:",
    233/800,
    "Wilson 95%:",
    overall_lo, overall_hi,
)

intervals = [
    wilson_interval(int(r.confirm), int(r.entry))
    for r in by_combo.itertuples()
]

by_combo = by_combo.assign(
    ci_low=[z[0] for z in intervals],
    ci_high=[z[1] for z in intervals],
)

print(by_combo[[
    "channel_at_entry", "device_at_entry",
    "customer_type_at_entry",
    "entry", "confirm", "end_to_end",
    "ci_low", "ci_high",
]].to_string(index=False))
~~~

Nếu `n` rất nhỏ, CI thường rộng; không kết luận “nhóm 100% conversion” là chắc chắn khi chỉ có vài người. Hơn nữa, **hai CI từng nhóm chồng nhau/không chồng nhau không là phép kiểm hiệu giữa nhóm đầy đủ**; khi cần phải ước lượng CI trực tiếp cho chênh lệch với mô hình phù hợp.

### 21.3. Đừng đưa ra quyết định bằng p-value của vài chục phân khúc

Khi chia theo:

- 2 kênh × 2 thiết bị × 2 loại khách = **8 cell**.
- Thêm 5 vùng × 4 tuần × 3 sản phẩm sẽ có nhiều trăm cell.

Nếu tìm nhóm có tỷ lệ thấp nhất rồi gắn nhãn “cần sửa gấp”, có thể chỉ là **dao động ngẫu nhiên** hoặc nhóm quá nhỏ. Nên:

1. Ưu tiên **giả thuyết có cơ chế nghiệp vụ** và phân khúc đã được chốt trước.
2. Báo **số người, CI, dấu hiệu lỗi data/traffic** cho từng nhóm.
3. Có chiến lược **multiplicity** nếu đưa ra nhiều tuyên bố suy luận.
4. Kiểm **sự khác biệt của chênh lệch giữa nhóm** nếu cần đánh giá hiệu ứng tương tác, không chỉ so p-value từng nhóm.
5. Xác nhận lại bằng thử nghiệm hoặc dữ liệu kỳ khác trước khi thay đổi chi phí cao.

**Khác biệt mô tả giữa organic và paid không chứng minh organic gây conversion cao hơn**: correlation và selection khác causal effect.

## 22. Từ drop-off đến chẩn đoán nguyên nhân

### 22.1. Nguyên tắc “đếm trước, giải thích sau”

Thấy **244 người** rơi ở Listing → Checkout trong toàn bộ tập không nói lý do. Các nguyên nhân tiềm năng:

- Người xem nhiều listing để so giá, chưa sẵn sàng thuê.
- Giá hoặc đặt cọc cao hơn kỳ vọng.
- Thiết bị không còn sẵn lịch.
- Trang chi tiết tải chậm, CTA không rõ.
- Điều kiện thuê khó hiểu, bảo hiểm hoặc quy định hoàn trả.
- Lỗi kỹ thuật khiến checkout không tạo state.
- Người đi vào bằng paid campaign có intent thấp.
- Mất logging checkout hoặc đổi event name sau deploy.

Muốn xác định **nguyên nhân** cần dữ liệu bổ trợ: lỗi API, inventory availability, thời gian tải, khảo sát, heatmap tương tác, usability test, hoặc **A/B test** của thay đổi khả thi.

### 22.2. Tạo bảng giả thuyết gắn đúng bước

| Giai đoạn | Phát hiện mô tả | Giả thuyết cần kiểm | Dữ liệu/kiểm chứng |
|---|---|---|---|
| Landing → Listing | Paid thấp hơn organic | Traffic paid chưa phù hợp nhu cầu | Intent, ad copy, source, cohort, listing availability |
| Listing → Checkout | Mobile 52,58% vs desktop 65,48% | UI mobile/CTA/price friction | Event click, latency, error, session replay hợp lệ, test UX |
| Checkout → Confirmed | New 60,56% vs returning 74,25% | Xác minh/đặt cọc/thanh toán khó cho khách mới | Error code, KYC, payment attempts, support |
| Cả funnel | Paid×mobile×new 12% | Chồng nhiều đặc tính | Phân rã từng stage, mix, tương tác, CI và kiểm nhiều nhóm |

**Không viết “nguyên nhân là UX mobile” vào báo cáo chỉ từ bảng tỷ lệ**. Tách rõ **observed difference** và **hypothesis**.

### 22.3. Ưu tiên dựa vào impact, cost và guardrails

Một nhóm có tỷ lệ thấp chưa chắc là nơi cần đầu tư nhất:

- Nếu nhóm có **volume rất nhỏ**, tăng vài điểm phần trăm chỉ có thể mang thêm ít đơn.
- Nếu nhóm đã gần 100% qua bước, rất khó tăng thêm.
- Nếu tăng một bước làm tăng **lỗi thanh toán** hoặc ticket hỗ trợ, lợi ích có thể không còn.
- Nếu traffic từ kênh paid có **CAC rất cao**, cần unit economics.
- Nếu một rào cản thuộc **quy định/rủi ro giao dịch**, không được gỡ chỉ để nâng conversion.

Ví dụ một cải thiện giả định từ **40% lên 45%** ở bước Listing → Checkout của cell paid/mobile/new có **90 người đã xem listing**:

\[
90\times(0.45-0.40)=4.5
\]

tức kỳ vọng khoảng **4,5 người bắt đầu checkout thêm** trên cohort tương tự 90 người xem listing, **không phải thêm 4,5 booking**. Muốn ngoại suy tới booking cần thêm giả định về xác suất đi từ checkout tới confirmed, traffic và can thiệp không làm thay đổi các bước khác.

Nếu **giữ cố định** tỷ lệ Checkout → Confirmed là 50% của cell này, lợi ích lý thuyết ở cuối:

\[
4.5\times0.50=2.25
\]

**booking kỳ vọng tăng thêm** trên cùng quy mô, với các giả định rất mạnh. Đừng trình bày 2,25 như kết quả A/B đã quan sát.

## 23. Những bẫy dữ liệu cần kiểm trước khi tin funnel đa chiều

### 23.1. Bỏ bước, lặp bước và đổi đường đi

- Người vào trang listing qua **deep link** mà không có landing: strict funnel bài này không tính họ; có thể cần **funnel riêng cho deep-link entry**.
- Một user xem nhiều listing: số view events > số người xem; `view=1` trong user-funnel.
- Một user mở ba checkout: cần attempt-level logic hoặc một quy tắc user-level rõ; không nhầm booking của attempt B là confirmation của checkout A.
- Một booking xác nhận ngày thứ tám: event hợp lệ nhưng **không nằm** trong seven-day funnel.
- Một checkout bị failed rồi retry thành công: cần biết failed là **attempt trạng thái** hay là một session.
- Event timestamp đến **không đúng thứ tự ingest**: nên dùng occurred_at khi đáng tin, có chính sách clock skew và backfill.

### 23.2. Cross-device và cross-channel

Nếu khách bắt đầu mobile nhưng xác nhận desktop, phải có **ID nối phù hợp**. Với `anonymous_id` chỉ ở mobile và `user_id` ở desktop, có thể thiếu nối; nếu không đủ căn cứ, **báo unknown** chứ không tự gán cùng user theo email/hash/fingerprint không được phép.

Kênh dùng cho attribution cần có:

- Định nghĩa source of truth.
- Lookback window.
- Quy tắc direct/organic/paid và trả về.
- Luật xử lý multi-touch và retargeting.
- Lúc gán channel so với lúc booking.
- Ngày thay đổi campaign tracking/UTM.

Không thay kênh tại S3 theo “kênh cuối cùng” rồi tiếp tục chia cho mẫu số S0 theo “kênh đầu tiên”.

### 23.3. Customer type phải được tính trước outcome

Nếu định nghĩa “returning” bằng **đã có booking trước landing**, cần **lịch sử trước `landed_at`**, không lấy trạng thái sau 7 ngày. Nếu chỉ tính `first_time_booking` theo hậu nghiệm rồi đưa vào funnel như một phân khúc ban đầu, có thể vô tình chia user theo kết quả cuối và tạo kết luận vòng tròn.

### 23.4. Event validity và data completeness

Kiểm ít nhất:

- `event_id` duplicate deliveries.
- Cùng ID nhưng payload khác nhau.
- `event_name`, `schema_version`, nguồn, semantics.
- User ID null/empty/invalid, anonymous match policy.
- Staging/internal/bot traffic.
- Lịch ingest và ngày mất log.
- Tỷ lệ orphan booking/checkout.
- Event time so received time; clock skew.
- Tỷ lệ client SDK version theo device.
- Product/campaign deploy ảnh hưởng từng stage.
- Cohort đủ bảy ngày **và** đủ lag.
- `checkout_id`/listing_id có tính toàn vẹn và không bị reuse.

Một funnel có các cột giảm đúng từ trái sang phải **vẫn có thể sai** nếu 30% mobile events bị mất log. Quan hệ monotonic là **kiểm tra số học**, không chứng nhận chất lượng instrumentation.

## 24. Funnel có thể trông tệ hơn vì định nghĩa quá nghiêm ngặt

Nếu người dùng đi từ `landing→checkout` qua shortcut và **không phát `listing_viewed`**, strict funnel loại checkout đó vì không có S1. Đó có thể là:

1. **Lỗi instrumentation**: view đã xảy ra nhưng bị mất log.
2. **Đường đi hợp lệ**: shortcut trực tiếp từ landing sang checkout.
3. **Lỗi thiết kế funnel**: bắt bước trung gian không bắt buộc với mọi path.
4. **Dữ liệu bất hợp lệ**: event time sai thứ tự hoặc ID không nối.

Cách xử lý không phải tự “điền S1” cho tất cả user có checkout. Cần:

- Vẽ state machine của các đường đi sản phẩm.
- Phân loại **mandatory vs optional stages**.
- Có thể tách thành nhiều **funnel routes** hoặc định nghĩa “has any listing engagement” thay vì một event cố định.
- Chốt cách đếm bypass theo hành vi thật, không hàn dữ liệu giả.
- Kiểm soát thay đổi metric version khi điều chỉnh đường đi.

**Funnel phải mô tả cấu trúc sản phẩm đủ chính xác** để kết luận drop-off có ý nghĩa.

## 25. Cohort funnel khác A/B test

Trong bảng ví dụ, organic, paid, mobile, desktop, new và returning là **phân khúc quan sát**, không được gán ngẫu nhiên. So các nhóm không cho ta tác động nhân quả của việc chuyển kênh hoặc thiết bị.

Nếu muốn kiểm giả thuyết “thay đổi CTA mobile giúp tăng Listing → Checkout”, có thể thiết kế A/B test:

1. Xác định quần thể eligible trước can thiệp.
2. Randomize ở **cấp user**, giữ assigned variant.
3. Primary metric ví dụ `checkout_started / eligible landing users` trong bảy ngày.
4. Theo dõi end-to-end booking và guardrails như lỗi thanh toán.
5. Có alpha/power/MDE và horizon được chốt.
6. Phân tích **intention-to-treat**, không chỉ những user đã xem listing nếu listing view có thể bị treatment thay đổi.
7. Nếu phân tích subgroup mobile/new/paid, dùng các thuộc tính **tiền can thiệp**, kế hoạch multiplicity và cỡ mẫu phù hợp.
8. Quy đổi uplift về incremental bookings và unit economics trước quyết định.

**Một tỷ lệ Listing → Checkout cao hơn** có thể do **chọn lọc người đã qua Listing** nếu treatment thay đổi ai đạt bước ấy. Phân tích A/B cần giữ **population primary ban đầu** cho claim ITT, còn conditional step rates thường dùng để chẩn đoán, không tự thay primary causal estimand.

## 26. Dashboard specification cho funnel nhiều chiều

### 26.1. Bộ lọc nên có nhưng không được phá cohort

| Thành phần | Yêu cầu |
|---|---|
| **Chart title** | “Strict 7-day user funnel, người vào từ 05/10–01/11/2026” |
| **Population** | Unique registered users, production, non-internal |
| **Entry cohort** | First eligible `rental_landing_viewed` |
| **Stage definitions** | Landing → listing → checkout → confirmed |
| **Order rule** | Sequential, no stage skipping |
| **Time horizon** | 7×24 giờ từ mỗi landing; timezone khi gán cohort |
| **Snapshot** | As-of và trạng thái ingestion/maturity |
| **Attribution** | `channel_at_entry`, `device_at_entry`, `customer_type_at_entry` |
| **Metrics** | N từng stage, step %, from-entry %, drop-off n và % |
| **Filters** | Cohort week, channel, device, customer type, có hiển thị n |
| **Segments with n=0** | NA, không hiển thị 0% như kết luận |
| **Missing** | Có marker data-quality, không tự coi missing là không chuyển đổi |
| **Notes** | Đường đi khác, cross-device, identity, giới hạn causal |
| **Export** | Bảng số/nguồn và metric version để tái lập |

### 26.2. Cấu trúc báo cáo một trang

**KPI trên cùng:** n landing **800**, n confirmed **233**, end-to-end **29,125%**, cửa sổ bảy ngày.

**Phần funnel chung:** 800→591→347→233, hiển thị step rates **73,875% → 58,714% → 67,147%** cùng drop-off counts.

**Phần phân khúc:** ba bảng bar/dot hoặc bảng số:

- Theo kênh: organic **123/360≈34,17%**, paid **110/440=25,00%**.
- Theo thiết bị: mobile **100/440≈22,73%**, desktop **133/360≈36,94%**.
- Theo loại khách: new **109/500=21,80%**, returning **124/300≈41,33%**.

**Phần cohort:** 4 tuần đầu vào, mỗi cohort đủ 7 ngày, có cảnh báo snapshot.

**Phần kiểm chứng:** tình trạng log, cỡ mẫu của tổ hợp, các phân tích giả thuyết cần kiểm và các giới hạn nhận dạng/causal.

### 26.3. Mẫu decision memo

> Trong dữ liệu mô phỏng 800 người vào hành trình tìm thuê, 591 người xem listing, 347 người bắt đầu checkout và 233 người có booking confirmed trong bảy ngày; **end-to-end conversion là 29,125%**. Bước **Listing → Checkout** đạt **347/591≈58,71%**, tương ứng **244 người không tiếp tục tới checkout**, là điểm cần đào sâu. Tỷ lệ đầu–cuối của **paid thấp hơn organic** (**25,00% so 34,17%**), **mobile thấp hơn desktop** (**22,73% so 36,94%**), và **khách mới thấp hơn khách quay lại** (**21,80% so 41,33%**). Tổ hợp **paid/mobile/new** có **18/150=12%**, nhưng các khác biệt là quan sát và có thể bị ảnh hưởng bởi intent, mix người dùng, điều kiện sản phẩm hoặc logging. Đề xuất kiểm thêm lỗi/latency ở bước checkout, tính đủ dữ liệu theo platform và customer type, rồi thiết kế một thử nghiệm có kiểm soát cho giả thuyết UX cụ thể. Chưa nên kết luận kênh/thiết bị tự gây ra mức chuyển đổi khác nhau, hoặc dự báo uplift sản phẩm chỉ từ các số mô phỏng.

Một memo tốt không chỉ báo nhóm có % thấp nhất; nó **nói rõ bước nào, mẫu số nào, điều gì chưa được kiểm và hành động xác minh nào có thể đưa tới quyết định**.

## 27. Những lỗi thường gặp khi phân tích funnel

| Lỗi | Vì sao sai | Cách sửa |
|---|---|---|
| Đếm số event ở stage như số người | Một user phát nhiều event và retries | Dedupe event rồi count distinct unit |
| Đếm người ở S3 mà không buộc qua S1/S2 | Loose event set giả làm strict funnel | Ordered path và điều kiện stage |
| Chỉ check đã có event, bỏ timestamp | Booking có thể xảy ra trước landing | Thứ tự và horizon |
| Lấy cả booking sau 8 ngày vào 7-day metric | Đổi cửa sổ mà không báo | Cắt theo landed_at + 7d |
| Dùng `received_at` thay `occurred_at` vô điều kiện | Sự kiện đến trễ làm đảo thứ tự | Event time + clock/ingest QA |
| Chọn segment theo event cuối | Numerator/denominator khác tập | Khóa `*_at_entry` |
| Chuyển mobile sang desktop sau booking | Làm funnel device méo | Một entry-device toàn đường |
| Dùng last-touch ở booking, first-touch ở landing | Kênh không cùng nguồn định nghĩa | Attribution nhất quán |
| Đổi new→returning sau conversion | Phân nhóm dựa vào outcome | Chốt customer type trước entry |
| Ghép checkout và booking chỉ qua `user_id` | Người có nhiều attempts bị nối nhầm | Join `checkout_id`/business ID |
| Bỏ qua deep-link/shortcut | Đánh nhầm drop-off do route khác | Định nghĩa nhiều path/optional stages |
| Cộng conversion của các cell chồng lấn | Người bị double count | Kiểm mutually exclusive cohort groups |
| Cộng step rates thay vì nhân | Không ra overall | Dùng tỷ lệ có mẫu số đúng |
| Dùng n từ bước trước của kênh khác | Step rate không còn nghĩa | Mẫu số cùng group |
| Tính 0% khi n=0 | Không có dữ liệu, không phải thất bại | NA và n=0 |
| So cohort tuần mới 2 ngày với tuần đủ 7 ngày | Chênh lệch do follow-up | Maturity + aligned window |
| Lấy booking trong tuần chia landing tuần | Hai tập cohort khác nhau | Join booking về cohort landing |
| Coi no booking=drop-off vĩnh viễn | Người có thể xác nhận muộn | Đặt rõ horizon, time-to-convert |
| Tính conversion rate bằng trung bình tỷ lệ cell không trọng số | Cell có quy mô khác nhau | Tổng numerator/tổng denominator |
| Tỷ lệ paid thấp nên tắt paid ngay | Thiếu CAC/margin/intent | Unit economics và causal evidence |
| Tỷ lệ mobile thấp nên kết luận UI lỗi | Device mix/confounding | Chẩn đoán và A/B test |
| Cả funnel giảm đúng thứ tự nên log chắc đúng | Lỗi thiếu sự kiện vẫn monotonic | QA tracking và source |
| Tìm 50 tổ hợp, chỉ báo nhóm thấp nhất | Selection/multiplicity | Hypothesis preregistration/CI |
| Rút kết luận từ cell 5 người | Bất định rất lớn | n, CI và chính sách minimum sample |
| Bỏ chi phí/guardrail khi tối ưu bước | Có thể tăng booking nhưng tăng lỗi | Safety + economics |
| Gọi chuyển đổi theo user là conversion theo checkout | Đổi estimand | Ghi unit và ID rõ |
| Chuyển alias event âm thầm | Thay metric giữa kỳ | Event contract version/change log |

## 28. Bài tập thực hành

### Đề bài

Tất cả số liệu trong phần này là **giả định**. Dùng đúng bảng tám tổ hợp tại mục 4 hoặc mã Python mục 14–18. Không cộng dữ liệu Simpson riêng ở mục 12 vào bộ 800 người. Với mọi phép chia, ghi rõ **tử số/mẫu số và grain người dùng**.

1. Viết một funnel contract gồm population, unit, stage events, order, horizon, timezone và attribution.
2. Vì sao user có ba lần xem listing chỉ được đếm một lần tại S1 trong bài?
3. Kết quả funnel chung `800→591→347→233` ứng với stage nào?
4. Tính Landing → Listing step conversion và số người rơi.
5. Tính Listing → Checkout step conversion và số người rơi.
6. Tính Checkout → Confirmed step conversion và số người rơi.
7. Tính end-to-end conversion từ Landing → Confirmed.
8. Giải thích vì sao `233/347` không phải end-to-end.
9. Chứng minh ba step rates nhân nhau ra end-to-end rate.
10. Vì sao tổng 209+244+114=567 đúng trong strict user funnel này?
11. Tính số và tỷ lệ đầu–cuối của organic vs paid. Chênh bao nhiêu **điểm phần trăm**?
12. Tính số và tỷ lệ đầu–cuối của mobile vs desktop. Hai kết quả có đủ để kết luận mobile UI gây lỗi không?
13. Tính số và tỷ lệ đầu–cuối của new vs returning. Vì sao phải chốt loại khách trước landing?
14. Với cell `paid/mobile/new`, tính cả ba step rates, end-to-end và số không đạt cuối.
15. Vì sao tỷ lệ của mỗi cell không thể được cộng trực tiếp để lấy tỷ lệ toàn hệ thống?
16. Một user bắt đầu checkout trên mobile và xác nhận desktop: người đó thuộc device nào trong funnel bài này?
17. Một user có hai checkout và một booking: rủi ro gì nếu nối confirmation chỉ bằng `user_id`?
18. Booking confirmed sau **tám ngày** có được tính trong bảy ngày không? Sự kiện đó có “không hợp lệ” với mọi metric không?
19. Một lượt view bị retry với cùng `event_id`: số raw deliveries thay đổi ra sao, số người qua S1 thay đổi không?
20. Phân biệt **first-entry cohort week** và **booking calendar week** trong cách tính funnel.
21. Đối chiếu bốn cohort tuần với tổng chung; tại sao cohort 26/10 chỉ được so khi đủ follow-up?
22. Tại sao group theo kênh/thiết bị của **event ở từng stage** có thể tạo funnel không lồng nhau?
23. Nêu hai dữ liệu cần thêm để kiểm giả thuyết mobile khó ở bước Listing → Checkout.
24. Trong bảng Simpson riêng, vì sao organic cao hơn trong từng device nhưng paid cao hơn khi gộp?
25. Tại sao p-value hoặc CI đơn lẻ không làm chênh lệch kênh thành **causal effect**?
26. Nếu nhiều tổ hợp chỉ có 10–20 user, cần làm gì trước khi xếp hạng để đầu tư?
27. Đề xuất ba chart/bảng trong một dashboard nhiều chiều và viết tên trục/đơn vị/mẫu số.
28. Viết memo 5–7 câu: có số chung, bước rơi nhiều, ba phân nhóm, một tổ hợp trọng tâm, giới hạn và hành động tiếp theo.

### Gợi ý tự đối chiếu và đáp án

1. Ví dụ: “Một user duy nhất có `rental_landing_viewed` production không internal, chốt first landing trong bốn tuần 05/10–01/11; phải đi lần lượt `listing_viewed→checkout_started→booking_confirmed` trong **7 ngày từ landing**, booking match `checkout_id`; ngày Việt Nam, channel/device/type chốt lúc vào.”
2. Vì stage flag là **1 nếu có ít nhất một lần đạt bước**, không bằng số view events.
3. `S0=Landing`, `S1=Listing`, `S2=Checkout`, `S3=Confirmed`.
4. `591/800=73,875%`, rơi `800−591=209` người (**26,125%**).
5. `347/591≈58,714%`, rơi `591−347=244` người (**41,286%**).
6. `233/347≈67,147%`, rơi `347−233=114` người (**32,853%**).
7. `233/800=29,125%`.
8. `233/347` chỉ tính **trên người đã checkout**, không trên 800 landing users.
9. `(591/800)×(347/591)×(233/347)=233/800` do tử/mẫu trung gian triệt tiêu.
10. Vì mỗi user ở S0 không đạt S3 thuộc **một bước đầu tiên bị rơi** trong strict sequence, không cộng trùng.
11. Organic `123/360≈34,17%`; paid `110/440=25,00%`; chênh **+9,17 điểm phần trăm** organic−paid; không tự causal.
12. Mobile `100/440≈22,73%`; desktop `133/360≈36,94%`; chênh **+14,22 điểm** desktop−mobile. Chưa chứng minh lỗi UI do confounding/mix.
13. New `109/500=21,80%`; returning `124/300≈41,33%`; chênh **+19,53 điểm** returning−new. Chốt trước landing để tránh post-outcome segmentation.
14. `90/150=60%`, `36/90=40%`, `18/36=50%`; end-to-end `18/150=12%`; `150−18=132` người không đạt S3 trong 7 ngày.
15. Cell có **mẫu số khác nhau**; tổng theo user là `SUM(confirm)/SUM(entry)`, không phải `SUM(rate)`.
16. **Mobile**, vì `device_at_entry=mobile`; cross-device là dimension bổ trợ.
17. Một user có nhiều attempts, booking của attempt B có thể bị gán cho checkout A. Cần match `checkout_id`.
18. **Không tính trong 7-day funnel**, nhưng booking vẫn có thể là event hợp lệ trong metric `14-day` hoặc lifetime nếu định nghĩa khác.
19. Raw delivery tăng **1**, nhưng logical event sau dedupe không tăng; unique user đã xem listing không tăng.
20. Cohort tuần theo **landing date** của người; booking calendar week theo **ngày xác nhận**. Booking tuần này có thể thuộc entry cohort tuần trước.
21. Các cohort `[202,149,89,60]`, `[202,149,88,60]`, `[198,147,85,57]`, `[198,146,85,56]` cộng ra `800,591,347,233`. Cohort cuối cần đủ bảy ngày + ingest lag.
22. Một user có thể chuyển device/channel, nên numerator của nhóm này không còn là tập con của denominator cùng tên nhóm ở bước trước.
23. Ví dụ latency/error API mobile khi bắt đầu checkout, availability và giá, event click → checkout-created, payment error, phân nhóm OS/app version, usability test.
24. Trong dataset riêng, organic tập trung ở mobile baseline thấp, paid tập trung ở desktop baseline cao; trọng số khác làm aggregate đảo chiều dù trong từng device organic cao hơn.
25. Kênh không được gán ngẫu nhiên; CI mô tả bất định lấy mẫu có điều kiện, không loại confounding, selection hoặc tracking bias.
26. Báo n/CI, gộp nhóm hợp lý có lý do, chốt giả thuyết trước, kiểm multiplicity và xác nhận ở kỳ/thử nghiệm khác.
27. Ví dụ: (i) bar counts 800→591→347→233, trục Y “người dùng duy nhất”; (ii) dot end-to-end % theo channel/device/type kèm `confirmed/landing`; (iii) cohort table theo tuần landing, n và maturity.
28. Ví dụ: “Trong 800 user landing mô phỏng, 591 xem listing, 347 bắt đầu checkout và 233 confirmed trong bảy ngày, tỷ lệ đầu–cuối **29,125%**. Bước Listing → Checkout chỉ đạt **58,71%**, có **244 người không qua bước**. Organic **34,17%** so paid **25,00%**; desktop **36,94%** so mobile **22,73%**; returning **41,33%** so new **21,80%**. Cell paid/mobile/new có **18/150=12%**, đáng điều tra theo từng stage. Các khác biệt chưa được điều chỉnh mix và không chứng minh tác động nhân quả của kênh hay thiết bị. Cần QA event/identity và xác minh lỗi checkout/mobile, sau đó thử nghiệm thay đổi có guardrails trước rollout.”

## 29. Checklist kiểm chất lượng và công bố funnel đa phân khúc

- [ ] Có **business question** rõ và metric contract được duyệt.
- [ ] Đã chọn grain: **user/session/checkout/booking**, không thay giữa đường.
- [ ] Có định nghĩa S0 entry và eligibility không mơ hồ.
- [ ] Các bước S1..Sn có **event semantic, trigger, source of truth**.
- [ ] Phân biệt **strict/ordered** với loose/open funnel.
- [ ] Có quy tắc cho **skip stages, repeat events, multiple attempts và direct links**.
- [ ] Có `event_id` để dedupe deliveries và kiểm payload collision.
- [ ] Dùng `occurred_at` hợp lệ, có timezone và rule clock skew.
- [ ] Các stage được so trong **cùng cohort** và trong horizon rõ.
- [ ] Booking confirmation match `checkout_id` khi cần.
- [ ] User identity ổn định qua device/session và tuân theo privacy policy.
- [ ] Internal/staging/bot/anonymous được xử lý theo population đã chốt.
- [ ] Ngày thiếu log không bị tự gán 0 khi chưa xác minh coverage.
- [ ] Cohort đã có **đủ follow-up và ingest lag** trước khi so.
- [ ] Tuần/tháng partial không bị so với full period như cùng exposure.
- [ ] Kênh được gắn theo **attribution rule đã duyệt** tại landing.
- [ ] Thiết bị được khóa thành **device_at_entry** xuyên các bước.
- [ ] Customer type được tính từ lịch sử **trước outcome**.
- [ ] Các tổ hợp nhóm là **mutually exclusive** nếu muốn cộng về total.
- [ ] Mọi cell hiển thị **numerator/denominator**, không chỉ phần trăm.
- [ ] Nhóm `n=0` hiển thị NA thay vì 0%.
- [ ] Báo **step conversion, cumulative conversion, dropout count và rate** riêng.
- [ ] Kiểm tích step rates ra end-to-end rate khi đủ điều kiện.
- [ ] Tổng S0..S3 theo từng dimension phải đối chiếu về tổng hệ thống.
- [ ] Không cộng `COUNT DISTINCT` giữa những nhóm người chồng lấn.
- [ ] Có kiểm Simpson's paradox và thay đổi mix khi so hai kênh/kỳ.
- [ ] Xem phân khúc nhỏ bằng n, CI và rủi ro multiple comparisons.
- [ ] Không gọi chênh phân khúc quan sát là hiệu ứng nhân quả.
- [ ] Chẩn đoán giả thuyết dựa trên latency/error/inventory/price, không chỉ funnel số.
- [ ] Có xem guardrails như lỗi thanh toán, khiếu nại, hủy đơn khi đề xuất cải thiện.
- [ ] Có unit economics khi quyết định tăng nguồn traffic hoặc rollout.
- [ ] Dashboard ghi rõ **source, as-of, timezone, event version và mức hoàn thiện dữ liệu**.
- [ ] Nội dung được ghi nhãn **mô phỏng**, không được xem là KPI sản phẩm thật.
- [ ] Khuyến nghị phân biệt **quan sát, bất định, giả thuyết và kiểm chứng tiếp theo**.

**Ghi nhớ:** phân tích funnel theo kênh, thiết bị, khách hàng và giai đoạn chỉ đáng tin khi những con số đang nói về **cùng một quần thể người, đi qua đúng các bước trong đúng cửa sổ, được phân khúc theo thuộc tính ổn định tại điểm vào**. Hãy xem **tỷ lệ qua bước và tỷ lệ đầu–cuối**, giữ **tử số/mẫu số** cạnh mỗi kết quả, đối soát theo cohort thời gian và tránh suy nhân quả từ khác biệt giữa nhóm. Một funnel tốt không chỉ cho biết “rơi ở đâu”, mà tạo ra **giả thuyết có thể kiểm chứng** cùng các giới hạn dữ liệu để dẫn tới quyết định kinh doanh có căn cứ.
