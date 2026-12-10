# Phân biệt dữ liệu đọc được và dữ liệu được nghiệp vụ chấp nhận

> **Chương:** Tính hợp lệ  
> **Module:** DATA_QUALITY  
> **Mục tiêu:** Hiểu vì sao một bản ghi **đọc/giải mã được** chưa chắc **được nghiệp vụ chấp nhận**; phân tách các bước parse, kiểm schema, kiểm miền giá trị, quy tắc ngữ nghĩa và xác minh bằng chứng. Người học thực hành data profiling, đặt chỉ số đúng mẫu số, phân loại bản ghi và giám sát pipeline qua SQL/Java.

## 1. Mở đầu: parse thành công nhưng đơn hàng vẫn sai

Một pipeline nhận sự kiện đơn hàng từ JSON:

```json
{
  "order_id": "O102",
  "source_system": "WEB_A",
  "order_status": "PAID",
  "total_amount_minor": -500,
  "currency_code": "VND",
  "occurred_on": "2026-12-10"
}
```

JSON này **có cú pháp hợp lệ**. Bộ đọc JSON có thể đọc được tất cả khóa; giá trị `-500` còn có kiểu số nguyên hợp lệ. Tuy nhiên, nếu hợp đồng nghiệp vụ quy định **tổng tiền của đơn snapshot không được âm**, bản ghi vẫn **không được chấp nhận** để xuất bản. Giá trị âm có thể là khoản điều chỉnh hoàn tiền hợp lệ **ở một loại bản ghi khác**, nhưng điều đó không làm nó hợp lệ trong trường tổng tiền đang xét.

Một ví dụ khác: `order_status = "PAID"` thuộc tập mã được phép, `total_amount_minor = 100000` không âm, nhưng nguồn thanh toán cho biết đơn mới được **ủy quyền** (*authorized*), chưa được **thu tiền** (*captured*). Bản ghi có thể hợp lệ về **kiểu và miền** mà vẫn **mâu thuẫn với quy tắc nghiệp vụ**.

Do đó, cần tách:

1. **Đọc được (*readable/parseable*):** dữ liệu có thể được giải mã, tách trường và chuyển thành kiểu dự kiến theo định dạng đã thống nhất.
2. **Hợp lệ theo schema và miền (*structurally/domain valid*):** trường, kiểu, cận và mã có đáp ứng hợp đồng dữ liệu không?
3. **Được nghiệp vụ chấp nhận (*business accepted*):** giá trị có phù hợp **loại đối tượng, trạng thái, quan hệ giữa các trường, thời điểm, phiên bản và ngoại lệ** đã được xác nhận không?

Đây là ba mức kiểm tra **khác nhau**. Đọc được chỉ là **điều kiện cần cho những kiểm tra cần đọc nội dung**; không phải cam kết về tính hợp lệ, tính chính xác hay quyền được phát hành dữ liệu.

## 2. “Đọc được” nghĩa là gì?

Tùy tầng xử lý, “đọc được” có thể có nhiều nghĩa. Để tránh nhập nhằng, hãy định nghĩa các cấp:

| Cấp | Hệ thống xác minh điều gì? | Ví dụ đạt | Ví dụ không đạt |
| --- | --- | --- | --- |
| **Giải mã vận chuyển** | Byte và cách mã hóa/đóng gói có thể được xử lý. | Payload UTF-8 hợp lệ, file không bị cắt. | Byte không giải mã được theo encoding đã công bố. |
| **Phân tích cú pháp** | Nội dung tuân theo format JSON/CSV/XML/Avro đã chọn. | JSON có ngoặc, dấu phẩy và quote đúng. | JSON thiếu dấu đóng `}`; CSV bị quote sai theo dialect. |
| **Nhận dạng cấu trúc** | Có thể ánh xạ tới field/schema đã biết. | `total_amount_minor` là số nguyên có thể đọc. | Cột bị đổi tên khiến mapping không đọc được; kiểu số không thể parse. |
| **Chuyển kiểu (*typed parsing*)** | Chuỗi đầu vào chuyển được thành kiểu nội bộ theo quy tắc chặt chẽ. | `"2026-12-10"` → ngày lịch hợp lệ. | `"2026-02-30"` là chuỗi đúng khuôn dạng nhưng không phải ngày lịch hợp lệ. |
| **Tính hợp lệ nghiệp vụ** | Quy tắc theo ngữ nghĩa/đối tượng/ngữ cảnh được đáp ứng. | Đơn `PAID` có đủ bằng chứng thanh toán, theo đúng chính sách. | Mã trạng thái không thuộc code set có hiệu lực; thứ tự chuyển trạng thái sai. |

**Không nên dùng một biến `is_valid` duy nhất cho tất cả các cấp.** Một parser có thể ghi `parse_status = PARSED`, bộ kiểm miền ghi `domain_result = FAIL`, còn quy trình đối soát ghi `business_result = INSUFFICIENT_DATA`. Các kết quả đó phản ánh những câu hỏi khác nhau và không mâu thuẫn.

### 2.1. Cú pháp giống định dạng không chứng minh chuyển kiểu được

Ví dụ chuỗi `2026-02-30` khớp mẫu `YYYY-MM-DD` nhưng ngày 30/02 không tồn tại. Regex kiểm được **hình dạng**, không tự kiểm lịch thực. Tương tự:

- `"1e3"` có thể được một thư viện parse thành số 1.000 nhưng bị **hợp đồng số tiền nguyên thập phân** cấm ký pháp mũ.
- `"12,500"` có thể được hiểu là mười hai nghìn năm trăm hoặc mười hai phẩy năm, tùy locale; không thể tự bỏ dấu phẩy để đoán.
- `"true"` có thể parse được thành boolean nếu hợp đồng cho phép chuỗi; nếu hợp đồng yêu cầu JSON boolean `true`, kiểu chuỗi vẫn **sai schema**.
- `"unknown@example.com"` có thể khớp định dạng email, nhưng không chứng minh hộp thư tồn tại hoặc người dùng cho phép liên hệ.
- `"000123"` có thể đọc thành số `123`, nhưng phép chuyển đó **làm hỏng định danh** nếu số 0 đầu có ý nghĩa.

Vì vậy, cần lưu ý **giá trị gốc, schema, encoding, locale, phiên bản parser và quy tắc chuẩn hóa**. Không được tùy tiện sửa đầu vào chỉ để tỷ lệ parse thành công cao hơn.

### 2.2. Khi nào lỗi parse và lỗi hợp lệ có thể chồng nhau?

Nếu dữ liệu nguồn ghi `amount = "abc"`, parse thành số thất bại. Không thể dùng quy tắc `amount >= 0` để kết luận nó âm hay không âm; đó là **lỗi có thể đọc ở cấp trường**, và phép so sánh số **chưa đủ dữ liệu đã chuyển kiểu để đánh giá**.

