# Xác định dữ liệu trọng yếu và mức độ ảnh hưởng khi sai

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích tại sao **tầm quan trọng của dữ liệu phụ thuộc vào cách sử dụng**, không chỉ phụ thuộc vào kiểu trường hay tỷ lệ lỗi.
2. Xác định **dữ liệu trọng yếu** (*critical data elements* — CDE) từ quyết định nghiệp vụ, đầu ra dữ liệu và luồng phụ thuộc.
3. Phân tích ảnh hưởng của lỗi theo **sáu chiều chất lượng**: đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời.
4. Đánh giá, lượng hóa và **ưu tiên rủi ro dữ liệu** theo mức thiệt hại, quy mô phơi nhiễm, khả năng phát hiện và biện pháp kiểm soát hiện có.
5. Biến kết quả đánh giá thành **quy tắc đo được, ngưỡng cảnh báo, cách xử lý và trách nhiệm**; minh họa bằng SQL và Java.
6. Phân biệt **mức độ trọng yếu** của trường dữ liệu với **chất lượng hiện tại** của nó và đánh giá rủi ro còn lại sau khi triển khai kiểm soát.

## 1. Vì sao phải xác định dữ liệu trọng yếu trước khi kiểm tra chất lượng?

Trong module **DATA_QUALITY**, mục tiêu không dừng ở việc xác nhận cột có đúng định dạng hay không. Người học cần đánh giá dữ liệu có **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** cho nhu cầu sử dụng thực tế; từ đó làm data profiling, xây quy tắc và chỉ số, phát hiện bất thường, xử lý bản ghi lỗi và giám sát pipeline bằng SQL/Java.

Một tỷ lệ đạt kiểm tra **99,9%** nghe có vẻ tốt nhưng có thể vẫn không chấp nhận được:

- Trong 1 triệu giao dịch, 0,1% lỗi tương đương **1.000 giao dịch**.
- Nếu lỗi chỉ nằm ở mô tả giao dịch phụ, tác động có thể thấp.
- Nếu lỗi làm sai **số tiền phải thanh toán** hoặc **tài khoản nhận tiền**, tác động có thể rất lớn.
- Nếu một bản ghi không có mặt ở hệ thống đích, kiểm tra định dạng trên các bản ghi đã đến sẽ **không phát hiện** được nó.

Vì thế, câu hỏi đầu tiên nên là:

> Nếu giá trị này thiếu, sai, trùng hoặc đến muộn, **ai sẽ đưa ra quyết định sai, hệ thống nào hoạt động sai, và hậu quả nghiêm trọng đến đâu**?

Chất lượng dữ liệu là khái niệm **phù hợp cho mục đích sử dụng** (*fitness for use*). Cùng một trường dữ liệu có thể trọng yếu với quy trình này và ít quan trọng với quy trình khác.

### Ví dụ về cùng một dữ liệu, hai nhu cầu khác nhau

Giả sử công ty có hai sản phẩm dữ liệu:

- **Báo cáo đối soát thanh toán cuối ngày:** dùng để xác định tiền cần đối soát và số dư phải ghi nhận; đòi hỏi số tiền và mã thanh toán đúng, đủ, duy nhất, khớp sổ cái.
- **Bảng điều khiển hoạt động theo phút:** giúp phát hiện hệ thống đang chậm hoặc lưu lượng giao dịch tăng bất thường; ưu tiên dữ liệu kịp thời, có thể chấp nhận một phần trạng thái tạm thời nếu được gắn nhãn rõ ràng.

Trường **paid_at** trong báo cáo cuối ngày cần đúng kỳ hạch toán. Với bảng điều khiển theo phút, sự chậm trễ cập nhật **paid_at** có thể làm cảnh báo phản ứng muộn. Một quy tắc duy nhất cho cả hai mục đích sẽ bỏ sót rủi ro hoặc gây chặn dữ liệu quá mức.

## 2. Dữ liệu trọng yếu (CDE) là gì?

**Dữ liệu trọng yếu** là các phần tử dữ liệu mà việc thiếu, sai hoặc chậm của chúng có thể ảnh hưởng đáng kể đến một **quyết định, quy trình, nghĩa vụ, báo cáo hoặc trải nghiệm khách hàng** đã được xác định.

CDE có thể là:

- **Trường**: `settled_amount_vnd`, `account_id`, `currency`.
- **Khóa định danh**: `payment_id` hoặc bộ khóa làm rõ một giao dịch.
- **Quan hệ**: ánh xạ từ thanh toán đến đơn hàng hay người thụ hưởng.
- **Tập dữ liệu/khoảng thời gian**: đủ giao dịch của ngày kết sổ, watermark sự kiện.
- **Giá trị dẫn xuất**: tổng tiền phải chi theo đối tác, số đơn hoàn thành trong kỳ.

Không nên mặc định mọi trường bắt buộc về mặt schema đều là CDE. Ngược lại, một trường **không bắt buộc trong schema** vẫn có thể trọng yếu cho một trường hợp sử dụng cụ thể.

### 2.1. Ba lớp cần phân biệt

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| **Trọng yếu (criticality)** | Trường này quan trọng đến đâu với quyết định/quy trình? | `settled_amount_vnd` quyết định số tiền ghi sổ. |
| **Chất lượng quan sát được (observed quality)** | Dữ liệu hiện đang sai đến mức nào, theo quy tắc nào? | 25 trong 50.000 giao dịch không khớp sổ cái. |
| **Rủi ro còn lại (residual risk)** | Sau khi có kiểm soát, tác động chưa được ngăn hoặc phát hiện còn bao nhiêu? | Đối soát trước khi xuất lệnh chuyển tiền giảm nguy cơ chi sai, nhưng một số trường hợp cần xử lý thủ công. |

