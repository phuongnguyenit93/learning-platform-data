# Thiết kế điều kiện áp dụng và các ngoại lệ có căn cứ

**Chương:** Quy tắc chất lượng  
**Module:** `DATA_QUALITY`

Quy tắc “mọi đơn hàng phải có mã khách hàng” nghe có vẻ hợp lý, nhưng sẽ gắn cờ sai cho đơn **khách vãng lai** nếu doanh nghiệp cho phép mua không cần tài khoản. Ngược lại, việc loại toàn bộ đơn vãng lai khỏi phép kiểm tra có thể che đi lỗi khác, chẳng hạn thiếu `order_id`. Một số đơn khách đã đăng ký có thể được **miễn trừ tạm thời** do đang chuyển đổi hệ thống, nhưng miễn trừ phải có bằng chứng, chủ sở hữu và thời hạn, không thể trở thành cách bỏ qua lỗi vĩnh viễn.

Khi thiết kế kiểm soát chất lượng dữ liệu, phải trả lời ba câu hỏi trước khi viết điều kiện `PASS`/`FAIL`:

1. **Quy tắc có áp dụng cho bản ghi này không?** (*applicability*)
2. **Nếu áp dụng, giá trị có đáp ứng yêu cầu không?** (*quality condition*)
3. **Nếu không đáp ứng, có ngoại lệ được xác nhận và còn hiệu lực không?** (*justified exception*)

Bài học trình bày cách xây dựng các điều kiện này một cách minh bạch trong module `DATA_QUALITY`, kết hợp data profiling, định nghĩa chỉ số, triển khai bằng SQL/Java, giám sát pipeline và xử lý bản ghi lỗi.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **điều kiện áp dụng**, **điều kiện đạt chất lượng**, **không áp dụng**, **ngoại lệ theo nghiệp vụ** và **miễn trừ đã phê duyệt**.
2. Thiết kế một quy tắc có phạm vi, grain, khóa, điều kiện áp dụng, điều kiện đạt, cách xử lý thiếu ngữ cảnh và ngoại lệ rõ ràng.
3. Tính tỷ lệ chất lượng với **tử số và mẫu số nhất quán**, không tăng tỷ lệ đạt một cách giả tạo bằng cách loại bỏ bản ghi khó xử lý.
4. Xây dựng và kiểm tra logic phân loại `PASS`, `FAIL`, `NOT_APPLICABLE`, `EXEMPTED` và `UNKNOWN_CONTEXT` bằng SQL/Java.
5. Thiết kế hồ sơ ngoại lệ có căn cứ, thời gian hiệu lực, người phê duyệt, bằng chứng, cảnh báo và quy trình hết hạn.

## 1. Phân biệt điều kiện áp dụng với điều kiện đạt

Một **quy tắc chất lượng dữ liệu** (*data quality rule*) có thể được biểu diễn bằng:

- **Phạm vi dữ liệu** (*scope*): bảng, nguồn, tenant, thời điểm, phiên bản và đối tượng được đánh giá.
- **Điều kiện áp dụng** (*applicability predicate*): khi nào quy tắc có ý nghĩa với bản ghi.
- **Điều kiện đạt** (*validation predicate*): dữ liệu cần thỏa yêu cầu gì khi quy tắc áp dụng.
- **Chính sách ngoại lệ** (*exception policy*): trường hợp nào được chuyển sang quy tắc khác hoặc được miễn trừ có kiểm soát.
- **Chính sách xử lý kết quả**: cách ghi nhận, đo lường và hành động cho từng trạng thái.

Ví dụ trong bảng đơn hàng, người dùng nghiệp vụ yêu cầu:

> Đơn của **khách đã đăng ký** phải có `customer_id`, còn đơn của **khách vãng lai** được phép không có trường này.

Giả định hợp đồng dữ liệu quy định `customer_type` nhận hai giá trị `REGISTERED` và `GUEST`.

| Bản ghi | `customer_type` | `customer_id` | Kết luận cho riêng quy tắc này |
| --- | --- | --- | --- |
| A | `REGISTERED` | `C-102` | **PASS**: quy tắc áp dụng và giá trị hiện diện. |
| B | `REGISTERED` | `NULL` | **FAIL** nếu không có miễn trừ hợp lệ. |
| C | `GUEST` | `NULL` | **NOT_APPLICABLE**: mã khách không bắt buộc cho khách vãng lai. |
| D | `VIP_UNKNOWN` | `NULL` | **UNKNOWN_CONTEXT**: không biết áp dụng chính sách nào. |
| E | `REGISTERED` | `NULL` | **EXEMPTED** nếu có hồ sơ miễn trừ chính xác cho đơn này, được phê duyệt và còn hiệu lực. |

Quy tắc này **không** chứng minh tính chính xác của `customer_id`: giá trị `C-102` có thể không tồn tại trong hệ thống khách hàng hoặc thuộc người khác. Kiểm tra **hiện diện**, **hợp lệ**, **chính xác**, **nhất quán**, **duy nhất** và **kịp thời** thường là các quy tắc riêng với nguồn đối chiếu, mẫu số hoặc cách đo khác nhau.

### 1.1. Các kết quả đánh giá cần phân biệt

| Kết quả | Ý nghĩa | Cách xử lý đề xuất |
| --- | --- | --- |
| **PASS** | Quy tắc áp dụng và điều kiện đạt được thỏa mãn. | Ghi nhận thành công trong thống kê theo quy tắc. |
| **FAIL** | Quy tắc áp dụng nhưng vi phạm; không có miễn trừ hợp lệ. | Ghi mã lỗi, xác minh tác động, cách ly/chặn/cảnh báo tùy mức độ. |
| **NOT_APPLICABLE** | Quy tắc **không có nghĩa vụ áp dụng** cho bản ghi theo chính sách đã xác nhận. | Theo dõi số lượng và lý do; không coi là PASS. |
| **EXEMPTED** | Quy tắc áp dụng, có vi phạm nhưng được miễn trừ theo phê duyệt cụ thể và có thời hạn. | Báo riêng, theo dõi rủi ro, thời hạn và kế hoạch khắc phục. |
| **UNKNOWN_CONTEXT** | Thiếu hoặc không tin cậy thuộc tính quyết định phạm vi/quy tắc. | Cách ly hoặc đưa vào hàng chờ xác minh; không âm thầm loại khỏi báo cáo. |