Nếu hợp đồng quy định `amount` **bắt buộc là số nguyên** thì bản ghi cũng vi phạm **rule kiểu dữ liệu**. Nên lưu hai kết quả tách biệt:

- `AMOUNT_INTEGER_TYPE = FAIL` (không chuyển được thành kiểu bắt buộc).
- `AMOUNT_NON_NEGATIVE = INSUFFICIENT_DATA` (không có số nguyên để so sánh).

Một hệ thống có thể chọn từ chối bản ghi ngay tại bước chuyển kiểu, nhưng vẫn cần phân biệt **nguyên nhân từ chối ở tầng kỹ thuật/schema** với **một vi phạm nghiệp vụ đã chứng minh**.

## 3. “Được nghiệp vụ chấp nhận” là một quyết định có ngữ cảnh

Một bản ghi được chấp nhận khi thỏa **những yêu cầu áp dụng** cho mục đích sử dụng đã xác định, với đủ bằng chứng tại thời điểm quyết định. Chấp nhận để lưu **raw** không nhất thiết có nghĩa chấp nhận để vào bảng **curated**, báo cáo tài chính hoặc luồng vận hành.

Một rule có thể phụ thuộc:

- **Đối tượng/grain:** đơn snapshot, dòng hàng, sự kiện thanh toán hay khoản hoàn tiền?
- **Nguồn/tenant/thị trường:** cùng mã `SETTLED` có thể được chấp nhận ở nguồn này và không được nhận diện ở nguồn khác.
- **Phiên bản và thời gian hiệu lực:** `RETURNED` có thể được bổ sung từ một ngày nhất định, nhưng không áp dụng hồi tố nếu chính sách không nói vậy.
- **Trạng thái nghiệp vụ:** `shipped_at` chỉ bắt buộc khi đơn thực sự đã giao cho hãng vận chuyển theo định nghĩa.
- **Quan hệ liên cột:** nếu `customer_type = REGISTERED` thì `customer_id` bắt buộc.
- **Quan hệ giữa nhiều bản ghi/bảng:** trạng thái `PAID` có cần sự kiện thanh toán tương ứng? Khóa có duy nhất trong snapshot?
- **Bằng chứng và mốc thời gian:** bảng đối soát đã đầy đủ tới watermark cần thiết chưa?

### 3.1. Ví dụ: cùng một giá trị được chấp nhận khác nhau

| Giá trị đọc được | Ngữ cảnh | Kết quả hợp lý |
| --- | --- | --- |
| `-500` | `orders.total_amount_minor`, hợp đồng cấm tổng tiền âm | **Vi phạm** điều kiện tổng tiền không âm. |
| `-500` | `refund_adjustments.adjustment_minor`, hợp đồng cho phép khoản điều chỉnh có dấu | **Có thể hợp lệ**, cần rule riêng cho khoản điều chỉnh. |
| `customer_id = NULL` | Khách `REGISTERED`, mã bắt buộc | **Vi phạm completeness có điều kiện**. |
| `customer_id = NULL` | Khách `GUEST`, chính sách cho phép không có tài khoản | **Không áp dụng** rule mã tài khoản đăng ký. |
| `customer_id = NULL` | Chưa biết `customer_type` | **Chưa đủ cơ sở** đánh giá rule có điều kiện. |
| `order_status = RETURNED` | Code set phiên bản hiện hành đã phê duyệt mã | **Có thể hợp lệ** tại mốc hiệu lực. |
| `order_status = RETURNED` | Code set đã xác nhận đầy đủ và chưa cho phép mã tại ngày giao dịch | **Vi phạm** allowed-set rule. |
| `order_status = RETURNED` | Bảng mã chưa đồng bộ | **Chưa đủ bằng chứng** để bác bỏ mã. |

Không dùng dữ liệu đang quan sát để tự công bố **quy tắc nghiệp vụ**. Mã hiếm không mặc định sai, mã phổ biến không mặc định đúng.

### 3.2. Chấp nhận dữ liệu không phải xác nhận sự thật

Một bản ghi `currency_code = VND`, `amount = 200000`, `status = PAID` có thể thỏa **schema, miền và tất cả rule đã triển khai**, nhưng giá trị vẫn có thể **không chính xác** nếu nguồn gửi nhầm số tiền. Muốn xác nhận accuracy cần chứng từ/nguồn chuẩn đáng tin và cùng nghĩa.

Tương tự, batch có thể chứa toàn bản ghi riêng lẻ hợp lệ nhưng **thiếu 10% số đơn kỳ vọng**, hoặc có khóa trùng; đó là các vấn đề completeness/uniqueness cấp tập dữ liệu. Vì vậy, câu “accepted” luôn phải kèm **phạm vi chấp nhận, danh sách rule và điều kiện áp dụng**.

## 4. Các trạng thái đánh giá cần giữ riêng

Với mỗi bản ghi/kiểm tra, nên tách **khả năng đọc được**, **kết quả rule** và **trạng thái thực thi**.

| Trường | Giá trị ví dụ | Ý nghĩa |
| --- | --- | --- |
| `parse_status` | `PARSED`, `PARSE_ERROR` | Bản ghi/field chuyển sang kiểu và cấu trúc dự kiến thành công hay không? |
| `rule_outcome` | `PASS`, `FAIL`, `INSUFFICIENT_DATA`, `NOT_APPLICABLE` | Kết quả của **từng rule**. |
| `execution_status` | `SUCCEEDED`, `TIMED_OUT`, `SKIPPED` | Engine có chạy phép kiểm theo kế hoạch không? |
| `acceptance_decision` | `ACCEPTED`, `REJECTED`, `PENDING_REVIEW` | Quyết định nhận vào **một tầng dữ liệu cụ thể** theo chính sách tổng hợp. |

Nếu muốn một nhãn tổng hợp dễ điều phối bài học, có thể dùng:

- **`UNREADABLE`**: Không thể parse một thành phần bắt buộc để xét tiếp.
- **`REJECTED`**: Đã có bằng chứng xác nhận vi phạm rule bắt buộc; kể cả trường hợp thiếu trường vốn bắt buộc theo schema.
- **`UNDETERMINED`**: Chưa đủ bằng chứng để xác nhận được chấp nhận hay bị từ chối.
- **`ACCEPTED`**: Các rule bắt buộc **đã có đủ bằng chứng và đều đạt** trong phạm vi/tầng chấp nhận đã công bố.

Đây là **một chính sách gắn nhãn tổng hợp minh họa**, không phải thuật ngữ tiêu chuẩn mọi hệ thống phải dùng. Ở tầng raw có thể tiếp nhận và lưu bản ghi `UNREADABLE` để điều tra; quyết định đưa vào bảng curated vẫn là `REJECTED`. Luôn lưu **chi tiết theo rule** thay vì chỉ nhãn tổng hợp.

### 4.1. Khi nào không nên gắn `FAIL`?

