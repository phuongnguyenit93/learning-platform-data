# Thiết lập quy trình chứng nhận dữ liệu và chỉ số đáng tin cậy

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích chứng nhận dữ liệu (data certification) và chứng nhận chỉ số (metric certification).
2. Phân biệt dữ liệu đã công bố, dữ liệu đã kiểm tra chất lượng và dữ liệu được phê duyệt để dùng cho quyết định.
3. Xác định phạm vi chứng nhận cho bảng, view, data product, semantic model, KPI và dashboard.
4. Thiết kế data contract và metric contract có owner, grain, định nghĩa, lineage, SLA và quy tắc kiểm thử.
5. Xây dựng tiêu chí chất lượng có thể đo và ngưỡng được phê duyệt.
6. Tổ chức quy trình đề xuất, thẩm định, phê duyệt, công bố, giám sát và tái chứng nhận.
7. Phân định trách nhiệm giữa Data Owner, Data Steward, Data Engineer, BI Developer và Metric Owner.
8. Kiểm soát thay đổi định nghĩa, schema, nguồn, quyền truy cập và phạm vi sử dụng.
9. Xử lý cảnh báo, sự cố chất lượng và thu hồi trạng thái chứng nhận.
10. Lập hồ sơ bằng chứng để người dùng biết dữ liệu nào đáng tin cậy, dùng cho mục đích gì và có giới hạn nào.

## 1. Chứng nhận dữ liệu giải quyết vấn đề gì?

Trong một tổ chức, cùng câu hỏi “Doanh thu tháng này là bao nhiêu?” có thể tạo ra nhiều con số:

- Một bảng tính cộng tất cả đơn đã tạo.
- Một dashboard chỉ tính đơn đã thanh toán.
- Một báo cáo tài chính tính theo ngày ghi nhận doanh thu.
- Một nhóm bán hàng tính theo ngày đặt hàng.
- Một hệ thống đã trừ hoàn tiền, nhưng hệ thống khác chưa cập nhật.

Các con số có thể đều được tính đúng theo logic riêng, nhưng không thể thay thế lẫn nhau nếu khác phạm vi và quy tắc nghiệp vụ. Khi người dùng không biết nguồn nào được phê duyệt, họ dễ chọn số thuận tiện hoặc tự tạo thêm một phiên bản KPI.

Chứng nhận dữ liệu và chỉ số thiết lập một cách xác định:

- Tài sản dữ liệu nào là nguồn được tổ chức khuyến nghị hoặc phê duyệt.
- Ai chịu trách nhiệm về ý nghĩa nghiệp vụ và chất lượng kỹ thuật.
- Dữ liệu được cập nhật khi nào và có thể trễ bao lâu.
- KPI được tính ở grain nào, gồm và loại trừ những trường hợp nào.
- Các kiểm tra nào đã chạy, kết quả ra sao và bằng chứng nằm ở đâu.
- Chứng nhận còn hiệu lực đến khi nào và sự kiện nào buộc phải xem xét lại.

Phạm vi của module BUSINESS_INTELLIGENCE là: **Xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh. Chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.** Chứng nhận là cơ chế quản trị để mọi người dùng chung một định nghĩa có thể truy xuất, kiểm tra và duy trì.

## 2. Phân biệt các loại xác nhận

Các từ Published, Reviewed, Validated, Certified và Trusted thường bị dùng thay thế nhau. Cần quy định ý nghĩa trong tổ chức.

| Trạng thái | Ý nghĩa | Có nên dùng làm nguồn chuẩn cho quyết định? |
|---|---|---|
| Draft | Đang phát triển, chưa được thẩm định | Không |
| Published | Đã được công bố cho người dùng theo quyền truy cập | Chưa đủ căn cứ |
| Reviewed | Đã có người xem xét, nhưng có thể chưa chạy đủ kiểm thử | Tùy phạm vi review |
| Validated | Đã vượt qua bộ kiểm tra được định nghĩa | Chưa chắc đã được chủ sở hữu nghiệp vụ phê duyệt |
| Certified | Đã đáp ứng tiêu chí, có owner, bằng chứng và phê duyệt chính thức | Có, trong phạm vi chứng nhận |
| Suspended | Tạm ngừng chứng nhận do lỗi, thay đổi hoặc thiếu bằng chứng | Không nên dùng cho quyết định chính thức mới |
| Deprecated | Không còn được khuyến nghị; có thể vẫn tồn tại để tra cứu lịch sử | Không |

Chứng nhận không có nghĩa dữ liệu không bao giờ sai. Nó có nghĩa tài sản đã đáp ứng một bộ tiêu chí tại thời điểm phê duyệt, có người chịu trách nhiệm và có cơ chế phát hiện khi điều kiện đó không còn đúng.

### 2.1. Chứng nhận tài sản nào?

Có thể chứng nhận ở nhiều cấp:

- **Source system:** hệ thống nguồn được chỉ định cho một loại dữ liệu.
- **Dataset/table/view:** tập dữ liệu đã chuẩn hóa, có schema, grain và chất lượng được quản trị.
- **Data product:** tập dữ liệu có giao diện sử dụng, owner, SLA, tài liệu và hỗ trợ rõ ràng.
- **Semantic model:** mô hình thống nhất quan hệ, dimension, measure và quyền truy cập.
- **Metric/KPI:** định nghĩa chỉ số được phê duyệt, có công thức và quy tắc nghiệp vụ.
- **Report/dashboard:** nội dung sử dụng đúng nguồn và KPI được duyệt, có đối soát và owner.