**NOT_APPLICABLE không phải PASS.** **EXEMPTED không chứng minh dữ liệu đúng**: nó chỉ ghi nhận quyết định chấp nhận một sai lệch đã được quản trị. **UNKNOWN_CONTEXT không đồng nghĩa NOT_APPLICABLE** vì thiếu thông tin không chứng minh quy tắc được phép bỏ qua.

Nếu hệ thống đo chỉ có hai giá trị Boolean, thông tin bị mất. Ví dụ `false` có thể là “không áp dụng”, “lỗi” hoặc “chưa đủ ngữ cảnh”; gộp ba trường hợp này khiến chỉ số và luồng xử lý sai.

## 2. Ba loại “ngoại lệ” thường bị đánh đồng

Trong thực tế, từ **ngoại lệ** có thể mang các ý nghĩa khác nhau. Nên đặt tên và xử lý riêng:

| Loại | Định nghĩa | Ví dụ | Hệ quả với chỉ số |
| --- | --- | --- | --- |
| **Không thuộc đối tượng áp dụng** (*not applicable*) | Bản ghi nằm ngoài phạm vi nghĩa vụ của quy tắc. | `customer_id` không bắt buộc với `GUEST`. | Không thuộc mẫu số **bản ghi phải đáp ứng** quy tắc này; vẫn phải báo số lượng loại trừ. |
| **Nhánh chính sách hợp lệ** (*alternative business condition*) | Dữ liệu thuộc một loại giao dịch có quy tắc riêng. | `REFUND` được phép có amount âm theo hợp đồng, `SALE` phải không âm. | Được đánh giá theo **quy tắc phù hợp**, không chuyển thành miễn trừ. |
| **Miễn trừ có phê duyệt** (*approved waiver*) | Bản ghi **đang vi phạm** một quy tắc áp dụng, nhưng được chấp nhận tạm thời theo hồ sơ có căn cứ. | Dữ liệu chuyển đổi của một danh sách ID được chấp thuận thiếu `customer_id` trong thời hạn ngắn. | Báo riêng **EXEMPTED**; không được cộng vào số bản ghi thực sự PASS. |

### 2.1. Khác biệt giữa hợp lệ theo nghiệp vụ và miễn trừ

Giả sử trường `amount` trên sự kiện giao dịch:

- Với `event_type = SALE`, chính sách quy định `amount > 0`.
- Với `event_type = REFUND`, chính sách quy định `amount < 0`.
- Với `event_type` lạ hoặc không có, **không thể tự chọn một trong hai nhánh**.

Một khoản hoàn tiền âm tuân thủ nhánh `REFUND` là **PASS** theo quy tắc hoàn tiền. Không có lý do gọi nó là `EXEMPTED`. Chỉ dùng miễn trừ khi **điều kiện áp dụng và điều kiện đạt đã được xác định rõ nhưng bản ghi vẫn không đạt**, đồng thời một người có thẩm quyền chấp nhận sai lệch trong phạm vi kiểm soát.

### 2.2. Không dùng ngoại lệ để che vấn đề nguồn

Đôi khi hệ thống nguồn liên tục gửi sự kiện trễ, thiếu ID hoặc không đối soát được. Một quy tắc “bỏ qua toàn bộ nguồn POS” có thể làm dashboard đẹp hơn, nhưng cũng loại bỏ chính nhóm rủi ro cần sửa.

Đối với vấn đề kéo dài, nên:

1. Xác nhận **mục đích sử dụng** và mức chấp nhận rủi ro của nhóm bị ảnh hưởng.
2. Giữ số liệu **trước và sau ngoại lệ**; báo số bản ghi nằm trong ngoại lệ.
3. Thu hẹp ngoại lệ theo ID, nguồn, loại giao dịch, trường, phiên bản và khoảng thời gian.
4. Có người phê duyệt, hạn hết hiệu lực, biện pháp bù và công việc khắc phục.
5. Đo lại sau khi ngoại lệ hết hạn; không tự động gia hạn mãi mãi.

Một ngoại lệ không được phép vô hiệu hóa những kiểm soát bắt buộc về tính toàn vẹn giao dịch hoặc quy định khi chủ sở hữu không có thẩm quyền phê duyệt.

## 3. Mô hình quyết định rõ ràng cho từng bản ghi

Để tránh kết quả phụ thuộc thứ tự viết `CASE` hoặc `if`, hãy thống nhất **thứ tự đánh giá**. Ví dụ cho quy tắc `CUST-ID-001`:

1. Xác định **bản ghi thuộc phạm vi** đã chốt; thống kê dữ liệu không tham gia kỳ đo.
2. Kiểm tra thông tin cần thiết để đánh giá: khóa nghiệp vụ, loại khách hàng, timestamp cần cho đối chiếu miễn trừ. Nếu thiếu, trả về **UNKNOWN_CONTEXT**, đồng thời ghi quy tắc riêng cho giá trị thiếu.
3. Nếu `customer_type = GUEST`, trả về **NOT_APPLICABLE**.
4. Nếu `customer_type = REGISTERED` và `customer_id` khác rỗng theo hợp đồng, trả về **PASS**.
5. Nếu `customer_type = REGISTERED` và `customer_id` thiếu, kiểm tra **miễn trừ đã duyệt và còn hiệu lực**; nếu có, trả về **EXEMPTED**.
6. Nếu không có miễn trừ phù hợp, trả về **FAIL**.