**CDE không biến mất khỏi danh sách trọng yếu chỉ vì hiện tại có chất lượng tốt.** Đây là lỗi thiết kế phổ biến: chỉ kiểm tra nơi từng xảy ra lỗi và quên dữ liệu có hậu quả cao nếu bất ngờ sai.

### 2.2. Tiêu chí chọn CDE

Hãy đánh giá dữ liệu dựa trên các câu hỏi sau:

1. **Quyết định bị tác động:** Dữ liệu có đi vào tính tiền, phê duyệt, cảnh báo hay báo cáo bắt buộc không?
2. **Hậu quả:** Có thể gây thất thoát tài chính, sai quyết định, gián đoạn vận hành, ảnh hưởng khách hàng hoặc rủi ro tuân thủ không?
3. **Mức lan truyền:** Trường có được sao chép vào nhiều bảng, dịch vụ hoặc dashboard không? Một lỗi ở nguồn có thể tạo nhiều kết quả sai.
4. **Khả năng thay thế:** Có nguồn độc lập để khôi phục đúng giá trị không? Có cần xử lý thủ công không?
5. **Độ nhạy thời gian:** Sai trong bao lâu thì trở thành không chấp nhận được?
6. **Đơn vị nghiệp vụ:** Mỗi bản ghi đại diện cho thực thể/sự kiện nào? Có thể có nhiều giao dịch hợp lệ cho một đơn không?

Nên ghi lại **bằng chứng** cho việc chọn CDE, ví dụ công thức báo cáo, quy trình nghiệp vụ, người phê duyệt, sơ đồ lineage hoặc hậu quả từ sự cố đã xảy ra. Không chọn chỉ dựa trên tên trường nghe có vẻ quan trọng.

## 3. Đi ngược từ quyết định đến dữ liệu nguồn

Cách làm đáng tin cậy là đi từ **mục đích sử dụng** đến từng dữ liệu mà mục đích đó phụ thuộc.

~~~mermaid
flowchart LR
    A["Quyết định / nghĩa vụ"] --> B["Báo cáo hoặc hành động"]
    B --> C["Chỉ số / công thức"]
    C --> D["Bảng phục vụ"]
    D --> E["Phép biến đổi / join"]
    E --> F["Sự kiện và hệ thống nguồn"]
    F --> G["CDE, chủ sở hữu, quy tắc DQ"]
    G -. "Kết quả kiểm soát & cảnh báo" .-> B
~~~

Ví dụ: để xác nhận **số tiền thanh toán thành công trong ngày**, hãy truy vết:

1. Báo cáo nào sử dụng tổng tiền và ai quyết định từ báo cáo ấy?
2. Công thức tổng là gì? Có trừ hoàn tiền, phí hoặc thanh toán một phần không?
3. Một hàng trong bảng là **đơn hàng**, **giao dịch thanh toán** hay **sự kiện trạng thái**?
4. Khóa nào phân biệt từng thanh toán? Nguồn nào cung cấp số tiền chuẩn?
5. Dữ liệu có thể đến chậm, cập nhật lại hoặc được gửi nhiều lần không?
6. Nếu lỗi xảy ra, có kiểm tra nào dừng trước khi số liệu được công bố hay tiền được chi trả không?

Trong tài liệu quản lý CDE nên giữ **đường đi dữ liệu** (*lineage*) tối thiểu:

| Thành phần | Ví dụ |
|---|---|
| Người sử dụng dữ liệu | Nhóm kế toán đối soát cuối ngày |
| Đầu ra quan trọng | Tổng tiền thanh toán đã xác nhận theo đối tác và ngày |
| Chỉ số/công thức | Tổng `settled_amount_vnd` của giao dịch đã ghi sổ |
| Grain | Một **payment_id** đại diện một giao dịch đã xác nhận |
| Nguồn chuẩn | Sổ cái thanh toán đã ghi nhận (*posted ledger*) |
| CDE | `payment_id`, `merchant_id`, `settled_amount_vnd`, `currency`, `settled_at` |
| Thời hạn | Dữ liệu đủ và đã đối soát trước giờ chốt báo cáo đã quy định |
| Owner | Nhóm chịu trách nhiệm dữ liệu thanh toán; người nhận cảnh báo được chỉ định |

**Lưu ý về grain:** một `order_id` có thể có nhiều `payment_id` hợp lệ. Nếu dùng `order_id` làm khóa duy nhất cho bảng thanh toán, thao tác khử trùng có thể xóa giao dịch thật.

## 4. Lỗi theo từng chiều gây tác động gì?

Khi đã có CDE và mục đích sử dụng, xây **kịch bản lỗi** thay vì gắn nhãn trường “quan trọng” chung chung.

