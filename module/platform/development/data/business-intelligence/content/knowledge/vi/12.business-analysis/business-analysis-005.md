# Phân tích phễu chuyển đổi và tỷ lệ rơi ở từng bước

Một cửa hàng trực tuyến có 1.000 người bắt đầu hành trình mua hàng nhưng chỉ 180 người thanh toán thành công. **Tỷ lệ chuyển đổi cuối phễu là 18%**; con số này hữu ích nhưng chưa trả lời được: khách rời đi nhiều nhất ở bước nào, vì sao ứng dụng di động chuyển đổi thấp hơn website, và nhóm kinh doanh nên ưu tiên cải thiện điều gì?

**Phân tích phễu chuyển đổi (conversion funnel analysis)** mô tả số lượng đối tượng đi qua một chuỗi bước nghiệp vụ và đo **tỷ lệ chuyển sang bước tiếp theo**, **tỷ lệ rơi tại từng bước** và **tỷ lệ hoàn tất toàn hành trình**. Trong chương **Phân tích kinh doanh** của mô-đun **Business Intelligence (BI)**, kỹ năng này hỗ trợ thiết kế KPI, mô hình dữ liệu, truy vấn SQL, kiểm tra số liệu và xây dashboard phục vụ quyết định trên Excel, Power BI, Tableau hoặc Looker.

> **Nguyên tắc quan trọng:** Một phễu đáng tin phải cố định **đối tượng được đếm**, **điều kiện được tham gia**, **thứ tự các bước**, **cửa sổ quan sát**, **kỳ xác định nhóm người bắt đầu** và **quy tắc khử trùng lặp**. Nếu mẫu số ở mỗi bước được lấy từ các quần thể khác nhau, những tỷ lệ tính được không còn mô tả một hành trình thống nhất.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định các **bước có ý nghĩa nghiệp vụ** của phễu và phân biệt phễu theo người dùng, phiên truy cập, khách hàng tiềm năng hoặc đơn hàng.
2. Tính **tỷ lệ chuyển đổi từng bước**, **tỷ lệ rơi từng bước**, **chuyển đổi tích lũy** và **chuyển đổi toàn phễu** với mẫu số chính xác.
3. Tạo một **cohort theo thời điểm bắt đầu**, áp dụng cửa sổ quan sát và xác minh **thứ tự sự kiện** bằng SQL.
4. Khoanh vùng bước, kênh hoặc nhóm khách có vấn đề mà không nhầm tương quan thành nguyên nhân.
5. Thiết kế kiểm tra chất lượng sự kiện và dashboard theo dõi phễu đủ tin cậy cho quyết định kinh doanh.

## 2. Phễu chuyển đổi là gì và dùng khi nào?

Phễu là mô hình về **một hành trình có các mốc tiến triển**. Ví dụ, trong thương mại điện tử:

~~~mermaid
flowchart TD
    A["B1. Bắt đầu hành trình"] --> B["B2. Xem sản phẩm"]
    B --> C["B3. Thêm vào giỏ"]
    C --> D["B4. Bắt đầu thanh toán"]
    D --> E["B5. Thanh toán thành công"]
~~~

Mỗi bước phải tương ứng với một điều kiện có thể kiểm chứng bằng dữ liệu, không chỉ là tên một màn hình.

| Bước | Sự kiện minh họa | Ý nghĩa nghiệp vụ | Điều cần làm rõ |
|---|---|---|---|
| **B1 – Bắt đầu** | `landing_view` | Một người vào trải nghiệm mua sắm thuộc phạm vi đo. | Người dùng hay phiên? Loại bot, kiểm thử ra sao? |
| **B2 – Xem sản phẩm** | `product_view` | Đã xem một trang/chi tiết sản phẩm. | Có tính thao tác xem nhanh không? |
| **B3 – Thêm giỏ** | `add_to_cart` | Có hành động thêm sản phẩm vào giỏ. | Có tính thêm sản phẩm bị lỗi không? |
| **B4 – Bắt đầu thanh toán** | `checkout_start` | Vào luồng thanh toán thực tế. | Có bao gồm chuyển sang ứng dụng ngoài không? |
| **B5 – Thanh toán thành công** | `payment_confirmed` | Hệ thống có xác nhận thanh toán hợp lệ. | Tính người mua, số đơn hay số giao dịch thanh toán? |

Phễu hữu ích cho bán hàng trực tuyến, đăng ký dịch vụ, quy trình thử sản phẩm, CRM lead → cơ hội → hợp đồng và nhiều hoạt động khác. **Các bước không nhất thiết luôn được thiết kế tuyến tính**: hệ thống có tính năng “Mua ngay” có thể cho phép bỏ qua giỏ hàng. Khi đó cần mô hình nhánh hoặc phễu phù hợp, không mặc nhiên gán người mua thiếu sự kiện giỏ là khách rơi.

### 2.1. Chọn đơn vị phân tích trước khi đếm

| Đơn vị đếm | Câu hỏi trả lời | Rủi ro nếu dùng nhầm |
|---|---|---|
| **Người dùng/visitor** | Bao nhiêu người trong cohort đã đạt mỗi bước? | Một người có nhiều lần truy cập; không được cộng tất cả lượt thành số người. |
| **Phiên (session)** | Bao nhiêu phiên có hành trình đạt từng bước? | Khách xem hôm nay, thanh toán ngày mai có thể thuộc phiên khác. |
| **Đơn hàng** | Bao nhiêu đơn chuyển qua các trạng thái? | Không thể lấy số đơn ở cuối chia trực tiếp cho số người vào đầu phễu mà gọi là tỷ lệ đơn. |
| **Lead/cơ hội bán hàng** | Bao nhiêu lead đi qua các trạng thái CRM? | Gộp lead và opportunity có thể đếm hai thực thể ở hai mức chi tiết. |

**Ví dụ xuyên suốt của bài dùng một người/visitor đã được xác định nhất quán** làm đơn vị. Mỗi visitor được tính **tối đa một lần tại mỗi bước** của hành trình trong cohort đang xét. Một visitor có thể tạo nhiều đơn, nhưng ở bước B5 vẫn chỉ được đếm **một người đã thanh toán ít nhất một lần**, không phải số đơn hay số lần thanh toán.

## 3. Định nghĩa phễu trước khi lập báo cáo

Để đo được cùng một hành trình, nhóm BI và người sở hữu KPI cần thống nhất hợp đồng:

| Thành phần | Quy ước ví dụ của bài |
|---|---|
| **Phạm vi** | Hành trình mua trên website hoặc ứng dụng của doanh nghiệp giả định. |
| **Khóa người dùng** | `visitor_key` ổn định; các sự kiện có thể nối đúng một người theo chính sách được phép. |
| **Cohort** | Người có sự kiện `landing_view` đầu tiên đủ điều kiện **trong tháng 11/2026** theo giờ Việt Nam. |
| **Bước** | B1 `landing_view` → B2 `product_view` → B3 `add_to_cart` → B4 `checkout_start` → B5 `payment_confirmed`. |
| **Thứ tự** | Chỉ công nhận một bước sau khi đã đạt bước trước; sự kiện phải xảy ra theo trình tự thời gian. |
| **Cửa sổ** | Tối đa **7 ngày kể từ B1** cho toàn hành trình. Đây là giả định minh họa, không phải tiêu chuẩn cho mọi doanh nghiệp. |
| **Đơn vị đếm** | **Visitor phân biệt**, không phải lượt sự kiện. |
| **Phân nhóm kênh** | `entry_channel` ghi tại B1; giữ nguyên kênh này cho cả hành trình dù người dùng đổi thiết bị/kênh về sau. |
| **Loại trừ** | Người dùng/bản ghi thử nghiệm, bot đã nhận diện theo quy tắc đã phê duyệt, khóa không hợp lệ. |
| **Đích thành công** | Có sự kiện `payment_confirmed` đáng tin trong cửa sổ, **sau B4**. |
| **Ngày báo cáo** | Ngày/tuần/tháng **bắt đầu cohort**, không tự chuyển sang ngày thanh toán khi chia nhóm. |

**Cohort** là tập đối tượng được xác định tại một mốc chung (ở đây là bắt đầu hành trình trong tháng 11). Người bắt đầu ngày **30/11** vẫn có thể hoàn tất ngày **02/12** và được tính trong cohort tháng 11, miễn trong **7 ngày** và đúng thứ tự.

### 3.1. Khi nào cohort “đủ chín” để so?

Với khoảng vào cohort từ **01/11/2026 00:00** đến trước **01/12/2026 00:00** theo giờ Việt Nam, người vào muộn nhất có thể cần quan sát đến ngay trước **08/12/2026 00:00** để đủ 7 ngày. Cần bảo đảm dữ liệu đến hết cửa sổ và xử lý độ trễ đồng bộ trước khi tuyên bố tỷ lệ cuối cùng.

Nếu xem báo cáo ngày **01/12**, người vào ngày 30/11 mới có chưa tới hai ngày để mua. Việc coi họ là “rơi” ngay có thể làm lệch giảm tỷ lệ chuyển đổi do **cửa sổ quan sát chưa đầy đủ** (*right censoring*). Có thể chỉ so **cohort đã đủ 7 ngày**, hoặc dùng phương pháp khác có nêu rõ mức độ chín của cohort.

### 3.2. Phễu tuần tự và phễu không yêu cầu thứ tự

- **Phễu tuần tự/khép kín (strict sequential funnel):** người được tính ở B4 chỉ khi đã đi qua B1 → B2 → B3 → B4 đúng trình tự và thời hạn.
- **Phễu dựa trên có sự kiện (unordered/event presence):** người được tính ở mỗi bước nếu từng phát sinh loại sự kiện trong khoảng xét, dù không có các bước trước.
- **Phễu mở (open funnel):** có thể cho phép người tham gia từ một bước giữa, tùy mục đích và tính năng công cụ.

Các kết quả **không thể so trực tiếp** nếu một phía dùng phễu tuần tự còn phía kia chỉ `COUNT(DISTINCT visitor_key)` độc lập theo tên sự kiện. Trong bài này, mọi tỷ lệ đều dựa trên **phễu tuần tự, cùng cohort, một visitor duy nhất**.

## 4. Tính tỷ lệ chuyển đổi và tỷ lệ rơi từng bước

Gọi `N_i` là **số visitor của cohort đã đạt hợp lệ bước i**, với `N_1 ≥ N_2 ≥ ... ≥ N_k` trong phễu tuyến tính. Với i lớn hơn 1:

**Tỷ lệ đi tiếp từ bước i−1 sang i:**

\[
\mathrm{Step\ Conversion}_i = \frac{N_i}{N_{i-1}}\times100\%
\]

**Tỷ lệ rơi giữa hai bước (step drop-off rate):**

\[
\mathrm{Step\ Dropoff}_i = \frac{N_{i-1}-N_i}{N_{i-1}}\times100\%
\]

**Số lượng rơi giữa hai bước:** `D_i = N_(i−1) − N_i`.

**Tỷ lệ hoàn tất tính từ đầu phễu:** `N_k / N_1 × 100%`.

**Tỷ lệ chuyển đổi tích lũy đến bước i:** `N_i / N_1 × 100%`.

Nếu mẫu số của một phép chia bằng **0**, tỷ lệ đó phải hiển thị **không xác định (NULL/N/A)**, không tự động thành 0%. Ví dụ, không có người bắt đầu thanh toán thì không thể nói “tỷ lệ rơi khi thanh toán là 100%”.

### 4.1. Bộ dữ liệu minh họa cho tháng 11/2026

Giả định có các số đếm đã **khử trùng lặp và xác nhận thứ tự**:

| Bước | Số visitor đạt bước | Tỷ lệ đi tiếp từ bước trước | Số rơi từ bước trước | Tỷ lệ rơi từ bước trước | Tỷ lệ tích lũy từ B1 |
|---|---:|---:|---:|---:|---:|
| **B1. Bắt đầu** | **1.000** | — | — | — | **100%** |
| **B2. Xem sản phẩm** | **800** | 800/1.000 = **80%** | 200 | **20%** | 80% |
| **B3. Thêm giỏ** | **500** | 500/800 = **62,5%** | **300** | **37,5%** | 50% |
| **B4. Bắt đầu thanh toán** | **300** | 300/500 = **60%** | 200 | **40%** | 30% |
| **B5. Thanh toán thành công** | **180** | 180/300 = **60%** | 120 | **40%** | **18%** |

**Tỷ lệ hoàn tất toàn phễu:** `180 / 1.000 × 100% = 18%`.

**Số visitor chưa hoàn tất đến cuối cửa sổ:** `1.000 − 180 = 820`. Tổng số rơi được phân bổ theo những bước cuối mà họ đạt trong phễu: `200 + 300 + 200 + 120 = 820`.