~~~mermaid
flowchart TD
    A[Đơn thuộc phạm vi đánh giá] --> B{Đủ khóa và ngữ cảnh tin cậy?}
    B -->|Không| C[UNKNOWN_CONTEXT: xác minh/cách ly]
    B -->|Có| D{Khách vãng lai GUEST?}
    D -->|Có| E[NOT_APPLICABLE: báo riêng]
    D -->|Không| F{Khách REGISTERED?}
    F -->|Không| C
    F -->|Có| G{customer_id có mặt?}
    G -->|Có| H[PASS]
    G -->|Không| I{Có miễn trừ đúng phạm vi, còn hiệu lực?}
    I -->|Có| J[EXEMPTED: theo dõi thời hạn]
    I -->|Không| K[FAIL: cảnh báo/xử lý lỗi]
~~~

**Quy tắc riêng cho dữ liệu phân loại**: điều kiện `customer_type IN ('REGISTERED', 'GUEST')` là một kiểm tra **validity** của trường ngữ cảnh. Bản ghi có giá trị ngoài miền nên bị ghi nhận lỗi tính hợp lệ, dù kết quả của `CUST-ID-001` là `UNKNOWN_CONTEXT`. Mỗi kiểm tra giải quyết một câu hỏi khác nhau, tránh mất lỗi gốc do ép chúng vào một kết quả.

Nếu một bản ghi vừa thiếu `order_id` vừa thiếu `customer_id`, cần báo **thiếu khóa** ở quy tắc khóa. Không nên tạo một quyết định miễn trừ giả dựa trên mã rỗng hoặc thay `NULL` bằng `UNKNOWN` rồi coi các bản ghi đó là cùng một đơn.

## 4. Hợp đồng quy tắc cần ghi những trường nào?

Một quy tắc có thể được biểu diễn thành một bản đặc tả nhỏ:

| Thuộc tính | Ví dụ cho `CUST-ID-001` | Lý do |
| --- | --- | --- |
| `rule_id`, `rule_version` | `CUST-ID-001`, `v1.0` | Kết quả theo nhiều kỳ phải truy ngược được logic thực thi. |
| Mục tiêu và chiều chất lượng | Đảm bảo khả năng liên kết đơn khách đăng ký; **đầy đủ**. | Gắn phép đo với mục đích nghiệp vụ. |
| Dataset/grain/khóa | `dq_orders_sample`; một dòng cho mỗi đơn; `(tenant_id, source_system, order_id)`. | Tránh đếm trùng sự kiện, phiên bản hoặc dòng sản phẩm. |
| Phạm vi thời gian và `as_of` | Dữ liệu nhận ngày 01/11/2026, chốt 06:00 ngày 02/11/2026 theo UTC+07. | Có thể tái lập mẫu số và việc xét miễn trừ. |
| Điều kiện áp dụng | `customer_type = 'REGISTERED'` sau khi kiểm tra ngữ cảnh. | Xác định ai bắt buộc có mã khách. |
| Điều kiện đạt | `customer_id` không NULL và không là chuỗi chỉ có khoảng trắng. | Định nghĩa pass cụ thể, nhất quán giữa SQL và Java. |
| Không áp dụng | `customer_type = 'GUEST'`. | Một ngoại lệ nghiệp vụ hợp lệ, không phải lỗi. |
| Miễn trừ | Chỉ ID đơn cụ thể có hồ sơ `APPROVED`, căn cứ, người phê duyệt và thời hạn. | Ngăn ngoại lệ rộng hoặc không thể kiểm toán. |
| Không rõ ngữ cảnh | Thiếu khóa, loại khách không hợp lệ, thiếu thời gian quyết định hiệu lực. | Ngăn chấm sai PASS/N/A. |
| Chỉ số, mẫu số | Tỷ lệ PASS trên tất cả bản ghi **áp dụng**, báo EXEMPTED riêng. | Không “làm đẹp” chất lượng bằng miễn trừ. |
| Chủ sở hữu và hành động | Data Owner duyệt ngưỡng; Data Engineering kiểm tra/cách ly; nhóm nguồn sửa lỗi. | Kết quả dẫn tới quyết định cụ thể. |

Quy tắc trong thực tế nên có cả **mức độ nghiêm trọng, ngưỡng, trạng thái phê duyệt, các hệ thống sử dụng, liên kết tài liệu hợp đồng, thời hạn rà soát và test cases**.

### 4.1. Hồ sơ miễn trừ có căn cứ

Hồ sơ miễn trừ nên chứa tối thiểu:

| Trường | Ví dụ | Kiểm soát |
| --- | --- | --- |
| `exception_id` và `rule_id` | `EX-CUST-2026-014`, `CUST-ID-001` | Gắn với **đúng quy tắc**; thay đổi rule version có thể cần duyệt lại. |
| Đối tượng nhận miễn trừ | Tenant A, WEB, đơn `O-718` | Không áp dụng cho toàn tenant nếu chỉ một đơn cần được duyệt. |
| Lý do và bằng chứng | Bản ghi legacy trong đợt migration; ticket đối soát, log nguồn. | Lý do phải kiểm chứng được và giải thích **vì sao cho phép tạm thời**. |
| Phê duyệt | Người phê duyệt, vai trò, thời điểm `approved_at`, trạng thái `APPROVED`. | Người phê duyệt phải có thẩm quyền và trách nhiệm rủi ro. |
| Khoảng dữ liệu được miễn | `valid_from` / `valid_to`, với đầu bao gồm và cuối không bao gồm. | Chỉ bản ghi trong giai đoạn đã thống nhất mới đủ điều kiện. |
| Thời hạn hiệu lực quyết định | `expires_at`; trạng thái thu hồi `revoked_at` nếu có. | Không áp dụng miễn trừ đã hết hạn hoặc bị thu hồi. |
| Biện pháp bù, kế hoạch sửa | Đối soát danh sách đơn, khôi phục mã khách sau migration. | Không để sai lệch trở thành trạng thái bình thường. |
| Người theo dõi và kiểm tra lại | Issue owner, ngày rà soát, điều kiện đóng. | Cảnh báo trước hạn và xác minh sau khắc phục. |