| Chiều chất lượng | Ví dụ lỗi của dữ liệu thanh toán | Tác động có thể xảy ra | Phương pháp xác minh |
|---|---|---|---|
| **Đầy đủ** | Sổ cái có giao dịch nhưng bảng phục vụ báo cáo không nhận được. | Tổng thanh toán có thể bị ghi thấp; thiếu nghĩa vụ đối soát. | So khớp danh sách `payment_id` giữa nguồn và đích theo cùng kỳ. |
| **Hợp lệ** | `currency` ngoài miền cho phép, số tiền âm ở loại nghiệp vụ chỉ cho phép dương. | Không thể phân loại hoặc tính đúng; giao dịch vào sai nhánh xử lý. | Kiểm tra domain, kiểu dữ liệu và quy tắc theo loại giao dịch. |
| **Chính xác** | `settled_amount_vnd` bằng 10 triệu, sổ cái xác nhận 100 triệu. | Báo cáo sai 90 triệu cho giao dịch đó; có thể gây hành động tài chính sai. | Đối soát với nguồn có thẩm quyền, cùng đơn vị và cùng định nghĩa tiền. |
| **Nhất quán** | Trạng thái `SETTLED` nhưng không có `settled_at`; tổng các khoản không khớp số tổng hợp. | Kỳ ghi nhận và phép tổng hợp thiếu tin cậy. | Ràng buộc liên trường, liên bảng, liên hệ thống; có cửa sổ hội tụ. |
| **Duy nhất** | Một `payment_id` được tính hai lần trong bảng chi trả. | Tổng tiền có thể bị ghi cao; khả năng chi trùng. | Kiểm tra khóa nghiệp vụ theo grain, cơ chế idempotency. |
| **Kịp thời** | Sự kiện đến sau thời điểm chốt đối soát. | Báo cáo sử dụng dữ liệu chưa đủ, có thể phải điều chỉnh hoặc đối soát lại. | Theo dõi event time, ingest time, watermark, SLA công bố. |

Tác động chỉ là **khả năng xảy ra** cho tới khi có bằng chứng về cách dữ liệu được dùng và tình trạng kiểm soát. Ví dụ, một hàng thanh toán bị trùng trong dữ liệu thô không nhất thiết gây **chi trả trùng** nếu tầng thực thi đã có khóa idempotency hoạt động đúng.

### Bốn nhóm hậu quả nên khảo sát

- **Tài chính:** ghi nhận sai, thanh toán sai, chênh lệch đối soát, chi phí sửa hoặc hoàn tác.
- **Vận hành:** pipeline tạm dừng, tăng thời gian xử lý, xử lý lại, sai ưu tiên nguồn lực.
- **Khách hàng:** thông báo sai, giao dịch chậm, giao sai, khó khiếu nại hoặc giảm niềm tin.
- **Quyết định và nghĩa vụ:** báo cáo sai kỳ, lựa chọn sai, không chứng minh được dữ liệu hoặc quy trình đã tuân thủ yêu cầu áp dụng.

Cần phân biệt **tác động trực tiếp** (ví dụ số tiền sai trong báo cáo) với **tác động thứ cấp** (nhân viên ra quyết định từ báo cáo ấy). Tránh cộng trùng cùng một thiệt hại khi quy đổi ra tiền.

## 5. Đánh giá mức độ ảnh hưởng và ưu tiên rủi ro

Có thể bắt đầu bằng thang định tính rồi mới lượng hóa. Thang sau là **mẫu minh họa để thực hành**, không phải chuẩn bắt buộc cho mọi tổ chức.

### 5.1. Định nghĩa mức ảnh hưởng (S)

| Điểm S | Mức độ | Ý nghĩa và ví dụ |
|---:|---|---|
| 1 | Không đáng kể | Lỗi trình bày, không ảnh hưởng quyết định hoặc quy trình. |
| 2 | Thấp | Cần sửa thủ công hạn chế, ít người dùng bị ảnh hưởng, không tác động quyết định trọng yếu. |
| 3 | Trung bình | Một báo cáo/nhóm vận hành bị ảnh hưởng, có thể phục hồi trong chu kỳ xử lý thông thường. |
| 4 | Cao | Phải điều chỉnh báo cáo quan trọng, giao dịch hoặc quy trình bị trì hoãn đáng kể; có nguy cơ ảnh hưởng nhiều người dùng. |
| 5 | Rất cao | Có khả năng gây thất thoát lớn, chi trả sai, dừng hoạt động trọng yếu hoặc vi phạm nghĩa vụ nghiêm trọng. |

Mô tả này nên được hiệu chỉnh bằng **mức tổn thất, số khách hàng, thời gian gián đoạn và ngưỡng nghiệp vụ thực tế** của tổ chức. Không thể xác nhận mức 5 chỉ từ tên trường.

### 5.2. Phân biệt ảnh hưởng, phơi nhiễm và khả năng phát hiện

Để ưu tiên kiểm soát, có thể bổ sung:

- **E — Mức phơi nhiễm (1–5):** tần suất hoặc quy mô mà lỗi có thể tác động, dựa trên khối lượng, số đối tượng, số hệ thống phụ thuộc và dữ liệu lịch sử.
- **D — Độ khó phát hiện trước khi gây hậu quả (1–5):** 1 khi có kiểm tra độc lập và ngăn chặn sớm đáng tin; 5 khi thường chỉ được biết sau khi quyết định hoặc giao dịch đã thực hiện.

Một điểm tham khảo:

\[
R = S \times E \times D,\qquad 1 \le R \le 125
\]

**R chỉ là chỉ số xếp thứ tự để thảo luận.** Các thang điểm có tính chủ quan; tích của ba mức thứ bậc không phải xác suất, tiền thiệt hại hay dự báo chính xác. Những trường hợp có S = 5 có thể cần xử lý bắt buộc dù R không cao; một nghĩa vụ đặc biệt cũng có thể có quyền ưu tiên độc lập.

Trong ví dụ đào tạo này, tạm phân nhóm:

- **P0:** R ≥ 60, ưu tiên ngăn tác động trước khi công bố/thực thi.
- **P1:** 30 ≤ R < 60, giám sát chặt, xử lý trong chu kỳ xác định.
- **P2:** R < 30, theo dõi và xử lý theo mức ảnh hưởng.