Ví dụ rule kiểm `PAID` phải có giao dịch `CAPTURED`: nếu cổng thanh toán chưa cập nhật đến thời điểm đơn, chưa thấy giao dịch **không** chứng minh nghiệp vụ sai. Rule nên trả `INSUFFICIENT_DATA` với lý do `REFERENCE_WATERMARK_BEHIND`; việc quá SLA có thể là `FAIL` của **rule timeliness độc lập**.

Ngược lại, khi tham chiếu đã đầy đủ và cùng ngữ nghĩa nhưng vẫn không có giao dịch phải có, rule có thể `FAIL`.

Một rule **bắt buộc có trường** có thể `FAIL` ngay khi trường `NULL`, trong khi rule **kiểm khoảng trên trường đó** là `INSUFFICIENT_DATA`. Không phải mọi `NULL` đều là `FAIL`, cũng không phải mọi `NULL` đều là `INSUFFICIENT_DATA`.

## 5. Ví dụ xuyên suốt: kiểm đơn hàng khi ingest

Giả định nguồn `WEB_A` gửi đơn snapshot với các trường:

| Trường | Ngữ nghĩa | Kiểm đọc/kiểu | Kiểm nghiệp vụ minh họa |
| --- | --- | --- | --- |
| `order_id` | Mã đơn nguồn | Có thể đọc dạng text, giữ số 0 đầu | Không rỗng; khóa duy nhất trong snapshot. |
| `source_system` | Định danh nguồn | Đọc dạng text | Phải nhận biết được nguồn hợp đồng. |
| `total_amount_minor` | Tổng tiền đơn theo đơn vị nhỏ nhất | Parse số nguyên thập phân trong phạm vi kiểu đã công bố | Không âm; đối soát nguồn tài chính nếu cần accuracy. |
| `currency_code` | Đồng tiền của đơn | Đọc text | Mã thuộc tập cho phép của nguồn/thị trường tại thời điểm đơn. |
| `order_status` | Trạng thái nghiệp vụ | Đọc text | Nằm trong code set có hiệu lực; chuyển trạng thái hợp lệ. |
| `customer_type` | `REGISTERED` hoặc `GUEST` | Đọc text | Thuộc miền được phép, làm tiền đề cho rule mã khách. |
| `customer_id` | Mã tài khoản | Đọc text nếu có | Bắt buộc khi `customer_type = REGISTERED`. |
| `occurred_on` | Ngày nghiệp vụ của đơn | Parse ngày lịch thực sự, không chỉ khớp regex | Dùng chọn version bảng mã; ràng buộc ngày riêng nếu có. |

Những giả định này **chỉ là hợp đồng minh họa**. Không áp quy tắc `total_amount_minor >= 0` lên mọi bảng hoàn tiền; không áp code set `WEB_A` cho nguồn khác.

### 5.1. Mẫu tình huống

| Đơn | Đầu vào minh họa | Có đọc/parse được? | Kết quả theo rule nghiệp vụ giả định |
| --- | --- | --- | --- |
| O101 | `total_amount_minor = "125000"`, `status = PAID` | **Có** | Có thể đạt nếu mọi rule bắt buộc và đối soát áp dụng đều đạt. |
| O102 | `total_amount_minor = "-500"` | **Có** | **`FAIL`** rule tổng tiền không âm. |
| O103 | `total_amount_minor = "abc"` | **Không parse được kiểu số** | **`PARSE_ERROR`**; rule so khoảng chưa thể đánh giá. |
| O104 | `occurred_on = "2026-02-30"` | **Không parse được ngày lịch hợp lệ** | **`PARSE_ERROR`** ở chuyển kiểu ngày. |
| O105 | `customer_type = REGISTERED`, `customer_id = NULL` | **Có thể đọc cả record** | **`FAIL`** rule đầy đủ có điều kiện. |
| O106 | `customer_type = GUEST`, `customer_id = NULL` | **Có** | **`NOT_APPLICABLE`** cho rule mã khách đăng ký. |
| O107 | `order_status = RETURNED`; bảng mã chưa đồng bộ | **Có** | **`INSUFFICIENT_DATA`** đối với membership rule. |
| O108 | `order_status = RETURNED`; bảng mã đầy đủ, không cho phép tại ngày đơn | **Có** | **`FAIL`** membership rule. |

Đặc biệt, O103 và O104 **không nên bị bỏ silently** trước khi đo completeness nguồn. Nếu ingest nhận 10.000 bản ghi nhưng loại 500 dòng không parse được, báo cáo chất lượng chỉ trên 9.500 bản ghi còn lại có thể đẹp giả.

## 6. Quy trình đánh giá nhiều lớp

```mermaid
flowchart TD
    A["Raw payload + nguồn + thời điểm"] --> B{"Giải mã/cú pháp và chuyển kiểu được?"}
    B -->|Không| C["Ghi PARSE_ERROR, giữ raw và reason"]
    B -->|Có| D{"Schema và điều kiện trường bắt buộc đạt?"}
    D -->|Không| E["FAIL rule schema/completeness"]
    D -->|Có| F{"Miền, khoảng và mã cho phép đúng?"}
    F -->|Không, có tham chiếu đáng tin| G["FAIL rule validity"]
    F -->|Chưa đủ bằng chứng| H["INSUFFICIENT_DATA"]
    F -->|Có| I{"Quy tắc nghiệp vụ/ngữ cảnh đủ chứng cứ?"}
    I -->|Vi phạm xác nhận| J["FAIL rule nghiệp vụ"]
    I -->|Chưa đủ chứng cứ| H
    I -->|Đạt| K["PASS trong phạm vi được xác nhận"]
    C --> L["Cách ly/reparse theo hợp đồng"]
    E --> L
    G --> L
    J --> L
    H --> M["Chờ nguồn, watermark hoặc owner xác nhận"]
    M --> F
    K --> N["Kiểm tiếp uniqueness, completeness nguồn, accuracy, freshness"]
```

### 6.1. Tránh suy luận sai theo tầng

- **Parse thành công** không chứng minh trường bắt buộc đã có hoặc mã thuộc code set.
- **Schema hợp lệ** không chứng minh trạng thái chuyển hợp lệ hoặc sự kiện thanh toán có thật.
- **Không có phản ví dụ quan sát được** không chứng minh thiếu toàn batch là không có lỗi; phải kiểm expected/observed và watermark.
- **Đọc được nhưng chưa có nguồn đối soát** không phải `PASS` cũng chưa chắc là `FAIL`.
- **Ngoài phạm vi một rule** không có nghĩa được miễn toàn bộ các rule khác.

Trong hệ thống thực tế, một vài rule nghiệp vụ cần được kiểm **song song**: ví dụ `amount`, `currency_code`, `status` và `customer_id` có thể cùng sai trong một record. Quy trình ở sơ đồ diễn đạt **cổng quyết định tổng hợp**, còn kho phát hiện phải lưu **tất cả rule outcomes** phù hợp để không che giấu các lỗi thứ cấp.