Một cách kiểm tra chéo là nhân tỷ lệ chuyển tiếp:

\[
0{,}80\times0{,}625\times0{,}60\times0{,}60 = 0{,}18 = 18\%.
\]

Đẳng thức này đúng khi **các mẫu số kế tiếp là tập con lồng nhau của cùng cohort**. Nó không được bảo đảm nếu mỗi tỷ lệ bước lấy từ một nhóm người hoặc cửa sổ khác nhau.

### 4.2. “Bước mất nhiều người nhất” có hai cách hiểu

- **Mất nhiều về số tuyệt đối:** B2 → B3 mất **300 visitor**, lớn nhất trong ví dụ.
- **Mất nhiều về tỷ lệ trên người đến bước đó:** B3 → B4 và B4 → B5 đều mất **40%**, cao nhất.

Vì vậy, không nên chỉ nhìn một màu đỏ trên biểu đồ phễu. Quyết định ưu tiên phải xem **quy mô người bị ảnh hưởng**, **tỷ lệ**, **mức quan trọng của sự kiện**, **khả năng cải thiện** và **chi phí triển khai**.

### 4.3. “Rơi” không nhất thiết là mất khách vĩnh viễn

Một người được ghi rơi ở B4 → B5 nghĩa là **chưa có sự kiện thanh toán xác nhận hợp lệ trong cửa sổ đo**, không chứng minh họ sẽ không mua sau 7 ngày. Sự kiện có thể đến muộn, khách chuyển sang kênh khác mà hệ thống chưa liên kết được định danh, hoặc người đó chủ động mua về sau. Báo cáo cần ghi rõ cửa sổ và phạm vi đo.

## 5. Phân tích phễu theo kênh: không chỉ nhìn số tổng

Giả định cohort 1.000 visitor gồm **600 người vào từ WEB** và **400 người vào từ APP**, được chia theo **kênh tại B1**. Đây là hai nhóm không chồng lấn trong ví dụ.

| Bước | WEB | APP | Tổng |
|---|---:|---:|---:|
| B1. Bắt đầu | 600 | 400 | **1.000** |
| B2. Xem sản phẩm | 510 | 290 | **800** |
| B3. Thêm giỏ | 330 | 170 | **500** |
| B4. Bắt đầu thanh toán | 210 | 90 | **300** |
| B5. Thanh toán thành công | 147 | 33 | **180** |

Tỷ lệ theo kênh:

| Chặng | WEB – đi tiếp | APP – đi tiếp | WEB – rơi | APP – rơi |
|---|---:|---:|---:|---:|
| B1 → B2 | 510/600 = **85%** | 290/400 = **72,5%** | 15% | 27,5% |
| B2 → B3 | 330/510 ≈ **64,71%** | 170/290 ≈ **58,62%** | 35,29% | 41,38% |
| B3 → B4 | 210/330 ≈ **63,64%** | 90/170 ≈ **52,94%** | 36,36% | 47,06% |
| B4 → B5 | 147/210 = **70%** | 33/90 ≈ **36,67%** | 30% | **63,33%** |
| B1 → B5 toàn phễu | **24,5%** | **8,25%** | — | — |

**Phát hiện:** Trong nhóm đã vào thanh toán, APP mất **57 trên 90 người** ở chặng cuối, tương ứng **63,33%**, trong khi WEB mất **63 trên 210 người**, tức **30%**. Đây là **tín hiệu đáng điều tra**, nhưng chưa thể kết luận giao diện thanh toán của APP là nguyên nhân.

Các khả năng phải xác minh gồm lỗi phát sự kiện `payment_confirmed` trên APP, cổng thanh toán, thành phần khách hàng, thiết bị, quốc gia/địa phương, phương thức thanh toán, hiệu năng hoặc người dùng hoàn tất trên WEB sau khi bắt đầu từ APP.

### 5.1. Khi phân rã theo nhiều chiều

Có thể chia tiếp theo **thiết bị**, **nguồn chiến dịch**, **khách mới/cũ**, **danh mục sản phẩm**, **vùng**, **phiên bản ứng dụng** và **ngày cohort**. Tuy nhiên:

1. Phân nhóm theo một thuộc tính **ổn định tại B1** khi muốn so tỷ lệ đi tiếp từ cùng điểm xuất phát (ví dụ `entry_channel`).
2. Nếu phân theo **thuộc tính phát sinh sau B1** (ví dụ phương thức thanh toán chỉ biết ở B4), mẫu số chỉ gồm những người tới B4; **không dùng nó làm tỷ lệ toàn phễu cho tất cả visitor**.
3. Khi một visitor xuất hiện ở nhiều nhóm tùy cách gán nguồn, tổng theo nhóm có thể **lớn hơn số visitor phân biệt**. Phải chọn quy tắc phân bổ hoặc khóa nhóm không chồng lấn.
4. Những nhóm quá nhỏ có tỷ lệ biến động mạnh; luôn hiển thị **N**, không chỉ phần trăm.

**Cảnh báo về sai lệch do cơ cấu (mix effect):** Tỷ lệ chung của hai kênh có thể đổi chỉ vì tỷ trọng WEB/APP thay đổi, dù tỷ lệ chuyển đổi nội bộ từng kênh không đổi. Khi đánh giá cải tiến, cần so sánh tỷ lệ **trong các phân khúc tương đương** và kiểm tra thành phần người dùng đầu vào.

## 6. Những quyết định về cách đếm dễ làm sai phễu

### 6.1. Một người có nhiều sự kiện cùng loại

Một visitor có thể xem sản phẩm 12 lần và thêm giỏ 3 lần. Với phễu theo visitor, chỉ tính **một lần khi người đó đạt từng bước**. Nếu đếm lượt `product_view` làm số người ở B2, tỷ lệ đi tiếp có thể vượt 100%. Nếu mục tiêu là **mức độ tương tác**, có thể tính số lượt xem riêng, nhưng không trộn vào mẫu số của phễu người dùng.

### 6.2. Bước xảy ra sai thứ tự hoặc bị bỏ qua

Ví dụ dữ liệu gồm: `landing_view → checkout_start → payment_confirmed` nhưng không có `add_to_cart`. Với **phễu tuần tự đã định nghĩa**, visitor **chưa hoàn tất B3** nên không được tính ở B4/B5 của phễu đó, dù có đơn đã thanh toán trong dữ liệu giao dịch.