Các ngưỡng chỉ phục vụ bài tập. Owner và người tiêu thụ dữ liệu phải phê duyệt ngưỡng thật dựa trên ngân sách rủi ro và cách vận hành.

### 5.3. Ma trận đánh giá minh họa

Giả định doanh nghiệp đối soát giao dịch đã ghi sổ theo ngày:

| CDE + kịch bản lỗi | S | E | D | R | Ưu tiên | Vì sao |
|---|---:|---:|---:|---:|---|---|
| `settled_amount_vnd` sai so với sổ cái | 5 | 5 | 4 | **100** | P0 | Có thể làm sai giá trị quyết toán; khó biết nếu thiếu đối soát. |
| `payment_id` trùng ở bảng dùng để lập tổng | 5 | 5 | 3 | **75** | P0 | Có nguy cơ tính cùng giao dịch nhiều lần. |
| `merchant_id` ánh xạ sai người thụ hưởng | 5 | 4 | 4 | **80** | P0 | Có thể phân bổ thanh toán sai đối tượng. |
| `settled_at` đến muộn trước giờ chốt | 4 | 4 | 3 | **48** | P1 | Có thể thiếu giao dịch trong kỳ và phải cập nhật lại. |
| Thiếu trường mô tả tùy chọn trên báo cáo nội bộ | 1 | 3 | 2 | **6** | P2 | Ảnh hưởng trình bày, không tác động công thức đối soát. |

Đây là **giả định ví dụ**. Trong thực tế, D giảm nếu đã có bộ đối soát độc lập trước khi chi trả; E có thể thấp hơn khi chỉ một loại giao dịch nhỏ chịu ảnh hưởng. Từng điểm phải có bằng chứng hoặc ghi rõ đang là ước lượng.

### 5.4. Khi có số liệu thực, lượng hóa tác động như thế nào?

Có ba cách bổ sung cho nhau:

1. **Đếm đơn vị bị ảnh hưởng:** số giao dịch, đối tác, khách hàng, báo cáo hoặc giờ gián đoạn.
2. **Đo độ lệch nghiệp vụ:** số tiền chênh so với nguồn chuẩn, phần trăm doanh thu sai, tổng thời gian chậm so với SLA.
3. **Ước lượng hậu quả:** chi phí xử lý lại, chi phí hỗ trợ, khả năng đảo quyết định hoặc thiệt hại được xác minh.

Ví dụ, trong một giao dịch, báo cáo ghi **10.000.000 VND** còn sổ cái ghi **100.000.000 VND**: độ lệch tuyệt đối là **90.000.000 VND**. Đây là **độ lệch dữ liệu**, chưa phải khẳng định đã mất 90 triệu: điều đó phụ thuộc liệu báo cáo đã được dùng để chuyển tiền hoặc ghi sổ hay chưa.

Không thể cộng tổng giá trị các giao dịch đáng ngờ và gọi đó là **thiệt hại thực tế**. Nếu 20 giao dịch bị đánh dấu là chưa đối soát, cần tách **giá trị có nguy cơ ảnh hưởng**, **độ lệch đã xác minh** và **tổn thất đã xảy ra**.

## 6. Lựa chọn ngưỡng chất lượng theo rủi ro

Tỷ lệ đạt kiểm tra chung hữu ích để theo dõi xu hướng nhưng có thể che giấu lỗi nghiêm trọng. Ví dụ có 50.000 giao dịch và 25 giao dịch sai tài khoản nhận tiền thì tỷ lệ đúng là 99,95%; con số đó **không đủ** để quyết định xuất lệnh chi.

Nên thiết kế hai lớp ngưỡng:

1. **Ngưỡng trên từng CDE/quy tắc trọng yếu:** ví dụ không cho phép `payment_id` trùng trong bảng kết sổ, không công bố giao dịch có chênh lệch số tiền chưa giải thích.
2. **Ngưỡng tổng theo tập dữ liệu và thời gian:** phần trăm bản ghi đạt chuẩn, tỷ lệ giao dịch đến đúng hạn, số lỗi mới theo giờ, tổng chênh lệch xác minh, độ trễ p95.

| Kịch bản | Chỉ số đúng mục tiêu | Ví dụ chính sách phản ứng |
|---|---|---|
| Giao dịch trùng ở bảng kết sổ | Số khóa trùng và số hàng dư theo `payment_id` | Cách ly phần dư/nhóm chưa phân xử; không tính tổng trước khi xác định bản ghi hợp lệ. |
| Giá trị thanh toán lệch sổ cái | Số giao dịch lệch và tổng độ lệch tiền cùng đơn vị | Chặn công bố số quyết toán cuối cùng của phạm vi bị ảnh hưởng; điều tra nguyên nhân. |
| Thiếu giao dịch từ nguồn | Tỷ lệ bao phủ `payment_id` nguồn–đích và số lượng thiếu | Giữ trạng thái chưa đầy đủ, đối soát và nạp bù theo khóa idempotent. |
| Trạng thái không đi kèm `settled_at` | Số vi phạm liên trường sau cửa sổ đồng bộ | Cảnh báo nếu chưa hội tụ; chuyển lỗi nếu vượt ngưỡng thời gian quy định. |
| Dữ liệu báo cáo đến muộn | Độ trễ ingest, watermark, tỷ lệ vượt SLA | Cảnh báo pipeline, lùi công bố hoặc đánh dấu số liệu tạm thời theo chính sách. |

**Không phải mọi lỗi đều phải dừng toàn bộ pipeline.** Quyết định chặn, cách ly, cảnh báo hay chấp nhận tạm thời phải xét đến việc **chặn dữ liệu** có thể làm giảm tính đầy đủ/kịp thời, còn **cho qua** có thể làm tăng thiệt hại. Nên có chủ sở hữu rủi ro phê duyệt ngoại lệ và thời hạn ngoại lệ.

