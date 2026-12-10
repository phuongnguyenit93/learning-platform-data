# Quản lý ngoại lệ hợp lệ mà không nới lỏng toàn bộ quy tắc

**Chương:** Tính hợp lệ  
**Module:** `DATA_QUALITY`

Một nhóm phát hiện 250 mã đơn hàng có dạng `LG-123456` trong khi quy tắc hiện tại yêu cầu `ORD-12345678`. Nếu mở rộng regex thành `.*` hoặc cho phép mọi mã bắt đầu bằng chữ, số lỗi trên dashboard sẽ giảm nhanh nhưng hệ thống cũng bắt đầu chấp nhận **những mã thực sự không hợp lệ**. Nếu chặn toàn bộ 250 dòng, trong khi nguồn POS phiên bản cũ vẫn được hợp đồng cho phép gửi mã legacy trong giai đoạn chuyển đổi, hệ thống lại loại sai dữ liệu hợp lệ.

Cách giải quyết không phải “nghiêm ngặt tuyệt đối” hay “nới lỏng cho tất cả”, mà là **thiết kế ngoại lệ có điều kiện, có căn cứ, giới hạn được phạm vi và có thể kiểm chứng lại**. Một biến thể hợp lệ theo hợp đồng được đánh giá là **đạt theo nhánh chính sách phù hợp**; một bản ghi thực sự sai nhưng được chấp nhận tạm thời theo quyết định quản trị là **miễn trừ**, và không được gọi là dữ liệu đã đạt.

Bài học này hướng dẫn quản lý ngoại lệ của **tính hợp lệ (validity)** trong module `DATA_QUALITY`: từ data profiling, thiết kế hợp đồng quy tắc, chỉ số theo mẫu số, SQL/Java, lưu bằng chứng đến giám sát pipeline và xử lý bản ghi lỗi. Các chiều **đầy đủ, chính xác, nhất quán, duy nhất và kịp thời** vẫn phải được kiểm tra riêng; một giá trị đúng định dạng không chứng minh dữ liệu đúng ở các chiều đó.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **biến thể hợp lệ** (*valid policy variant*), **không áp dụng** (*not applicable*), **miễn trừ tạm thời** (*waiver*) và **bất thường chưa được xác minh**.
2. Xác định ngoại lệ bằng **đối tượng, nguồn, phiên bản schema, loại nghiệp vụ, mốc thời gian và bằng chứng** thay vì một điều kiện quá rộng.
3. Thiết kế chính sách **mặc định nghiêm ngặt, chỉ chấp nhận đúng ngoại lệ đã duyệt**, có bộ ca kiểm thử tích cực và tiêu cực.
4. Đo tỷ lệ theo **mẫu chuẩn**, **nhánh hợp lệ được duyệt**, **không đạt**, **được miễn trừ**, và **chưa xác định ngữ cảnh** với mẫu số nhất quán.
5. Thực hành SQL và Java để áp dụng chính sách, ghi lý do kết quả, phát hiện việc sử dụng ngoại lệ sai phạm vi và quản trị hết hạn.
6. Đề xuất hành động xử lý, giám sát xu hướng, kế hoạch bỏ định dạng legacy và quy trình mở lại kiểm tra sau khi có thay đổi hợp đồng.

## 1. Vì sao không nên nới lỏng quy tắc toàn hệ thống?

Giả sử mã tham chiếu đơn hàng `order_ref` theo hợp đồng chính là:

~~~regex
^ORD-[0-9]{8}$
~~~

Mã có tiền tố `ORD-` và đúng tám chữ số ASCII. Nhưng một connector POS phiên bản cũ gửi mã dạng:

~~~regex
^LG-[0-9]{6}$
~~~

Hai định dạng không tự động đúng hoặc sai. Câu hỏi quan trọng là **nguồn nào được phép gửi loại mã nào, trong giai đoạn nào và phiên bản hợp đồng nào**. Nếu POS cũ được duyệt gửi mã legacy trong một khoảng xác định, đó là **nhánh hợp lệ có điều kiện**. Nếu một API mới bất ngờ gửi `LG-123456`, chính mẫu đó phải **không đạt** ở nguồn API.

| Dữ liệu và ngữ cảnh | Kết luận theo chính sách ví dụ |
| --- | --- |
| API_V2 gửi `ORD-12345678` | **PASS_STANDARD**: phù hợp mẫu chuẩn. |
| POS_LEGACY, tenant A, schema v1 gửi `LG-123456` trong cửa sổ đã duyệt | **PASS_APPROVED_VARIANT**: biến thể hợp lệ cho đúng nhóm. |
| API_V2 gửi `LG-123456` | **FAIL_PATTERN**: không có nhánh legacy cho API_V2. |
| POS_LEGACY v2 gửi `LG-123456` | **FAIL_PATTERN**: schema v2 không được hưởng ngoại lệ dành cho v1. |
| POS_LEGACY v1 gửi `LG-123456` ngoài thời hạn được phép tiếp nhận | **FAIL_PATTERN** hoặc sự cố vi phạm thời hạn theo chính sách. |
| Đơn thiếu `order_ref` | **MISSING**: lỗi đầy đủ trường, không phải ngoại lệ mẫu. |
| Thiếu nguồn/phiên bản để quyết định nhánh | **UNKNOWN_CONTEXT**: chưa đủ căn cứ; không tự coi là hợp lệ. |

Regex dạng `^(ORD-[0-9]{8}|LG-[0-9]{6})$` nếu được dùng **cho mọi nguồn, mọi thời gian**, đã loại bỏ chính điều kiện giúp xác định định dạng legacy có được phép hay không. Tỷ lệ PASS tăng nhưng ý nghĩa chất lượng bị suy giảm.

### Tách “được phép theo hợp đồng” khỏi “được tha lỗi”

| Tình huống | Ý nghĩa | Trạng thái nên dùng |
| --- | --- | --- |
| Nguồn được hợp đồng cho phép dùng định dạng legacy theo ngữ cảnh xác nhận | **Hợp lệ thực sự** theo nhánh chính sách được duyệt. | `PASS_APPROVED_VARIANT` |
| Một trường không bắt buộc với loại giao dịch cụ thể | Quy tắc này **không áp dụng**; bản ghi vẫn chịu quy tắc khác. | `NOT_APPLICABLE` |
| Giá trị sai hợp đồng nhưng nghiệp vụ chấp nhận rủi ro tạm thời theo một hồ sơ | Vẫn là giá trị **vi phạm**, chỉ có quyết định chấp nhận sai lệch. | `EXEMPTED` |
| Giá trị lạ mới thấy trong data profiling, chưa rõ hợp đồng | Dấu hiệu cần xác minh, **chưa được phép tự công nhận là hợp lệ**. | `FAIL_PATTERN` hoặc `NEEDS_VALIDATION` theo giai đoạn khảo sát |
| Không thể xác định nguồn/loại giao dịch/phiên bản | Không đủ ngữ cảnh đánh giá quy tắc. | `UNKNOWN_CONTEXT` |
| Công cụ/lookup chính sách không sẵn sàng | Không kiểm tra được, **không có bằng chứng PASS**. | `CHECK_ERROR` |

Không dùng tên trạng thái `EXEMPTED` cho một trường hợp vốn **hợp lệ theo hợp đồng**; cũng không dùng `PASS_APPROVED_VARIANT` cho dữ liệu sai chỉ vì một người đồng ý tiếp tục dùng tạm.

## 2. Thiết kế theo hai lớp: quy tắc chuẩn và nhánh hợp lệ hẹp

Một cách cấu trúc dễ kiểm toán:

1. **Quy tắc chuẩn** áp dụng cho quần thể được xác định rõ, ví dụ `order_ref` phải là `ORD-` + tám chữ số.
2. **Nhánh biến thể** áp dụng **chỉ khi tất cả điều kiện ngữ cảnh khớp**: tenant, nguồn, channel, schema version, loại sự kiện và khoảng thời gian.
3. **Quy tắc xác minh ngữ cảnh** bảo đảm những thuộc tính quyết định nhánh thực sự có mặt và hợp lệ.
4. **Cơ chế miễn trừ riêng** cho dữ liệu không đạt, có thẩm quyền phê duyệt, lý do, thời hạn và kế hoạch khắc phục.
5. **Kết quả được phân loại** để biết bản ghi đạt bằng quy tắc chuẩn hay ngoại lệ, thay vì lưu một Boolean `is_valid` duy nhất.

### 2.1. Ví dụ hồ sơ nhánh legacy

Giả sử chỉ có một nhánh legacy được nghiệp vụ phê duyệt:

| Thuộc tính | Giá trị minh họa | Ý nghĩa |
| --- | --- | --- |
| `policy_id` | `LEGACY-ORDER-REF-001` | ID duy nhất của nhánh chính sách. |
| `rule_id` / `rule_version` | `VAL-ORDER-REF-01 / v1.2` | Nhánh gắn với phiên bản quy tắc cụ thể. |
| `tenant_id` | `A` | Không áp dụng cho tenant B. |
| `source_system` | `POS_LEGACY` | Không áp dụng cho nguồn `API_V2`. |
| `schema_version` | `1` | Chỉ khi thông điệp đúng phiên bản 1. |
| `channel` | `STORE` | Không áp dụng cho kênh WEB hoặc MOBILE. |
| `allowed_pattern` | `^LG-[0-9]{6}$` | Định dạng được duyệt, **không phải `.*`**. |
| `event_from` | `2026-10-01 00:00:00+07` | Sự kiện bắt đầu được thuộc nhánh. |
| `event_until` | `2026-12-01 00:00:00+07` | Mốc cuối **không bao gồm** của sự kiện được phép. |
| `ingest_before` | `2026-12-03 00:00:00+07` | Hạn cuối nhận nạp bù cho nhánh; không bao gồm. |
| `status` | `APPROVED` | Đã được phê duyệt, không ở trạng thái nháp. |
| `approved_by` / `evidence_ref` | Data Owner / mã hợp đồng nguồn | Có người và căn cứ kiểm chứng được. |
| `replacement_plan` | Chuyển connector lên v2, đo giảm dần tỷ lệ LG | Có kế hoạch kết thúc định dạng cũ. |

Tất cả giá trị, mốc thời gian và mẫu ký tự trong bài là **dữ liệu minh họa**, không phải chính sách có hiệu lực cho một hệ thống thực. Khi triển khai, chủ sở hữu hợp đồng nguồn phải xác nhận.

### 2.2. Điều kiện áp dụng gồm nhiều yếu tố — phải đồng thời đúng

Gọi \(x\) là một bản ghi đã kiểm tra đủ ngữ cảnh. Điều kiện chấp nhận:

\[
\operatorname{Accepted}(x)
= \operatorname{MatchesStandard}(x)
\ \lor\
\bigl(\operatorname{InApprovedCohort}(x)
\land\operatorname{WithinEventWindow}(x)
\land\operatorname{WithinIngestCutoff}(x)
\land\operatorname{MatchesLegacy}(x)\bigr).
\]

Trong đó:

- `MatchesStandard` **không** phụ thuộc vào nguồn: mã đúng định dạng chuẩn đạt.
- `InApprovedCohort` yêu cầu đủ tenant, nguồn, schema version và channel theo hồ sơ.
- `WithinEventWindow` dùng **thời gian phát sinh sự kiện** đã đủ tin cậy.
- `WithinIngestCutoff` dùng **thời điểm được hệ thống tiếp nhận** để giới hạn nạp bù.
- `MatchesLegacy` vẫn là một kiểm tra định dạng **chặt chẽ**; không được bỏ qua vì nguồn thuộc nhóm legacy.

Chỉ cần thiếu **một điều kiện** thì không thể áp dụng nhánh. Nếu thuộc tính ngữ cảnh chưa xác thực, phải xử lý `UNKNOWN_CONTEXT` hoặc rule kiểm tra ngữ cảnh riêng; không suy luận theo tên file hay prefix của mã.

### 2.3. Có nên suy nguồn từ mẫu dữ liệu?

**Không.** Mã `LG-123456` trông như legacy **không chứng minh** nó xuất phát từ POS_LEGACY. Nếu pipeline tự gắn nhãn `source_system='POS_LEGACY'` chỉ dựa vào prefix `LG-`, dữ liệu giả hoặc sai có thể tự “được cấp quyền” hưởng ngoại lệ.

Thuộc tính áp dụng chính sách phải đến từ **metadata có thẩm quyền** (định danh connector, tenant, schema registry, hợp đồng vận chuyển), được kiểm tra độc lập với giá trị cần đánh giá. Nên kiểm tra chéo `schema_version` và nguồn, ghi lỗi khi không khớp.

## 3. Quy trình chấp nhận một ngoại lệ hợp lệ

Một giá trị lạ xuất hiện trong profiling **chưa đủ** để bổ sung ngay vào tập được phép. Quy trình minh họa:

| Bước | Câu hỏi phải trả lời | Bằng chứng đầu ra |
| --- | --- | --- |
| **1. Phát hiện** | Giá trị lệch nằm ở trường nào, bao nhiêu dòng, nguồn nào, bắt đầu lúc nào? | Thống kê số lượng/tỷ lệ theo nhóm, mẫu đã che dữ liệu nhạy cảm. |
| **2. Xác minh hợp đồng** | Nguồn có thực sự được phép gửi mẫu này? Tại thời điểm nào? | Hợp đồng API/schema, changelog, xác nhận của Data Owner/nguồn. |
| **3. Xác định phạm vi** | Chỉ tenant/source/schema/event type nào? Có giới hạn thời gian không? | Điều kiện áp dụng kiểm chứng được và ví dụ phản chứng. |
| **4. Đánh giá rủi ro** | Mẫu có gây nhầm ID, trùng, không đối soát được hoặc ảnh hưởng downstream không? | Phân tích tác động và severity; quyết định chấp nhận hay chặn. |
| **5. Phê duyệt và version** | Ai có quyền duyệt, chính sách áp dụng từ khi nào? | `policy_id`, `rule_version`, người phê duyệt, mốc hiệu lực, bằng chứng. |
| **6. Test phạm vi** | Có nhận đúng mẫu được phép và từ chối giá trị ngoài phạm vi không? | Test case tích cực, tiêu cực, ranh giới thời gian và nhiều nguồn. |
| **7. Triển khai và quan sát** | Tỷ lệ dùng nhánh legacy có tăng bất thường, có bị sử dụng ngoài nhóm không? | Metrics, dashboard, log policy match, cảnh báo. |
| **8. Kết thúc nhánh** | Khi nguồn nâng cấp, làm sao ngừng nhận mã mới mà vẫn giải thích dữ liệu cũ? | Kế hoạch migration, mốc dừng, quy tắc versioned và dữ liệu lịch sử. |

Một đề xuất ngoại lệ nên được **từ chối** nếu không có hợp đồng/đầu mối sở hữu xác minh, không thể giới hạn phạm vi, hoặc gây rủi ro lớn đến đối soát định danh. Khi có yêu cầu cấp bách, xử lý bằng **miễn trừ rủi ro có kiểm soát**, không giả vờ rằng quy tắc gốc đã được đáp ứng.