Điều này có thể chỉ ra **thiếu event tracking**, hoặc **luồng mua ngay hợp lệ**. Cần đối chiếu với dữ liệu đơn hàng và chức năng sản phẩm. Nếu mua ngay là đường đi chủ đạo, hãy thiết kế **hai nhánh** hoặc phễu có bước tùy chọn; không sửa số bằng cách giả tạo sự kiện giỏ hàng.

### 6.3. Session khác visitor

Khách xem hàng trên điện thoại buổi sáng và thanh toán trên máy tính buổi tối: nếu thống nhất được định danh theo cơ chế hợp lệ, phễu **theo visitor trong 7 ngày** có thể ghi nhận hoàn tất. Phễu **theo session** có thể ghi nhận hai phiên riêng biệt. Hai loại phễu phục vụ câu hỏi khác nhau và không thể đổi tên cho nhau.

### 6.4. Nhiều lần bắt đầu trong cùng kỳ

Ví dụ SQL ở phần sau chọn **lần B1 đầu tiên trong cohort tháng 11 cho mỗi visitor**; những lần B1 tiếp theo trong tháng không tạo thêm một visitor. Nếu doanh nghiệp muốn phân tích **mỗi lần thử mua (attempt)**, cần khóa phiên hành trình riêng và quy tắc liên kết sự kiện với attempt đó. Không vừa dùng `COUNT(DISTINCT visitor_key)` vừa tuyên bố đang đếm số lần thử.

### 6.5. Định nghĩa thanh toán thành công

`payment_confirmed` cần được lấy từ sự kiện đáng tin cậy của hệ thống thanh toán/đơn hàng, không chỉ cú nhấp vào nút “Đặt mua”. Lỗi thanh toán, giao dịch bị từ chối hoặc đơn chưa xác nhận không được coi là hoàn tất nếu hợp đồng KPI quy định phải thu tiền thành công. **Tỷ lệ người thanh toán** khác **tỷ lệ đơn được thanh toán** và khác **doanh thu ghi nhận kế toán**.

## 7. Mô hình dữ liệu sự kiện để phân tích phễu

Một bảng sự kiện tối thiểu có thể là `bi_events`:

| Trường | Vai trò | Kiểm tra thiết yếu |
|---|---|---|
| `event_id` | Định danh sự kiện nguồn để chống gửi lại. | Duy nhất theo hệ thống nguồn hoặc khóa ghép đã thống nhất. |
| `visitor_key` | Khóa visitor được phép dùng xuyên các phiên. | Không rỗng với tập đưa vào phễu; định danh ổn định, tuân thủ quyền riêng tư. |
| `event_name` | Tên sự kiện `landing_view`, `product_view`, ... | Thuộc từ điển sự kiện; tên/ý nghĩa không đổi tùy tiện. |
| `event_at_utc` | Thời điểm thực tế xảy ra sự kiện, kiểu **TIMESTAMPTZ**. | UTC chuẩn, không dùng thời điểm nhận thay cho thời điểm phát sinh. |
| `ingested_at_utc` | Thời điểm pipeline nhận dữ liệu. | Dùng để theo dõi độ trễ, phát hiện sự kiện đến muộn. |
| `session_id` | Khóa phiên truy cập nếu có. | Không gộp nhầm nhiều session thành một. |
| `channel_at_event` | WEB hoặc APP tại sự kiện. | Kênh phân nhóm toàn hành trình lấy từ B1. |
| `order_id` | Liên kết đơn cho sự kiện thanh toán nếu có. | Đối soát với bảng đơn/thu tiền, không dùng để thay visitor_key. |
| `is_test` | Cờ loại dữ liệu thử nghiệm. | Định nghĩa rõ; thêm cơ chế loại bot theo chính sách. |
| `event_sequence` nếu có | Thứ tự đáng tin của sự kiện cùng timestamp. | Dùng khi thời gian không đủ độ phân giải để sắp xếp. |

**Độ hạt nguồn:** một dòng trên **một sự kiện hợp lệ**. Nếu hệ thống gửi lại `event_id`, cần khử lặp trước khi đo số sự kiện/đơn. Phép chọn **lần đầu đạt mỗi bước** trong SQL phễu giúp mỗi visitor chỉ được tính một lần, nhưng **không thay thế kiểm soát trùng ở dữ liệu nguồn** và kiểm tra xung đột cùng `event_id`.

~~~mermaid
flowchart LR
    A["Website / APP events"] --> B["Nhận sự kiện và kiểm tra khóa"]
    B --> C["Chuẩn hóa event name, visitor, UTC"]
    C --> D["Cohort B1 theo ngày bắt đầu"]
    D --> E["Tìm B2 → B5 tuần tự trong 7 ngày"]
    E --> F["Tổng theo kênh / ngày / phân khúc"]
    F --> G["Đối soát và dashboard BI"]
    H["Đơn hàng / thanh toán"] -.-> G
~~~

Nếu chính sách dữ liệu cá nhân không cho phép ghép định danh qua thiết bị, **không được tự ghép bằng dấu vết định danh không được phép** chỉ để nâng tỷ lệ chuyển đổi. Cần ghi nhận hạn chế đo lường và diễn giải kết quả trong phạm vi nhận diện hợp pháp.

## 8. Ví dụ SQL: xây phễu tuần tự với cửa sổ 7 ngày

Ví dụ sử dụng **PostgreSQL** và bảng `bi_events` đã có các cột `event_id`, `visitor_key`, `event_name`, `event_at_utc` kiểu TIMESTAMPTZ, `channel_at_event`, `is_test`. Giả định dữ liệu nguồn đã loại bot theo quy tắc, khử trùng lặp `event_id`, xử lý các sự kiện có nội dung mâu thuẫn và đồng bộ đủ cửa sổ quan sát.

**Phạm vi:** visitor đầu tiên có `landing_view` trong **tháng 11/2026 giờ Việt Nam**, một lần tham gia cohort cho mỗi visitor, phân nhóm theo **kênh của B1**, tìm lần đạt từng bước đúng **thứ tự tăng thời gian** trong vòng **7 ngày kể từ B1**. Dùng `LEFT JOIN LATERAL` để chọn sự kiện sớm nhất đạt từng bước sau sự kiện đã chọn ở bước trước.