## 7. Thực hành data profiling và lượng hóa ảnh hưởng với SQL

Ví dụ dùng **PostgreSQL** với hai bảng:

- `payments_current(payment_id, order_id, merchant_id, amount_vnd, currency, status, event_at, ingested_at, business_date)`: dữ liệu đích dùng cho báo cáo, có thể còn lỗi trùng.
- `settlement_ledger(payment_id, merchant_id, settled_amount_vnd, currency, business_date, ledger_status)`: sổ cái tham chiếu độc lập, giả định **mỗi payment_id xuất hiện nhiều nhất một lần trong mỗi ngày nghiệp vụ** và đã được xác minh làm nguồn chuẩn.

Giả định `business_date` là ngày nghiệp vụ thống nhất giữa hai bảng, `payment_id` là định danh thanh toán bất biến, trạng thái `SETTLED` ở đích và `POSTED` ở sổ cái là các trạng thái được phép so sánh. Số tiền đều có ý nghĩa **giá trị thanh toán đã xác nhận**, chưa gồm các khoản được xử lý riêng như phí hay hoàn tiền.

### 7.1. Kiểm tra tỷ lệ và số lượng lỗi trong phạm vi ngày

~~~sql
WITH scoped AS (
    SELECT *
    FROM payments_current
    WHERE business_date = DATE '2026-12-09'
),
per_key AS (
    SELECT payment_id, COUNT(*) AS copies
    FROM scoped
    WHERE payment_id IS NOT NULL AND BTRIM(payment_id) <> ''
    GROUP BY payment_id
),
key_summary AS (
    SELECT
        COUNT(*) FILTER (WHERE copies > 1) AS duplicate_keys,
        COALESCE(SUM(copies - 1), 0) AS extra_rows
    FROM per_key
)
SELECT
    COUNT(*) AS rows_total,
    COUNT(*) FILTER (
        WHERE payment_id IS NULL OR BTRIM(payment_id) = ''
    ) AS payment_id_missing,
    COUNT(*) FILTER (WHERE amount_vnd IS NULL) AS amount_missing,
    COUNT(*) FILTER (
        WHERE amount_vnd IS NOT NULL AND amount_vnd < 0
    ) AS negative_amount_rows,
    COUNT(*) FILTER (
        WHERE status NOT IN ('PENDING', 'SETTLED', 'FAILED')
           OR status IS NULL
    ) AS invalid_status_rows,
    COUNT(*) FILTER (
        WHERE event_at IS NULL OR ingested_at IS NULL
    ) AS missing_time_rows,
    COUNT(*) FILTER (
        WHERE event_at IS NOT NULL AND ingested_at IS NOT NULL
          AND (
              ingested_at < event_at
              OR ingested_at > event_at + INTERVAL '15 minutes'
          )
    ) AS outside_ingest_sla_rows,
    (SELECT duplicate_keys FROM key_summary) AS duplicate_keys,
    (SELECT extra_rows FROM key_summary) AS extra_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE amount_vnd IS NOT NULL)
        / NULLIF(COUNT(*), 0), 2
    ) AS amount_complete_pct
FROM scoped;
~~~

Điều cần chú ý:

- **Số hàng lỗi** và **tỷ lệ lỗi** đều cần thiết. Một quy tắc trọng yếu có thể không chấp nhận chỉ một lỗi.
- Chuỗi `payment_id = ''` được tính thiếu và đã bị loại khỏi tập khóa hợp lệ trong `per_key`; không được tính chuỗi rỗng như một khóa nghiệp vụ hợp lệ.
- `business_date` giúp xác định phạm vi trước khi kiểm tra `event_at`, tránh mất các hàng thiếu thời điểm sự kiện chỉ vì lọc trên một cột NULL.
- Để biết **thiếu hẳn giao dịch ở đích**, vẫn phải đối chiếu danh sách ID từ nguồn: bảng đích không thể tự cho biết những hàng chưa bao giờ đến.

### 7.2. Đối soát với nguồn chuẩn và phân loại tác động

Truy vấn sau chỉ so sánh **giá trị** của bản ghi đích khi một `payment_id` xuất hiện đúng một lần. Nhóm ID trùng được tách riêng để không làm tổng sai hai lần.

~~~sql
WITH destination AS (
    SELECT *
    FROM payments_current
    WHERE business_date = DATE '2026-12-09'
      AND payment_id IS NOT NULL
      AND BTRIM(payment_id) <> ''
),
key_counts AS (
    SELECT payment_id, COUNT(*) AS copies
    FROM destination
    GROUP BY payment_id
),
ledger AS (
    SELECT payment_id, merchant_id,
           settled_amount_vnd, currency
    FROM settlement_ledger
    WHERE business_date = DATE '2026-12-09'
      AND ledger_status = 'POSTED'
)
SELECT
    COUNT(*) AS posted_ledger_payments,
    COUNT(*) FILTER (
        WHERE k.payment_id IS NULL
    ) AS missing_in_destination,
    COUNT(*) FILTER (
        WHERE k.copies > 1
    ) AS ambiguous_duplicate_payments,
    COUNT(*) FILTER (
        WHERE k.copies = 1
          AND (
            d.amount_vnd IS DISTINCT FROM l.settled_amount_vnd
            OR d.currency IS DISTINCT FROM l.currency
            OR d.merchant_id IS DISTINCT FROM l.merchant_id
            OR d.status IS DISTINCT FROM 'SETTLED'
          )
    ) AS mismatched_payments,
    COALESCE(
        SUM(ABS(d.amount_vnd - l.settled_amount_vnd))
            FILTER (
                WHERE k.copies = 1
                  AND d.amount_vnd IS NOT NULL
                  AND l.settled_amount_vnd IS NOT NULL
                  AND d.currency = 'VND'
                  AND l.currency = 'VND'
            ), 0
    ) AS absolute_amount_difference_vnd