### Biến thể có hiệu lực theo ngày sự kiện hay ngày đánh giá?

Phải tách hai câu hỏi:

1. **Giá trị hợp lệ tại thời điểm dữ liệu được tạo ra không?** Có thể xác định bằng `event_at` và phiên bản hợp đồng áp dụng lúc đó. Một đơn legacy hợp lệ vào tháng 11 **không tự trở thành sai về lịch sử** khi hệ thống chuyển sang v2 vào tháng 12.
2. **Pipeline có còn được phép nhận hoặc xuất bản bản ghi legacy mới không?** Có thể bị giới hạn bởi `ingested_at`, `ready_at` hoặc một mốc chốt đã được phê duyệt.

Trong ví dụ, nhánh chỉ áp dụng khi **event_at thuộc tháng 10–11** và **ingested_at trước ngày 03/12**. Một bản ghi được nạp lại sau mốc này có thể được giữ để đối soát lịch sử nhưng phải đi vào **luồng backfill được kiểm soát**, không tự lọt qua kiểm tra tiếp nhận thông thường. Khi tái chạy ở thời điểm khác, phải công bố **policy version, input snapshot và cách xử lý backfill** để tránh kết quả thay đổi không giải thích được.

## 4. Miễn trừ cho lỗi thực sự phải tách khỏi biến thể hợp lệ

Giả sử 20 đơn trong đợt migration có mã `order_ref` không khớp **cả chuẩn mới lẫn mẫu legacy**, nhưng nguồn có bảng đối chiếu giúp truy vết tạm thời. Nếu người có thẩm quyền cho phép đưa chúng vào một báo cáo nội bộ có cảnh báo, trạng thái phải là **EXEMPTED**, không phải `PASS_APPROVED_VARIANT`.

| Đặc điểm | Biến thể hợp lệ | Miễn trừ lỗi |
| --- | --- | --- |
| Bản chất | Tuân thủ **một nhánh hợp đồng** được duyệt. | Vi phạm hợp đồng, có quyết định chấp nhận rủi ro. |
| Kết quả chất lượng | `PASS_APPROVED_VARIANT`. | `EXEMPTED`; **không tính là PASS**. |
| Phạm vi | Có thể là nhóm sự kiện hợp lệ theo nguồn/schema/kỳ. | Nên **hẹp nhất có thể**: ID, batch, tenant, trường, rule. |
| Yêu cầu bằng chứng | Hợp đồng nhánh, owner, quy tắc versioned. | Ticket sai lệch, rủi ro, phê duyệt, biện pháp bù, thời hạn, kế hoạch sửa. |
| Khi hết thời hạn | Không nhận thêm bản ghi mới theo nhánh; giữ lịch sử hợp lệ. | Ngừng miễn trừ, đánh giá lại lỗi chưa sửa và chặn/cách ly phù hợp. |

Miễn trừ theo **toàn bộ tenant không giới hạn thời gian** có thể biến lỗi kéo dài thành trạng thái bình thường. Nếu thực sự có một loại nghiệp vụ hợp lệ lâu dài, cần **sửa hợp đồng và thêm nhánh quy tắc đúng bản chất** thay vì gia hạn waiver vô hạn.

**Lưu ý:** hồ sơ waiver có thể không được phép dùng ở những điểm kiểm soát bắt buộc như ghi tiền, đối soát thanh toán hoặc các yêu cầu tuân thủ trọng yếu. Quyền phê duyệt phải phù hợp hậu quả và không được dùng miễn trừ để bỏ qua ràng buộc mà chủ sở hữu không có thẩm quyền thay đổi.

## 5. Mô hình kết quả và mẫu số để không “làm đẹp” chỉ số

Đề xuất lưu kết quả với nhãn chi tiết:

| Kết quả | Nghĩa | Thuộc tập đã áp dụng quy tắc? | Tính là đạt? |
| --- | --- | --- | --- |
| `PASS_STANDARD` | Có giá trị, khớp định dạng chuẩn. | Có | Có |
| `PASS_APPROVED_VARIANT` | Có giá trị, khớp nhánh legacy và toàn bộ điều kiện đã duyệt. | Có | Có, nhưng báo riêng |
| `MISSING` | Trường bắt buộc rỗng/thiếu. | Có | Không |
| `FAIL_PATTERN` | Giá trị hiện diện nhưng không khớp bất kỳ nhánh hợp lệ nào. | Có | Không |
| `EXEMPTED` | Vẫn vi phạm nhưng có waiver hợp lệ; xử lý rủi ro riêng. | Có | **Không** |
| `NOT_APPLICABLE` | Bản ghi không chịu yêu cầu của rule này. | Không | Không |
| `UNKNOWN_CONTEXT` | Chưa đủ ngữ cảnh xác định nhánh/phạm vi. | Chưa kết luận | Không |
| `CHECK_ERROR` | Kiểm tra không thực hiện được. | Chưa xác minh | Không |

**Ví dụ số liệu giả định:** trong 10.000 lần tiếp nhận thuộc phạm vi, có:

| Trạng thái | Số dòng | Giải thích |
| --- | ---: | --- |
| `PASS_STANDARD` | 9.300 | Đúng mẫu chuẩn. |
| `PASS_APPROVED_VARIANT` | 250 | Đúng mẫu legacy **và** đúng nguồn/version/cửa sổ được duyệt. |
| `MISSING` | 120 | Không có mã. |
| `FAIL_PATTERN` | 180 | Có mã nhưng không đáp ứng nhánh nào. |
| `EXEMPTED` | 50 | Có vi phạm, được miễn trừ theo ID/hồ sơ cụ thể. |
| `UNKNOWN_CONTEXT` | 100 | Không xác định được nguồn/schema/kỳ đánh giá. |
| **Tổng** | **10.000** | Chưa có `CHECK_ERROR` hay `NOT_APPLICABLE` trong mẫu này. |

Tập có nghĩa vụ áp dụng và đủ ngữ cảnh: \(A = 9.300+250+120+180+50 = 9.900\). Khi đó:

\[
\begin{aligned}
\text{Tỷ lệ đúng mẫu chuẩn trên tập áp dụng}
  &= 9.300/9.900 \approx 93{,}94\%,\\
\text{Tỷ lệ hợp lệ theo chính sách đã duyệt}
  &= (9.300+250)/9.900 \approx 96{,}46\%,\\
\text{Tỷ lệ vi phạm không miễn trừ}
  &= (120+180)/9.900 \approx 3{,}03\%,\\
\text{Tỷ lệ được miễn trừ}
  &= 50/9.900 \approx 0{,}51\%.
\end{aligned}
\]

- **250** biến thể legacy là **hợp lệ**, không bị tính vào vi phạm nếu đúng hợp đồng.
- **50** waiver **không** được cộng vào số PASS. Nếu muốn theo dõi “tỷ lệ được phép xử lý về vận hành”, phải đặt tên chỉ số **riêng** và ghi rõ phần rủi ro chấp nhận; không gọi đó là chất lượng đạt.
- **100** bản ghi `UNKNOWN_CONTEXT` = 1% tổng quan sát; không được bỏ qua khi báo cáo độ bao phủ phép đo.
- Nếu muốn chỉ đo **mức độ tuân thủ mẫu chuẩn mới**, chỉ số 93,94% là hữu ích cho kế hoạch migration, nhưng không phải tỷ lệ “lỗi validity”, bởi 250 legacy là biến thể được chấp nhận.
- Các số `MISSING`, `FAIL_PATTERN` và `EXEMPTED` không thể cộng với lỗi của các rule khác để suy ra số **bản ghi lỗi phân biệt**; một bản ghi có thể vi phạm nhiều chiều chất lượng.