**Điều kiện ngoài thời gian:** hồ sơ phải thuộc đúng tenant, nguồn, khóa, loại sai lệch và version quy tắc đã được duyệt. Khi có nhiều hồ sơ trùng phạm vi hoặc chồng lấn thời gian, cần cảnh báo xung đột quản trị. Việc chỉ dùng `EXISTS` có thể tránh nhân bản dòng trong SQL, nhưng **không chứng minh hồ sơ ngoại lệ được quản lý đúng**.

## 5. Tử số, mẫu số và cách không che giấu ngoại lệ

Giả sử kiểm tra **10.000 dòng đơn hàng** đã chốt, kết quả:

| Trạng thái | Số dòng | Ghi chú |
| --- | ---: | --- |
| **PASS** | 8.620 | Đơn khách đăng ký có mã khách. |
| **FAIL** | 50 | Đơn khách đăng ký thiếu mã, không có miễn trừ hợp lệ. |
| **EXEMPTED** | 30 | Đơn khách đăng ký thiếu mã, được miễn trừ có căn cứ. |
| **NOT_APPLICABLE** | 1.200 | Đơn khách vãng lai được phép thiếu mã. |
| **UNKNOWN_CONTEXT** | 100 | Thiếu hoặc sai trường quyết định áp dụng. |
| **Tổng quan sát** | **10.000** | Một dòng được phân vào đúng một trạng thái của quy tắc. |

Đặt \(A = \text{PASS}+\text{FAIL}+\text{EXEMPTED} = 8.700\) là **số dòng được xác định quy tắc có áp dụng**:

\[
\text{Tỷ lệ PASS thực tế trên tập áp dụng}
=\frac{8\,620}{8\,700}\times100\%
\approx99{,}08\%.
\]

\[
\text{Tỷ lệ FAIL trên tập áp dụng}
=\frac{50}{8\,700}\times100\%
\approx0{,}57\%, \qquad
\text{Tỷ lệ EXEMPTED}
=\frac{30}{8\,700}\times100\%
\approx0{,}34\%.
\]

Hai chỉ số về độ bao phủ cũng cần theo dõi:

- **Không áp dụng:** \(1.200/10.000=12\%\) số dòng quan sát. Tăng đột ngột có thể phản ánh thay đổi cơ cấu khách hàng hoặc lỗi phân loại.
- **Chưa rõ ngữ cảnh:** \(100/10.000=1\%\) số dòng quan sát. Đây là **khoảng trống kiểm soát**, không phải dữ liệu đã đạt.

Nếu tổ chức cần một chỉ số **“được chấp nhận về mặt vận hành”**, có thể định nghĩa riêng \((8.620+30)/8.700\approx99,43\%\), **nhưng phải đặt tên khác “tỷ lệ dữ liệu đạt chất lượng”**. Miễn trừ là chấp nhận rủi ro được phê duyệt, không phải bản ghi đã sửa đúng. Không gộp **NOT_APPLICABLE** hoặc **UNKNOWN_CONTEXT** vào tử số PASS.

Ngoài ra, tỷ lệ PASS **trong những dòng đã có kết luận đạt/lỗi và không được miễn trừ** là \(8.620/(8.620+50)\approx99,42\%\). Mẫu số này có thể hữu ích cho phân tích kỹ thuật, nhưng **không thể thay thế âm thầm** tỷ lệ \(8.620/8.700\) khi trình bày mức chất lượng của toàn tập áp dụng. Mỗi chỉ số phải công bố định nghĩa.

### Quy tắc quản lý mẫu số

1. Xác định **grain** trước: một dòng đơn hàng, sự kiện logic hay lần nạp thô?
2. Công bố **số lượng quan sát**, số **N/A**, số **UNKNOWN**, số **EXEMPTED** và số dòng áp dụng.
3. Không loại bỏ dữ liệu thiếu ngữ cảnh trước khi đếm; nếu bộ lọc thời gian khiến dữ liệu mất khỏi phạm vi, hãy đo lỗi thời gian ở tầng tiếp nhận.
4. Không thay đổi cách tính giữa các kỳ nếu không ghi version và giải thích tác động.
5. Đối với **completeness bản ghi**, cần danh sách hoặc số lượng bản ghi **đáng lẽ phải đến** từ nguồn; một quy tắc tính trên bản ghi đã quan sát không thay thế phép đối soát này.

## 6. Thực hành SQL: xác định điều kiện áp dụng và ngoại lệ

Giả sử hệ thống dùng **PostgreSQL**, với bảng đầu vào `dq_orders_sample` đã được chốt thành **một dòng cho mỗi đơn hàng** ở cấp tenant/nguồn. Nếu dữ liệu thực còn trùng khóa, cần kiểm tra uniqueness riêng trước khi tin kết quả ở grain “một đơn”.

~~~text
dq_orders_sample(
    tenant_id TEXT,
    source_system TEXT,
    order_id TEXT,
    customer_type TEXT,
    customer_id TEXT,
    ordered_at TIMESTAMPTZ,
    ingested_at TIMESTAMPTZ
)

dq_rule_exceptions(
    exception_id TEXT,
    rule_id TEXT,
    rule_version TEXT,
    tenant_id TEXT,
    source_system TEXT,
    order_id TEXT,
    status TEXT,
    reason TEXT,
    approved_by TEXT,
    approved_at TIMESTAMPTZ,
    valid_from TIMESTAMPTZ,
    valid_to TIMESTAMPTZ,
    expires_at TIMESTAMPTZ,
    revoked_at TIMESTAMPTZ
)
~~~