FROM ledger AS l
LEFT JOIN key_counts AS k
       ON k.payment_id = l.payment_id
LEFT JOIN destination AS d
       ON d.payment_id = l.payment_id
      AND k.copies = 1;
~~~

Cần kiểm tra **duy nhất của `payment_id` ở sổ cái tham chiếu** trước khi chạy, vì nguồn chuẩn có ID trùng sẽ làm sai mẫu số. Kết quả `absolute_amount_difference_vnd` là **tổng độ lệch tuyệt đối của những cặp đã ghép một-một và cùng VND**, không bao gồm nhóm trùng, thiếu bản ghi hoặc thiếu tiền. Giá trị **0** vì thế không chứng minh toàn bộ tập dữ liệu chính xác. Nên công bố cùng `missing_in_destination`, `ambiguous_duplicate_payments` và số giao dịch chưa đối soát.

Ngoài ra, truy vấn lấy **sổ cái làm gốc** nên chưa kiểm tra được hàng xuất hiện ở đích nhưng không có trong sổ cái. Để phát hiện nhóm đó, thực hiện đối soát ngược hoặc phép `FULL OUTER JOIN` có kiểm soát grain và trạng thái. Nếu các bảng có khác biệt kỳ nghiệp vụ, xác minh ánh xạ ngày trước khi kết luận sai lệch.

### 7.3. Chuyển kết quả thành bảng kiểm soát

Đầu ra đánh giá chất lượng có thể lưu dưới dạng bảng chỉ số với các trường như:

~~~text
dataset, business_date, rule_id, dimension, cde_name,
rows_evaluated, error_count, error_rate,
affected_business_keys, amount_at_risk_vnd,
watermark, measured_at, owner, action, status
~~~

Ví dụ, một bản ghi quy tắc có thể có:

~~~text
dataset: payments_current
rule_id: DQ-PAY-RECON-01
dimension: ACCURACY
cde_name: amount_vnd
business_date: 2026-12-09
owner: Payment Data Owner
action: HOLD_FINAL_REPORT_AND_RECONCILE
~~~

`amount_at_risk_vnd` phải có **định nghĩa và nguồn tính riêng**, tránh nhầm với tổng tiền mất thực tế. Các cảnh báo nên dựa vào **trạng thái thay đổi, số lỗi mới, mức ảnh hưởng và thời gian kéo dài**, không chỉ một tỷ lệ đạt kiểm tra.

## 8. Mã hóa ưu tiên kiểm soát bằng Java

Java có thể dùng để thực thi **chính sách ưu tiên đã được phê duyệt** từ hồ sơ CDE. Ví dụ Java 17 sau minh họa cách chấm điểm R trên các số 1–5 và thêm quy tắc bảo vệ kịch bản có tác động rất cao:

~~~java
import java.util.List;

public final class DataQualityPriority {
    public record CriticalRule(
            String ruleId,
            String dataElement,
            String dimension,
            int severity,
            int exposure,
            int detectionDifficulty,
            String owner
    ) {
        public CriticalRule {
            if (ruleId == null || ruleId.isBlank()
                    || dataElement == null || dataElement.isBlank()
                    || dimension == null || dimension.isBlank()
                    || owner == null || owner.isBlank()) {
                throw new IllegalArgumentException("Missing rule metadata");
            }
            if (!inRange(severity) || !inRange(exposure)
                    || !inRange(detectionDifficulty)) {
                throw new IllegalArgumentException("Scores must be 1..5");
            }
        }

        private static boolean inRange(int value) {
            return value >= 1 && value <= 5;
        }

        public int riskScore() {
            return severity * exposure * detectionDifficulty;
        }

        public String priority() {
            if (severity == 5 || riskScore() >= 60) return "P0";
            if (riskScore() >= 30) return "P1";
            return "P2";
        }
    }

    public static void main(String[] args) {
        List<CriticalRule> rules = List.of(
            new CriticalRule("DQ-PAY-RECON-01", "amount_vnd",
                "ACCURACY", 5, 5, 4, "Payment Data Owner"),
            new CriticalRule("DQ-PAY-LATE-01", "ingested_at",
                "TIMELINESS", 4, 4, 3, "Data Platform Owner"),
            new CriticalRule("DQ-PAY-LABEL-01", "display_note",
                "COMPLETENESS", 1, 3, 2, "Reporting Owner")
        );

        for (CriticalRule rule : rules) {
            System.out.printf("%s | %s | R=%d | %s | owner=%s%n",
                    rule.ruleId(), rule.dataElement(),
                    rule.riskScore(), rule.priority(), rule.owner());
        }
    }
}
~~~

Kết quả minh họa:

~~~text
DQ-PAY-RECON-01 | amount_vnd | R=100 | P0 | owner=Payment Data Owner
DQ-PAY-LATE-01 | ingested_at | R=48 | P1 | owner=Data Platform Owner
DQ-PAY-LABEL-01 | display_note | R=6 | P2 | owner=Reporting Owner
~~~