Không suy rộng chứng nhận từ lớp này sang lớp khác. Một bảng đã Certified không tự động chứng nhận mọi dashboard dùng bảng đó. Một semantic model đã Certified cũng không chứng minh mọi phép tính tùy biến trong workbook đều đúng.

### 2.2. Phạm vi và mục đích sử dụng

Một tài sản có thể phù hợp cho phân tích vận hành nhưng chưa phù hợp cho báo cáo tài chính đã kiểm toán. Hồ sơ chứng nhận phải nêu rõ:

- Domain và đối tượng sử dụng.
- Quyết định hoặc quy trình được hỗ trợ.
- Khoảng thời gian dữ liệu được bảo đảm.
- Mức độ chi tiết và các trường được phép dùng.
- Những trường hợp không được hỗ trợ.
- Các hạn chế còn tồn tại và biện pháp kiểm soát.

## 3. Nguyên tắc của một quy trình chứng nhận đáng tin cậy

### 3.1. Ownership rõ ràng

Mỗi data product và metric phải có người chịu trách nhiệm nghiệp vụ. Không chứng nhận một tài sản không có owner, vì khi định nghĩa thay đổi hoặc số liệu sai sẽ không có người quyết định xử lý.

### 3.2. Evidence thay cho lời khẳng định

Không chứng nhận chỉ vì dashboard trông hợp lý hoặc người phát triển nói rằng đã kiểm tra. Cần bằng chứng có thể kiểm tra lại:

- Data contract và metric contract.
- SQL/test result.
- Reconciliation với hệ thống nguồn hoặc báo cáo được phê duyệt.
- Lineage và phiên bản model.
- Kết quả kiểm tra quyền truy cập.
- Refresh history và freshness measurement.
- Phê duyệt của owner/steward.

### 3.3. Tiêu chí đo được

“Dữ liệu tốt”, “báo cáo nhanh” hoặc “KPI chính xác” chưa phải tiêu chí kiểm thử. Hãy chuyển thành điều kiện đo được, ví dụ:

- transaction_line_id không null và duy nhất.
- Tỷ lệ customer_id hợp lệ đạt ngưỡng đã thống nhất.
- Dữ liệu ngày hoàn tất trước 07:00 giờ địa phương.
- Tổng doanh thu khớp nguồn kế toán trong tolerance được phê duyệt.
- Mọi metric được dùng trong executive dashboard có owner và định nghĩa.

Ngưỡng phải dựa trên rủi ro và nhu cầu nghiệp vụ. Không áp một tỷ lệ 99% chung cho mọi trường; một khóa giao dịch có thể yêu cầu 100% duy nhất, trong khi một thuộc tính phân loại không bắt buộc có thể cho phép tỷ lệ null đã được chấp nhận.

### 3.4. Tách kiểm tra kỹ thuật và phê duyệt nghiệp vụ

Data Engineer có thể xác nhận pipeline chạy và schema hợp lệ; điều đó không thay thế phê duyệt của Finance Owner về cách ghi nhận doanh thu. BI Developer có thể xác nhận dashboard dùng đúng measure; điều đó không thay thế Metric Owner về định nghĩa KPI.

### 3.5. Chứng nhận có thời hạn và điều kiện duy trì

Trạng thái chứng nhận phải được rà soát khi:

- Nguồn dữ liệu thay đổi.
- Schema hoặc grain thay đổi.
- Metric formula hoặc filter thay đổi.
- Pipeline trễ hoặc lỗi vượt SLA.
- Test chất lượng quan trọng thất bại.
- Quyền truy cập hoặc mức phân loại dữ liệu thay đổi.
- Owner rời tổ chức hoặc chuyển trách nhiệm.
- Tài sản không còn được sử dụng hoặc có nguồn thay thế.

## 4. Phân vai và trách nhiệm

| Vai trò | Trách nhiệm chính | Không tự quyết định |
|---|---|---|
| Data Owner | Chịu trách nhiệm nghiệp vụ, mục đích dùng và rủi ro dữ liệu | Không tự bỏ qua kiểm soát kỹ thuật bắt buộc |
| Metric Owner | Phê duyệt định nghĩa, công thức, grain và cách diễn giải KPI | Không tự thay đổi metric dùng chung mà không thông báo |
| Data Steward | Duy trì glossary, quy tắc chất lượng, metadata và quy trình review | Không thay thế owner phê duyệt quyết định nghiệp vụ |
| Data Engineer | Nạp, biến đổi, kiểm tra pipeline, lineage và freshness | Không tự định nghĩa chính sách kế toán |
| BI Developer | Xây semantic model, dashboard và kiểm tra phép tính | Không tự chứng nhận KPI do mình phát triển |
| Security/IAM Owner | Phê duyệt phân loại, quyền và kiểm soát truy cập | Không tự xác nhận ý nghĩa nghiệp vụ của KPI |
| Certification Approver | Kiểm tra hồ sơ và quyết định cấp/tạm dừng chứng nhận | Không phê duyệt nếu thiếu evidence bắt buộc |
| Report Consumer | Dùng tài sản đúng mục đích và báo vấn đề | Không sửa định nghĩa chuẩn ngoài quy trình |

Trong nhóm nhỏ, một người có thể đảm nhận nhiều vai trò. Với KPI hoặc dữ liệu nhạy cảm, nên có người review độc lập để giảm xung đột lợi ích.