### Đo theo nhóm để phát hiện ngoại lệ bị lạm dụng

Theo dõi `PASS_APPROVED_VARIANT` và `EXEMPTED` theo **tenant × source × schema_version × giờ**, bên cạnh số lượng tuyệt đối và mẫu số. Tỷ lệ legacy giảm ở POS_LEGACY có thể phản ánh lộ trình chuyển đổi tốt; nhưng cũng có thể do nguồn POS ngừng gửi dữ liệu. Phải đo thêm số lượng sự kiện kỳ vọng và tỷ lệ completeness, không chỉ quan sát tỷ lệ nhánh legacy.

Nếu `PASS_APPROVED_VARIANT` xuất hiện ở một source **không được duyệt**, không chỉ điều chỉnh ngưỡng cảnh báo: phải kiểm tra **việc thực thi điều kiện áp dụng**, data lineage và tính tin cậy của metadata nguồn.

## 6. Thực hành SQL PostgreSQL: giữ điều kiện chuẩn và nhánh legacy riêng

Giả sử bảng sự kiện thô có **một dòng cho mỗi lần tiếp nhận vật lý**, có thể bao gồm retry:

~~~text
raw_order_events(
    ingest_id BIGINT PRIMARY KEY,
    tenant_id TEXT,
    source_system TEXT,
    schema_version TEXT,
    channel TEXT,
    event_id TEXT,
    order_ref TEXT,
    event_at TIMESTAMPTZ,
    ingested_at TIMESTAMPTZ NOT NULL
)

approved_format_policies(
    policy_id TEXT,
    rule_id TEXT,
    rule_version TEXT,
    tenant_id TEXT,
    source_system TEXT,
    schema_version TEXT,
    channel TEXT,
    kind TEXT,             -- LEGACY_ORDER_REF
    status TEXT,           -- APPROVED, DRAFT, REVOKED
    approved_by TEXT,
    approved_at TIMESTAMPTZ,
    evidence_ref TEXT,
    event_from TIMESTAMPTZ,
    event_until TIMESTAMPTZ,
    ingest_before TIMESTAMPTZ
)
~~~

**Quy ước đo minh họa:** lần tiếp nhận có `ingested_at` trong **[01/11/2026 00:00, 02/11/2026 00:00), UTC+07**; chốt dữ liệu chính sách ở `as_of = 02/11/2026 06:00+07`. Quy tắc `VAL-ORDER-REF-01 / v1.2` yêu cầu `order_ref` có mặt trên mọi dòng của tập này. Các trường ngữ cảnh phải có mặt và đáng tin cậy; nếu thiếu, kết quả là `UNKNOWN_CONTEXT`.

### 6.1. Phân loại theo nhánh chính sách có bằng chứng

~~~sql
WITH params AS (
    SELECT TIMESTAMPTZ '2026-11-02 06:00:00+07' AS as_of
),
scoped AS (
    SELECT r.*, p.as_of
    FROM raw_order_events AS r
    CROSS JOIN params AS p
    WHERE r.ingested_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND r.ingested_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07'
),
classified AS (
    SELECT
        r.ingest_id,
        r.tenant_id,
        r.source_system,
        r.schema_version,
        CASE
            WHEN r.order_ref IS NULL
              OR BTRIM(r.order_ref) = ''
                THEN 'MISSING'
            WHEN r.tenant_id IS NULL OR BTRIM(r.tenant_id) = ''
              OR r.source_system IS NULL OR BTRIM(r.source_system) = ''
              OR r.schema_version IS NULL
              OR BTRIM(r.schema_version) = ''
              OR r.channel IS NULL OR BTRIM(r.channel) = ''
              OR r.event_at IS NULL
                THEN 'UNKNOWN_CONTEXT'
            WHEN r.order_ref ~ '^ORD-[0-9]{8}$'
                THEN 'PASS_STANDARD'
            WHEN r.order_ref ~ '^LG-[0-9]{6}$'
             AND EXISTS (
                SELECT 1
                FROM approved_format_policies AS p
                WHERE p.rule_id = 'VAL-ORDER-REF-01'
                  AND p.rule_version = 'v1.2'
                  AND p.kind = 'LEGACY_ORDER_REF'
                  AND p.status = 'APPROVED'
                  AND p.tenant_id = r.tenant_id
                  AND p.source_system = r.source_system
                  AND p.schema_version = r.schema_version
                  AND p.channel = r.channel
                  AND p.approved_by IS NOT NULL
                  AND BTRIM(p.approved_by) <> ''
                  AND p.evidence_ref IS NOT NULL
                  AND BTRIM(p.evidence_ref) <> ''
                  AND p.approved_at <= r.as_of
                  AND p.event_from <= r.event_at
                  AND r.event_at < p.event_until
                  AND r.ingested_at < p.ingest_before
             )
                THEN 'PASS_APPROVED_VARIANT'
            ELSE 'FAIL_PATTERN'
        END AS result
    FROM scoped AS r
)
SELECT
    COALESCE(NULLIF(BTRIM(source_system), ''),
             '__MISSING_SOURCE__') AS source_group,
    COALESCE(NULLIF(BTRIM(schema_version), ''),
             '__MISSING_SCHEMA__') AS schema_group,
    result,
    COUNT(*) AS received_rows
FROM classified
GROUP BY
    COALESCE(NULLIF(BTRIM(source_system), ''),
             '__MISSING_SOURCE__'),
    COALESCE(NULLIF(BTRIM(schema_version), ''),
             '__MISSING_SCHEMA__'),
    result
ORDER BY source_group, schema_group, result;
~~~

**Những điểm quan trọng:**

- Nhánh chuẩn và nhánh legacy **dùng hai regex rõ ràng**. Legacy chỉ thành PASS khi `EXISTS` tìm được **hồ sơ APPROVED đúng ngữ cảnh**; không có hồ sơ thì trả `FAIL_PATTERN`.
- `EXISTS` không nhân số dòng vì nhiều bản ghi policy trùng phạm vi, nhưng **các policy chồng lấn** vẫn là lỗi quản trị và cần kiểm tra riêng.
- `BTRIM` chỉ nhận diện chuỗi toàn khoảng trắng cho `MISSING` hoặc ngữ cảnh thiếu; **không tự trim mã khi kiểm tra regex**. Mã `' ORD-12345678'` không khớp vì raw chứa khoảng trắng.
- Nhánh `MISSING` được xét trước `UNKNOWN_CONTEXT` để vẫn đếm được thiếu mã khi metadata nguồn bị lỗi; phải có **rule độc lập** kiểm tra completeness của tenant/source/schema/event_at.
- Số lượng trong ví dụ dùng **lần tiếp nhận vật lý**, không phải số sự kiện logic: bản ghi được gửi lặp có thể tăng cả tử và mẫu số. Đo theo sự kiện logic cần khóa `(tenant_id, source_system, event_id)` và chiến lược xử lý retry/xung đột đã được phê duyệt.
- Chính sách cần được đọc từ **snapshot/version có thể tái lập**. Một bảng `approved_format_policies` chỉ lưu trạng thái hiện tại sẽ không tự chứng minh hồ sơ đó đã ở trạng thái `APPROVED` tại `as_of` trong lịch sử nếu hồ sơ từng bị sửa đè.
- Các giả định về timestamp và việc xác thực metadata phải được kiểm tra ở tầng tiếp nhận. `ingested_at NOT NULL` là một hợp đồng ví dụ; dữ liệu không bao giờ vào bảng phải được đối soát với nguồn/manifest, không thể thấy từ truy vấn này.

### 6.2. Tách tỷ lệ “đúng chuẩn” và “hợp lệ theo chính sách”