## 7. Data profiling để phát hiện sự lệch nhau giữa parseability và acceptance

Profiling cần giữ ít nhất hai mẫu số:

1. **Tập đã nhận từ nguồn**: gồm cả payload không đọc được; dùng để đánh giá thành công parse và bao phủ kỹ thuật.
2. **Tập đã parse thành công**: dùng để đánh giá các rule cần giá trị đã chuyển kiểu.

Với các rule nghiệp vụ có điều kiện, tiếp tục tách **ngoài phạm vi**, **chưa đủ bằng chứng** và **đã có kết luận**.

| Câu hỏi | Phép đo | Vì sao quan trọng? |
| --- | --- | --- |
| Có bao nhiêu record được nhận? | `received_rows` và manifest `expected_rows` | Biết có thiếu cả batch hoặc dữ liệu nguồn không. |
| Có bao nhiêu record parse được? | `parsed_rows / received_rows` | Phát hiện thay đổi format, lỗi kiểu, schema drift. |
| Có bao nhiêu giá trị đọc được nhưng ngoài miền? | Nhóm `FAIL` của domain/range/code rules | Phân biệt lỗi nghiệp vụ với lỗi parser. |
| Bao nhiêu trường chưa xác định phạm vi rule? | `INSUFFICIENT_DATA` và `reason_code` | Tránh tính thiếu bằng chứng thành đạt. |
| Có các mã mới nào? | Phân phối mã lạ theo nguồn và version | Phát hiện code set thay đổi hoặc mapping lỗi. |
| Có số âm hoặc số vượt cận nào? | `MIN`, `MAX`, `COUNT(*) FILTER (...)` | Phát hiện vi phạm range đã được hợp đồng xác nhận. |
| Chất lượng khác nhau theo nguồn không? | Tỷ lệ theo `source_system`, ngày, tenant | Tránh điểm trung bình che lỗi của một phân vùng. |

### 7.1. Tình huống KPI đánh lừa

Một batch có 10.000 đơn kỳ vọng và nhận được 9.800 record. Trong số đó:

- 100 record **không parse được**.
- 9.700 record **parse được**.
- Trên 9.700 record đã parse, có 9.000 `ACCEPTED`, 400 `REJECTED`, 300 `UNDETERMINED`.

Các con số phải được công bố:

```text
arrival_coverage  = 9,800 / 10,000 = 98.00%
parse_success_rate = 9,700 / 9,800 ≈ 98.98%
acceptance_decision_coverage = (9,000 + 400) / 9,700 ≈ 96.91%
accepted_among_decided = 9,000 / (9,000 + 400) ≈ 95.74%
confirmed_reject_rate_on_parsed = 400 / 9,700 ≈ 4.12%
```

Không được chỉ báo “95,74% dữ liệu đạt” rồi ngầm xem đó là toàn bộ 10.000 đơn: còn **200 đơn chưa tới**, **100 record không parse được** và **300 record chưa có kết luận nghiệp vụ**.

Với quyết định tổng hợp sau parse, khoảng kịch bản **tỷ lệ bị từ chối** trên 9.700 record:

```text
lower_reject_bound = 400 / 9,700 ≈ 4.12%
upper_reject_bound = (400 + 300) / 9,700 ≈ 7.22%
```

Khoảng này là cận bảo thủ cho nhóm đã parse, **không** phải khoảng tin cậy thống kê và **không bao gồm** 100 record parse lỗi hay 200 record chưa đến. Nếu sau đó có trường hợp được chứng minh ngoài phạm vi một rule, phải tính lại mẫu số của rule đó.

## 8. SQL PostgreSQL: tách kết quả parse, validity và nghiệp vụ

Trong pipeline thật, tốt nhất **không bắt SQL đo validity phải tự parse mọi raw field lỗi**. Có thể dùng tầng ingest/Java chuyển kiểu, giữ nguyên raw và tạo bảng typed staging có cờ parse riêng.

Giả định bảng `parsed_orders` là **mỗi record raw đầu vào đúng một dòng**, kể cả parse lỗi, với cấu trúc minh họa:

```text
parsed_orders(
    batch_id text,
    raw_row_id text,
    parse_status text,          -- PARSED hoặc PARSE_ERROR
    source_system text,
    order_id text,
    total_amount_minor bigint,
    order_status text,
    customer_type text,
    customer_id text,
    occurred_on date,
    code_set_version text
)

ref_status_codes(
    source_system text, code_set_version text, code text,
    valid_from date, valid_to date
)

dq_reference_readiness(
    batch_id text, source_system text, code_set_version text,
    is_ready boolean
)
```

`raw_row_id` là ID **kỹ thuật tại ingest**, để vẫn truy vết được record không parse ra `order_id`. Bảng tham chiếu và readiness phải có khóa/phạm vi được quản trị; mỗi `(batch_id, source_system, code_set_version)` chỉ có **một** cờ readiness tương ứng với một bản mã thực sự đã đối soát và có hiệu lực.

### 8.1. Profiling không làm mất bản ghi parse lỗi

```sql
SELECT
    COUNT(*) AS received_rows,
    COUNT(*) FILTER (
        WHERE parse_status = 'PARSED'
    ) AS parsed_rows,
    COUNT(*) FILTER (
        WHERE parse_status = 'PARSE_ERROR'
    ) AS parse_error_rows,
    COUNT(*) FILTER (
        WHERE parse_status = 'PARSED'
          AND (order_id IS NULL OR BTRIM(order_id) = '')
    ) AS parsed_but_missing_order_id,
    COUNT(*) FILTER (
        WHERE parse_status = 'PARSED'
          AND total_amount_minor < 0
    ) AS parsed_but_negative_amount_rows
FROM parsed_orders
WHERE batch_id = :batch_id;
```

Truy vấn không giả định các dòng có `PARSE_ERROR` có thể kiểm số tiền; khi không parse được, kết quả riêng của rule range là **chưa thể đánh giá**. Nếu `parse_status` có trạng thái khác hoặc `NULL`, phải giám sát **trạng thái không hợp lệ của chính pipeline**, không để các dòng đó biến mất khỏi đếm.

**Chú ý:** `:batch_id` và các tham số `:...` ở ví dụ SQL do ứng dụng/driver truyền vào; PostgreSQL không tự tạo những biến này.

### 8.2. Phân loại ở cấp record với reference-readiness guard

Giả sử contract đã xác nhận: mã đơn và tổng tiền bắt buộc; tổng tiền đơn không được âm; khách đã đăng ký cần mã khách; trạng thái phải thuộc bảng mã theo `source_system`, `code_set_version`, `occurred_on`. Sau khi các rule cá thể được ghi riêng, một **quyết định tổng hợp minh họa** có thể tính:

```sql
WITH assessed AS (
    SELECT
        o.batch_id,
        o.raw_row_id,
        o.order_id,
        CASE
            WHEN o.parse_status <> 'PARSED'
              OR o.parse_status IS NULL
                THEN 'UNREADABLE'
            WHEN o.order_id IS NULL OR BTRIM(o.order_id) = ''
                THEN 'REJECTED'
            WHEN o.total_amount_minor IS NULL
                THEN 'REJECTED'
            WHEN o.total_amount_minor < 0
                THEN 'REJECTED'
            WHEN o.order_status IS NULL OR BTRIM(o.order_status) = ''
                THEN 'REJECTED'
            WHEN o.customer_type IS NOT NULL
             AND o.customer_type NOT IN ('REGISTERED', 'GUEST')
                THEN 'REJECTED'
            WHEN o.customer_type IS NULL
                THEN 'UNDETERMINED'
            WHEN o.customer_type = 'REGISTERED'
             AND (o.customer_id IS NULL OR BTRIM(o.customer_id) = '')
                THEN 'REJECTED'
            WHEN o.source_system IS NULL
              OR o.code_set_version IS NULL
              OR o.occurred_on IS NULL
                THEN 'UNDETERMINED'
            WHEN r.is_ready IS DISTINCT FROM TRUE
                THEN 'UNDETERMINED'
            WHEN NOT EXISTS (
                SELECT 1
                FROM ref_status_codes AS c
                WHERE c.source_system = o.source_system
                  AND c.code_set_version = o.code_set_version
                  AND c.code = o.order_status
                  AND o.occurred_on >= c.valid_from
                  AND (
                      c.valid_to IS NULL
                      OR o.occurred_on < c.valid_to
                  )
            ) THEN 'REJECTED'
            ELSE 'ACCEPTED'
        END AS decision
    FROM parsed_orders AS o
    LEFT JOIN dq_reference_readiness AS r
      ON r.batch_id = o.batch_id
     AND r.source_system = o.source_system
     AND r.code_set_version = o.code_set_version
    WHERE o.batch_id = :batch_id
)
SELECT batch_id, raw_row_id, order_id, decision
FROM assessed
ORDER BY raw_row_id;
```

**Những giới hạn cần nhớ:**

1. Query áp dụng **thứ tự ưu tiên** để xuất một nhãn tổng hợp. Khi đã có một lỗi chắc chắn, nó trả `REJECTED` dù còn rule khác chưa đủ dữ liệu; cần **lưu đầy đủ kết quả theo từng rule** nếu muốn điều tra nhiều lỗi trên cùng record.
2. Không tự coi thiếu `code_set_version` hoặc bảng mã chưa đồng bộ là **mã sai**. Ở đây `UNDETERMINED` chờ bằng chứng; nhưng nếu hợp đồng yêu cầu bắt buộc `code_set_version`, có thể có **rule completeness độc lập** `FAIL`.
3. `is_ready = true` chỉ đáng tin khi được kiểm từ manifest/code set **cùng nguồn, cùng version và phạm vi thời gian**. Chỉ có dữ liệu trong bảng tham chiếu không chứng minh nó đã đầy đủ.
4. `LEFT JOIN` có thể **nhân dòng** khi bảng readiness trùng khóa. Hãy có unique constraint và kiểm riêng chất lượng bảng tham chiếu trước khi dùng kết quả.
5. Cột `occurred_on` đã là `date` do tầng parse tạo. **Không** biến chuỗi ngày sai thành ngày giả để qua được rule.
6. Kết quả `ACCEPTED` ở đây chỉ bao phủ **những rule được liệt kê trong truy vấn**, không chứng minh thanh toán đã được thu hoặc dữ liệu accuracy/uniqueness/toàn batch đạt chuẩn.

### 8.3. Giám sát tỷ lệ hai tầng bằng SQL

```sql
WITH sample AS (
    SELECT
        COUNT(*) AS received_rows,
        COUNT(*) FILTER (WHERE parse_status = 'PARSED') AS parsed_rows,
        COUNT(*) FILTER (WHERE parse_status = 'PARSE_ERROR')
            AS parse_error_rows
    FROM parsed_orders
    WHERE batch_id = :batch_id
)
SELECT
    received_rows,
    parsed_rows,
    parse_error_rows,
    ROUND(
        parsed_rows::numeric / NULLIF(received_rows, 0), 4
    ) AS parse_success_rate
FROM sample;
```

Để tính tỉ lệ `ACCEPTED/REJECTED/UNDETERMINED`, tạo một bảng kết quả `dq_record_decisions` theo `run_id + raw_row_id + acceptance_policy_version` từ bước 8.2. Trong một batch, xác nhận mỗi record chỉ có một quyết định theo đúng version. Ví dụ:

```sql
SELECT
    COUNT(*) AS records_with_decision,
    COUNT(*) FILTER (WHERE decision = 'UNREADABLE') AS unreadable,
    COUNT(*) FILTER (WHERE decision = 'REJECTED') AS rejected,
    COUNT(*) FILTER (WHERE decision = 'UNDETERMINED') AS undetermined,
    COUNT(*) FILTER (WHERE decision = 'ACCEPTED') AS accepted,
    ROUND(
        COUNT(*) FILTER (WHERE decision = 'ACCEPTED')::numeric
        / NULLIF(
            COUNT(*) FILTER (
                WHERE decision IN ('ACCEPTED', 'REJECTED')
            ), 0
        ), 4
    ) AS accepted_among_decided
FROM dq_record_decisions
WHERE run_id = :run_id;
```

`accepted_among_decided` **không** phải tỷ lệ đủ dữ liệu của toàn nguồn. Phải nối số `received_rows` với manifest đầu vào và kiểm các `raw_row_id` **thiếu quyết định**. `COUNT(*)` của bảng kết quả không chứng minh mọi record đã được đánh giá: có thể một phần bị mất trước khi ghi kết quả.

### 8.4. Kiểm chuyển trạng thái: đúng code nhưng sai trình tự

Ví dụ một bảng event log có `source_system, order_id, event_seq, order_status`. Một mã có thể **thuộc allowed code set** nhưng chuyển từ trạng thái trước sang trạng thái mới là bất hợp lệ theo workflow. Với *mô hình minh họa*:

```text
CREATED -> PAID
CREATED -> CANCELLED
PAID    -> SHIPPED
```

Một phép kiểm sơ bộ:

```sql
WITH ordered_events AS (
    SELECT
        source_system,
        order_id,
        event_seq,
        order_status,
        LAG(order_status) OVER (
            PARTITION BY source_system, order_id
            ORDER BY event_seq
        ) AS previous_status
    FROM order_status_events
)
SELECT
    source_system, order_id, event_seq,
    previous_status, order_status,
    CASE
        WHEN previous_status IS NULL THEN 'INSUFFICIENT_DATA'
        WHEN previous_status = 'CREATED'
         AND order_status IN ('PAID', 'CANCELLED') THEN 'PASS'
        WHEN previous_status = 'PAID'
         AND order_status = 'SHIPPED' THEN 'PASS'
        ELSE 'FAIL'
    END AS transition_result
FROM ordered_events;
```