~~~sql
WITH cohort AS (
    SELECT DISTINCT ON (e.visitor_key)
        e.visitor_key,
        e.event_at_utc AS entry_at,
        e.channel_at_event AS entry_channel
    FROM bi_events AS e
    WHERE e.event_name = 'landing_view'
      AND e.visitor_key IS NOT NULL
      AND e.is_test = FALSE
      AND e.event_at_utc >= (
          TIMESTAMP '2026-11-01 00:00:00'
          AT TIME ZONE 'Asia/Ho_Chi_Minh'
      )
      AND e.event_at_utc < (
          TIMESTAMP '2026-12-01 00:00:00'
          AT TIME ZONE 'Asia/Ho_Chi_Minh'
      )
    ORDER BY e.visitor_key, e.event_at_utc, e.event_id
),
funnel AS (
    SELECT
        c.visitor_key,
        c.entry_channel,
        c.entry_at,
        p.event_at_utc AS product_at,
        a.event_at_utc AS cart_at,
        k.event_at_utc AS checkout_at,
        t.event_at_utc AS paid_at
    FROM cohort AS c
    LEFT JOIN LATERAL (
        SELECT e.event_at_utc
        FROM bi_events AS e
        WHERE e.visitor_key = c.visitor_key
          AND e.event_name = 'product_view'
          AND e.is_test = FALSE
          AND e.event_at_utc > c.entry_at
          AND e.event_at_utc <= c.entry_at + INTERVAL '7 days'
        ORDER BY e.event_at_utc, e.event_id
        LIMIT 1
    ) AS p ON TRUE
    LEFT JOIN LATERAL (
        SELECT e.event_at_utc
        FROM bi_events AS e
        WHERE p.event_at_utc IS NOT NULL
          AND e.visitor_key = c.visitor_key
          AND e.event_name = 'add_to_cart'
          AND e.is_test = FALSE
          AND e.event_at_utc > p.event_at_utc
          AND e.event_at_utc <= c.entry_at + INTERVAL '7 days'
        ORDER BY e.event_at_utc, e.event_id
        LIMIT 1
    ) AS a ON TRUE
    LEFT JOIN LATERAL (
        SELECT e.event_at_utc
        FROM bi_events AS e
        WHERE a.event_at_utc IS NOT NULL
          AND e.visitor_key = c.visitor_key
          AND e.event_name = 'checkout_start'
          AND e.is_test = FALSE
          AND e.event_at_utc > a.event_at_utc
          AND e.event_at_utc <= c.entry_at + INTERVAL '7 days'
        ORDER BY e.event_at_utc, e.event_id
        LIMIT 1
    ) AS k ON TRUE
    LEFT JOIN LATERAL (
        SELECT e.event_at_utc
        FROM bi_events AS e
        WHERE k.event_at_utc IS NOT NULL
          AND e.visitor_key = c.visitor_key
          AND e.event_name = 'payment_confirmed'
          AND e.is_test = FALSE
          AND e.event_at_utc > k.event_at_utc
          AND e.event_at_utc <= c.entry_at + INTERVAL '7 days'
        ORDER BY e.event_at_utc, e.event_id
        LIMIT 1
    ) AS t ON TRUE
),
counts AS (
    SELECT
        entry_channel,
        COUNT(*) AS n1_entry,
        COUNT(product_at) AS n2_product,
        COUNT(cart_at) AS n3_cart,
        COUNT(checkout_at) AS n4_checkout,
        COUNT(paid_at) AS n5_paid
    FROM funnel
    GROUP BY entry_channel
)
SELECT
    entry_channel,
    n1_entry, n2_product, n3_cart, n4_checkout, n5_paid,
    ROUND(100.0 * n2_product / NULLIF(n1_entry, 0), 2)
        AS step_1_to_2_pct,
    ROUND(100.0 * n3_cart / NULLIF(n2_product, 0), 2)
        AS step_2_to_3_pct,
    ROUND(100.0 * n4_checkout / NULLIF(n3_cart, 0), 2)
        AS step_3_to_4_pct,
    ROUND(100.0 * n5_paid / NULLIF(n4_checkout, 0), 2)
        AS step_4_to_5_pct,
    ROUND(100.0 * n5_paid / NULLIF(n1_entry, 0), 2)
        AS overall_conversion_pct
FROM counts
ORDER BY entry_channel;
~~~

**Cách hiểu:**

- `DISTINCT ON (visitor_key)` với thứ tự xác định chọn **B1 sớm nhất trong tháng 11** cho từng visitor (đây là cú pháp PostgreSQL).
- Mỗi `LATERAL` chọn **một sự kiện sớm nhất sau bước trước**, không tính sự kiện xảy ra trước hoặc sau hạn 7 ngày.
- Nếu không có B2, giá trị `product_at` NULL và các bước sau cũng không thể được tính; các tập **N1 → N5 lồng nhau**.
- `COUNT(product_at)` chỉ đếm visitor có timestamp đã đạt bước, không đếm tất cả event; `NULLIF` tránh chia cho 0.
- `entry_channel` được giữ cố định từ B1. Một visitor có thể đổi kênh ở B3 nhưng không bị đếm hai lần trong hai kênh.

**Giới hạn cần xác nhận khi triển khai:** Truy vấn minh họa yêu cầu **timestamp tăng nghiêm ngặt (`>`)**. Nếu hệ thống phát nhiều sự kiện hợp lệ cùng timestamp vì độ phân giải thấp, cần thêm **sequence/offset có thẩm quyền** để sắp thứ tự thay vì tự bỏ chúng. Nếu ứng dụng hỗ trợ hành trình nhiều nhánh, mua ngay hoặc checkout theo nhiều lần thử, mô hình phải thay đổi tương ứng. Cần có cơ chế hiệu quả về chỉ mục/partition theo dữ liệu thực tế; truy vấn dạng LATERAL giúp giải thích thuật toán, không mặc định tối ưu cho mọi quy mô.

### 8.1. Tỷ lệ rơi và chuyển đổi tích lũy từ kết quả SQL

Khi đã có các cột `n1_entry` đến `n5_paid`, tính:

~~~sql
-- Áp dụng cho bảng hoặc CTE tên counts từ truy vấn phía trên
SELECT
    entry_channel,
    n2_product - n3_cart AS lost_product_to_cart,
    ROUND(
        100.0 * (n2_product - n3_cart) / NULLIF(n2_product, 0), 2
    ) AS drop_product_to_cart_pct,
    n4_checkout - n5_paid AS lost_checkout_to_payment,
    ROUND(
        100.0 * (n4_checkout - n5_paid) / NULLIF(n4_checkout, 0), 2
    ) AS drop_checkout_to_payment_pct,
    ROUND(100.0 * n4_checkout / NULLIF(n1_entry, 0), 2)
        AS cumulative_checkout_pct