**Dùng lại nguyên ba CTE `params`, `scoped` và `classified` của truy vấn trên**, thay câu `SELECT` cuối thành:

~~~sql
SELECT
    COALESCE(NULLIF(BTRIM(source_system), ''),
             '__MISSING_SOURCE__') AS source_group,
    COUNT(*) AS observed_receipts,
    COUNT(*) FILTER (
        WHERE result = 'PASS_STANDARD'
    ) AS standard_pass,
    COUNT(*) FILTER (
        WHERE result = 'PASS_APPROVED_VARIANT'
    ) AS approved_variant_pass,
    COUNT(*) FILTER (WHERE result = 'MISSING') AS missing_count,
    COUNT(*) FILTER (
        WHERE result = 'FAIL_PATTERN'
    ) AS fail_pattern_count,
    COUNT(*) FILTER (
        WHERE result = 'UNKNOWN_CONTEXT'
    ) AS unknown_count,
    COUNT(*) FILTER (
        WHERE result <> 'UNKNOWN_CONTEXT'
    ) AS known_context_count,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE result IN (
                'PASS_STANDARD', 'PASS_APPROVED_VARIANT'
            )
        )
        / NULLIF(
            COUNT(*) FILTER (
                WHERE result <> 'UNKNOWN_CONTEXT'
            ), 0
        ), 2
    ) AS policy_valid_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE result = 'PASS_STANDARD'
        )
        / NULLIF(
            COUNT(*) FILTER (
                WHERE result <> 'UNKNOWN_CONTEXT'
            ), 0
        ), 2
    ) AS standard_only_pct
FROM classified
GROUP BY COALESCE(NULLIF(BTRIM(source_system), ''),
                  '__MISSING_SOURCE__')
ORDER BY observed_receipts DESC;
~~~

**Cách diễn giải:** `policy_valid_pct` đếm cả nhánh chuẩn và biến thể đã duyệt; `standard_only_pct` chỉ cho biết tỷ lệ đạt chuẩn mới để theo dõi migration. Báo cả `approved_variant_pass` và `unknown_count`. Dòng có `known_context_count = 0` trả tỷ lệ `NULL`, không phải 100% đạt.

Ở truy vấn mẫu, `MISSING` được xếp vào nhóm cần áp dụng dù ngữ cảnh còn thiếu; vì vậy `known_context_count` thực chất là **tập đã có kết luận kết quả cho quy tắc**, không khẳng định tất cả metadata trong nhóm đó đầy đủ. Khi tính riêng *tỷ lệ đạt trên tập có đủ ngữ cảnh xác nhận*, nên lưu thêm cờ `context_known` trong CTE để có mẫu số chính xác thay vì suy từ nhãn kết quả. Không so hai kỳ có định nghĩa mẫu số khác nhau.

### 6.3. Kiểm tra chính sách cấp quyền quá rộng hoặc sai cấu trúc

Policy registry phải được kiểm tra **như một dataset chất lượng dữ liệu**. Truy vấn sau phát hiện hồ sơ legacy thiếu các điều kiện quan trọng:

~~~sql
SELECT
    policy_id, rule_id, rule_version, status,
    CASE
        WHEN rule_id IS DISTINCT FROM 'VAL-ORDER-REF-01'
          OR rule_version IS DISTINCT FROM 'v1.2'
            THEN 'WRONG_RULE_OR_VERSION'
        WHEN NULLIF(BTRIM(tenant_id), '') IS NULL
          OR NULLIF(BTRIM(source_system), '') IS NULL
          OR NULLIF(BTRIM(schema_version), '') IS NULL
          OR NULLIF(BTRIM(channel), '') IS NULL
            THEN 'SCOPE_MISSING'
        WHEN NULLIF(BTRIM(approved_by), '') IS NULL
          OR NULLIF(BTRIM(evidence_ref), '') IS NULL
          OR approved_at IS NULL
            THEN 'APPROVAL_EVIDENCE_MISSING'
        WHEN event_from IS NULL OR event_until IS NULL
          OR ingest_before IS NULL
          OR event_from >= event_until
            THEN 'INVALID_TIME_BOUNDARY'
        ELSE 'REVIEW_REQUIRED'
    END AS finding
FROM approved_format_policies
WHERE kind = 'LEGACY_ORDER_REF'
  AND status = 'APPROVED'
  AND (
       rule_id IS DISTINCT FROM 'VAL-ORDER-REF-01'
    OR rule_version IS DISTINCT FROM 'v1.2'
    OR NULLIF(BTRIM(tenant_id), '') IS NULL
    OR NULLIF(BTRIM(source_system), '') IS NULL
    OR NULLIF(BTRIM(schema_version), '') IS NULL
    OR NULLIF(BTRIM(channel), '') IS NULL
    OR NULLIF(BTRIM(approved_by), '') IS NULL
    OR NULLIF(BTRIM(evidence_ref), '') IS NULL
    OR approved_at IS NULL
    OR event_from IS NULL OR event_until IS NULL
    OR ingest_before IS NULL
    OR event_from >= event_until
  );
~~~

Truy vấn chỉ kiểm tra **độ đầy đủ và cấu trúc tối thiểu**, chưa kiểm tra quyền người phê duyệt, tính đúng của evidence, xung đột nhiều policy hoặc việc mở nhánh legacy rộng hơn hợp đồng nguồn. Các kiểm tra đó phải được làm bằng quy tắc quản trị và đối chiếu với chủ sở hữu dữ liệu.

Không lưu regex tùy ý do input người dùng cung cấp rồi chạy ngay ở pipeline. Mẫu được phép phải nằm trong **registry được kiểm soát**, được kiểm thử về cú pháp và hiệu năng trước khi triển khai; ví dụ SQL cố định mẫu mã để tránh biến một ngoại lệ thành lỗ hổng mở rộng toàn hệ thống.

## 7. Java 17+: chính sách hẹp thay vì gộp regex

Trong Java, có thể mô hình hóa từng nhánh bằng một policy đã phê duyệt. Mã dưới đây là minh họa **đánh giá một lần tiếp nhận**; việc tải policy từ kho quản trị, xác nhận chữ ký/quyền phê duyệt và lưu lịch sử do thành phần khác đảm nhiệm.

~~~java
import java.time.Instant;
import java.util.List;
import java.util.regex.Pattern;

enum ValidityResult {
    PASS_STANDARD,
    PASS_APPROVED_VARIANT,
    MISSING,
    FAIL_PATTERN,
    UNKNOWN_CONTEXT
}

record OrderReceived(
        String tenantId,
        String sourceSystem,
        String schemaVersion,
        String channel,
        String orderRef,
        Instant eventAt,
        Instant ingestedAt) {}

record LegacyPolicy(
        String policyId,
        String ruleId,
        String ruleVersion,
        String kind,
        String tenantId,
        String sourceSystem,
        String schemaVersion,
        String channel,
        boolean approved,
        String approvedBy,
        String evidenceRef,
        Instant approvedAt,
        Instant eventFrom,
        Instant eventUntil,
        Instant ingestBefore) {}

record Assessment(ValidityResult result, String policyId) {}

final class OrderRefValidity {
    private static final Pattern STANDARD =
            Pattern.compile("ORD-[0-9]{8}");
    private static final Pattern LEGACY =
            Pattern.compile("LG-[0-9]{6}");

    private static boolean blank(String s) {
        return s == null || s.isBlank();
    }