### 4.1. RACI tham khảo

R = thực hiện, A = chịu trách nhiệm cuối cùng, C = tham vấn, I = được thông báo.

| Hoạt động | Data Owner | Metric Owner | Steward | Engineer | BI Dev | Security | Approver |
|---|---|---|---|---|---|---|---|
| Đề xuất chứng nhận | A | R | R | C | C | I | I |
| Định nghĩa KPI | C | A/R | C | C | R | I | I |
| Data contract | A | C | R | R | C | C | I |
| Quality tests | A | C | R | R | R | C | I |
| RLS/CLS review | C | I | C | R | R | A/R | I |
| Phê duyệt chứng nhận | A | A* | R | C | C | C | R |
| Theo dõi vận hành | A | C | R | R | R | C | I |
| Thu hồi chứng nhận | A | A* | R | R | C | C | R |

A* áp dụng cho chứng nhận metric; Data Owner chịu trách nhiệm với data product. Tổ chức cần chỉ định một approver cuối cùng cho từng loại tài sản để không có hai người cùng cho rằng người kia chịu trách nhiệm.

## 5. Xây dựng data contract

Data contract mô tả cam kết giữa bên cung cấp và bên sử dụng dữ liệu. Nó giúp xác định cấu trúc, ý nghĩa, chất lượng và cách thay đổi dữ liệu.

### 5.1. Thành phần tối thiểu

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Tên và mục đích | Dataset phục vụ quyết định nào? |
| Owner/steward | Ai chịu trách nhiệm? |
| Source of truth | Hệ thống nào là nguồn chuẩn? |
| Grain | Một dòng đại diện cho điều gì? |
| Primary/business key | Khóa nào định danh duy nhất? |
| Schema | Trường, kiểu dữ liệu, mô tả và nullability? |
| Semantics | Ý nghĩa của status, amount, date và dimension? |
| Quality rules | Những test nào phải đạt? |
| Freshness/SLA | Dữ liệu mới nhất được bảo đảm lúc nào? |
| Availability | Khi nào dataset có thể truy cập? |
| Security | Classification, RLS, CLS và quyền sử dụng? |
| Lineage | Nguồn và các bước biến đổi? |
| Change policy | Cách thông báo, version và xử lý breaking change? |
| Support | Kênh báo lỗi, thời gian phản hồi và escalation? |

### 5.2. Ví dụ data contract

Ví dụ dưới đây minh họa nội dung contract, không phải schema bắt buộc của một công cụ cụ thể:

~~~yaml
data_product: sales_reporting_fact
domain: sales
purpose: reporting_sales_performance
owner: head_of_sales_operations
technical_owner: data_platform_team
grain: one_posted_sales_or_return_line
primary_key:
  - transaction_line_id
source_of_truth: order_and_billing_system
business_date: recognition_date
refresh:
  frequency: daily
  expected_available_by: "07:00 Asia/Ho_Chi_Minh"
  freshness_sla_minutes: 1440
quality:
  unique_transaction_line_id: 100_percent
  required_recognition_date: 100_percent
  reconciliation: approved_finance_tolerance
security:
  classification: confidential
  row_scope: region
  restricted_fields:
    - customer_tax_identifier
change_policy:
  breaking_change_notice_days: 14
  require_consumer_review: true
status: draft
~~~

Các giá trị owner, SLA và ngưỡng chất lượng cần thay bằng cam kết thực tế. Không đưa secret, credential hoặc dữ liệu cá nhân vào contract.

### 5.3. Schema evolution

Thay đổi schema có thể là:

- Additive: thêm cột nullable, thêm giá trị enum đã được công bố.
- Breaking: xóa/đổi tên cột, đổi kiểu dữ liệu, thay grain, đổi ý nghĩa field hoặc đổi khóa.
- Semantic: giữ nguyên schema nhưng đổi ý nghĩa hoặc công thức.

Không coi mọi thay đổi “không làm pipeline lỗi” là backward-compatible. Đổi Revenue từ gross sang net là thay đổi semantic nghiêm trọng dù kiểu dữ liệu vẫn NUMERIC.

## 6. Xây dựng metric contract

Metric contract là định nghĩa có thể kiểm tra của một KPI. Nó ngăn nhiều dashboard dùng cùng tên nhưng tính khác nhau.

### 6.1. Các trường bắt buộc

1. Tên chuẩn và tên hiển thị.
2. Câu hỏi nghiệp vụ mà metric trả lời.
3. Định nghĩa bằng ngôn ngữ tự nhiên.
4. Công thức hoặc biểu thức tính.
5. Grain của dữ liệu đầu vào.
6. Date dimension và timezone.
7. Điều kiện bao gồm và loại trừ.
8. Đơn vị, tiền tệ và quy tắc quy đổi.
9. Cách xử lý NULL, zero, negative và adjustment.
10. Aggregation được phép.
11. Dimension được phép phân tích.
12. Owner, steward, version và trạng thái.
13. Test cases và expected results.
14. Hạn chế sử dụng và thời điểm cập nhật.

### 6.2. Ví dụ: Doanh thu thuần đã ghi nhận

Giả sử bảng sales_postings có grain một dòng bút toán doanh thu đã chuẩn hóa. net_sales_amount là số tiền có dấu, đã trừ chiết khấu, không gồm VAT và các khoản hoàn trả/credit note được ghi nhận là giá trị âm. Chỉ bút toán posting_status = posted mới được tính.