**Giả định:** `ingested_at` không NULL ở tầng tiếp nhận và bảng đầu vào có một snapshot nhất quán; dữ liệu thuộc **cửa sổ nạp ngày 01/11/2026 theo UTC+07**, chốt lúc **06:00 ngày 02/11/2026**. Điều kiện ngoại lệ xét theo `ordered_at`, còn hiệu lực khi `as_of < expires_at`, được duyệt **không muộn hơn as-of**, không bị thu hồi tại as-of. Hệ thống thực có thể cần cả nguồn quy tắc, hợp đồng quyền phê duyệt và lịch sử cập nhật miễn trừ để tái lập đầy đủ.

### 6.1. Phân loại từng dòng, giữ riêng UNKNOWN và EXEMPTED

~~~sql
WITH params AS (
    SELECT TIMESTAMPTZ '2026-11-02 06:00:00+07' AS as_of
),
scoped AS (
    SELECT o.*, p.as_of
    FROM dq_orders_sample AS o
    CROSS JOIN params AS p
    WHERE o.ingested_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND o.ingested_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07'
      AND o.ingested_at <= p.as_of
),
evaluated AS (
    SELECT
        b.tenant_id,
        b.source_system,
        b.order_id,
        'CUST-ID-001' AS rule_id,
        'v1.0' AS rule_version,
        CASE
            WHEN NULLIF(BTRIM(b.tenant_id), '') IS NULL
              OR NULLIF(BTRIM(b.source_system), '') IS NULL
              OR NULLIF(BTRIM(b.order_id), '') IS NULL
              OR b.ordered_at IS NULL
              OR b.customer_type IS NULL
              OR b.customer_type NOT IN ('REGISTERED', 'GUEST')
                THEN 'UNKNOWN_CONTEXT'
            WHEN b.customer_type = 'GUEST'
                THEN 'NOT_APPLICABLE'
            WHEN NULLIF(BTRIM(b.customer_id), '') IS NOT NULL
                THEN 'PASS'
            WHEN EXISTS (
                SELECT 1
                FROM dq_rule_exceptions AS e
                WHERE e.rule_id = 'CUST-ID-001'
                  AND e.rule_version = 'v1.0'
                  AND e.tenant_id = b.tenant_id
                  AND e.source_system = b.source_system
                  AND e.order_id = b.order_id
                  AND e.status = 'APPROVED'
                  AND NULLIF(BTRIM(e.reason), '') IS NOT NULL
                  AND NULLIF(BTRIM(e.approved_by), '') IS NOT NULL
                  AND e.approved_at <= b.as_of
                  AND e.valid_from <= b.ordered_at
                  AND b.ordered_at < e.valid_to
                  AND b.as_of < e.expires_at
                  AND (e.revoked_at IS NULL OR e.revoked_at > b.as_of)
            )
                THEN 'EXEMPTED'
            ELSE 'FAIL'
        END AS result
    FROM scoped AS b
)
SELECT
    result,
    COUNT(*) AS rows_in_state
FROM evaluated
GROUP BY result
ORDER BY result;
~~~

**Điểm cần chú ý khi đọc truy vấn:**

- Điều kiện `UNKNOWN_CONTEXT` được kiểm tra **trước** mọi nhánh. Thiếu khóa, sai loại khách hoặc thiếu thời gian để xét hiệu lực miễn trừ không được xem là “không áp dụng”.
- `GUEST` là **NOT_APPLICABLE** với **riêng quy tắc `CUST-ID-001`**; bản ghi đó vẫn phải qua các quy tắc khác về khóa, số tiền, trạng thái và độ trễ.
- `PASS` có ưu tiên trước miễn trừ. Một bản ghi đã đủ mã khách **không bị đánh dấu EXEMPTED** chỉ vì từng có hồ sơ miễn trừ.
- `EXISTS` tránh nhân số dòng nếu có nhiều hồ sơ miễn trừ trùng khớp, nhưng vẫn cần cơ chế kiểm tra **hồ sơ chồng lấn và duyệt sai thẩm quyền**.
- Mốc `as_of` cố định giúp kết quả tái lập với cùng snapshot của dữ liệu nguồn và bảng miễn trừ. Nếu bảng miễn trừ bị ghi đè mất lịch sử, chỉ truy vấn lại tại as-of chưa đủ để khôi phục trạng thái phê duyệt trong quá khứ.
- Kỳ đo này dựa trên `ingested_at`. Dữ liệu **không bao giờ đến bảng** hoặc thiếu chính `ingested_at` phải kiểm bằng log nguồn/ingestion và phép đối soát bổ sung; không thể tự suy ra từ CTE `scoped`.

### 6.2. Tổng hợp chỉ số và phân nhóm

Tiếp tục giữ nguyên **ba CTE `params`, `scoped`, `evaluated`** ở truy vấn trước, sau đó thay `SELECT` cuối bằng:

~~~sql
SELECT
    COALESCE(NULLIF(BTRIM(source_system), ''),
             '__MISSING_SOURCE__') AS source_group,
    COUNT(*) AS observed_rows,
    COUNT(*) FILTER (WHERE result = 'PASS') AS passed_rows,
    COUNT(*) FILTER (WHERE result = 'FAIL') AS failed_rows,
    COUNT(*) FILTER (WHERE result = 'EXEMPTED') AS exempted_rows,
    COUNT(*) FILTER (WHERE result = 'NOT_APPLICABLE') AS not_applicable_rows,
    COUNT(*) FILTER (WHERE result = 'UNKNOWN_CONTEXT') AS unknown_rows,
    COUNT(*) FILTER (
        WHERE result IN ('PASS', 'FAIL', 'EXEMPTED')
    ) AS applicable_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE result = 'PASS')
        / NULLIF(COUNT(*) FILTER (
            WHERE result IN ('PASS', 'FAIL', 'EXEMPTED')
        ), 0), 2
    ) AS strict_pass_pct