Truy vấn này **chỉ là ví dụ minh họa**. Nó giả định `event_seq` xác định thứ tự duy nhất, các sự kiện đầu không bị thiếu, và đúng ba chuyển trạng thái đã được xác nhận. Trong thực tế phải xử lý retry, event tới muộn, sự kiện hủy/hoàn tiền, trùng phiên bản, việc thiếu event đầu và nhiều nhánh workflow khác. Nếu `previous_status IS NULL` do không có lịch sử đủ, không được tự báo trình tự đạt hay không đạt. Chỉ dùng rule transition sau khi đã xác minh sequence, nguồn và chính sách.

## 9. Java 17: tách parse được và được nghiệp vụ chấp nhận

Đoạn Java 17 sau nhận **giá trị raw** của một đơn, kiểm `total_amount_minor` là số nguyên thập phân không có ký pháp mũ và có thể chứa trong `long`, sau đó kiểm miền nghiệp vụ và điều kiện mã khách. Tập mã trạng thái được caller cung cấp **chỉ khi đã xác nhận đầy đủ**:

```java
import java.util.Objects;
import java.util.Set;
import java.util.regex.Pattern;

public final class OrderIntakeAssessment {
    public enum Decision {
        UNREADABLE, REJECTED, UNDETERMINED, ACCEPTED
    }

    public record RawOrder(
        String rawRowId,
        String orderId,
        String sourceSystem,
        String rawAmountMinor,
        String orderStatus,
        String customerType,
        String customerId
    ) {}

    public record Assessment(
        Decision decision,
        String reasonCode,
        Long parsedAmountMinor
    ) {}

    // Đúng hợp đồng minh họa: số nguyên thập phân, cho phép dấu trừ.
    private static final Pattern DECIMAL_INTEGER =
        Pattern.compile("-?[0-9]+");

    public static Assessment assess(
        RawOrder order,
        Set<String> approvedStatusCodes,
        boolean referenceReady
    ) {
        Objects.requireNonNull(order, "order");
        Objects.requireNonNull(approvedStatusCodes, "approvedStatusCodes");

        // Parse: missing amount khác với số không parse được.
        if (blank(order.rawAmountMinor())) {
            return new Assessment(
                Decision.REJECTED, "REQUIRED_AMOUNT_MISSING", null
            );
        }
        if (!DECIMAL_INTEGER.matcher(order.rawAmountMinor()).matches()) {
            return new Assessment(
                Decision.UNREADABLE, "AMOUNT_NOT_DECIMAL_INTEGER", null
            );
        }

        long amount;
        try {
            amount = Long.parseLong(order.rawAmountMinor());
        } catch (NumberFormatException e) {
            return new Assessment(
                Decision.UNREADABLE, "AMOUNT_OUT_OF_LONG_RANGE", null
            );
        }

        if (blank(order.orderId())) {
            return new Assessment(
                Decision.REJECTED, "REQUIRED_ORDER_ID_MISSING", amount
            );
        }
        if (amount < 0L) {
            return new Assessment(
                Decision.REJECTED, "NEGATIVE_ORDER_AMOUNT", amount
            );
        }
        if (blank(order.orderStatus())) {
            return new Assessment(
                Decision.REJECTED, "REQUIRED_ORDER_STATUS_MISSING", amount
            );
        }
        if (order.customerType() != null
                && !Set.of("REGISTERED", "GUEST")
                    .contains(order.customerType())) {
            return new Assessment(
                Decision.REJECTED, "CUSTOMER_TYPE_NOT_ALLOWED", amount
            );
        }
        if (order.customerType() == null) {
            return new Assessment(
                Decision.UNDETERMINED, "CUSTOMER_TYPE_UNKNOWN", amount
            );
        }
        if ("REGISTERED".equals(order.customerType())
                && blank(order.customerId())) {
            return new Assessment(
                Decision.REJECTED, "REGISTERED_CUSTOMER_ID_MISSING", amount
            );
        }
        if (blank(order.sourceSystem()) || !referenceReady) {
            return new Assessment(
                Decision.UNDETERMINED, "STATUS_REFERENCE_NOT_READY", amount
            );
        }
        if (!approvedStatusCodes.contains(order.orderStatus())) {
            return new Assessment(
                Decision.REJECTED, "STATUS_CODE_NOT_APPROVED", amount
            );
        }
        return new Assessment(
            Decision.ACCEPTED, "CHECKED_RULES_PASSED", amount
        );
    }

    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }
}
```

**Giới hạn của ví dụ Java:**

- `approvedStatusCodes` đã được caller chọn theo **nguồn, phiên bản và ngày hiệu lực**; cờ `referenceReady` phải có chứng cứ manifest/watermark. Nếu chưa có chứng cứ, không được tự đặt `true` hoặc coi mã vắng mặt là sai.
- Đây là **quyết định tổng hợp ưu tiên nguyên nhân đầu tiên**. Trong hệ thống thật, nên trả **danh sách kết quả theo rule**, để một đơn vừa thiếu mã khách vừa sai trạng thái không bị che một lỗi.
- `RawOrder` chưa chứa ngày giao dịch; muốn kiểm version thực tế phải bổ sung `occurred_on`, parse **lịch hợp lệ** bằng `LocalDate.parse` với định dạng chặt chẽ và đưa vào key tra cứu code set.
- Hàm chỉ cho phép chuỗi nguyên dạng `"-123"` hoặc `"123"`. Nếu hợp đồng cho phép khoảng trắng hoặc dấu `+`, phải có quy tắc normalize/version rõ ràng; không tự cắt chuỗi hay đổi locale.
- `Long.parseLong` có thể báo lỗi với số quá lớn; đó là lỗi chuyển kiểu theo **kiểu đích đang chọn**, không nhất thiết có nghĩa nguồn sai nếu hợp đồng cho phép số lớn hơn. Khi ấy đổi kiểu thiết kế hoặc rule, không tự cắt số.
- Không kiểm được uniqueness, completeness toàn nguồn, tính chính xác từ chứng từ, mâu thuẫn liên bảng hoặc SLA chỉ qua một record. Những phép kiểm đó cần SQL tập dữ liệu, nguồn tham chiếu và giám sát riêng.

### 9.1. Thực hành ca kiểm thử