| Thuộc tính | Định nghĩa |
|---|---|
| Tên chuẩn | Net Recognized Sales |
| Tên tiếng Việt | Doanh thu thuần đã ghi nhận |
| Grain | Một dòng bút toán bán hàng/điều chỉnh đã ghi nhận |
| Công thức | SUM(net_sales_amount) cho posting_status = posted |
| Date dimension | recognition_date |
| Đơn vị | VND, quy đổi theo tỷ giá được Finance phê duyệt nếu đa tiền tệ |
| Bao gồm | Bút toán bán hàng đã ghi nhận và credit note/return đã ghi nhận |
| Loại trừ | Draft, void, pending approval |
| NULL | net_sales_amount NULL là lỗi dữ liệu cần xử lý, không tự đổi thành 0 |
| Negative | Hợp lệ với credit note/return |
| Owner | Finance Metric Owner |
| Mục đích | Báo cáo doanh thu quản trị theo ngày ghi nhận |

Đây là ví dụ định nghĩa. Chính sách ghi nhận thực tế phải do Finance Owner phê duyệt; không mặc định mọi doanh nghiệp ghi nhận doanh thu theo cùng quy tắc.

### 6.3. Metric contract dạng tài liệu

~~~yaml
metric:
  id: net_recognized_sales
  display_name: Doanh thu thuần đã ghi nhận
  domain: finance_sales
  owner: finance_controller
  version: 1.0.0
  grain: posting_line
  expression: >
    SUM(net_sales_amount)
    WHERE posting_status = 'posted'
  date_field: recognition_date
  currency: VND
  tax_basis: excluding_vat
  includes:
    - posted_sales
    - posted_returns_and_credit_notes
  excludes:
    - draft
    - void
    - pending_approval
  null_policy: reject_and_investigate
  negative_policy: valid_for_returns
  additive_dimensions:
    - recognition_date
    - region
    - product_category
  non_additive_measures:
    - distinct_customer_count
  certification:
    status: draft
    required_tests:
      - posting_status_valid
      - net_sales_amount_not_null
      - finance_reconciliation
~~~

Metric contract cần chỉ ra phép tổng hợp nào được phép. Ví dụ doanh thu có thể cộng theo ngày/vùng nếu grain và quy tắc ghi nhận nhất quán; distinct customer count không thể cộng máy móc qua các vùng hoặc tháng có khách trùng nhau.

## 7. Chất lượng dữ liệu và bằng chứng

Chứng nhận cần dựa trên các chiều chất lượng phù hợp với loại dữ liệu.

| Chiều chất lượng | Ý nghĩa | Ví dụ kiểm tra |
|---|---|---|
| Accuracy | Giá trị phản ánh đúng thực tế hoặc nguồn được duyệt | Reconcile tổng doanh thu với sổ nguồn |
| Completeness | Trường/bản ghi bắt buộc không bị thiếu | recognition_date không null |
| Uniqueness | Khóa không bị trùng ngoài quy tắc | transaction_line_id unique |
| Validity | Giá trị tuân theo miền hợp lệ | posting_status thuộc danh sách cho phép |
| Consistency | Các bảng/hệ thống không mâu thuẫn | order_id tồn tại trong order header |
| Timeliness | Dữ liệu đến đúng thời gian cam kết | Batch hoàn tất trước 07:00 |

Không phải chiều nào cũng có cùng trọng số. Với bảng bút toán tài chính, uniqueness và reconciliation có thể là điều kiện bắt buộc. Với bảng mô tả sản phẩm, một số thuộc tính có thể cho phép thiếu nhưng phải công bố.

### 7.1. Ví dụ SQL kiểm tra khóa và trường bắt buộc

~~~sql
-- Các trường bắt buộc phải có giá trị
SELECT
  COUNTIF(transaction_line_id IS NULL) AS null_keys,
  COUNTIF(recognition_date IS NULL) AS null_dates,
  COUNTIF(net_sales_amount IS NULL) AS null_amounts
FROM bi_prod.mart.sales_postings;

-- Khóa phải duy nhất
SELECT
  transaction_line_id,
  COUNT(*) AS row_count
FROM bi_prod.mart.sales_postings
GROUP BY transaction_line_id
HAVING COUNT(*) > 1;

-- Trạng thái phải nằm trong miền hợp lệ
SELECT DISTINCT posting_status
FROM bi_prod.mart.sales_postings
WHERE posting_status NOT IN ('posted', 'draft', 'void', 'pending_approval')
   OR posting_status IS NULL;
~~~

Kết quả mong đợi của ba test trên là không có khóa null, không có amount/date null theo contract, không có duplicate key và không có trạng thái ngoài miền. Nếu nghiệp vụ có ngoại lệ hợp lệ, phải ghi rõ ngoại lệ và owner phê duyệt.

### 7.2. Reconciliation

Reconciliation so sánh dữ liệu BI với nguồn tham chiếu có thẩm quyền:

- Tổng tiền theo ngày và tiền tệ.
- Số lượng giao dịch hoặc dòng bút toán.
- Số đơn theo trạng thái.
- Số dư đầu kỳ/cuối kỳ nếu là dữ liệu tồn.
- Chênh lệch theo vùng, sản phẩm hoặc tài khoản.

Ví dụ:

~~~sql
SELECT
  recognition_date,
  currency_code,
  SUM(net_sales_amount) AS net_sales,
  COUNT(*) AS posting_lines
FROM bi_prod.mart.sales_postings
WHERE posting_status = 'posted'
GROUP BY recognition_date, currency_code;
~~~