FROM evaluated
GROUP BY COALESCE(NULLIF(BTRIM(source_system), ''),
                  '__MISSING_SOURCE__')
ORDER BY observed_rows DESC;
~~~

Số `UNKNOWN_CONTEXT`, `NOT_APPLICABLE` và `EXEMPTED` phải được công bố cạnh tỷ lệ PASS. Một nhóm có `applicable_rows = 0` trả về **NULL** cho `strict_pass_pct` — tức **không có tập áp dụng để đo**, không phải đạt 100%.

Khi so sánh nguồn WEB và POS, cần biết có nhóm nào chứa nhiều khách vãng lai hơn, nhiều đơn migration hơn hoặc nhiều loại khách chưa xác định hơn. Nếu chỉ công bố `strict_pass_pct` mà bỏ qua sự khác biệt trong **tỷ trọng áp dụng** và **miễn trừ**, một nguồn có thể trông tốt hơn chỉ vì đã chuyển phần lớn bản ghi sang `NOT_APPLICABLE` hoặc `EXEMPTED`.

## 7. Java: một hàm phân loại minh bạch

Trong pipeline Java, nên biểu diễn trạng thái bằng một kiểu xác định thay vì một Boolean. Ví dụ Java 17+ sau minh họa cùng quy tắc `CUST-ID-001` và cùng thứ tự kiểm tra; các hồ sơ miễn trừ được truyền từ dịch vụ đã xác thực quyền duyệt:

~~~java
import java.time.Instant;
import java.util.List;

enum RuleResult {
    PASS, FAIL, NOT_APPLICABLE, EXEMPTED, UNKNOWN_CONTEXT
}

record Order(
        String tenantId,
        String sourceSystem,
        String orderId,
        String customerType,
        String customerId,
        Instant orderedAt) {}

record Waiver(
        String ruleId,
        String ruleVersion,
        String tenantId,
        String sourceSystem,
        String orderId,
        boolean approved,
        String reason,
        String approvedBy,
        Instant approvedAt,
        Instant validFrom,
        Instant validTo,
        Instant expiresAt,
        Instant revokedAt) {}

final class CustomerIdRule {
    private static boolean blank(String s) {
        return s == null || s.isBlank();
    }

    static RuleResult evaluate(
            Order order, List<Waiver> waivers, Instant asOf) {

        if (order == null || asOf == null
                || blank(order.tenantId())
                || blank(order.sourceSystem())
                || blank(order.orderId())
                || order.orderedAt() == null
                || (!"REGISTERED".equals(order.customerType())
                    && !"GUEST".equals(order.customerType()))) {
            return RuleResult.UNKNOWN_CONTEXT;
        }
        if ("GUEST".equals(order.customerType())) {
            return RuleResult.NOT_APPLICABLE;
        }
        if (!blank(order.customerId())) {
            return RuleResult.PASS;
        }

        boolean allowed = waivers != null && waivers.stream()
            .anyMatch(w ->
                w.approved()
                && "CUST-ID-001".equals(w.ruleId())
                && "v1.0".equals(w.ruleVersion())
                && order.tenantId().equals(w.tenantId())
                && order.sourceSystem().equals(w.sourceSystem())
                && order.orderId().equals(w.orderId())
                && !blank(w.reason())
                && !blank(w.approvedBy())
                && w.approvedAt() != null
                && !w.approvedAt().isAfter(asOf)
                && w.validFrom() != null
                && w.validTo() != null
                && !order.orderedAt().isBefore(w.validFrom())
                && order.orderedAt().isBefore(w.validTo())
                && w.expiresAt() != null
                && asOf.isBefore(w.expiresAt())
                && (w.revokedAt() == null
                    || asOf.isBefore(w.revokedAt())));

        return allowed ? RuleResult.EXEMPTED : RuleResult.FAIL;
    }
}
~~~

Hàm trên đánh giá **một đơn** và giả định khóa nghiệp vụ đã được kiểm tra duy nhất ở bước riêng. Để dùng sản xuất, cần lưu kết quả cùng `run_id`, `rule_id`, `rule_version`, mã lý do, `as_of`, khóa tham chiếu an toàn, `exception_id` nếu được miễn trừ và nơi lưu bằng chứng. Với nhiều waiver cùng khóa, dịch vụ quản lý ngoại lệ cần báo xung đột thay vì để cơ chế `anyMatch` che hồ sơ bất thường.

### 7.1. Bộ ca kiểm thử tối thiểu cho một quy tắc

| Ca kiểm thử | Dữ liệu/điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| T1 | `REGISTERED` + `customer_id` hiện diện | **PASS** |
| T2 | `REGISTERED` + thiếu ID, không có waiver | **FAIL** |
| T3 | `GUEST` + thiếu ID | **NOT_APPLICABLE** |
| T4 | `customer_type` rỗng/ngoài miền | **UNKNOWN_CONTEXT** |
| T5 | Thiếu thành phần business key | **UNKNOWN_CONTEXT**, kèm quy tắc khóa ghi lỗi riêng |
| T6 | `REGISTERED` + thiếu ID, waiver đúng ID, đã duyệt, còn hiệu lực | **EXEMPTED** |
| T7 | Waiver đúng ID nhưng hết hạn hoặc bị thu hồi | **FAIL** |
| T8 | Waiver cho tenant khác hoặc rule version khác | **FAIL** |
| T9 | `REGISTERED` có ID và waiver cũ còn hiệu lực | **PASS** |
| T10 | Waiver đã ghi lý do nhưng **chưa phê duyệt** | **FAIL** |
| T11 | Có nhiều waiver chồng lấn cho một ID | Cần cảnh báo xung đột quản trị; không tự coi hồ sơ hợp lệ về mặt quy trình. |