    private static boolean policyMatches(
            LegacyPolicy p, OrderReceived e, Instant asOf) {
        return p != null
                && p.approved()
                && "VAL-ORDER-REF-01".equals(p.ruleId())
                && "v1.2".equals(p.ruleVersion())
                && "LEGACY_ORDER_REF".equals(p.kind())
                && !blank(p.policyId())
                && !blank(p.approvedBy())
                && !blank(p.evidenceRef())
                && p.approvedAt() != null
                && !p.approvedAt().isAfter(asOf)
                && e.tenantId().equals(p.tenantId())
                && e.sourceSystem().equals(p.sourceSystem())
                && e.schemaVersion().equals(p.schemaVersion())
                && e.channel().equals(p.channel())
                && p.eventFrom() != null
                && p.eventUntil() != null
                && p.eventFrom().isBefore(p.eventUntil())
                && !e.eventAt().isBefore(p.eventFrom())
                && e.eventAt().isBefore(p.eventUntil())
                && p.ingestBefore() != null
                && e.ingestedAt().isBefore(p.ingestBefore());
    }

    static Assessment evaluate(
            OrderReceived e, List<LegacyPolicy> policies,
            Instant asOf) {
        if (e == null) {
            return new Assessment(
                    ValidityResult.UNKNOWN_CONTEXT, null);
        }
        if (blank(e.orderRef())) {
            return new Assessment(ValidityResult.MISSING, null);
        }
        if (asOf == null
                || blank(e.tenantId())
                || blank(e.sourceSystem())
                || blank(e.schemaVersion())
                || blank(e.channel())
                || e.eventAt() == null
                || e.ingestedAt() == null) {
            return new Assessment(
                    ValidityResult.UNKNOWN_CONTEXT, null);
        }
        if (STANDARD.matcher(e.orderRef()).matches()) {
            return new Assessment(ValidityResult.PASS_STANDARD, null);
        }
        if (LEGACY.matcher(e.orderRef()).matches()
                && policies != null) {
            for (LegacyPolicy p : policies) {
                if (policyMatches(p, e, asOf)) {
                    return new Assessment(
                            ValidityResult.PASS_APPROVED_VARIANT,
                            p.policyId());
                }
            }
        }
        return new Assessment(ValidityResult.FAIL_PATTERN, null);
    }
}
~~~

**Điểm học thuật cần lưu ý:**

- `Matcher.matches()` kiểm tra **toàn chuỗi**. Không dùng `find()` hoặc mở regex thành `.*` để “chấp nhận thêm”.
- Mẫu chuẩn và legacy được **biên dịch sẵn**, còn nhánh legacy phụ thuộc **policy ID và metadata**. Kết quả chứa `policyId` để truy vết vì sao bản ghi được chấp nhận.
- Khi `policies` không được tải do **lỗi hạ tầng**, ứng dụng thực tế nên trả **CHECK_ERROR/đóng cổng công bố theo rủi ro**; mã trên chỉ dùng `null` như danh sách không có policy và cần tầng tích hợp phân biệt **tải thất bại** với **registry hợp lệ nhưng rỗng**.
- Cần xác thực rằng metadata nguồn và event_at là đáng tin cậy; nếu không, một bản ghi có thể giả tạo ngữ cảnh để hưởng nhánh legacy.
- Nếu có nhiều policy cùng khớp, dịch vụ quản trị nên **phát hiện chồng lấn**, thay vì chấp nhận chính sách đầu tiên mà không log sự cố quản trị. Ở hệ thống thật nên buộc tính duy nhất/không giao nhau theo khóa và khoảng thời gian.
- Mã này không kiểm tra danh sách ID waiver riêng và **không được dùng PASS_APPROVED_VARIANT để thay cho EXEMPTED**.

### 7.1. Kiểm tra đồng nhất SQL và Java

Với cùng snapshot dữ liệu, version quy tắc và policy, SQL và Java phải cho **cùng trạng thái**. Một khác biệt như Java chấp nhận chữ số Unicode nhưng PostgreSQL chỉ chấp nhận ASCII có thể làm số liệu pipeline khác số liệu profiling.

Nên dùng một **bộ test dữ liệu chuẩn** chứa input, ngữ cảnh, thời gian, policy version và kết quả kỳ vọng. Chạy test đó trên cả hai implementation; các mẫu regex của PostgreSQL và Java có cú pháp/escape khác nhau, không suy ra hành vi chỉ từ biểu thức nhìn giống nhau.

## 8. Bộ ca kiểm thử để bảo đảm “hẹp đúng chỗ”

Giả sử bản ghi có metadata chính xác. Các mốc ngày dưới đây là **mốc trong chính sách minh họa của bài**, không phải ngưỡng chung.

| Ca | Input/nhóm | Kết quả kỳ vọng | Điều đang chứng minh |
| --- | --- | --- | --- |
| T01 | API_V2, schema v2, `ORD-12345678` | `PASS_STANDARD` | Mẫu chuẩn vẫn hoạt động. |
| T02 | POS_LEGACY, tenant A, schema 1, STORE, `LG-123456`, trong cửa sổ | `PASS_APPROVED_VARIANT` | Chấp nhận đúng nhánh đã duyệt. |
| T03 | API_V2 gửi `LG-123456` | `FAIL_PATTERN` | Không cho nguồn khác mượn ngoại lệ. |
| T04 | POS_LEGACY, tenant B, `LG-123456` | `FAIL_PATTERN` | Không mở ngoại lệ sang tenant khác. |
| T05 | POS_LEGACY, tenant A nhưng schema 2, `LG-123456` | `FAIL_PATTERN` | Không kéo dài ngoại lệ sang schema mới. |
| T06 | POS_LEGACY, tenant A, schema 1, channel WEB, `LG-123456` | `FAIL_PATTERN` | Không nới phạm vi kênh. |
| T07 | Đúng nhóm legacy nhưng event_at sau `event_until` | `FAIL_PATTERN` | Mốc cuối sự kiện là **không bao gồm**. |
| T08 | Đúng nhóm legacy nhưng ingested_at bằng `ingest_before` | `FAIL_PATTERN` | Hạn nhận dữ liệu là **không bao gồm**. |
| T09 | Đúng nhóm legacy nhưng policy ở trạng thái DRAFT | `FAIL_PATTERN` | Chưa được phê duyệt không có hiệu lực. |
| T10 | Đúng nhóm legacy nhưng thiếu bằng chứng hoặc người duyệt | `FAIL_PATTERN` | Không công nhận hồ sơ thiếu căn cứ. |
| T11 | `order_ref = NULL` hoặc `'   '` | `MISSING` | Không trộn thiếu trường và sai mẫu. |
| T12 | Có mã `LG-123456` nhưng thiếu nguồn/schema | `UNKNOWN_CONTEXT` | Không tự suy nguồn từ prefix. |
| T13 | Giá trị `LG-12345X` trong nhóm legacy được duyệt | `FAIL_PATTERN` | Ngoại lệ vẫn có regex nghiêm ngặt. |
| T14 | `order_ref = ' ORD-12345678'` | `FAIL_PATTERN` | Không tự trim để che lỗi nguồn. |
| T15 | Mẫu `ORD-１２３４５６７８` chứa chữ số full-width | `FAIL_PATTERN` | Hợp đồng yêu cầu ASCII. |
| T16 | Registry lỗi kết nối, chưa lấy được policy snapshot | `CHECK_ERROR` ở tầng tích hợp | Không coi “không kiểm tra được” là PASS. |
| T17 | Hai policy cùng khớp một bản ghi legacy | Cảnh báo chồng lấn policy | Không để quản trị ngoại lệ thiếu tính xác định. |

**Tập test quan trọng nhất thường là những trường hợp phải từ chối**, vì một thay đổi regex tưởng như nhỏ có thể mở quyền chấp nhận cho dữ liệu của mọi nguồn. Nên test các mốc `valid_from`/`valid_to`, thời gian chuyển đổi múi giờ và bản ghi nạp bù ở đúng ranh giới.