FROM counts;
~~~

Trong mô hình đã chọn, các số mẫu được định nghĩa là **đã tuần tự và khử lặp**. Nếu người dùng yêu cầu phễu **từng phiên**, phải thay khóa `visitor_key` bằng khóa thực thể/phân đoạn phiên phù hợp và định nghĩa sự kiện trong session, không chỉ đổi nhãn của báo cáo.

## 9. Đối soát chất lượng dữ liệu phễu

Một phễu dễ cho hình ảnh đẹp nhưng vẫn sai vì thiếu sự kiện hoặc lệch định danh. Nhóm BI nên kiểm tra tối thiểu:

| Nhóm kiểm tra | Vấn đề cần phát hiện | Cách xử lý |
|---|---|---|
| **Khóa sự kiện** | `event_id` được phát lại, cùng id có hai nội dung. | Khử trùng lặp theo khóa nguồn; cách ly xung đột. |
| **Định danh visitor** | Thiếu khóa, đổi khóa khi đăng nhập, không ghép được thiết bị. | Đo tỷ lệ thiếu; chỉ dùng cách liên kết được phép và ghi hạn chế. |
| **Event taxonomy** | Tên event mới sau phiên bản app, event đổi ý nghĩa. | Duy trì từ điển tên và phiên bản; kiểm thử tracking khi phát hành. |
| **Timestamp và thứ tự** | `payment_confirmed` đến trước checkout do clock skew/độ trễ. | Ưu tiên thời gian sự kiện có nguồn tin cậy, thứ tự có thẩm quyền. |
| **Tính đầy đủ của cohort** | Chưa đủ 7 ngày hoặc sự kiện đến muộn. | Theo dõi độ chín cohort và trạng thái lần đồng bộ. |
| **Trạng thái thanh toán** | Event click nút bị hiểu nhầm là thanh toán thành công. | Đối chiếu với đơn hàng/cổng thanh toán. |
| **Đúng phạm vi kênh** | Người đổi WEB → APP bị chuyển nhóm ở giữa phễu. | Giữ quy tắc kênh tại điểm bắt đầu, hoặc đo funnel đa kênh riêng. |
| **Đặc tính phễu** | Bước sau có số visitor lớn hơn bước trước trong phễu strict. | Kiểm tra tập lồng nhau, logic đếm và khóa nhóm. |

Ví dụ truy vấn tìm các nhóm `event_id` có nhiều bản ghi (phạm vi định danh theo ví dụ):

~~~sql
SELECT event_id, COUNT(*) AS copies
FROM bi_events
WHERE event_id IS NOT NULL
GROUP BY event_id
HAVING COUNT(*) > 1;
~~~

Với số lượng phễu `N1..N5`, một kiểm tra logic đơn giản là `N1 ≥ N2 ≥ N3 ≥ N4 ≥ N5`. **Đây chỉ là điều kiện cần, chưa phải đủ**: số lượt sự kiện bị đếm sai vẫn có thể tình cờ thỏa thứ tự. Cần kiểm tra ở **cấp visitor**, có thể tái dựng danh sách visitor đạt từng bước và đối chiếu với hệ thống giao dịch.

### 9.1. Đối soát với bảng đơn hàng

Đếm visitor hoàn tất phễu từ event có thể thấp hơn số visitor có đơn thanh toán thật vì mất tracking, luồng mua nhanh hoặc lỗi định danh. Có thể đối soát:

1. Tập **`payment_confirmed`** trong hệ thống event tracking.
2. Tập **đơn đã thanh toán** từ nguồn giao dịch có thẩm quyền.
3. Tập **visitor đạt B1 → B5 tuần tự** trong 7 ngày.

Ba tập có thể khác nhau **hợp lệ** do phạm vi, thời gian hoặc quy tắc liên kết. Phân loại rõ **đơn không truy được visitor**, **event thanh toán không tìm được đơn**, **đơn không có chuỗi B1–B4** và **đơn sau 7 ngày**. Không âm thầm thêm những người mua vào B5 của phễu strict khi họ chưa thỏa điều kiện các bước trước.

### 9.2. Kiểm tra theo ngày và phiên bản ứng dụng

Nếu tỷ lệ B4 → B5 của APP giảm mạnh sau một lần phát hành, cần so theo **ngày cohort và phiên bản ứng dụng**, kèm số lượng đạt B4 để đánh giá biến động. Một đợt tracking mất sự kiện `payment_confirmed` có thể tạo hình ảnh rơi tăng dù số đơn thực tế không giảm. Không công bố kết luận kinh doanh trước khi xác minh điểm này.

## 10. Từ kết quả phễu đến quyết định cải thiện

Phễu chỉ cho thấy **điểm nào cần điều tra**, chưa tự chỉ ra **nguyên nhân**. Với ví dụ chính:

| Phát hiện | Giả thuyết có thể kiểm chứng | Cách kiểm tra tiếp |
|---|---|---|
| B2 → B3 mất nhiều người nhất (**300**) | Trang sản phẩm khó giúp khách ra quyết định. | Xem tỷ lệ theo loại sản phẩm, nguồn truy cập, hiệu năng và phiên bản UI. |
| B3 → B4 mất **40%** | Phí vận chuyển chỉ lộ ra khi vào giỏ, hoặc quy trình giỏ phức tạp. | Đối chiếu thời điểm hiển thị phí, lỗi giỏ, nguồn/thiết bị và khảo sát định tính. |
| B4 → B5 mất **40%**, nhất là APP (**63,33%**) | Thanh toán APP có ma sát hoặc tracking thiếu. | Đối soát đơn thanh toán thật, lỗi cổng thanh toán, crash, phương thức thanh toán. |
| APP có tỷ lệ toàn phễu **8,25%** so với WEB **24,5%** | Trải nghiệm hoặc thành phần người dùng khác nhau. | So nhóm khách tương đương, nguồn chiến dịch, thiết bị, lịch sử mua và chất lượng tracking. |

Khi chọn một cải tiến, thiết kế **thử nghiệm có nhóm đối chứng** nếu phù hợp: xác định KPI chính, các chỉ số an toàn (đơn hủy, lỗi thanh toán, hoàn tiền, thời gian tải), kích thước mẫu đủ và thời gian quan sát. Theo dõi **tỷ lệ cuối phễu** cùng các chỉ số đầu phễu để tránh “tối ưu một bước nhưng giảm kết quả cuối”.

### 10.1. Tính tác động giả định của một cải tiến