SQL và Java phải dùng **cùng định nghĩa** về kiểu khách hàng, chuỗi rỗng, mốc thời gian, phiên bản quy tắc và hiệu lực miễn trừ. Tránh việc SQL trả về `NOT_APPLICABLE` nhưng Java lại coi `GUEST` là `PASS` khiến số liệu sau pipeline khác số liệu profiling.

## 8. Giám sát ngoại lệ và quản lý bản ghi lỗi trong pipeline

Với một hệ thống có nhiều nguồn, quy tắc không nên chỉ chạy một lần tại thời điểm khởi tạo. Giám sát cần phát hiện cả **lỗi chất lượng** lẫn **bất thường trong cách áp dụng quy tắc**.

| Tín hiệu theo dõi | Vì sao hữu ích | Phản ứng đề xuất |
| --- | --- | --- |
| `FAIL` theo rule, nguồn, tenant và giờ | Xác định nơi phát sinh lỗi và mức ảnh hưởng. | Cảnh báo, cách ly hoặc giới hạn sử dụng tùy rủi ro. |
| `UNKNOWN_CONTEXT` tăng đột ngột | Nguồn có thể ngừng gửi trường phân loại/khóa. | Điều tra mapping/schema, ghi lỗi nguồn, không tự chuyển N/A. |
| `NOT_APPLICABLE` tăng mạnh | Cơ cấu nghiệp vụ có thể thay đổi hoặc thuộc tính phân loại bị sai. | Đối chiếu với hệ thống nguồn và sự kiện triển khai. |
| `EXEMPTED` tăng theo nguồn hoặc rule | Miễn trừ đang thay thế việc sửa gốc. | Yêu cầu phê duyệt rà soát, mở kế hoạch giảm miễn trừ. |
| Waiver sắp hết hạn, đã hết hạn, bị thu hồi | Bản ghi có thể đổi từ EXEMPTED sang FAIL. | Gửi nhắc người phụ trách, đo lại, xử lý trước hạn. |
| Số hồ sơ ngoại lệ thiếu lý do, thiếu người duyệt, chồng lấn | Quyết định miễn trừ thiếu khả năng kiểm toán. | Chặn hiệu lực hồ sơ không hợp lệ, điều tra và sửa. |
| Khác biệt SQL/Java ở cùng tập mẫu | Các implementation không đồng nhất. | So test cases, phiên bản logic, timezone và quy tắc NULL. |

Đường đi xử lý có thể như sau:

1. **PASS:** chuyển sang bước kế tiếp; ghi chỉ số đã đánh giá.
2. **NOT_APPLICABLE:** vẫn kiểm tra các quy tắc khác; ghi lý do thuộc trường hợp N/A.
3. **EXEMPTED:** giữ cờ miễn trừ, lý do, ID phê duyệt và ngày hết hạn; tùy mức rủi ro có thể hạn chế việc dùng dữ liệu ở downstream.
4. **FAIL:** tạo bản ghi lỗi với quy tắc và bằng chứng, cách ly hoặc chặn xuất bản khi mức độ nghiêm trọng đòi hỏi.
5. **UNKNOWN_CONTEXT:** chuyển vào nhánh xác minh hoặc cách ly; nếu thiếu dữ liệu ngữ cảnh từ nguồn, xử lý tại nguồn và nạp lại có kiểm soát.

Không nên **xóa im lặng**, thay giá trị lỗi bằng mã mặc định hoặc dùng waiver diện rộng để nâng tỷ lệ PASS. Khi sửa dữ liệu và nạp lại, phải bảo đảm idempotency và tránh trùng khóa. Lưu phiên bản quy tắc để giải thích tại sao cùng một bản ghi được phân loại khác nhau ở hai thời điểm.

## 9. Các lỗi thiết kế dễ gặp

| Thiết kế sai | Hậu quả | Cách sửa |
| --- | --- | --- |
| `WHERE customer_id IS NOT NULL` rồi mới tính tỷ lệ đầy đủ. | Mọi dòng còn lại đều đủ ID; lỗi bị loại khỏi mẫu số. | Giữ toàn phạm vi đầu vào, đánh dấu pass/fail sau khi xác định applicability. |
| `customer_type IS NULL` được coi là GUEST. | Thiếu ngữ cảnh bị biến thành N/A. | Dùng UNKNOWN_CONTEXT và kiểm tra validity loại khách. |
| Gọi giao dịch `REFUND` là “waiver” khỏi quy tắc amount dương. | Trộn chính sách nghiệp vụ hợp lệ với chấp nhận dữ liệu sai. | Viết nhánh điều kiện riêng theo loại giao dịch. |
| Cho phép miễn trừ toàn bộ nguồn vô thời hạn. | Che lỗi tồn tại lâu dài, thiếu khả năng khắc phục. | Thu hẹp phạm vi, yêu cầu phê duyệt, hạn, bằng chứng và theo dõi. |
| Cộng EXEMPTED vào PASS mà không công bố. | Tỷ lệ chất lượng bị nâng giả tạo. | Báo PASS, FAIL, EXEMPTED riêng; nếu cần chỉ số vận hành, đặt tên khác. |
| Waiver được tạo sau sự cố mà không lưu lịch sử hiệu lực. | Không tái hiện được kết luận của kỳ đo cũ. | Lưu approved_at, valid_from/to, as-of, lịch sử thu hồi và version. |
| Dùng `COUNT(*)` sau JOIN với bảng waiver có hồ sơ trùng. | Dòng đơn hàng bị nhân, tỷ lệ sai. | Dùng `EXISTS` khi đánh giá và kiểm tra chồng lấn hồ sơ riêng. |
| Tính tỷ lệ từ bản ghi đã đến rồi kết luận “đủ tất cả”. | Bỏ sót dữ liệu chưa được nạp. | Đối soát với nguồn có thẩm quyền/manifest. |
| Bỏ nhóm N/A/UNKNOWN khỏi dashboard. | Khó phát hiện phân loại thay đổi hoặc nguồn mất dữ liệu. | Hiển thị số lượng và xu hướng từng trạng thái theo nhóm. |