So sánh kết quả với nguồn kế toán theo cùng ngày ghi nhận, cùng tiền tệ, cùng loại bút toán và cùng quy tắc loại trừ. Không so sánh tổng tháng BI theo Order Date với tổng tháng Finance theo Recognition Date rồi kết luận hệ thống sai.

### 7.3. Freshness và availability

Phân biệt:

- **Freshness:** dữ liệu hiện có trễ bao lâu so với nguồn hoặc thời điểm nghiệp vụ.
- **Availability:** người dùng có thể truy cập tài sản khi cần hay không.
- **Refresh duration:** pipeline mất bao lâu để cập nhật.
- **Completeness of period:** kỳ báo cáo đã nhận đủ dữ liệu hay còn giao dịch đến muộn.

Một bảng có thể refresh thành công lúc 06:00 nhưng thiếu dữ liệu từ hệ thống nguồn đến 07:00. Refresh success không tự chứng minh completeness.

## 8. Thiết kế bộ kiểm thử cho chứng nhận

Mỗi data product hoặc metric cần test suite được quản lý phiên bản.

### 8.1. Nhóm test

1. **Schema tests:** tên, kiểu, nullability và breaking changes.
2. **Key tests:** unique, not null, relationship.
3. **Domain tests:** accepted values, range, format.
4. **Reconciliation tests:** tổng và count so với nguồn.
5. **Freshness tests:** thời điểm batch cuối và độ trễ.
6. **Semantic tests:** metric expression, grain, filters và aggregation.
7. **Security tests:** RLS, CLS và quyền truy cập.
8. **Operational tests:** retry, late-arriving, recovery và alert.
9. **Consumer tests:** dashboard và downstream report dùng đúng model.

### 8.2. Phân loại mức độ

| Mức | Ý nghĩa | Quy tắc gợi ý |
|---|---|---|
| Critical | Có thể làm sai quyết định trọng yếu hoặc lộ dữ liệu | Phải PASS trước chứng nhận |
| High | Ảnh hưởng KPI chính hoặc một nhóm người dùng quan trọng | Phải PASS hoặc có waiver chính thức |
| Medium | Ảnh hưởng một phần phân tích, có workaround | Có owner và hạn xử lý |
| Low | Vấn đề metadata/hiển thị nhỏ | Có kế hoạch khắc phục |

Không chứng nhận nếu còn lỗi Critical chưa giải quyết. Waiver phải nêu rủi ro, phạm vi, biện pháp bù, người phê duyệt và ngày hết hạn; không dùng waiver vô thời hạn để biến lỗi thành bình thường.

### 8.3. Expected result và actual result

Mẫu ghi nhận:

| Test ID | Rule | Expected | Actual | Severity | Status | Evidence |
|---|---|---|---|---|---|---|
| DQ-001 | transaction_line_id unique | 0 duplicate | 0 | Critical | PASS | Query run 2026-02-01 |
| DQ-002 | recognition_date not null | 0 null | 0 | Critical | PASS | Query run 2026-02-01 |
| DQ-003 | finance reconciliation | Within approved tolerance | Pending | Critical | BLOCKED | Finance sign-off |
| DQ-004 | freshness | Available by 07:00 | 06:42 | High | PASS | Pipeline log |

BLOCKED hoặc NOT RUN không phải PASS. Nếu chưa có nguồn đối chiếu hoặc chưa được owner phê duyệt, không nên cấp trạng thái Certified chỉ vì các test kỹ thuật đã xanh.

## 9. Quy trình chứng nhận đầu-cuối

~~~mermaid
flowchart TD
    A[Đề xuất data product hoặc metric] --> B[Chỉ định owner và phạm vi]
    B --> C[Hoàn thiện contract, metadata và lineage]
    C --> D[Chạy quality, semantic và security tests]
    D --> E{Các gate bắt buộc đạt?}
    E -->|Không| F[Khắc phục hoặc ghi waiver có hạn]
    F --> D
    E -->|Có| G[Owner và Steward review]
    G --> H[Approver phê duyệt]
    H --> I[Đánh dấu Certified và công bố]
    I --> J[Giám sát SLA, tests và usage]
    J --> K{Có thay đổi hoặc vi phạm?}
    K -->|Không| J
    K -->|Có| L[Suspend, review hoặc recertify]
    L --> C
~~~

### 9.1. Bước 1 — Đề xuất

Người đề xuất nêu:

- Tài sản hoặc metric cần chứng nhận.
- Người dùng và quyết định được hỗ trợ.
- Nguồn dữ liệu và phạm vi.
- Owner nghiệp vụ.
- Lý do cần chứng nhận.

Không bắt đầu quy trình nếu chưa có owner có thẩm quyền xác nhận ý nghĩa nghiệp vụ.

### 9.2. Bước 2 — Chuẩn hóa hồ sơ

Hoàn thiện data contract/metric contract, glossary, grain, lineage, schema, security classification, SLA và known limitations. Xác định downstream reports bị ảnh hưởng.

### 9.3. Bước 3 — Chạy kiểm thử

Chạy test suite trên phiên bản dữ liệu/model cụ thể. Lưu query, kết quả, timestamp, environment và version. Với metric trọng yếu, cần reconciliation độc lập từ nguồn tham chiếu.

### 9.4. Bước 4 — Review