Giả sử giữ nguyên **300 người vào B4**, và tỷ lệ B4 → B5 tăng từ **60%** lên **65%** nhờ một thay đổi. Khi đó:

- Số visitor thanh toán **giả định mới** = `300 × 65% = 195`.
- Tăng **15 người** so với 180 trước đó.
- Tỷ lệ toàn phễu giả định = `195/1.000 = 19,5%`, tăng **1,5 điểm phần trăm (pp)** so với 18%.

Đây là **phép mô phỏng điều kiện giữ nguyên các bước khác**, không phải dự báo chắc chắn. Nếu thay đổi ở checkout làm thay đổi thành phần người tới B4, hành vi mua hay đo lường event, tác động thực tế sẽ khác.

**Phân biệt phần trăm và điểm phần trăm:** tăng từ 18% lên 19,5% là **+1,5 pp**; mức tăng tương đối là `(19,5−18)/18 ≈ 8,33%`. Không dùng “tăng 1,5%” khi ý định là tăng 1,5 điểm phần trăm.

## 11. Thiết kế dashboard theo dõi phễu

Một dashboard phễu phục vụ quyết định nên hiển thị **số người và tỷ lệ**, không chỉ hình thu hẹp dần:

| Thành phần | Nội dung đề xuất | Câu hỏi được trả lời |
|---|---|---|
| **Bảng bước** | Số visitor, tỷ lệ đi tiếp, tỷ lệ rơi, số lượng rơi, tích lũy từ B1. | Mất khách ở đâu, nhiều theo số tuyệt đối hay theo tỷ lệ? |
| **So sánh phân khúc** | WEB vs APP, khách mới/cũ, chiến dịch, phiên bản. | Điểm nghẽn tập trung ở nhóm nào? |
| **Xu hướng cohort** | Các tuần/tháng **bắt đầu hành trình**, cờ cohort đã đủ cửa sổ. | Vấn đề có ổn định hay mới xảy ra? |
| **Thời gian chuyển bước** | Trung vị hoặc phân vị thời gian từ B3 đến B4, B4 đến B5. | Khách gặp ma sát trong thời gian bao lâu? |
| **Dữ liệu tin cậy** | Lần refresh, tỷ lệ visitor thiếu ID, tỷ lệ sự kiện trễ, đối soát thanh toán. | Có thể tin vào thay đổi của tỷ lệ không? |
| **Ghi chú định nghĩa** | Đơn vị đếm, bước, trình tự, cửa sổ 7 ngày, nguồn và phạm vi. | Những con số có đang được so sánh cùng quy tắc? |

Các công cụ có thể triển khai khác nhau:

- **Excel:** bảng tổng hợp đã chuẩn hóa từ SQL, PivotTable và biểu đồ cột ngang theo bước; công thức **IFERROR/kiểm tra mẫu số** để hiển thị N/A khi không có người ở bước trước. Cẩn thận không SUM các tỷ lệ từ nhiều phân khúc.
- **Power BI:** xây bảng `visitor_funnel` một dòng/visitor-cohort với các cờ đạt B1..B5, hoặc một bảng bước đã tổng hợp; measures tính số người và tỷ lệ qua ngữ cảnh lọc. Đảm bảo slicer không thay đổi mẫu số ngoài chủ đích và tránh đếm visitor hai lần khi nối bảng sự kiện một-nhiều.
- **Tableau:** dùng dữ liệu ở grain visitor/cohort hoặc bảng `step_counts` có khóa bước/phân khúc; tính tỷ lệ từ **các số đếm ở đúng phạm vi**, không lấy trung bình đơn giản của các tỷ lệ tuần.
- **Looker:** đặt tên measure và mô tả rõ cohort, `visitor_key`, cửa sổ quan sát, thứ tự; xem xét tính chỉ số từ bảng funnel đã kiểm chứng để tránh fanout khi join với thông tin chiến dịch.

**Bẫy tổng hợp:** Nếu tuần 1 có 10/10 người hoàn tất (**100%**) và tuần 2 có 10/100 người (**10%**), trung bình đơn giản hai tỷ lệ là **55%**, nhưng tỷ lệ chung đúng là `(10+10)/(10+100) = 20/110 ≈ 18,18%`. Hãy **cộng tử số và mẫu số trước, chia sau**.

## 12. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách tránh |
|---|---|---|
| Dùng lượt xem ở B2 nhưng người dùng ở B1 | Tử và mẫu không cùng đơn vị. | Chốt grain visitor hoặc session và dùng xuyên suốt. |
| `COUNT(DISTINCT)` độc lập từng event rồi gọi là phễu tuần tự | Người có B4 nhưng thiếu B3 vẫn được tính ở B4. | Dựng chuỗi sự kiện theo thứ tự và thời hạn. |
| So cohort mới với cohort cũ dù chưa đủ 7 ngày | Người tham gia muộn chưa có cơ hội hoàn tất. | Chỉ so cohort đã đủ cửa sổ hoặc ghi mức độ chín. |
| Đếm các lần lặp của cùng visitor | Số bước phình to, tỷ lệ có thể trên 100%. | Mỗi visitor/cohort tối đa một lần mỗi bước; xử lý event ID. |
| Gộp WEB/APP bằng kênh của từng event | Người đổi kênh bị xuất hiện ở nhiều nhóm. | Gắn kênh đầu vào hoặc mô hình đa kênh có quy tắc riêng. |
| Xem người mua theo “Mua ngay” là thiếu tracking chắc chắn | Có thể là luồng nghiệp vụ hợp lệ bỏ giỏ. | Xác nhận hành trình và thiết kế phễu có nhánh. |
| Xem tỷ lệ rơi cao là bằng chứng lỗi UI | Có thể do thay đổi mix, chính sách giá, sản phẩm hoặc tracking. | Đối soát và kiểm tra giả thuyết có đối chứng. |
| Cộng/tính trung bình tỷ lệ bước từ các nhóm | Mẫu số khác nhau gây kết quả sai. | Cộng số đếm cùng định nghĩa rồi tính lại tỷ lệ. |
| Đổi event taxonomy giữa kỳ nhưng vẫn vẽ chung đường xu hướng | So các phiên bản tracking khác nhau. | Phiên bản hóa event và đánh dấu điểm đổi. |
| Dùng `payment_confirmed` như doanh thu kế toán | Người mua, đơn hàng và doanh thu ghi nhận là các đại lượng khác. | Liên kết nguồn tài chính khi đo tiền, ghi rõ KPI. |