## 10. Bài tập thực hành

Trong một kỳ đo, pipeline nhận **500 dòng đơn hàng** đã được xác minh đúng grain và thuộc cùng phạm vi. Theo quy tắc `CUST-ID-001`:

- **60 dòng** thuộc khách vãng lai `GUEST` được phép không có mã khách.
- **10 dòng** thiếu hoặc sai `customer_type`/khóa cần thiết để xác định applicability.
- **410 dòng** thuộc `REGISTERED` và có `customer_id`.
- **12 dòng** thuộc `REGISTERED` thiếu `customer_id`, không có miễn trừ.
- **8 dòng** thuộc `REGISTERED` thiếu `customer_id` nhưng có hồ sơ miễn trừ đã duyệt, đúng phạm vi, còn hạn.

**Câu hỏi**

1. Tính số dòng **áp dụng quy tắc**, tỷ lệ PASS trên tập áp dụng, tỷ lệ FAIL và tỷ lệ EXEMPTED.
2. Có nên coi 60 dòng GUEST là PASS để làm tăng tỷ lệ chất lượng không? Vì sao?
3. Nếu trong 8 hồ sơ miễn trừ có **1 hồ sơ vừa hết hạn**, và mọi điều kiện khác giữ nguyên tại thời điểm đánh giá mới, kết quả thay đổi thế nào?
4. Giả sử `customer_type` ở 10 dòng không rõ đã được nguồn bổ sung. Để so sánh chỉ số trước/sau công bằng, cần công bố thay đổi nào?
5. Hãy đề xuất ba trường không thể thiếu trong hồ sơ miễn trừ và hai cảnh báo phục vụ giám sát.
6. Một người triển khai đề nghị “loại toàn bộ POS khỏi kiểm tra vì tỷ lệ lỗi cao”. Cần đánh giá và ra quyết định như thế nào?

### Gợi ý đáp án

1. Số dòng áp dụng = \(410+12+8=430\). Tỷ lệ PASS = \(410/430\approx95{,}35\%\); FAIL = \(12/430\approx2{,}79\%\); EXEMPTED = \(8/430\approx1{,}86\%\). N/A = 60/500 = **12%**; UNKNOWN = 10/500 = **2%**.
2. **Không.** GUEST là **NOT_APPLICABLE** theo hợp đồng; không chứng minh trường mã khách đáp ứng yêu cầu dành cho REGISTERED. Báo riêng số lượng và tỷ lệ N/A.
3. Nếu một hồ sơ hết hạn và bản ghi vẫn thiếu ID: **7 EXEMPTED, 13 FAIL, 410 PASS**; tập áp dụng vẫn **430**, tỷ lệ PASS không đổi. Cần ghi thời điểm mới, lịch sử miễn trừ và lý do thay đổi kết quả.
4. Phải báo lại **mẫu số áp dụng, số N/A, số UNKNOWN, kỳ đo, phiên bản rule, thời điểm chốt và trạng thái phê duyệt**. Khi 10 dòng được phân loại lại, kết quả khác có thể do dữ liệu ngữ cảnh được sửa, không chỉ do chất lượng customer_id cải thiện.
5. Tối thiểu có **rule_id + đối tượng chính xác**, **lý do/bằng chứng**, **người phê duyệt và thời hạn hiệu lực**; thêm version, biện pháp bù, người theo dõi. Cảnh báo ví dụ: số EXEMPTED tăng bất thường và waiver sắp hết hạn hoặc đã quá hạn.
6. **Không loại ngay.** Xác định POS phục vụ quyết định nào, mức độ rủi ro, dữ liệu cần kiểm, nguyên nhân lỗi, khả năng áp dụng **nhánh chính sách khác** hay miễn trừ hẹp có căn cứ. Giữ số liệu POS, yêu cầu chủ sở hữu phê duyệt quyết định phù hợp thẩm quyền và kế hoạch khắc phục.

## Ghi nhớ

- Điều kiện **áp dụng** quyết định quy tắc có nghĩa vụ kiểm tra bản ghi nào; điều kiện **đạt** xác định bản ghi có tuân thủ khi quy tắc áp dụng không.
- Phân biệt **NOT_APPLICABLE** (không thuộc đối tượng), **PASS** (đáp ứng), **FAIL** (vi phạm), **EXEMPTED** (miễn trừ được duyệt) và **UNKNOWN_CONTEXT** (chưa đủ ngữ cảnh).
- Nhánh nghiệp vụ hợp lệ không phải miễn trừ. Miễn trừ cần **phạm vi chính xác, bằng chứng, người phê duyệt, thời gian hiệu lực, kế hoạch sửa và khả năng truy vết**.
- Luôn công bố **tử số, mẫu số, số N/A, số UNKNOWN và số EXEMPTED** để tránh kết luận chất lượng tăng giả tạo.
- SQL và Java phải nhất quán về thứ tự xét điều kiện, NULL, phạm vi khóa, thời điểm chốt và hiệu lực ngoại lệ; các chiều chính xác, nhất quán, duy nhất và kịp thời còn cần quy tắc và nguồn đối chiếu tương ứng.
- Kiểm soát chất lượng dữ liệu chỉ có ý nghĩa khi phục vụ **mục đích sử dụng**, dẫn đến cảnh báo, xử lý bản ghi lỗi, cải thiện nguồn dữ liệu và giám sát pipeline có trách nhiệm.