- Data Steward kiểm tra metadata, glossary, chất lượng và bằng chứng.
- Data Engineer xác nhận pipeline, lineage và vận hành.
- BI Developer xác nhận semantic model/report.
- Security Owner xác nhận quyền và phân loại.
- Metric Owner/Data Owner xác nhận định nghĩa và mục đích sử dụng.

### 9.5. Bước 5 — Phê duyệt và công bố

Approver kiểm tra các gate bắt buộc, xác nhận waiver nếu có và ghi quyết định. Sau đó cập nhật trạng thái, nhãn chứng nhận, ngày hiệu lực, version và link tới hồ sơ.

### 9.6. Bước 6 — Giám sát và tái chứng nhận

Theo dõi test failures, freshness, SLA, schema changes, owner changes, security findings và consumer feedback. Đặt ngày review tiếp theo hoặc điều kiện tự động chuyển Suspended khi gate quan trọng thất bại.

## 10. Tiêu chí cấp chứng nhận

Một checklist tham khảo:

| Gate | Điều kiện tối thiểu | Bằng chứng |
|---|---|---|
| Ownership | Có Data Owner và technical owner | Hồ sơ owner |
| Purpose | Có mục đích và phạm vi sử dụng | Use case/consumer list |
| Definition | Grain, schema, metric contract rõ | Contract và glossary |
| Lineage | Nguồn và bước biến đổi truy vết được | Lineage graph/query |
| Quality | Critical tests PASS | Test run và threshold |
| Reconciliation | Khớp nguồn trong tolerance được duyệt | Reconciliation report |
| Freshness | Đáp ứng SLA | Pipeline history |
| Security | RLS/CLS và quyền được review | Security test evidence |
| Documentation | Known limitations và hướng dẫn được công bố | Catalog/documentation |
| Change management | Version và breaking-change process có | Change policy |
| Approval | Owner/approver chấp thuận | Approval record |

Không dùng điểm chất lượng tổng hợp để bù trừ một lỗi Critical. Ví dụ, 99/100 điểm không có ý nghĩa nếu bảng tài chính bị trùng khóa hoặc lộ trường Restricted.

## 11. Trạng thái và vòng đời chứng nhận

Một vòng đời mẫu:

| Trạng thái | Ý nghĩa | Hành động người dùng |
|---|---|---|
| Draft | Đang chuẩn bị | Không dùng làm nguồn chuẩn |
| In Review | Đang thẩm định | Chỉ reviewer/nhóm thử nghiệm |
| Certified | Đã đạt gate và được phê duyệt | Dùng trong phạm vi đã công bố |
| Suspended | Tạm ngừng do vi phạm hoặc thiếu điều kiện | Không dùng cho báo cáo chính thức mới |
| Deprecated | Đã có tài sản thay thế hoặc hết nhu cầu | Chuyển sang tài sản thay thế |
| Retired | Ngừng cung cấp | Chỉ lưu theo chính sách retention/audit |

### 11.1. Khi nào phải Suspended?

- Critical quality test thất bại.
- Reconciliation vượt tolerance mà chưa có giải thích được phê duyệt.
- Freshness SLA bị vi phạm liên tục hoặc kỳ báo cáo thiếu dữ liệu.
- Phát hiện RLS/CLS sai hoặc dữ liệu bị lộ.
- Metric formula thay đổi nhưng chưa review.
- Nguồn dữ liệu không còn đáng tin cậy.
- Không còn owner chịu trách nhiệm.

Tạm dừng không nhất thiết xóa tài sản. Cần giữ lại lịch sử, bằng chứng, thông báo và phương án thay thế.

### 11.2. Tái chứng nhận theo sự kiện và theo lịch

Tái chứng nhận khi:

- Có breaking schema/semantic change.
- Đổi nguồn hoặc logic transformation.
- Đổi grain, khóa hoặc date attribution.
- Thay đổi chính sách bảo mật.
- Thay đổi owner.
- Test Critical thay đổi hoặc thất bại.
- Đến ngày review định kỳ.

Tần suất review tùy rủi ro: KPI tài chính có thể cần review thường xuyên hơn báo cáo nội bộ ít sử dụng. Không nên chỉ dựa vào lịch năm; thay đổi lớn phải kích hoạt review ngay.

## 12. Quản lý thay đổi metric và dữ liệu

### 12.1. Versioning

Metric contract nên có version. Ví dụ:

- 1.0.0: định nghĩa ban đầu được chứng nhận.
- 1.1.0: thêm dimension không làm đổi kết quả metric.
- 2.0.0: thay đổi cách ghi nhận hoặc công thức làm thay đổi lịch sử.

Quy tắc version cụ thể do tổ chức định nghĩa. Điều quan trọng là người dùng biết dashboard đang dùng phiên bản nào và thay đổi có ảnh hưởng số liệu lịch sử không.

### 12.2. Breaking change

Ví dụ breaking change:

- Đổi grain từ order line sang order.
- Đổi Revenue từ gross sang net.
- Đổi ngày báo cáo từ Order Date sang Recognition Date.
- Thay nguồn chuẩn.
- Đổi đơn vị hoặc tiền tệ.
- Thêm điều kiện loại trừ đơn hoàn tiền.

Quy trình:

1. Mở change request.
2. Nêu lý do và metric/data assets bị ảnh hưởng.
3. Tạo version mới hoặc model mới nếu cần tương thích ngược.
4. Chạy regression và reconciliation.
5. Owner phê duyệt.
6. Thông báo consumer và thời điểm chuyển đổi.
7. Theo dõi song song nếu KPI trọng yếu.
8. Deprecate phiên bản cũ sau thời hạn chuyển đổi.