| Đầu vào | Dự kiến | Nguyên nhân |
| --- | --- | --- |
| `rawAmountMinor = "125000"`, status được duyệt, các trường bắt buộc đủ | `ACCEPTED` | Các rule được viết trong ví dụ đều đạt. |
| `rawAmountMinor = "-1"` | `REJECTED` | Parse được, nhưng tổng tiền âm. |
| `rawAmountMinor = "abc"` | `UNREADABLE` | Không phải chuỗi số nguyên theo hợp đồng. |
| `rawAmountMinor = "1e3"` | `UNREADABLE` | Ký pháp mũ bị hợp đồng ví dụ cấm. |
| `rawAmountMinor = null` | `REJECTED` | Trường số tiền bắt buộc bị thiếu, khác lỗi parse chữ `abc`. |
| `orderId = ""` với tiền hợp lệ | `REJECTED` | Mã đơn bắt buộc không hiện diện. |
| `customerType = REGISTERED`, `customerId = null` | `REJECTED` | Điều kiện bắt buộc mã khách. |
| `customerType = GUEST`, `customerId = null` và các rule khác đạt | `ACCEPTED` | Miễn mã khách đúng phạm vi; không miễn rule khác. |
| Tập mã chưa được xác minh sẵn sàng | `UNDETERMINED` | Thiếu bằng chứng về membership. |
| Mã ngoài tập đã xác nhận đầy đủ | `REJECTED` | Không thuộc allowed code set ở phạm vi được kiểm. |

### 9.2. Bổ sung parse ngày lịch chặt chẽ

Không chỉ dùng regex cho ngày. Java:

```java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;

public class StrictDateExample {
    static LocalDate parseEventDate(String raw) {
        try {
            return LocalDate.parse(raw, DateTimeFormatter.ISO_LOCAL_DATE);
        } catch (DateTimeParseException ex) {
            throw new IllegalArgumentException(
                "INVALID_CALENDAR_DATE: " + raw, ex
            );
        }
    }
}
```

`2026-02-30` không phải ngày lịch hợp lệ, cho nên không được tự “điều chỉnh” thành ngày tháng 3 rồi coi record đạt. Khi parser thất bại, nên ghi mã lỗi và giữ raw value có kiểm soát để sửa upstream.

## 10. Phân loại nguyên nhân và xử lý pipeline

| Loại phát hiện | Dữ liệu có đọc được không? | Bằng chứng cần có | Phản ứng hợp lý |
| --- | --- | --- | --- |
| JSON/CSV sai cú pháp hoặc kiểu số không parse được | Không ở tầng tương ứng | Raw payload, schema, parser version | Ghi `PARSE_ERROR`, cách ly, kiểm định dạng/nguồn; không coi là range `PASS`. |
| Thiếu trường bắt buộc | Có thể đọc record | Hợp đồng trường, phạm vi áp dụng | `FAIL` rule completeness, xử lý nguồn/cách ly. |
| Giá trị nằm ngoài khoảng đã xác nhận | Có | Cận, đơn vị, rule version, ngữ cảnh | `FAIL` rule validity; không ép về cận để “sửa” giả. |
| Mã ngoài tập cho phép đã được xác minh đầy đủ | Có | Code set, version, nguồn, thời gian hiệu lực | `FAIL`, đối soát producer và cập nhật có phê duyệt nếu chính sách đổi. |
| Không tìm thấy mã khi code set chưa đồng bộ | Có | Manifest/watermark tham chiếu | `INSUFFICIENT_DATA`, retry/recheck, giám sát readiness. |
| Trạng thái thuộc code set nhưng đi sai workflow | Có | Lịch sử sự kiện đầy đủ, thứ tự, chuyển trạng thái hợp lệ | `FAIL` rule workflow khi đã đủ bằng chứng. |
| Thanh toán chưa có đối soát vì nguồn đến muộn | Có | Mốc `as_of`, watermark, SLA | `INSUFFICIENT_DATA` của rule đối soát; có thể `FAIL` rule SLA riêng nếu quá hạn. |
| Bản ghi hoàn toàn không đến | Không có payload để parse | Manifest/danh sách khóa kỳ vọng | Rule completeness/freshness cấp batch, không tính là record `PASS`. |

**Nguyên tắc xử lý:** lưu bản gốc, trạng thái parse, `run_id`, `raw_row_id`, `rule_id`, phiên bản, `reason_code`, nguồn bằng chứng, thời gian, mức ảnh hưởng và chủ sở hữu. Nếu cần cách ly, phải có quy trình sửa tại nguồn hoặc xử lý lại **idempotent**. Đừng đẩy record không đọc được ra khỏi mẫu số rồi gọi phần còn lại là toàn bộ nguồn.

### 10.1. Bằng chứng của một kết quả

```yaml
run_id: "dq-20261210-1000"
batch_id: "orders-20261210-10"
raw_row_id: "ingest-raw-00428"
source_system: "WEB_A"
parse_status: "PARSED"
rule_id: "ORDER_AMOUNT_NON_NEGATIVE"
rule_version: "1.0"
rule_outcome: "FAIL"
reason_code: "NEGATIVE_ORDER_AMOUNT"
observed_value: "-500"
unit: "minor_currency_unit"
evaluated_at: "2026-12-10T10:00:00+07:00"
execution_status: "SUCCEEDED"
owner: "order-data-producer"
```

Đây là **định dạng minh họa**, không phải schema bắt buộc. Trong hệ thống thực tế, tránh lưu dữ liệu cá nhân hoặc raw payload nhạy cảm không cần thiết vào log; giữ nguyên liệu thô theo chính sách bảo mật và quyền truy cập.

### 10.2. Theo dõi báo sai và bỏ sót

Một rule quá nghiêm có thể **báo sai**:

- Chỉ cho phép `total_amount_minor > 0` trong khi đơn 0 đồng hợp lệ theo chính sách.
- Từ chối `RETURNED` vì local code set chưa được cập nhật đúng phiên bản.
- Cấm số âm cho **mọi** loại điều chỉnh, kể cả khoản hoàn tiền cho phép âm.

Một rule quá lỏng có thể **bỏ sót**:

- Chỉ cần parse thành công, không kiểm miền/ngoại lệ.
- Tự cho phép mọi mã trạng thái mới xuất hiện trong dữ liệu.
- Kiểm `NOT IN` nhưng bỏ qua `NULL` do SQL ba giá trị.
- Chỉ kiểm dòng đã nạp mà không kiểm mất cả nguồn/batch.

Khi có tập dữ liệu đã gán nhãn độc lập, tính `TP/FP/FN/TN`, **precision/recall**, nhưng chỉ trên các bản ghi có **đủ nhãn và đúng phạm vi**. Phải công bố số chưa được gán nhãn và độ bao phủ kiểm; không dùng precision của cảnh báo làm tỷ lệ dữ liệu đúng.

## 11. Bài thực hành

### Bài 1 — Phân biệt đọc được và hợp lệ

Với hợp đồng `total_amount_minor` là **số nguyên thập phân** của tổng tiền đơn, bắt buộc có giá trị và không âm:

| Raw value | Có chuyển kiểu được không? | Kết luận |
| --- | --- | --- |
| `"25000"` | Có | `PASS` về kiểu/range; còn cần rule khác. |
| `"-1"` | Có | `FAIL` về range; không âm. |
| `"0"` | Có | `PASS` về range nếu 0 được phép. |
| `"abc"` | Không | `PARSE_ERROR`; range chưa thể kiểm. |
| `"1e3"` | Không theo hợp đồng ví dụ | `PARSE_ERROR`, dù một thư viện số khác có thể hiểu. |
| `NULL` | Không có giá trị | `FAIL` của rule bắt buộc; range chưa thể kiểm. |
| `"999999999999999999999"` | Không trong kiểu `long` | `PARSE_ERROR` theo kiểu đích; kiểm xem schema nguồn có cho phép số lớn hơn không. |