## 13. Bài thực hành: xác định điểm nghẽn và tính tác động

Một sản phẩm số giả định đo phễu **B1 → B2 → B3 → B4 → B5** theo **visitor phân biệt**, cùng định nghĩa như mục 3. Hai nhóm chiến dịch A và B được gán theo **chiến dịch tại B1**, không chồng lấn; mọi visitor đều có **đủ cửa sổ 7 ngày**, sự kiện đã khử trùng lặp và đúng thứ tự.

| Bước | Chiến dịch A | Chiến dịch B |
|---|---:|---:|
| B1. Bắt đầu | 500 | 300 |
| B2. Xem sản phẩm | 400 | 240 |
| B3. Thêm giỏ | 250 | 120 |
| B4. Bắt đầu thanh toán | 125 | 72 |
| B5. Thanh toán thành công | 100 | 36 |

**Yêu cầu:**

1. Tính tỷ lệ chuyển đổi **toàn phễu** của A, B và gộp cả hai. Không lấy trung bình đơn giản của tỷ lệ hai nhóm.
2. Tính **tổng số rơi và tỷ lệ rơi** ở từng chặng khi gộp A+B. Chặng nào rơi **nhiều người nhất**, chặng nào rơi **theo tỷ lệ cao nhất**?
3. Với chiến dịch B, tính tỷ lệ đi tiếp từ B4 → B5, số người rơi và tỷ lệ rơi ở chặng này.
4. Giả sử nhờ cải tiến mà **tỷ lệ B4 → B5 của B đạt 75%**, giữ nguyên 72 người ở B4 và tất cả các bước/kênh khác. Tính số người B5 mới của B, tổng người B5 mới, tỷ lệ toàn phễu gộp mới và mức tăng **điểm phần trăm**.
5. Liệt kê ba kiểm tra cần hoàn tất trước khi kết luận “chiến dịch B có trải nghiệm thanh toán kém hơn”.

### Đáp án tự đối chiếu

**1. Chuyển đổi cuối phễu:**

- A: `100/500 = 20%`.
- B: `36/300 = 12%`.
- Gộp: `(100+36)/(500+300) = 136/800 = 17%`, **không phải** trung bình `(20%+12%)/2 = 16%`.

**2. Gộp theo bước:** số visitor lần lượt là **800 → 640 → 370 → 197 → 136**.

| Chặng | Số rơi | Tỷ lệ rơi |
|---|---:|---:|
| B1 → B2 | 800 − 640 = **160** | 160/800 = **20%** |
| B2 → B3 | 640 − 370 = **270** | 270/640 = **42,19%** |
| B3 → B4 | 370 − 197 = **173** | 173/370 = **46,76%** |
| B4 → B5 | 197 − 136 = **61** | 61/197 = **30,96%** |

**B2 → B3** rơi nhiều nhất về **số lượng (270)**, còn **B3 → B4** rơi cao nhất về **tỷ lệ (46,76%)**. Tổng số người chưa hoàn tất là `160+270+173+61 = 664 = 800−136`.

**3. Nhóm B ở chặng thanh toán:** `36/72 = 50%` đi tiếp; rơi **36 người**, tương ứng **50%**.

**4. Mô phỏng tăng chuyển đổi của B:** `72 × 75% = 54` người B5, tăng **18** so với 36. Tổng B5 mới `100+54 = 154`; tỷ lệ gộp mới `154/800 = 19,25%`, tăng **2,25 điểm phần trăm** so với 17%. Đó là phép tính **giả định các điều kiện khác không đổi**, không phải dự báo nhân quả.

**5. Kiểm tra cần làm:** (i) đối chiếu event thanh toán với nguồn giao dịch, (ii) xác nhận hai cohort đã đủ 7 ngày và tracking không lệch theo thiết bị/phiên bản, (iii) so thành phần người dùng, phương thức thanh toán và các yếu tố khác trước khi khẳng định nguyên nhân. Có thể cần thử nghiệm có đối chứng và theo dõi KPI cuối cùng.

## 14. Checklist trước khi công bố phễu trên dashboard

- [ ] Xác định **câu hỏi kinh doanh**, đơn vị đếm, tên các bước và điều kiện thành công.
- [ ] Ghi rõ **cohort bắt đầu**, múi giờ và thời điểm dữ liệu đủ chín.
- [ ] Thống nhất phễu **tuần tự hay mở**, thời hạn hoàn tất và cách xử lý đường đi bỏ bước.
- [ ] Xác nhận `visitor_key` ổn định, đúng quyền sử dụng; xử lý duplicate `event_id` và test/bot.
- [ ] Sự kiện có **thứ tự và timestamp đáng tin**; phát hiện trường hợp cùng timestamp, tracking đến muộn.
- [ ] Bảo đảm **N1 ≥ N2 ≥ ... ≥ Nk** và có thể đối chiếu các tập visitor ở từng bước.
- [ ] Tính **tỷ lệ bước = Ni/N(i−1)** và **tỷ lệ toàn phễu = Nk/N1**, xử lý mẫu số bằng 0.
- [ ] Khi phân nhóm, dùng cùng quy tắc gán kênh/cohort và kiểm tra các nhóm có chồng lấn hay không.
- [ ] Hiển thị **cả số lượng và phần trăm**, rơi tuyệt đối và rơi tương đối, không chỉ biểu đồ hình phễu.
- [ ] Đối soát bước thành công với nguồn nghiệp vụ có thẩm quyền và theo dõi sự kiện bị thiếu.
- [ ] Không coi tỷ lệ rơi là kết luận nhân quả; lưu giả thuyết, phương pháp kiểm chứng và người chịu trách nhiệm.
- [ ] Ghi phiên bản định nghĩa KPI, lần làm mới dữ liệu và thay đổi tracking để so sánh các kỳ đúng cách.

**Kết luận:** Phân tích phễu chuyển đổi giúp biến câu hỏi “tại sao chỉ 18% khách hoàn tất?” thành các vấn đề đo lường cụ thể: **bước nào mất nhiều visitor, tỷ lệ rơi ở đâu cao, nhóm nào bị ảnh hưởng và dữ liệu có đủ tin cậy hay không**. Khi thiết kế cohort, thứ tự sự kiện, mẫu số và cửa sổ quan sát nhất quán, người làm BI có thể đưa ra đề xuất cải tiến có cơ sở thay vì tối ưu theo một tỷ lệ phần trăm thiếu ngữ cảnh.