## 9. Giám sát, cảnh báo và xử lý bản ghi bị loại

Quản lý ngoại lệ là một phần của **vòng đời kiểm soát dữ liệu**, không kết thúc sau khi sửa SQL hoặc Java. Các tín hiệu nên được thu thập:

| Metric / cảnh báo | Phân nhóm | Ý nghĩa |
| --- | --- | --- |
| `standard_pass_count` và tỷ lệ | Nguồn, schema, ngày | Mức tuân thủ chuẩn mới. |
| `approved_variant_count` và tỷ lệ | `policy_id`, tenant, source, schema | Nhánh hợp lệ được dùng bao nhiêu, có giảm theo kế hoạch không? |
| `fail_pattern_count` và mẫu | Source, channel, prefix, phiên bản | Lỗi thật hoặc nguồn bắt đầu gửi format mới chưa được xác nhận. |
| `missing_count` | Nguồn, loại sự kiện | Lỗi **đầy đủ** riêng với regex validity. |
| `unknown_context_count` | Connector, pipeline step | Ngữ cảnh thiếu/sai có thể che kết quả. |
| `exempted_count` và hồ sơ sắp hết hạn | Owner, rule, ngày hết hạn | Miễn trừ có tăng thay vì sửa nguyên nhân không? |
| `policy_expiry_risk` | Policy và nguồn | Còn nhận nhiều mã legacy gần mốc dừng hay không? |
| `policy_overlap_count` / `registry_check_error` | Kho quản trị | Có quyết định mâu thuẫn hoặc kiểm tra không chạy được không? |
| `no_data` / số sự kiện kỳ vọng chưa đến | Nguồn/manifest | Tỷ lệ PASS đẹp có phải do một nguồn ngừng gửi dữ liệu không? |

### 9.1. Không chỉ nhìn tỷ lệ tổng

Giả sử luồng có 9.800 sự kiện từ API mới và 200 sự kiện POS legacy; API mới có thể đạt 99,9% trong khi POS chỉ có 50% được phân loại hợp lệ. Tỷ lệ toàn cục sẽ che việc POS đang dùng sai nhánh hoặc metadata sai. Báo cáo nên có:

- **Tử số và mẫu số** của từng nhóm, không chỉ phần trăm.
- Tỷ lệ chuẩn, tỷ lệ nhánh được duyệt, lỗi, miễn trừ, không rõ ngữ cảnh.
- Số sự kiện nguồn **dự kiến** và số đã đến để tránh kết luận tốt khi thiếu bản ghi.
- **Rule version, policy ID, as-of, cohort, thời gian** và liên kết đến bằng chứng phê duyệt.
- Độ trễ và trạng thái cách ly để biết một nguồn được kiểm tra tốt nhưng dữ liệu có đến kịp điểm sử dụng hay không.

Khi bảng kết quả chỉ có 1–2 dòng từ một nhóm nhỏ, cần báo cỡ mẫu và tính bất định; tuy nhiên **không được bỏ qua lỗi trọng yếu chỉ vì mẫu nhỏ**.

### 9.2. Quy trình khi một bản ghi không đạt

~~~mermaid
flowchart TD
    A[Nhận bản ghi và giữ giá trị gốc] --> B[Kiểm tra ngữ cảnh có thẩm quyền]
    B --> C{Đủ ngữ cảnh?}
    C -->|Không| D[UNKNOWN_CONTEXT: xác minh/cách ly]
    C -->|Có| E{Khớp mẫu chuẩn?}
    E -->|Có| F[PASS_STANDARD]
    E -->|Không| G{Khớp mẫu legacy?}
    G -->|Không| H[FAIL_PATTERN hoặc MISSING: ghi lỗi]
    G -->|Có| I{Đúng policy đã duyệt và còn đúng cửa sổ?}
    I -->|Có| J[PASS_APPROVED_VARIANT + policy_id]
    I -->|Không| H
    H --> K{Có waiver hợp lệ cho vi phạm này?}
    K -->|Có| L[EXEMPTED: rủi ro + phê duyệt + hạn]
    K -->|Không| M[FAIL: cách ly/cảnh báo theo severity]
    D --> N[Đối soát nguồn, sửa ngữ cảnh hoặc dữ liệu]
    M --> N
    N --> O[Chạy lại rule versioned, nạp bù idempotent]
    J --> P[Giám sát tỷ lệ sử dụng nhánh legacy]
    F --> P
    L --> P
    O --> P
~~~

Sơ đồ rút gọn; khi bản ghi **thiếu** giá trị bắt buộc, phân loại `MISSING` **trước** khi chạy regex. Nếu policy registry bị lỗi thì trả `CHECK_ERROR` và đi qua nhánh xử lý lỗi hệ thống, không tự chuyển thành FAIL_PATTERN hay PASS.

**Nguyên tắc xử lý:**

1. **Bảo toàn giá trị gốc** và metadata nguồn; không tự sửa dữ liệu để làm đẹp PASS.
2. Dùng `rule_id`, `rule_version`, `policy_id`, `reason_code`, `run_id`, `as_of` và khóa tham chiếu an toàn cho mỗi quyết định.
3. Đối với `FAIL_PATTERN`, ghi rõ vì sao không đủ điều kiện legacy; không chỉ báo “regex mismatch” nếu cần đối soát nguồn.
4. Cách ly/chặn ở **đúng điểm sử dụng rủi ro cao**; không nhất thiết chặn mọi nguồn vì một bản ghi lỗi.
5. Không retry vô hạn bản ghi sai format; retry chỉ thích hợp với lỗi kiểm tra tạm thời. Sau khi sửa nguồn hoặc cập nhật chính sách được duyệt, nạp lại có **idempotency**.
6. Không biến các bản ghi đã đến trễ thành “đúng hạn” chỉ vì cuối cùng được nạp bù; validity và timeliness là hai chiều độc lập.

## 10. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Thấy giá trị mới trong profiling rồi tự thêm `.*` vào regex. | Gần như mọi giá trị đều PASS, mất ý nghĩa kiểm soát. | Xác minh hợp đồng và tạo nhánh có điều kiện hẹp. |
| Chấp nhận legacy cho mọi tenant/nguồn. | Nguồn sai có thể lọt qua quy tắc. | Ràng buộc đủ nguồn, tenant, channel, schema, thời gian. |
| Xác định nguồn bằng prefix của chính giá trị đang kiểm tra. | Bản ghi có thể “tự cấp quyền” hưởng ngoại lệ. | Dùng metadata nguồn có thẩm quyền, kiểm tra riêng. |
| Coi waiver là dữ liệu đã đạt validity. | Tỷ lệ chất lượng tăng giả; không biết số rủi ro còn tồn. | Giữ `EXEMPTED` riêng khỏi PASS. |
| Có quy tắc legacy nhưng không có hạn kết thúc. | Hợp đồng cũ kéo dài vô hạn, khó chuyển đổi. | Mốc ngừng phát sinh, hạn nhận bù, owner và kế hoạch migration. |
| Dùng as-of mới để viết lại lịch sử mà không lưu policy version. | Không tái hiện được kết quả cũ. | Snapshot chính sách, audit approvals và định nghĩa backfill rõ ràng. |
| Cho giá trị `NULL` qua nhánh legacy vì chưa kiểm tra completeness. | Thiếu trường được biến thành lỗi format hoặc PASS giả. | Nhánh `MISSING` riêng; kiểm tra điều kiện áp dụng. |
| Bỏ nguồn không có dữ liệu hoặc source UNKNOWN khỏi dashboard. | Lỗi cục bộ và mất nguồn bị che giấu. | Theo dõi NO_DATA, UNKNOWN_CONTEXT, manifest nguồn. |
| Nạp lại dữ liệu bị cách ly mà không kiểm tra khóa. | Có nguy cơ tạo bản ghi/sự kiện trùng. | Idempotency, đối soát manifest, kiểm tra uniqueness. |
| Copy regex giữa SQL và Java mà không test. | Khác escape, Unicode, full-match và flags. | Chạy bộ test chung với cùng rule/policy snapshot. |
| Chấp nhận chính sách thiếu lý do hoặc nhiều policy chồng lấn. | Không biết ai cho phép và tại sao; khó kiểm toán. | Yêu cầu phê duyệt, evidence, uniqueness và kiểm tra xung đột. |
| Áp dụng chuẩn hóa im lặng trước khi đánh giá. | Mất bằng chứng nguồn gửi sai, có thể nhập nhằng định danh. | Chỉ chuẩn hóa theo hợp đồng, lưu raw và kết quả hai giai đoạn. |