**Câu hỏi:** Nếu thay kiểu đích từ `long` sang `BigInteger`, giá trị cuối có thể đọc được không? **Có**, với parser đúng, nhưng vẫn phải xét hợp đồng kiểu, giới hạn nghiệp vụ và khả năng lưu đích. Việc đổi kiểu làm thay đổi **khả năng parse**, không tự thay đổi quy tắc nghiệp vụ.

### Bài 2 — Xét code set và thời điểm

Nguồn `WEB_A` bổ sung mã `RETURNED` có hiệu lực từ **01/12/2026**. Đánh giá:

1. Đơn ngày 30/11/2026 mang mã `RETURNED`; bảng mã đã được xác nhận đầy đủ, không có hiệu lực hồi tố.
2. Đơn ngày 01/12/2026 mang mã `RETURNED`; đúng version hợp đồng.
3. Đơn ngày 05/12/2026 mang mã `RETURNED`; bảng tham chiếu local chưa đồng bộ.

**Đáp án:** (1) `FAIL` code-set rule; (2) `PASS` nếu các điều kiện khác đạt; (3) `INSUFFICIENT_DATA` về membership, cần bổ sung bằng chứng. Cả ba đều có thể đọc chuỗi `RETURNED` thành công.

### Bài 3 — Tính chỉ số đúng mẫu số

Manifest của một batch cho biết kỳ vọng **5.000** record. Hệ thống nhận **4.900**, trong đó 50 record không parse được. Trên **4.850** record đã parse có `ACCEPTED = 4.500`, `REJECTED = 200`, `UNDETERMINED = 150`.

Tính: arrival coverage, parse success rate, acceptance decision coverage, tỷ lệ chấp nhận trong nhóm đã quyết định và tỷ lệ rejected trên nhóm đã parse.

**Đáp án:**

```text
arrival_coverage  = 4,900 / 5,000 = 98.00%
parse_success_rate = 4,850 / 4,900 ≈ 98.98%
decision_coverage = (4,500 + 200) / 4,850 ≈ 96.91%
accepted_among_decided = 4,500 / 4,700 ≈ 95.74%
confirmed_reject_rate_on_parsed = 200 / 4,850 ≈ 4.12%
```

Không có quyền báo “95,74% của toàn bộ 5.000 record được nghiệp vụ chấp nhận”: còn 100 record chưa tới, 50 không parse được và 150 đang chờ bằng chứng.

### Bài 4 — Viết SQL/Java và phát hiện lỗi thiết kế

1. Thêm rule `ORDER_STATUS_REQUIRED` và rule `ORDER_STATUS_ALLOWED_SET` độc lập. Kiểm `NULL` và trạng thái lạ khi bảng mã đã/chưa sẵn sàng.
2. Thêm `occurred_on` vào Java `RawOrder` và parse bằng `LocalDate.parse` theo ISO; thử `2026-02-28` và `2026-02-30`.
3. Cài kiểm `customer_type = REGISTERED` thì `customer_id` bắt buộc; giữ `GUEST` ngoài phạm vi của rule mã khách.
4. Xây test bảo đảm **một record có thể có nhiều phát hiện**, thay vì chỉ trả nguyên nhân đầu tiên. Gắn `rule_id` và `reason_code` cho từng rule.
5. Giả lập một batch chỉ có JSON không parse được: kiểm xem dashboard có báo `parse_success_rate = 0%` và **không** báo “100% đơn đã parse đạt nghiệp vụ”.
6. Tạo bản ghi trạng thái `PAID` nhưng nguồn thanh toán chưa có watermark đủ. Đánh giá `INSUFFICIENT_DATA` chứ không tự `PASS` hoặc `FAIL` của rule đối soát.

### Bài 5 — Chọn phát biểu đúng

| Phát biểu | Đúng/Sai | Giải thích |
| --- | --- | --- |
| “JSON đúng cú pháp thì dữ liệu hợp lệ với nghiệp vụ.” | **Sai** | Có thể sai schema, khoảng, code set hoặc ngữ nghĩa. |
| “Một số âm có thể parse được thành số nguyên.” | **Đúng** | Parse được không chứng minh được chấp nhận ở trường đang xét. |
| “Regex ngày `YYYY-MM-DD` bảo đảm ngày lịch tồn tại.” | **Sai** | `2026-02-30` khớp hình dạng nhưng không phải ngày hợp lệ. |
| “Mã lạ trong code set chưa đồng bộ luôn là lỗi nghiệp vụ chắc chắn.” | **Sai** | Cần nguồn tham chiếu đầy đủ mới có kết luận. |
| “`NULL` trong trường bắt buộc có thể là `FAIL` của completeness.” | **Đúng** | Không phải mọi `NULL` đều chỉ là chờ. |
| “Có thể cho raw landing lưu record lỗi để điều tra nhưng từ chối ở curated.” | **Đúng** | Chấp nhận phụ thuộc **tầng và mục đích sử dụng**. |
| “Không thấy record sai trong bảng curated chứng minh ingest không làm mất record.” | **Sai** | Cần manifest, số đầu vào và nhóm bị loại. |
| “Cùng mã có thể được chấp nhận khác nhau theo nguồn và thời gian.” | **Đúng** | Tùy version/hiệu lực và chính sách được xác nhận. |

## 12. Ghi nhớ

- **Đọc được** là chuyện giải mã, cú pháp và chuyển kiểu; **được nghiệp vụ chấp nhận** đòi thỏa quy tắc về **miền, ngữ nghĩa, phạm vi, thời điểm và bằng chứng**. Hai khái niệm này không thể đánh đồng.
- Phải lưu riêng **lỗi parse**, **vi phạm schema/completeness/validity**, **trường hợp chưa đủ bằng chứng** và **trạng thái thực thi**. Đừng coi mất tham chiếu là bản ghi sai, hoặc coi record parse thành công là đạt.
- **Tỷ lệ parse**, **độ bao phủ ingest**, **tỷ lệ chấp nhận trong phần đã kết luận** và **độ bao phủ quyết định** có mẫu số khác nhau; số đẹp trên tập đã nạp không chứng minh toàn nguồn đầy đủ.
- Kết hợp **data profiling, SQL/Java, tập mã theo version, kiểm thử biên, bảng tham chiếu có watermark, cách ly, xử lý lại và giám sát pipeline**. Sau khi dữ liệu đọc được và thỏa rule validity, vẫn phải kiểm accuracy, consistency, uniqueness, completeness và timeliness theo mục đích sử dụng.