### 12.3. Không âm thầm sửa lịch sử

Nếu một công thức mới làm thay đổi doanh thu các tháng trước, phải ghi:

- Kỳ nào thay đổi.
- Giá trị cũ và mới.
- Lý do và nguồn thay đổi.
- Version metric.
- Ai phê duyệt.
- Báo cáo nào bị ảnh hưởng.

Với số liệu tài chính, có thể cần giữ snapshot hoặc audit trail theo chính sách kế toán và kiểm soát nội bộ.

## 13. Công bố và sử dụng nhãn chứng nhận

Nhãn Certified chỉ có giá trị khi người dùng tra được hồ sơ chứng nhận.

Trên catalog hoặc trang report nên hiển thị:

- Trạng thái và ngày chứng nhận.
- Owner và contact.
- Định nghĩa metric/data product.
- Nguồn và lineage.
- Freshness/SLA.
- Classification và quyền truy cập.
- Version.
- Known limitations.
- Link tới test evidence hoặc hồ sơ phê duyệt phù hợp.

Các nền tảng BI có thể cung cấp cơ chế endorsement, certification, validation hoặc đánh dấu nguồn được khuyến nghị. Cách triển khai cụ thể khác nhau theo phiên bản, license và cấu hình quản trị. Nhãn trong công cụ chỉ nên là giao diện hiển thị trạng thái của quy trình quản trị; không thay thế hợp đồng dữ liệu, bằng chứng test và phê duyệt.

### 13.1. Certified không có nghĩa mọi cách dùng đều đúng

Một certified dataset vẫn có thể bị dùng sai nếu:

- Người dùng cộng một metric không additive qua các nhóm.
- Dashboard lọc sai ngày hoặc sai timezone.
- Người dùng blend với bảng có grain khác gây fanout.
- Report dùng phiên bản metric cũ.
- Dữ liệu được export và sửa ngoài hệ thống.

Vì vậy, tài liệu chứng nhận cần nêu cách sử dụng được hỗ trợ và những phép tính không được phép.

## 14. Giám sát sau chứng nhận

### 14.1. Chỉ số vận hành

Theo dõi ít nhất:

- Freshness lag.
- Pipeline success rate.
- Duration và retry count.
- Row count và volume anomaly.
- Critical data quality test pass rate.
- Reconciliation variance.
- Schema change events.
- Consumer usage và query failure.
- Security policy test status.
- Số incident đang mở.

Không nên dùng một trust score duy nhất mà không giải thích cấu phần. Một điểm 95% có thể che giấu một lỗi critical. Hãy hiển thị trạng thái gate và các dimension riêng.

### 14.2. Alert và escalation

Ví dụ quy tắc:

| Sự kiện | Phản ứng |
|---|---|
| Batch chưa xong trước SLA | Cảnh báo Data Engineer và Data Owner |
| Critical key uniqueness test fail | Dừng publish hoặc suspend tài sản |
| Reconciliation vượt tolerance | Gửi Metric Owner/Finance Owner điều tra |
| Security test fail | Thu hồi/chặn truy cập liên quan và báo Security Owner |
| Breaking schema change | Chặn release downstream cho tới khi review |
| Owner không còn phụ trách | Chuyển trạng thái cần review, chỉ định owner mới |

Alert phải có owner, mức độ, kênh liên hệ và hành động tiếp theo. Cảnh báo không được xử lý sẽ trở thành nhiễu và làm giảm độ tin cậy của quy trình.

## 15. Ví dụ kiểm tra metric trước khi chứng nhận

Giả sử bảng sales_postings có các dòng:

| Posting ID | Recognition Date | Status | Type | Net Sales Amount |
|---|---|---|---|---:|
| P001 | 2026-01-03 | posted | sale | 1.000 |
| P002 | 2026-01-05 | posted | sale | 500 |
| P003 | 2026-01-10 | posted | credit_note | -100 |
| P004 | 2026-01-12 | draft | sale | 200 |
| P005 | 2026-02-01 | posted | sale | 700 |

Đơn vị là nghìn VND; số tiền đã loại VAT và đã chuẩn hóa theo quy ước tiền tệ. Credit note được ghi âm; draft chưa được ghi nhận.

Theo metric contract:

- Tháng 1: 1.000 + 500 − 100 = **1.400**.
- Tháng 2: **700**.
- Toàn kỳ: **2.100**.
- P004 bị loại vì Status = draft.

SQL tham chiếu:

~~~sql
SELECT
  DATE_TRUNC(recognition_date, MONTH) AS reporting_month,
  SUM(net_sales_amount) AS net_recognized_sales
FROM bi_prod.mart.sales_postings
WHERE posting_status = 'posted'
GROUP BY reporting_month
ORDER BY reporting_month;
~~~

### 15.1. Test cases

| Test ID | Kiểm tra | Expected |
|---|---|---|
| M-001 | Chỉ tính posting_status = posted | P004 bị loại |
| M-002 | Credit note có dấu âm | P003 làm giảm doanh thu 100 |
| M-003 | Tháng 1 | 1.400 |
| M-004 | Tháng 2 | 700 |
| M-005 | Toàn kỳ | 2.100 |
| M-006 | posting_id duy nhất | Không có duplicate |
| M-007 | net_sales_amount bắt buộc | Không có NULL |
| M-008 | recognition_date | Không có NULL |
| M-009 | Reconciliation Finance | Khớp tolerance được phê duyệt |
| M-010 | Freshness | Đạt SLA được công bố |