## 11. Bài tập thực hành

Một nền tảng bán hàng có hai nguồn: `API_V2` dùng mẫu chuẩn `^ORD-[0-9]{8}$` và `POS_LEGACY`. Một nhánh `LG-[0-9]{6}` được duyệt **chỉ** cho tenant A, nguồn POS_LEGACY, schema version 1, channel STORE, sự kiện tháng 11/2026 và lần tiếp nhận trước **03/12/2026 00:00+07**. Giả sử metadata, version và thời gian được lưu tin cậy.

Trên 1.000 lần tiếp nhận trong một ngày, báo cáo ghi:

- **850** mã khớp mẫu chuẩn.
- **70** mã `LG-xxxxxx` khớp mẫu legacy và **đúng toàn bộ phạm vi** đã duyệt.
- **20** mã `LG-xxxxxx` khớp hình dạng nhưng đến từ `API_V2`.
- **25** mã có giá trị nhưng không khớp mẫu nào.
- **15** mã thiếu/rỗng.
- **10** mã sai theo quy tắc nhưng có **waiver từng ID** đúng thẩm quyền và còn hiệu lực.
- **10** lần tiếp nhận không xác định được metadata nguồn/schema.

**Yêu cầu:**

1. Phân loại 1.000 dòng theo `PASS_STANDARD`, `PASS_APPROVED_VARIANT`, `FAIL_PATTERN`, `MISSING`, `EXEMPTED` và `UNKNOWN_CONTEXT`.
2. Tính tỷ lệ **hợp lệ theo hợp đồng trên tập áp dụng đã có kết luận**, giữ waiver ngoài tử số. So sánh với tỷ lệ chỉ khớp mẫu chuẩn.
3. Giải thích vì sao 20 mã legacy do API_V2 gửi không thể được công nhận hợp lệ chỉ vì hình dạng giống POS_LEGACY.
4. Nếu nâng `POS_LEGACY` lên schema v2, có nên tự động tiếp tục cho phép `LG-[0-9]{6}`? Cần bằng chứng và thay đổi gì?
5. Một đơn legacy có `event_at` thuộc 30/11 nhưng `ingested_at` đúng **03/12 00:00+07**. Quy tắc minh họa cho kết quả nào? Muốn nạp bù hợp lệ thì làm gì?
6. Nêu **ba ca kiểm thử tiêu cực** quan trọng nhất và **hai chỉ số giám sát** để ngăn ngoại lệ lan ra ngoài phạm vi.
7. Nếu policy registry không kết nối được trong một đợt tải dữ liệu, hệ thống phải làm gì để không biến “không kiểm tra được” thành PASS?

### Gợi ý đáp án

1. `PASS_STANDARD = 850`, `PASS_APPROVED_VARIANT = 70`, `FAIL_PATTERN = 20+25=45`, `MISSING = 15`, `EXEMPTED = 10`, `UNKNOWN_CONTEXT = 10`; tổng **1.000**.
2. Tập áp dụng có kết luận = `1.000-10=990`. Tỷ lệ hợp lệ theo hợp đồng = `(850+70)/990 ≈ 92,93%`; tỷ lệ đúng mẫu chuẩn = `850/990 ≈ 85,86%`. **10 waiver không phải PASS**; 10 trường hợp chưa rõ nguồn phải báo riêng.
3. Điều kiện chính sách là **hợp của nhiều ràng buộc đồng thời**: mẫu legacy + nguồn POS_LEGACY + tenant A + schema 1 + channel STORE + thời gian. API_V2 không đáp ứng ràng buộc nguồn, vì thế vẫn `FAIL_PATTERN`.
4. **Không.** Phải xác nhận hợp đồng schema v2, có chính sách legacy mới được duyệt và test khác phiên bản; mặc định v2 sử dụng định dạng chuẩn hoặc quy tắc mới được công bố.
5. Mốc `ingest_before` là **không bao gồm**, nên bản ghi tại đúng mốc không được `PASS_APPROVED_VARIANT` trong luồng thông thường, dù `event_at` thuộc giai đoạn cũ. Nếu cần backfill, mở luồng có quyết định, thời hạn và kiểm soát riêng; không tự nới regex toàn hệ thống.
6. Test ví dụ: API_V2 gửi `LG-123456` phải FAIL; POS_LEGACY schema v2 gửi mã legacy phải FAIL; bản ghi đúng nguồn nhưng qua mốc nhận phải FAIL. Metrics: `approved_variant_count` theo nguồn/schema/policy ID; `fail_pattern_count` và `unknown_context_count` theo nguồn/time; theo dõi thêm số lượng nguồn kỳ vọng.
7. Ghi `CHECK_ERROR` ở tầng tích hợp, giữ trạng thái chưa xác minh, retry có giới hạn và bảo vệ điểm dùng dữ liệu theo severity. Chỉ dùng snapshot policy đã được xác thực nếu quy trình vận hành **cho phép rõ ràng**; không tự coi registry lỗi là “mọi nguồn đều được ngoại lệ”.

## Ghi nhớ

- **Ngoại lệ hợp lệ** là một **nhánh hợp đồng có điều kiện**, không phải lý do để biến regex thành `.*` hoặc cho phép toàn bộ nguồn.
- Phải phân biệt **PASS_STANDARD**, **PASS_APPROVED_VARIANT**, **MISSING**, **FAIL_PATTERN**, **EXEMPTED**, **UNKNOWN_CONTEXT** và **CHECK_ERROR**; không gộp tất cả thành một Boolean `valid`.
- Gắn nhánh ngoại lệ với **ngữ cảnh có thẩm quyền, phiên bản, phạm vi, mốc thời gian, bằng chứng và phê duyệt**; chỉ chấp nhận khi mọi điều kiện cần đều đúng.
- Theo dõi **tử số, mẫu số, tỷ lệ đạt chuẩn, tỷ lệ đạt theo nhánh, số miễn trừ và số không đủ ngữ cảnh**; không làm đẹp chỉ số bằng cách loại dữ liệu khó kiểm tra.
- Ngoại lệ phải có **kiểm thử tiêu cực, giám sát theo nhóm, kế hoạch kết thúc và nhật ký kiểm toán**; backfill dữ liệu cũ và giá trị hợp lệ ở thời điểm lịch sử phải được quản lý rõ.
- Trong `DATA_QUALITY`, SQL/Java giúp phát hiện và phân loại, còn quyết định tin cậy dữ liệu cần thêm kiểm tra **đầy đủ, chính xác, nhất quán, duy nhất, kịp thời** và cơ chế xử lý bản ghi lỗi, nạp bù, theo dõi pipeline theo mục đích sử dụng.