Chương trình này **không tự chứng minh** dữ liệu nào thực sự quan trọng. Điểm S/E/D phải được phân tích và phê duyệt từ ngữ cảnh nghiệp vụ; mức P0/P1/P2 và ngoại lệ S = 5 là **chính sách minh họa**. Khi đưa vào vận hành, cần lưu **phiên bản bộ quy tắc, ngày hiệu lực, người duyệt, bằng chứng, lịch sử sửa đổi**, đồng thời xây các phép đo thực tế bằng SQL/Java và dashboard.

## 9. Từ phân tích tác động đến quy trình xử lý lỗi

Một hồ sơ CDE hữu dụng không chỉ liệt kê cột. Nó cần đóng được vòng đời từ **phát hiện → đánh giá ảnh hưởng → hành động → xác minh sau sửa**.

### 9.1. Mẫu hồ sơ cho một CDE

| Trường trong hồ sơ | Cách điền ví dụ |
|---|---|
| CDE | `settled_amount_vnd` |
| Mục đích và người dùng | Tổng tiền thanh toán cuối ngày cho kế toán |
| Grain | Một `payment_id` đã được ghi sổ |
| Dòng dữ liệu | Nguồn thanh toán → đối soát → bảng báo cáo |
| Nguồn kiểm chứng | Sổ cái đã ghi nhận |
| Chiều/chính sách | ACCURACY: so khớp tiền cùng loại tiền; COMPLETENESS: đủ giao dịch nguồn |
| Hậu quả nếu sai | Số liệu quyết toán sai, phải điều chỉnh hoặc có nguy cơ chi trả sai |
| Mức ưu tiên | P0, đã phê duyệt từ đánh giá S/E/D |
| Tần suất và ngưỡng | Kiểm tra theo batch và trước công bố cuối ngày; không công bố phần chưa đối soát |
| Chủ sở hữu | Payment Data Owner |
| Hành động | Cách ly phạm vi chưa phân xử; mở sự cố/đối soát; sửa hoặc nạp lại có truy vết |
| Bằng chứng | Kết quả SQL, ID giao dịch bị ảnh hưởng, ledger reference, thời điểm/phiên bản quy tắc |

### 9.2. Xử lý đúng theo từng kiểu lỗi

1. **Thiếu ở đích:** kiểm tra source event ID, queue, batch checkpoint; nạp bù theo khóa và đối soát lại.
2. **Không hợp lệ:** phân loại lỗi schema, mapping hay nghiệp vụ; cách ly nếu ảnh hưởng nghiêm trọng, giữ dữ liệu gốc để điều tra.
3. **Không chính xác:** truy nguồn có thẩm quyền, xác định giá trị đúng và phạm vi bị lan truyền; không tự thay giá trị bằng mặc định.
4. **Không nhất quán:** kiểm tra ràng buộc và khoảng hội tụ của pipeline; chỉ kết luận vi phạm sau thời hạn phù hợp.
5. **Trùng:** xác định grain và quy tắc idempotent; không xóa các thanh toán hợp lệ chỉ vì chúng cùng `order_id`.
6. **Trễ:** kiểm tra watermark, nguồn phát, ingestion và xử lý; cân nhắc đánh dấu tạm thời hoặc cập nhật lại kết quả đã công bố.

**Cần giám sát cả hai mặt:** tỷ lệ dữ liệu đạt chất lượng và **ảnh hưởng nghiệp vụ chưa được giải quyết**. Một quy tắc được sửa cho hiện tại không có nghĩa mọi báo cáo hoặc quyết định đã tạo từ dữ liệu lỗi đều được điều chỉnh.

### 9.3. Rủi ro còn lại và tính hiệu quả của kiểm soát

Sau khi bổ sung kiểm soát, cần đánh giá lại:

- Kiểm tra có chạy **trước khi** dữ liệu gây tác động không?
- Có phát hiện lỗi độc lập hay chỉ kiểm tra lại bằng cùng một nguồn sai?
- Khi phát hiện, hệ thống có chặn đúng phạm vi, cảnh báo đúng owner và hỗ trợ khôi phục không?
- Sự cố có được điều tra nguyên nhân gốc và kiểm tra lại dữ liệu lịch sử không?
- Có theo dõi số lần **lọt lỗi**, cảnh báo nhầm, thời gian phát hiện và thời gian khắc phục không?

Ví dụ, nếu đối soát với sổ cái chạy **sau** khi chuyển tiền, nó giúp phát hiện nhưng có thể không ngăn được thiệt hại. Chuyển kiểm soát **trước** bước chuyển tiền có thể giảm rủi ro còn lại; đồng thời phải đánh giá liệu thao tác chặn có làm chậm giao dịch hợp lệ vượt SLA hay không.

## 10. Bài tập tình huống

**Bối cảnh:** Nhóm dữ liệu xây hai đầu ra: báo cáo đối soát cuối ngày và dashboard giao dịch theo phút. Trong một ngày có 50.000 thanh toán đã ghi sổ theo sổ cái. Các kiểm tra ban đầu phát hiện:

- 20 `payment_id` đã ghi sổ **không có ở bảng báo cáo**.
- 3 `payment_id` xuất hiện **hai lần** trong bảng báo cáo; mỗi giao dịch tương ứng 2.000.000 VND.
- 1 giao dịch duy nhất có giá trị **10.000.000 VND** ở bảng báo cáo nhưng **100.000.000 VND** trên sổ cái, cùng loại tiền và cùng định nghĩa.
- 1.000 giao dịch đến trễ hơn 15 phút nhưng đều có mặt trước giờ chốt báo cáo cuối ngày.
- Trường `display_note` bị NULL ở 2.000 giao dịch; trường này chỉ hiển thị nội bộ và không nằm trong công thức đối soát.