Nếu dashboard cho tháng 1 là 1.500, điều tra trước khi chứng nhận. Có thể dashboard đã loại credit note, dùng Order Date, tính draft hoặc join làm nhân bản P001/P002.

## 16. Bài thực hành: chứng nhận data product và KPI doanh thu

Một nhóm BI chuẩn bị công bố Sales Reporting Mart và KPI Net Recognized Sales cho Executive Dashboard. Dữ liệu lấy từ hệ thống đơn hàng và hệ thống kế toán. Bảng chi tiết có grain một dòng bút toán; một đơn có thể có nhiều dòng; credit note được ghi âm; draft chưa được ghi nhận.

Dữ liệu kiểm thử:

| Posting ID | Recognition Date | Status | Type | Net Sales Amount |
|---|---|---|---|---:|
| P001 | 2026-01-03 | posted | sale | 1.000 |
| P002 | 2026-01-05 | posted | sale | 500 |
| P003 | 2026-01-10 | posted | credit_note | -100 |
| P004 | 2026-01-12 | draft | sale | 200 |
| P005 | 2026-02-01 | posted | sale | 700 |

Đơn vị là nghìn VND, số tiền đã loại VAT và được chuẩn hóa theo quy ước tiền tệ. Đây là dữ liệu giả lập phục vụ kiểm thử.

Yêu cầu:

1. Viết data contract cho Sales Reporting Mart.
2. Viết metric contract cho Net Recognized Sales.
3. Xác định owner, steward, technical owner và approver.
4. Xác định grain, source of truth, date attribution và chính sách credit note.
5. Viết ít nhất năm quality tests và năm metric tests.
6. Tính expected result theo tháng và toàn kỳ.
7. Xác định freshness SLA và quy tắc khi batch trễ.
8. Xác định classification, RLS/CLS và consumer scope.
9. Thiết kế trạng thái Draft → In Review → Certified → Suspended/Deprecated.
10. Xác định bằng chứng và điều kiện bắt buộc trước khi gắn nhãn Certified.
11. Nêu những thay đổi nào kích hoạt recertification.
12. Viết thông báo cho người dùng nếu metric chuyển từ Order Date sang Recognition Date.

### Gợi ý tự đối chiếu

- Tháng 1 = **1.400 nghìn VND**.
- Tháng 2 = **700 nghìn VND**.
- Toàn kỳ = **2.100 nghìn VND**.
- P004 không được tính.
- P003 phải làm giảm doanh thu.
- Không chứng nhận nếu chưa có owner, định nghĩa, reconciliation, freshness và security review.
- Đổi date attribution là breaking semantic change, cần version mới hoặc tái chứng nhận.

## 17. Checklist trước khi cấp nhãn Certified

### Ownership và định nghĩa

- [ ] Có Data Owner, Metric Owner và technical owner.
- [ ] Mục đích và phạm vi sử dụng được công bố.
- [ ] Data contract và metric contract đầy đủ.
- [ ] Grain, khóa, date attribution, timezone và currency rõ ràng.
- [ ] Glossary và lineage có thể truy xuất.
- [ ] Known limitations và cách dùng sai phổ biến được ghi lại.

### Chất lượng và kiểm soát

- [ ] Critical quality tests PASS.
- [ ] Reconciliation được owner phê duyệt.
- [ ] Freshness và availability đáp ứng SLA.
- [ ] Schema/semantic changes được kiểm soát phiên bản.
- [ ] RLS/CLS và export permissions được review.
- [ ] Downstream reports đã được kiểm thử.
- [ ] Không có Critical issue chưa xử lý.

### Phê duyệt và duy trì

- [ ] Có approval record, ngày hiệu lực và version.
- [ ] Nhãn Certified liên kết tới hồ sơ bằng chứng.
- [ ] Có lịch review và điều kiện suspend/revoke.
- [ ] Có owner nhận alert và incident.
- [ ] Có quy trình backfill/reconciliation.
- [ ] Consumer được thông báo về breaking changes.

## Ghi nhớ

**Chứng nhận là cam kết có bằng chứng và có thời hạn, không phải một biểu tượng trang trí trên dashboard.** Một tài sản đáng tin cần owner, định nghĩa, grain, lineage, quality tests, reconciliation, freshness SLA, security review và quy trình thay đổi. Hãy chứng nhận đúng phạm vi, hiển thị rõ giới hạn sử dụng, giám sát sau khi công bố và tạm dừng khi điều kiện quan trọng không còn được đáp ứng.

## Tài liệu tham khảo

- [DAMA International — Data Management Body of Knowledge (DAMA-DMBOK)](https://www.dama.org/cpages/body-of-knowledge)
- [Data Contract Specification](https://datacontract.com/)
- [Great Expectations — Data Docs and Validation Results](https://docs.greatexpectations.io/)
- [dbt — Data tests](https://docs.getdbt.com/docs/build/data-tests)
- [Microsoft Learn — Endorsement in Power BI](https://learn.microsoft.com/power-bi/collaborate-share/service-endorsement-overview)
- [Tableau Help — Certify Data Sources](https://help.tableau.com/current/online/en-us/certified_data_sources.htm)
- [Google Cloud — Looker content validation](https://cloud.google.com/looker/docs/content-validation)
- [Google Cloud — Dataplex data quality overview](https://cloud.google.com/dataplex/docs/data-quality-overview)