**Yêu cầu:**

1. Chọn ít nhất **bốn CDE** và nêu rõ **đầu ra/quyết định** mà chúng phục vụ.
2. Mỗi hiện tượng thuộc chiều chất lượng nào? Vì sao tỷ lệ lỗi thấp không đồng nghĩa rủi ro thấp?
3. Nếu báo cáo cộng trực tiếp các hàng bị trùng, ba hàng dư có thể làm **ghi cao bao nhiêu**? Giao dịch sai số tiền có độ lệch tuyệt đối bao nhiêu? Có được gọi tổng hai số đó là **tổn thất tài chính thực tế** không?
4. Giữa dashboard theo phút và báo cáo cuối ngày, tác động của **1.000 giao dịch đến sau 15 phút** khác nhau thế nào?
5. Đề xuất thứ tự xử lý, điểm kiểm tra và hành động đối với từng nhóm lỗi.

### Gợi ý đáp án

1. Có thể chọn `payment_id`, `merchant_id`, `settled_amount_vnd`, `currency`, `settled_at` và watermark/độ đầy đủ giao dịch. Nêu được người sử dụng, grain và nguồn chuẩn mới đủ lập luận rằng chúng là CDE.
2. 20 giao dịch thiếu là **đầy đủ** cấp tập; 3 ID trùng là **duy nhất**; 1 số tiền chênh nguồn chuẩn là **chính xác**; 1.000 bản ghi trễ là **kịp thời**; `display_note` thiếu là **đầy đủ** của trường không trọng yếu trong ngữ cảnh đã nêu. Lỗi một giao dịch lớn có thể tác động nhiều hơn nhiều lỗi trường phụ.
3. Ba hàng dư, nếu mỗi hàng 2.000.000 VND được cộng lặp, có thể làm tổng **tăng 6.000.000 VND**. Giao dịch lệch 100.000.000 − 10.000.000 = **90.000.000 VND**. Hai con số là **mức sai lệch tiềm tàng của phép tổng**, không tự động là số tiền đã thất thoát. Nếu ba trường hợp trùng và một trường hợp sai tiền là khác giao dịch, báo cáo có thể bị tác động theo hai chiều; vẫn phải đối soát cách tính tổng trước khi kết luận sai lệch ròng.
4. Với dashboard 15 phút, giao dịch đến muộn có thể làm người vận hành hiểu sai lưu lượng đúng thời điểm; cần hiển thị watermark và dữ liệu tạm thời. Với báo cáo cuối ngày, nếu tất cả đã vào trước lúc chốt và đã đối soát, cùng độ trễ đó **có thể không làm sai** báo cáo cuối ngày. SLA mỗi sản phẩm phải định nghĩa riêng.
5. Ưu tiên ngăn tổng sai/chi sai do trùng và sai số tiền, đối soát 20 giao dịch thiếu trước công bố; xử lý trễ theo nhu cầu dashboard, còn `display_note` có thể theo dõi sau. Cần kiểm tra lại nguồn–đích, lưu ID bị ảnh hưởng và xác minh sau sửa.

## 11. Checklist áp dụng vào dự án

Trước khi triển khai một quy tắc chất lượng quan trọng, hãy tự kiểm tra:

- [ ] Xác định được **quyết định nghiệp vụ** và người sử dụng dữ liệu.
- [ ] Biết **grain**, khóa nghiệp vụ, phạm vi ngày/phiên bản và pipeline phụ thuộc.
- [ ] Chọn CDE có **lý do và bằng chứng** thay vì chọn tất cả trường.
- [ ] Mô tả được kịch bản lỗi theo **sáu chiều** và các hậu quả liên quan.
- [ ] Có thang mức ảnh hưởng, phơi nhiễm, khó phát hiện và **ngoại lệ rủi ro nghiêm trọng**.
- [ ] Định nghĩa rõ cách đo, **tử số/mẫu số**, nguồn chuẩn, ngưỡng và cửa sổ thời gian.
- [ ] Tách **số hàng lỗi, giá trị có nguy cơ sai, độ lệch đã xác minh và tổn thất thực tế**.
- [ ] Có owner, hành động khi lỗi, cách phục hồi và trạng thái công bố dữ liệu.
- [ ] Có thể chứng minh kiểm soát hoạt động **trước thời điểm gây tác động** khi cần.
- [ ] Kiểm tra ảnh hưởng lan truyền và **rủi ro còn lại** sau khi xử lý.

## Ghi nhớ

- Dữ liệu chỉ thật sự trọng yếu khi có **liên hệ cụ thể với quyết định, quy trình hoặc nghĩa vụ**; tính trọng yếu phụ thuộc ngữ cảnh sử dụng.
- **Tỷ lệ chất lượng cao không tự đảm bảo rủi ro thấp**: một lỗi ở dữ liệu chi trả có thể quan trọng hơn hàng nghìn lỗi mô tả phụ.
- Xác định CDE nên bắt đầu từ **đầu ra và luồng dữ liệu**, sau đó mới đặt quy tắc trên các trường nguồn và dẫn xuất.
- Đánh giá tác động phải xem đồng thời **hậu quả, quy mô phơi nhiễm, khả năng phát hiện và kiểm soát hiện có**, đồng thời tách tác động dự kiến khỏi thiệt hại đã xác minh.
- Mọi phép đo phải công bố **grain, nguồn chuẩn, phạm vi, mẫu số, thời hạn và người chịu trách nhiệm**; chỉ khi đó kết quả SQL/Java mới hỗ trợ quyết định kiểm soát chất lượng một cách đáng tin cậy.
