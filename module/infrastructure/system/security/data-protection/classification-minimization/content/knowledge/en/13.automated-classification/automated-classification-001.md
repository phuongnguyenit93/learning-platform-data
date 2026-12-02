# Rule-based classification: Phân loại dữ liệu tự động dựa trên luật

Trong hệ thống có hàng trăm API, bảng dữ liệu, tài liệu và luồng sự kiện, việc yêu cầu từng nhân viên gắn nhãn bằng tay cho mọi trường dữ liệu khó có thể theo kịp tốc độ thay đổi. Một cách tiếp cận là định nghĩa những **luật có điều kiện rõ ràng** để hệ thống tự phát hiện dấu hiệu nhạy cảm, đề xuất hoặc gắn nhãn, rồi chuyển nhãn đó thành chính sách bảo vệ thích hợp. Cách tiếp cận này gọi là **rule-based classification** — phân loại dựa trên luật.

Chẳng hạn, một trường khai báo là `password_hash`, cột `customer_email`, bản export từ kho khách hàng và một cấu hình chứa private key không có cùng mức nhạy cảm. Rule engine có thể nhận biết dựa trên **loại dữ liệu, schema, nguồn, mẫu nội dung, metadata và ngữ cảnh**. Nhưng một chuỗi trông giống email chưa chắc là dữ liệu cá nhân thật, còn một bản ghi không khớp mẫu nào vẫn có thể chứa bí mật. Vì vậy, luật là công cụ hỗ trợ quyết định **có thể giải thích và kiểm thử**, không phải bằng chứng rằng mọi dữ liệu đã được phân loại đúng.

Bài học thuộc chương **Phân loại tự động** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module tập trung thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và phạm vi chia sẻ; người học áp dụng masking, giới hạn thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

Sau bài học, người học có thể:

- Phân biệt **rule-based classification** với phân loại thủ công, phân loại dựa trên ML, phát hiện dữ liệu nhạy cảm và thực thi DLP.
- Xây dựng luật từ schema, tên trường, loại nội dung, pattern, dictionary, nguồn và metadata đáng tin.
- Thiết kế ưu tiên, xử lý nhiều luật khớp, nhãn nhiều chiều, ngoại lệ và kết quả chưa xác định.
- Tổ chức một pipeline có version, evidence, owner, audit và cơ chế rà soát thủ công.
- Đưa nhãn vào kiểm soát truy cập, masking, export, retention, log, backup và dữ liệu test.
- Kiểm thử false positive/false negative, hiệu năng, schema drift và hành vi an toàn khi thiếu thông tin.

## 1. Rule-based classification là gì?

**Rule-based classification** là phương pháp dùng tập luật được định nghĩa trước để gán một hoặc nhiều thuộc tính phân loại cho dữ liệu. Mỗi luật quy định điều kiện, phạm vi áp dụng và kết quả dự kiến.

Dạng khái quát:

```text
IF (điều kiện về field, nội dung, nguồn, metadata hoặc ngữ cảnh)
THEN (đề xuất/gắn category, classification level hoặc handling requirement)
WITH (rule_id, phiên bản, lý do, phạm vi và trạng thái xác minh)
```

Ví dụ:

- Nếu schema xác nhận field `credential_private_key` chứa vật liệu khóa, đặt category `CRYPTOGRAPHIC_SECRET` và đề xuất mức bảo vệ cao.
- Nếu một file từ luồng `customer_support_attachment` chứa dấu hiệu thông tin liên hệ, đề xuất category `PERSONAL_CONTACT` và chuyển kiểm tra khi độ tin cậy chưa đủ.
- Nếu một dataset là bản export nguyên vẹn từ asset đã được duyệt nhãn `RESTRICTED`, kế thừa mức bảo vệ phù hợp cùng lineage; **không hạ nhãn chỉ do đổi định dạng**.
- Nếu mục đích tạo báo cáo chỉ cần `order_count`, luật có thể phát hiện `customer_email` là trường **không được phép đi vào luồng đó**; kết luận này cần dựa trên mapping mục đích đã được phê duyệt, không chỉ vào tên trường.

Ở đây **phân loại dữ liệu** là xác định tính chất và mức bảo vệ. Việc chặn export, masking hoặc xóa là **bước thực thi chính sách khác** dùng kết quả phân loại làm đầu vào.

### 1.1. So sánh các cách phân loại

| Cách tiếp cận | Dựa vào | Điểm mạnh | Giới hạn chính |
|---|---|---|---|
| **Thủ công** | Đánh giá của người có trách nhiệm | Hiểu ngữ cảnh và tác động nghiệp vụ | Khó mở rộng, dễ không nhất quán |
| **Rule-based** | Điều kiện tường minh, metadata và mẫu xác định | Có thể giải thích, kiểm thử, kiểm toán và chạy ổn định | Dễ bỏ sót mẫu lạ, khó hiểu ngữ nghĩa phức tạp |
| **ML-assisted** | Mô hình học từ dữ liệu và đặc trưng | Phát hiện tín hiệu ngữ cảnh linh hoạt hơn | Sai số, drift, khó giải thích và cần quản trị mô hình |
| **Hybrid** | Luật + tín hiệu mô hình + người rà soát | Tăng bao phủ, áp dụng kiểm soát theo rủi ro | Cần điều phối ưu tiên, review và đánh giá chất lượng |

Rule-based thường phù hợp làm **nền tảng có thể dự đoán** cho các trường và nguồn rõ ràng. Với ghi chú tự do, ảnh scan hoặc ngữ cảnh đặc thù, nên kết hợp kiểm tra bổ sung thay vì coi một biểu thức chính quy là đủ.

## 2. Đầu ra của luật: category, level và trạng thái không giống nhau

Một lỗi thiết kế phổ biến là chỉ lưu `sensitive: true`. Cách đó không cho biết **dữ liệu nhạy cảm ở điểm nào, cần bảo vệ ra sao và tại sao**.

Nên phân biệt những chiều sau:

| Chiều | Ý nghĩa | Ví dụ |
|---|---|---|
| **Data category** | Dữ liệu thuộc nhóm gì? | `PERSONAL_CONTACT`, `FINANCIAL`, `AUTH_SECRET` |
| **Classification level** | Mức bảo vệ theo tác động và chính sách | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `SECRET` |
| **Handling restriction** | Hành động cần giới hạn | `NO_RAW_LOG`, `REVIEW_EXTERNAL_SHARE` |
| **Purpose mapping** | Mục đích sử dụng được xác định | `ORDER_NOTIFICATION`, `FRAUD_INVESTIGATION` |
| **Label state** | Nhãn có hiệu lực hay mới đề xuất? | `PROPOSED`, `VERIFIED`, `PENDING_REVIEW` |
| **Evidence/provenance** | Vì sao có nhãn, nguồn nào đáng tin? | `rule_id`, `asset_id`, `schema_version` |

Tên mức `SECRET` và các mức khác là **ví dụ về taxonomy nội bộ**, không phải một thang bắt buộc cho mọi tổ chức. Cần định nghĩa thứ tự mức độ và quy tắc kiểm soát trong chính sách.

Một quy tắc phát hiện `EMAIL_PATTERN` có thể đề xuất category `PERSONAL_CONTACT`. Nhưng nó **không được tự xác định căn cứ xử lý, sự đồng ý hay tính hợp pháp của việc chia sẻ**. Những điều kiện đó thuộc phần phê duyệt mục đích và trách nhiệm liên quan.

## 3. Nguồn tín hiệu để viết luật

Luật tốt thường dựa trên nhiều nhóm tín hiệu. Mỗi nhóm có điểm mạnh và rủi ro riêng.

### 3.1. Tên trường và schema

Ví dụ tên trường `email`, `phone_number`, `access_token`, `date_of_birth`, `account_number`. Có thể kết hợp với type, annotation, schema registry và tài liệu về nguồn.

Ưu điểm là chi phí thấp và có thể áp dụng trước khi đọc dữ liệu thật. Hạn chế là tên trường có thể sai hoặc chung chung: `value`, `payload`, `description` không phản ánh nội dung; `email_sent` có thể chỉ là một cờ boolean.

**Luật đặt theo tên trường chỉ nên là tín hiệu**, không thay thế việc xác nhận kiểu, nguồn và nội dung. Đừng xếp `SECRET` chỉ vì chuỗi “secret” xuất hiện trong tên tệp hướng dẫn.

### 3.2. Kiểu và định dạng dữ liệu

Có thể phát hiện:

- Kiểu dữ liệu hoặc schema được định nghĩa cho một nhóm thông tin.
- Cấu trúc chuỗi có dạng email, số điện thoại, số tài khoản hoặc token.
- Dấu hiệu PEM header trong tệp khóa, nhưng phải kết hợp bối cảnh để tránh nhầm ví dụ tài liệu.
- Định dạng document, scan hoặc tệp nhị phân cần pipeline trích xuất riêng.

**Regex phát hiện dấu hiệu** không đồng nghĩa xác minh dữ liệu thật. Một chuỗi giống số điện thoại có thể là số kiểm thử; một bí mật thật có thể không khớp mẫu phổ biến.

### 3.3. Source và provenance

Nguồn đáng tin có thể cung cấp tín hiệu mạnh: bảng đã được data owner xác minh chứa thông tin tài chính, webhook đến từ đối tác, bucket lưu tài liệu nhân sự hoặc dòng dữ liệu sao chép từ asset `RESTRICTED`.

Luật có thể kế thừa phân loại **nếu lineage đáng tin và nội dung chưa được biến đổi theo cách làm thay đổi đánh giá**. Nguồn ngoài hoặc metadata do client tự khai không nên được phép hạ nhãn.

### 3.4. Mục đích và consumer

Một field có thể được phép dùng cho chức năng giao hàng nhưng **không cần** cho báo cáo số đơn theo tháng. Tín hiệu mục đích nên tới từ purpose registry được phê duyệt, không phải từ header `purpose=analytics` do client tự đặt.

Luật dựa trên mục đích hỗ trợ quyết định **field có được vào một pipeline hay không**. Đây là kiểm soát tối thiểu hóa bổ sung, không tự suy ra độ nhạy cảm của field chỉ từ mục đích.

### 3.5. Dictionary và danh sách kiểm tra

Danh sách thuật ngữ dự án, mã thuộc phạm vi nội bộ, định danh đã đăng ký hoặc exact-data-match có thể giúp giảm báo nhầm.

Tuy nhiên danh sách kiểm tra cũng có thể chứa dữ liệu nhạy cảm. Không nên tải bản rõ toàn bộ hồ sơ khách hàng vào rule registry hoặc log kết quả so khớp. Cần hạn chế quyền, mục đích, thời gian lưu và thiết kế phương án đối sánh an toàn.

### 3.6. Ngữ cảnh tài liệu và tài sản

Ví dụ tài liệu từ bộ phận tài chính, trong một thư mục chỉ có nhân sự được cấp quyền, có nhãn nguồn `CONFIDENTIAL` và chứa bảng tổng hợp giao dịch. Kết hợp ngữ cảnh làm tăng chất lượng quyết định.

Ngược lại, thư mục `public` trên một ổ chia sẻ không tự chứng minh từng file bên trong đều đã được phép công khai. Chỉ metadata **đã được xác minh và có nguồn đáng tin** mới được dùng làm cơ sở hạ mức bảo vệ.

## 4. Cấu trúc của một luật có thể quản trị

Một luật nên có nhiều hơn câu `if email then confidential`.

| Thuộc tính | Vai trò |
|---|---|
| `rule_id`, `version` | Định danh và lịch sử thay đổi |
| `owner`, `approver` | Người chịu trách nhiệm cho điều kiện và kết quả |
| `scope` | Hệ thống/loại asset/field hay môi trường áp dụng |
| `predicates` | Điều kiện theo schema, nội dung, provenance và context |
| `match_semantics` | Yêu cầu tất cả điều kiện hay bất kỳ điều kiện nào |
| `action` | Thêm category, đề xuất level, đặt review flag hoặc deny |
| `priority` / `precedence` | Cách xử lý khi nhiều luật cùng khớp |
| `evidence_policy` | Ghi loại tín hiệu và ID, không sao chép dữ liệu thô |
| `review_policy` | Khi nào cần người kiểm tra hoặc điều chỉnh |
| `tests` | Mẫu dương tính, âm tính và ca biên |
| `effective_from`, `status` | Phiên bản đang hiệu lực và có được chạy không |

Quy tắc nên đặt trong registry có version control, review thay đổi và cách rollback. Tách **policy để ra quyết định** khỏi mã thực thi để có thể kiểm tra tính nhất quán giữa API, data lake, DLP và kho tài liệu.

## 5. Ví dụ rule registry bằng YAML

Mẫu này minh họa **một schema thiết kế nội bộ**, không phải cú pháp của sản phẩm phân loại cụ thể. Các pattern chỉ nhằm phục vụ phát hiện sơ bộ và cần được kiểm thử trong hệ thống thật.

```yaml
rule_set_id: DATA_CLASSIFICATION_RULES_V1
owner: data-security-governance
classification_policy_ref: CLASSIFICATION_LEVELS_V2
default_when_unknown: PENDING_REVIEW
schema_version: 1

rules:
  - rule_id: AUTH_SECRET_BY_VERIFIED_SCHEMA
    version: 1
    scope:
      asset_types: [database_field, application_config]
    all_of:
      - field_annotation_equals: CRYPTOGRAPHIC_SECRET
      - source_schema_verified: true
    result:
      categories: [AUTH_SECRET]
      minimum_level: SECRET
      restrictions: [NO_RAW_LOG, NO_EXTERNAL_EXPORT]
      review_required: false
    priority: 100

  - rule_id: PERSONAL_EMAIL_DETECTION
    version: 2
    scope:
      asset_types: [text_field, document_text]
    all_of:
      - signal_type: EMAIL_PATTERN
      - match_count_at_least: 1
    result:
      categories: [PERSONAL_CONTACT_CANDIDATE]
      proposed_level: CONFIDENTIAL
      review_required: true
    priority: 50

  - rule_id: INHERIT_VERIFIED_SOURCE_LABEL
    version: 1
    scope:
      asset_types: [file_copy, dataset_copy]
    all_of:
      - lineage_verified: true
      - transformation_type: EXACT_COPY
    result:
      inherit_classification: true
      inherit_restrictions: true
    priority: 80

  - rule_id: ANALYTICS_FIELD_SCOPE
    version: 1
    scope:
      pipelines: [monthly_order_count_report]
    all_of:
      - approved_purpose_equals: MONTHLY_ORDER_COUNTS
      - requested_field_not_in:
          - report_month
          - completed_order_count
    result:
      action: DENY_FIELD_EXPORT
      reason_code: FIELD_NOT_NEEDED_FOR_PURPOSE
    priority: 110

governance:
  require_approval_for_level_downgrade: true
  reject_unverified_client_labels: true
  audit_match_metadata_only: true
  recheck_on_schema_change: true
```

Ở luật `AUTH_SECRET_BY_VERIFIED_SCHEMA`, tổ chức đã xác minh annotation bằng quy trình riêng nên có thể gắn nhãn trực tiếp. Ở luật `PERSONAL_EMAIL_DETECTION`, một pattern khớp **chưa đủ ngữ cảnh** để cho phép tự động kết luận mọi asset là dữ liệu cá nhân; hệ thống đề xuất và chuyển review.

Luật `ANALYTICS_FIELD_SCOPE` là **data minimization gate**, không phải luật về độ nhạy cảm. Nó được đưa vào ví dụ để minh họa cách category/level đã có kết hợp với mục đích xử lý; trong triển khai có thể tách rule engine phân loại khỏi policy engine cấp quyền/chia sẻ.

### 5.1. Không lưu giá trị nhạy cảm trong rule registry

Rule registry nên chứa pattern, loại tín hiệu, ID tham chiếu và policy chứ không chứa danh sách mật khẩu hoặc email người thật dưới dạng clear text. Bộ test dùng chuỗi giả lập có thể nhận biết rõ là dữ liệu test.

Một danh sách đối sánh thật, nếu bắt buộc dùng, cũng cần quản lý như một tài sản nhạy cảm: phân quyền, hạn chế dùng, mã hóa, retention và đánh giá việc tái nhận diện.

## 6. Pattern matching và giới hạn của regex

Regex hữu ích khi một dấu hiệu có cấu trúc nhất định. Nhưng một quy tắc quét với regex quá rộng sẽ gây **báo nhầm**, còn regex quá hẹp sẽ **bỏ sót**. Ngoài ra, biểu thức không kiểm soát độ phức tạp có thể tiêu tốn CPU khi quét văn bản dài.

### 6.1. Ví dụ mẫu phát hiện email mang tính gợi ý

```text
# Regex phát hiện dấu hiệu email để đưa vào classifier;
# không phải bộ xác thực địa chỉ email đầy đủ.
[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+[.][A-Za-z]{2,}
```

Mẫu này có thể nhận ra `test.person@example.invalid` trong fixture. Nhưng nó không xử lý đủ mọi địa chỉ hợp lệ, tên miền đặc biệt, Unicode, văn bản đứt dòng hoặc trường hợp email bị làm rối. Đồng thời, sự xuất hiện của email giả trong tài liệu hướng dẫn không đủ kết luận tài liệu chứa dữ liệu khách hàng thật.

### 6.2. Tăng độ chính xác bằng kiểm tra ngữ cảnh

Thay vì chỉ xét chuỗi khớp, có thể kết hợp:

1. Tên field trong schema đã xác minh là `contact_email`.
2. Source là form tiếp nhận liên hệ khách hàng.
3. Mục đích đã duyệt là giao tiếp hỗ trợ hoặc thông báo.
4. Pattern khớp tại trường hoặc text span.
5. Tài liệu không nằm trong tập fixture/test đã được chứng minh.

Khi đó tín hiệu có thể mạnh hơn, nhưng vẫn cần đánh giá **quy mô, rủi ro và hậu quả nếu nhãn sai**.

### 6.3. An toàn của bộ máy quét

- Giới hạn chiều dài đầu vào, dung lượng file, số lần và thời gian quét phù hợp.
- Tránh regex có backtracking cực lớn; ưu tiên engine/cấu trúc xử lý có giới hạn tài nguyên.
- Không thực thi macro hoặc mã nhúng khi đọc tài liệu để phân loại.
- Với file nén, giới hạn độ sâu, số file, dung lượng sau giải nén và xử lý chống zip bomb.
- Khi parser lỗi hoặc không đọc được file, ghi trạng thái `UNSCANNED` thay vì `CLEAN`.
- Không ghi toàn bộ chuỗi khớp vào log hoặc ticket vì có thể vô tình tạo bản sao của secret.

**Đếm số pattern khớp không đồng nghĩa đánh giá rủi ro.** Một private key thật chỉ xuất hiện một lần có thể nghiêm trọng hơn hàng nghìn email giả trong tài liệu mẫu.

## 7. Nhiều luật cùng khớp: ưu tiên, hợp nhất và xung đột

Một tài liệu có thể khớp nhiều luật: chứa số điện thoại, có bản sao từ một kho nội bộ nhạy cảm và nằm trong luồng xuất báo cáo.

Nếu chỉ dùng “luật chạy cuối ghi đè luật trước”, kết quả sẽ phụ thuộc thứ tự thực thi và có nguy cơ **hạ nhãn ngoài ý muốn**.

Cần định nghĩa chính sách hợp nhất tường minh:

| Tình huống | Nguyên tắc xử lý phù hợp |
|---|---|
| Nhiều category khác nhau | Có thể giữ **tập category** thay vì chọn một |
| Nhiều mức nhạy cảm | Chọn mức bảo vệ ít nhất không thấp hơn mức bắt buộc từ nguồn đáng tin; rà soát khi mâu thuẫn |
| Một rule yêu cầu chặn export | Không cho rule ít nghiêm ngặt hơn tự động ghi đè |
| Nhãn nguồn đã xác minh vs. tín hiệu suy đoán | Không cho tín hiệu yếu tự hạ nhãn đã được duyệt |
| Người dùng đề nghị hạ nhãn | Cần review có thẩm quyền và bằng chứng |
| Mất nguồn/không đọc được asset | `UNKNOWN`/`PENDING_REVIEW` và bảo vệ theo policy |
| Các luật phủ định nhau | Báo conflict, lưu rule IDs, chuyển rà soát |
| Nhãn sau transformation | Kế thừa hoặc đánh giá lại theo loại biến đổi và khả năng truy vết |

Ví dụ một file có nhãn nguồn `SECRET`, còn nội dung trích xuất chỉ thấy vài chuỗi thông thường. **Không tự hạ xuống `INTERNAL`** chỉ vì scanner không tìm ra dấu hiệu. Cần xác minh bản sao có thật sự loại bỏ thông tin bí mật hay không, khả năng phân tích đầy đủ đến đâu và ai có quyền hạ nhãn.

### 7.1. Một thứ tự ưu tiên minh họa

Một policy có thể xác định:

1. **Nghĩa vụ/điều kiện kiểm soát bắt buộc** và chặn chia sẻ không được miễn trừ.
2. **Nhãn đã xác minh từ nguồn đáng tin** cùng lineage.
3. **Luật dựa trên schema/annotation được phê duyệt**.
4. **Tín hiệu nội dung và từ điển** để bổ sung category hoặc đề xuất review.
5. **Mức mặc định khi thiếu thông tin** (không tự công khai).

Đây là cách tổ chức quyết định, không phải công thức chung cho mọi công ty. “Priority cao hơn” không có nghĩa một rule nội dung được phép lấn át hạn chế bảo mật bắt buộc; cần mô hình chính sách rõ ràng phân biệt **minimum level, proposed level và deny action**.

## 8. Pipeline phân loại tự động có thể kiểm toán

```mermaid
flowchart TD
    A["Nguồn: database, API, file, event, log"] --> B["Asset ID + owner + purpose + lineage"]
    B --> C["Đọc metadata/schema đáng tin"]
    C --> D["Trích xuất nội dung cần thiết, có giới hạn"]
    D --> E["Chạy tập luật có version"]
    E --> F["Hợp nhất category, level, restriction"]
    F --> G{"Rõ ràng và trong quyền auto-label?"}
    G -- "Không" --> H["PENDING_REVIEW / cách ly phù hợp"]
    G -- "Có" --> I["Ghi nhãn + evidence metadata"]
    H --> J["Reviewer quyết định có dấu vết"]
    J --> I
    I --> K["Policy enforcement: access, masking, DLP"]
    K --> L["Lineage, retention, xóa và giám sát"]
    L --> M["Rà soát khi schema/purpose/nguồn thay đổi"]
```

**Bước trích xuất** chỉ nên đọc nội dung thực sự cần thiết và nằm trong phạm vi đã được phép. Không vì mục đích phân loại mà tập trung mọi dữ liệu nhạy cảm vào một kho scanner không được bảo vệ.

### 8.1. Metadata trước, content scan khi cần

Nếu data catalog và schema đã xác minh rằng một field chứa private key, có thể xác định mức bảo vệ từ metadata mà **không cần in hoặc chuyển giá trị khóa** sang một dịch vụ phân loại. Với tài liệu phi cấu trúc, có thể cần quét nội dung, nhưng nên giới hạn vùng, mục đích, quyền scanner và tránh lưu nguyên nội dung trích xuất không cần thiết.

### 8.2. Evidence metadata thay vì payload

Một bản ghi quyết định có thể lưu:

```yaml
asset_id: support/ticket-204/attachment-1
content_version: sha256-reference-version-7
classification_result:
  categories:
    - PERSONAL_CONTACT_CANDIDATE
  proposed_level: CONFIDENTIAL
  effective_level: CONFIDENTIAL
  decision_state: PENDING_REVIEW
  matched_rules:
    - rule_id: PERSONAL_EMAIL_DETECTION
      version: 2
      signal: EMAIL_PATTERN
      match_count: 2
  source_lineage_verified: true
  classifier_version: DATA_CLASSIFICATION_RULES_V1
  decided_at: "2026-11-30T08:00:00Z"
  evidence_storage_ref: restricted-evidence-reference
```

Giá trị `content_version` ở đây chỉ là **mã tham chiếu minh họa**, không phải digest tính từ tài liệu thật. Không cần lưu địa chỉ email được phát hiện vào audit để chứng minh rule đã chạy. Nếu phải giữ một đoạn nội dung phục vụ review, hãy đặt nó trong vùng được bảo vệ, cấp quyền hẹp và retention riêng.

### 8.3. Pseudocode của classifier

```text
classify(assetId, trustedContext):
    asset = catalog.getVerified(assetId)
    if asset is missing:
        return protectedPendingReview("UNKNOWN_ASSET")

    metadata = loadApprovedSchemaAndLineage(asset)
    if metadata is insufficient:
        return protectedPendingReview("MISSING_PROVENANCE")

    signals = collectAllowedSignals(asset, metadata)
    if signals.scanFailed or signals.isPartial:
        return protectedPendingReview("SCAN_INCOMPLETE")

    matches = []
    for rule in ruleRegistry.getActiveRulesFor(asset.type):
        if rule.scopeMatches(asset, trustedContext)
           and rule.predicatesMatch(metadata, signals):
            matches.add({
                ruleId: rule.id,
                version: rule.version,
                action: rule.action
            })

    decision = policyResolver.combine(
        trustedLabels = asset.verifiedLabels,
        ruleMatches = matches,
        classificationOrder = approvedClassificationOrder()
    )

    if decision.hasConflict or decision.needsManualReview:
        persistEvidenceMetadata(asset.id, matches, "PENDING_REVIEW")
        return protectedPendingReview("REVIEW_REQUIRED")

    persistLabelWithVersion(asset.id, decision, matches)
    publishPolicyMetadataToConsumers(asset.id, decision)
    return decision
```

Đây là **pseudocode minh họa**, chưa đủ để sử dụng trong production. Hệ thống thật còn cần xác thực danh tính scanner, kiểm soát quyền theo nguồn, khả năng thay đổi nội dung trong khi quét, xử lý phân tán, tính nhất quán version, giới hạn tài nguyên và retry. Đặc biệt, `trustedContext` không được chỉ lấy từ giá trị tự khai của người gửi request.

## 9. Gắn nhãn ở cấp field, record, asset và derived data

Phân loại có thể xảy ra ở nhiều cấp:

| Mức | Ví dụ | Hệ quả |
|---|---|---|
| **Field** | `account.contact_email` → `PERSONAL_CONTACT` | Masking hoặc hạn chế truy xuất theo cột |
| **Record** | Một ticket có nội dung tự do chứa thông tin sức khỏe | Có thể cần hạn chế cho bản ghi cụ thể |
| **Dataset/table** | Tập hồ sơ khách hàng quy mô lớn | Quyền truy cập, chia sẻ và retention ở cấp asset |
| **Document/attachment** | PDF chứa thông tin định danh | DLP và bảo vệ cả file nếu chưa tách được phần nhạy cảm |
| **Chunk/region** | Đoạn OCR hoặc vùng ảnh nhạy cảm | Redaction và truy xuất từng phần có kiểm soát |
| **Derived output** | Bản sao, báo cáo, transcript, embedding | Phân loại theo nội dung, lineage và rủi ro suy luận |

Nếu một file có đoạn `SECRET`, mà storage không hỗ trợ quyền theo đoạn, thường cần bảo vệ **toàn file** ở mức tương ứng hoặc tạo bản đã redaction có kiểm chứng để chia sẻ.

Luật kế thừa nên theo dõi:

- Source asset và **phiên bản nội dung**.
- Loại biến đổi: exact copy, lọc trường, tổng hợp, OCR, dịch, tóm tắt, masking.
- Category và classification từ nguồn đã được duyệt.
- Khả năng dữ liệu nhạy cảm còn tồn tại hoặc được suy ra.
- Người đã phê duyệt việc hạ nhãn, nếu có.
- Những bản sao, index, file export và bên nhận đã tạo ra.

Một bản export từ database `CONFIDENTIAL` sang CSV không thành `INTERNAL` chỉ vì không còn nằm trong database. Tương tự, nội dung AI tóm tắt hay embedding không mặc nhiên được coi là vô danh.

## 10. Ví dụ: kiểm soát cột dữ liệu và report export

Giả sử hệ thống bán hàng có các trường:

```text
orders(
    order_id,
    customer_email,
    shipping_address,
    total_amount,
    created_at,
    payment_token_reference
)
```

Nhu cầu nghiệp vụ: tạo báo cáo **số đơn hoàn thành theo tháng**.

Một rule engine có thể:

1. Phát hiện `customer_email` thuộc nhóm thông tin liên hệ, yêu cầu nhãn phù hợp.
2. Nhận biết `shipping_address` có dữ liệu địa chỉ cần bảo vệ.
3. Xác định `payment_token_reference` cần xem xét theo khả năng sử dụng và bối cảnh; không tự kết luận token tham chiếu vô hại hoặc là private key.
4. Đọc mục đích `MONTHLY_ORDER_COUNTS` đã được phê duyệt.
5. Kiểm tra mapping trường: mục đích chỉ cần tháng và số đơn.
6. Chặn việc gửi `customer_email`, địa chỉ và token sang báo cáo.
7. Ghi lineage của dataset đầu ra và đánh giá mức phân loại dựa trên **mức tổng hợp và nguy cơ suy luận**, không sao chép máy móc nhãn nguồn cho mọi trường hợp.

Một dataset đầu ra phù hợp có thể là:

```text
monthly_orders(
    report_month,
    completed_order_count
)
```

**Lưu ý:** Dù đầu ra không còn email, báo cáo theo tháng và nhóm quá nhỏ vẫn có thể tiết lộ thông tin khi kết hợp với nguồn khác. Việc hạ nhãn cần có bước kiểm tra rủi ro phù hợp.

## 11. Ví dụ: bảo vệ log và telemetry

Giả sử một ứng dụng Spring Boot xuất log theo sự kiện:

```json
{
  "event": "checkout_failed",
  "route": "POST /checkout",
  "error_code": "PAYMENT_TIMEOUT",
  "customer_email": "demo@example.invalid",
  "authorization": "Bearer DEMO_ONLY"
}
```

Hai trường `customer_email` và `authorization` không cần để theo dõi tỷ lệ lỗi thanh toán. Một rule cho structured log có thể nhận biết `customer_email` là ứng viên thông tin liên hệ và `authorization` là trường **không được thu vào telemetry**. Nhưng hệ thống không nên đợi đến khi log đã gửi tới kho quan sát mới phát hiện.

Thiết kế tốt hơn là:

```json
{
  "event": "checkout_failed",
  "route_template": "POST /checkout",
  "error_code": "PAYMENT_TIMEOUT",
  "duration_ms": 190,
  "request_id": "req-demo-001"
}
```

Các điểm bảo vệ:

- **Instrumentation tại nguồn** dùng allowlist field; không ghi request body, cookie, token hay query nhạy cảm.
- Collector kiểm tra schema như **lớp phòng thủ bổ sung**, không phải điểm bảo vệ duy nhất.
- Rule engine có thể giám sát **schema drift**: trường mới chưa được phê duyệt phải bị từ chối hoặc cách ly.
- Dashboard truy xuất chỉ những tín hiệu phục vụ mục đích, có phân quyền và retention.
- Khi phát hiện credential thật đã vào log hoặc trace, cần xử lý như sự kiện rủi ro: ngăn ghi tiếp, xác định bản sao/người nhận, đánh giá thu hồi hoặc luân chuyển credential theo quy trình và ghi evidence mà không sao chép secret.

**Không giải quyết sự cố chỉ bằng việc gắn nhãn log ở mức `SECRET`.** Giá trị nhạy cảm có thể đã được truyền đến nhà cung cấp, buffer, DLQ hoặc backup.

## 12. Quy trình đánh giá và xử lý sai nhãn

### 12.1. False positive và false negative

- **False positive:** luật đánh dấu dữ liệu là nhạy cảm trong khi thực tế không thuộc loại đó. Ví dụ tài liệu dạy lập trình chứa email giả.
- **False negative:** luật không phát hiện dữ liệu nhạy cảm thực tế. Ví dụ số liên hệ nằm trong ảnh scan hoặc credential có định dạng chưa được bổ sung luật.

Tác động không cân xứng. False positive gây khó chia sẻ và tăng chi phí rà soát; false negative có thể dẫn đến lộ dữ liệu nếu hệ thống dựa vào kết quả “không khớp luật” để cấp quyền rộng.

Vì vậy cần trạng thái **không xác định** rõ ràng: `UNKNOWN`, `UNSCANNED`, `PENDING_REVIEW`. Những trạng thái này **không được đồng nghĩa với `PUBLIC` hoặc “an toàn để export”**.

### 12.2. Precision và recall

Nếu có bộ dữ liệu mẫu đã được phân loại bằng quy trình kiểm chứng, có thể đo:

```text
Precision = TruePositive / (TruePositive + FalsePositive)
Recall    = TruePositive / (TruePositive + FalseNegative)
```

Các chỉ số này được tính **trên tập kiểm thử và tiêu chí gắn nhãn đã xác định**, không phải tuyên bố tổng quát rằng hệ thống đã tìm thấy mọi bí mật.

Một mô hình nhiều category cần đo **theo từng category, nguồn và loại file**, ví dụ email trong bảng SQL, thông tin liên hệ trong PDF scan và credential trong cấu hình. Tỷ lệ phát hiện pattern trong chuỗi text không phản ánh khả năng phát hiện thông tin nằm trong ảnh hoặc audio.

### 12.3. Test fixture và quy trình gắn nhãn chuẩn

Để đánh giá chất lượng:

1. Xây mẫu dương tính và âm tính **có kiểm soát**, ưu tiên dữ liệu giả lập.
2. Định nghĩa expected category, level hoặc review action từ taxonomy đã duyệt.
3. Bao phủ viết hoa, Unicode, ký tự xuống dòng, định dạng lỗi, field alias và dữ liệu không đúng tên.
4. Thêm ca gần giống nhưng không phải dữ liệu nhạy cảm để đo false positive.
5. Thêm file không quét được hoặc nguồn mất nhãn để đo hành vi an toàn.
6. Chạy regression tests khi thay rule, parser, OCR, schema hoặc chính sách.
7. Lưu metric và lý do sửa trong version history; không đưa payload nhạy cảm thật vào báo cáo test.

Không dùng dữ liệu production để tạo bộ thử nếu không có mục đích và cơ chế cho phép phù hợp. Việc ẩn tên người trong một bản sao chưa chắc đã loại hết khả năng tái nhận diện.

## 13. Vận hành rule engine ở quy mô lớn

### 13.1. Phân loại dựa vào metadata trước khi đọc payload

Nên ưu tiên dữ liệu từ catalog, schema và metadata đã xác minh: trường, annotation, nguồn và classification hiện hành. Chỉ quét nội dung khi cần thiết và trong phạm vi được phép.

Lợi ích: giảm việc nhân bản dữ liệu nhạy cảm, giảm thời gian xử lý và bớt rủi ro đưa nội dung vào hệ thống scanner.

### 13.2. Scanning theo thay đổi và phiên bản

Có thể phân loại khi asset mới tạo, khi schema thay đổi, theo đợt kiểm kê hoặc sau khi chính sách cập nhật. Kết quả phải gắn với **version của nội dung/schema, rule set và policy**.

Nếu file thay đổi sau khi quét, nhãn cũ có thể không còn phản ánh nội dung. Để tránh lỗi *time-of-check/time-of-use*, hệ thống export cần xác minh rằng bản được chia sẻ chính là **phiên bản đã được phân loại và phê duyệt**.

### 13.3. Hiệu năng, bảo vệ scanner và phân tán

- Đặt giới hạn CPU, bộ nhớ, số lần retry, độ sâu và dung lượng file cho scanner.
- Quét theo lô có checkpoint; ưu tiên asset mới hoặc có rủi ro cao.
- Không ghi nguyên payload khi parser lỗi; chỉ ghi mã lỗi, asset ID và rule version theo quyền.
- Tránh tạo cache không kiểm soát chứa text trích xuất hoặc sample dữ liệu nhạy cảm.
- Tách quyền đọc nội dung nguồn khỏi quyền ghi label; không cho scanner tự thay đổi dữ liệu nghiệp vụ.
- Giám sát tỷ lệ thất bại, backlog, thời gian hoàn thành và các asset chưa được đánh giá.
- Khi phân loại không sẵn sàng, chọn hành vi đã được chính sách duyệt: chặn luồng nhạy cảm, cách ly hoặc giảm quyền; không mặc định “cho qua”.

### 13.4. Phân loại dữ liệu dẫn xuất và bản sao

Một rule có thể gán nhãn ngay lúc ingestion, nhưng bản sao tiếp theo như CSV, PDF export, BI dataset, log, cache, backup hoặc dữ liệu test phải giữ nhãn hoặc được đánh giá lại có bằng chứng.

Đặc biệt, **bản copy từ nguồn được phân loại `SECRET` không được tự hạ nhãn** chỉ vì công cụ đích không hỗ trợ trường metadata. Nếu thiếu khả năng mang nhãn, cần áp dụng kiểm soát tương đương ở đích hoặc chặn luồng.

## 14. Kết nối nhãn tự động với policy enforcement

Phân loại thường đứng **trước hoặc phối hợp** với hệ thống cấp quyền và bảo vệ dữ liệu:

```mermaid
flowchart LR
    A["Asset + metadata + content"] --> B["Rule-based classifier"]
    B --> C["Category / level / confidence / status"]
    C --> D["Data catalog và lineage"]
    C --> E["Access / purpose policy engine"]
    E --> F["API / BI / DLP / export"]
    D --> G["Retention và deletion workflow"]
    F --> H["Audit quyết định và kiểm tra thực tế"]
    G --> H
```

Ví dụ một tài liệu có `classification=CONFIDENTIAL` và category `PERSONAL_CONTACT`:

- **Truy cập:** chỉ tài khoản/workload có nhiệm vụ và quyền phù hợp.
- **Masking:** tạo bản redacted khi người nhận chỉ cần nội dung không định danh.
- **Chia sẻ:** kiểm tra purpose, recipient và điều kiện áp dụng trước khi xuất dữ liệu.
- **Retention:** dùng policy dựa trên mục đích và nghĩa vụ; không tự suy ra từ một chữ `CONFIDENTIAL`.
- **Xóa:** theo dõi file nguồn, bản dẫn xuất, index, cache, backup và export thuộc phạm vi.
- **Audit:** ghi actor, asset ID, policy version và quyết định, tránh ghi nguyên dữ liệu nhạy cảm.

### 14.1. Pseudocode của cổng xuất dữ liệu

```text
authorizeExport(actor, assetId, purposeId, fields, destination):
    asset = catalog.getVerified(assetId)
    label = classifier.getEffectiveLabel(assetId, asset.version)
    purpose = purposeRegistry.getApproved(purposeId)

    if asset is missing or label is missing:
        deny("Unknown asset or classification")

    if label.state in ["UNKNOWN", "UNSCANNED", "PENDING_REVIEW"]:
        deny("Classification not verified for this export")

    if purpose is missing:
        deny("Unapproved purpose")

    if not accessPolicy.allows(actor, asset, purpose, destination):
        deny("Actor, purpose or recipient not permitted")

    if not processingConditionsSatisfied(asset, purpose, destination):
        deny("Required processing conditions missing")

    if not approvedFieldScopeAllows(fields, asset, purpose):
        deny("Requested fields exceed approved scope")

    output = readMinimumData(asset, fields, purpose)
    output = enforceHandlingRestrictions(output, label, destination)

    if not destinationEnforcesRequiredControls(destination, label):
        deny("Destination cannot protect output")

    registerOutputLineageAndRetention(output, asset, purpose, destination)
    auditMetadataOnly(actor.id, asset.id, purpose.id, "allow")
    deliver(output, destination)
```

Pseudocode chỉ minh họa tư duy thiết kế. Trình tự triển khai thật cần xử lý việc kiểm tra phiên bản trước khi đọc, transaction, quyền theo bản ghi, retry, bảo vệ file tạm và các trường hợp dữ liệu đã chuyển tới đích nhưng bước ghi lineage thất bại.

**Cảnh báo:** `purposeId` và `label` do client tự truyền không phải chứng cứ được phép. Chúng phải được ràng buộc với metadata, danh tính, chính sách và trạng thái phê duyệt đáng tin.

## 15. Governance: ai sửa luật và ai hạ nhãn?

Một bộ luật tồn tại lâu dài sẽ đổi theo schema, quy định, sản phẩm và dữ liệu mới. Cần phân định trách nhiệm:

| Vai trò | Trách nhiệm |
|---|---|
| **Data owner** | Xác định nhóm dữ liệu, mục đích, mức ảnh hưởng và giới hạn sử dụng |
| **Security owner** | Rà soát rủi ro phân loại, mức bảo vệ, DLP, truy cập và ngoại lệ bảo mật |
| **Privacy/legal** | Xác định điều kiện xử lý và nghĩa vụ cần đáp ứng theo bối cảnh |
| **Data steward / taxonomy owner** | Duy trì danh mục category/level, rule registry và chất lượng metadata |
| **Engineering/platform** | Xây classifier, triển khai rule, bảo vệ pipeline, kiểm thử, vận hành |
| **Reviewer có thẩm quyền** | Kiểm tra kết quả mâu thuẫn, trường hợp rủi ro cao và đề nghị hạ nhãn |
| **Risk owner được ủy quyền** | Chấp nhận rủi ro còn lại trong phạm vi và thời hạn có thể cho phép |

Mọi thay đổi rule có thể ảnh hưởng hàng nghìn asset. Vì vậy cần:

1. **Change proposal** mô tả lý do, phạm vi và tác động dự kiến.
2. **Unit/regression tests** cùng bộ mẫu đã được chuẩn hóa.
3. **Dry run/shadow mode** để so nhãn mới với nhãn hiện tại trước khi áp dụng rộng.
4. **Review và phê duyệt** với thay đổi làm giảm mức bảo vệ hoặc mở rộng quyền.
5. **Rollout có giới hạn**, giám sát tỉ lệ nhãn thay đổi và lỗi.
6. **Rollback** rule set, đồng thời sửa những asset đã bị hạ nhãn sai nếu có.
7. **Audit** gồm rule version, người phê duyệt, thời điểm và dữ liệu bị ảnh hưởng ở mức metadata.

Không cho phép người yêu cầu export tự thêm rule “tất cả CSV từ nhóm này đều `PUBLIC`” rồi dùng nó để hạ nhãn nguồn nhạy cảm.

## 16. Tình huống: phân loại file, dữ liệu test và bản export

**Bối cảnh:** Một nền tảng hỗ trợ khách hàng lưu ticket, email, PDF scan và log kỹ thuật. Nhóm vận hành muốn dùng rule engine để phân loại rồi đồng bộ một số tài liệu sang dịch vụ tìm kiếm. Dữ liệu khác được copy vào staging để thử chức năng.

Các tài sản minh họa:

| Tài sản | Tín hiệu | Quyết định ban đầu |
|---|---|---|
| Ticket chứa email thật trong nội dung | Pattern + nguồn support được xác minh | Đề xuất category `PERSONAL_CONTACT`; cần mức bảo vệ theo ngữ cảnh |
| PDF scan có ảnh giấy tờ | Parser text thường không đọc được | Chuyển OCR/review an toàn; không xem “không khớp” là sạch |
| Tài liệu lập trình chứa `demo@example.invalid` | Regex khớp email giả | Có thể false positive; kiểm tra ngữ cảnh/fixture |
| Log có header `Authorization` | Field cấu trúc thuộc nhóm cấm thu | Ngăn ghi ở nguồn, xử lý dữ liệu đã lộ nếu có |
| Dataset tổng hợp số ticket theo tháng | Kết quả từ nguồn nhạy cảm | Đánh giá lại sau tổng hợp, kiểm tra nguy cơ nhóm nhỏ |
| Bản copy ticket vào staging | Exact copy từ asset được phân loại | Không tự hạ nhãn; ưu tiên dữ liệu giả lập và kiểm soát sao chép |

### 16.1. Phương án triển khai

1. Đăng ký nguồn, owner, mục đích, asset ID và data flow của ticket, PDF, logs và kho tìm kiếm.
2. Sử dụng schema/metadata đã xác minh để gắn nhãn ban đầu; kiểm tra nội dung tự do chỉ trong phạm vi cần thiết.
3. Khi PDF không thể quét, trả `UNSCANNED` và hạn chế chia sẻ cho đến khi có xử lý bổ sung.
4. Với regex khớp email giả, không dùng duy nhất kết quả đó để tuyên bố tài liệu chứa hồ sơ khách hàng; ghi evidence và cơ chế review.
5. Tại log producer, loại header nhạy cảm trước khi phát sự kiện; không chỉ redaction ở dashboard.
6. Khi indexing tài liệu, giữ source ID, classification và giới hạn mục đích tại từng chunk hoặc điểm truy xuất.
7. Với staging, tạo dữ liệu giả lập hoặc bản biến đổi được duyệt; không copy nguyên production nếu không cần.
8. Đối với export, policy engine kiểm tra cả nhãn, mục đích, bên nhận, tập trường và retention.

Mục tiêu không chỉ “phát hiện nhiều hơn” mà là **phát hiện đủ đáng tin để kiểm soát những hành động có hậu quả**.

## 17. Kiểm thử rule-based classification

| Nhóm kiểm thử | Thao tác | Kết quả mong đợi |
|---|---|---|
| **Tên field** | Thêm `customer_email` vào schema đã xác minh | Category được đề xuất/áp dụng theo rule version |
| **Tên gần giống** | Thêm boolean `email_sent` | Không coi là giá trị email chỉ vì trùng từ |
| **Pattern dương tính** | Văn bản thử chứa `demo@example.invalid` | Bộ dò trả evidence đúng, không ghi giá trị vào audit |
| **Pattern âm tính** | Chuỗi gần giống email nhưng không khớp điều kiện | Không kết luận sai; theo dõi chất lượng bộ dò |
| **Nội dung ngữ cảnh** | Tài liệu hướng dẫn có dữ liệu giả | Không tự gán mức nhạy cảm cao khi thiếu bằng chứng |
| **Bí mật kỹ thuật** | Trường annotation `CRYPTOGRAPHIC_SECRET` | Mức bảo vệ và handling requirement phù hợp |
| **Xung đột luật** | Hai luật đề xuất mức khác nhau | Không hạ mức trái policy; ghi conflict/review |
| **Nhãn nguồn** | Copy asset đã xác minh nhãn `SECRET` | Giữ nhãn và lineage |
| **Hạ nhãn** | Client gửi `classification=PUBLIC` | Không thay nhãn đã phê duyệt |
| **File không quét** | PDF bị mã hóa hoặc lỗi parser | `UNSCANNED`, hạn chế chia sẻ |
| **OCR/scan** | File ảnh chứa thông tin thử | Được quét hoặc ghi cần review; không tự coi an toàn |
| **Nhóm nhỏ** | Báo cáo tổng hợp chỉ có một cá nhân | Không tự hạ nhãn thành `PUBLIC` |
| **Sai mục đích** | Yêu cầu dùng email cho report chỉ cần số đơn | Chặn field không cần theo policy |
| **Log/trace** | Log request thử có token giả | Không ghi token tại nguồn, collector, lỗi hoặc export |
| **Schema drift** | Thêm cột mới vào API/event | Phát hiện và yêu cầu rà soát/policy cập nhật |
| **Rule version** | Bật bộ luật V2 trên một nhóm asset | Kết quả truy vết theo version, có rollback |
| **Quyền scanner** | Scanner truy cập nguồn ngoài scope | Bị từ chối, audit metadata |
| **DLP/export** | Export file chứa dữ liệu nhạy cảm sang đích chưa duyệt | Bị chặn vì policy, không chỉ gắn nhãn |
| **Backup/restore** | Khôi phục asset sau khi thay đổi nhãn hoặc xóa | Tái áp dụng nhãn, quyền và retention thích hợp |
| **Performance** | Quét file lớn, mẫu dễ gây regex chậm | Giới hạn tài nguyên, không làm treo pipeline |
| **Deletion** | Xóa nguồn và bản dẫn xuất tới hạn | Index, cache, bản export thuộc phạm vi được xử lý và có evidence |

Các test nên kiểm tra **đầu ra của hệ thống ở điểm nhận**, không chỉ xem hàm phân loại trả tên nhãn. Nếu classifier hoạt động nhưng exporter bỏ qua nhãn, chính sách không được thực thi.

### 17.1. Các chỉ số nên theo dõi

- Tỷ lệ data asset có classification, category, owner và purpose đã được xác minh.
- Phần trăm tài sản bị `UNKNOWN`, `UNSCANNED` hoặc `PENDING_REVIEW`.
- Precision/recall theo rule, loại dữ liệu, nguồn và định dạng.
- Số false negative nghiêm trọng được phát hiện từ kiểm toán/sự cố.
- Tỷ lệ rule có unit/regression test và owner.
- Số lần hạ nhãn, thay đổi rule hoặc ngoại lệ chưa có phê duyệt.
- Thời gian từ khi asset thay đổi đến khi phân loại lại hoàn tất.
- Tỷ lệ dữ liệu downstream giữ nhãn và lineage.
- Tỷ lệ export bị chặn vì sai mục đích hoặc đích nhận.
- Tỷ lệ bản sao quá hạn được xử lý theo retention và xóa.
- Số credential thực bị phát hiện trong log/repository cùng thời gian khắc phục.

Đừng chỉ tối ưu “số lượng phát hiện”. Một scanner tạo hàng nghìn cảnh báo giả có thể khiến đội vận hành bỏ qua rủi ro thực, trong khi hệ thống ít cảnh báo có thể đơn giản vì chưa quét đủ nguồn.

## 18. Những sai lầm thường gặp

1. **Đánh đồng pattern match với quyết định phân loại cuối cùng.** Thiếu ngữ cảnh, nguồn và mức ảnh hưởng.
2. **Xem nhãn là quyền xử lý.** Classification không tự tạo căn cứ hay cho phép dùng dữ liệu cho mục đích mới.
3. **Tin tên field tuyệt đối.** Trường `email_sent` khác `customer_email`; `payload` có thể chứa bí mật.
4. **Rule chạy sau ghi đè rule chạy trước.** Có thể hạ nhãn vô tình và tạo kết quả không ổn định.
5. **Không có trạng thái chưa biết.** “Không match” bị coi là “dữ liệu công khai”.
6. **Không xử lý parser/OCR thất bại.** PDF scan hoặc tài liệu mã hóa lọt qua như tài liệu sạch.
7. **Ghi giá trị khớp vào audit.** Tạo kho dữ liệu nhạy cảm mới trong log hệ thống phân loại.
8. **Dùng regex không giới hạn.** Dễ nghẽn tài nguyên hoặc bị khai thác với input lớn.
9. **Chỉ quét bảng nghiệp vụ.** Bỏ qua file, log, cache, backup, event, test data và dữ liệu dẫn xuất.
10. **Chỉ gắn nhãn ở nguồn.** Sau convert, export, OCR hoặc RAG, nhãn mất ở downstream.
11. **Cho phép client tự quyết nhãn hoặc purpose.** Tạo đường vượt chính sách.
12. **Dùng nhãn cũ sau khi nội dung thay đổi.** Quyết định không còn khớp phiên bản dữ liệu.
13. **Không có phiên bản và review rule.** Khó giải thích vì sao một asset bị hạ nhãn hoặc chặn chia sẻ.
14. **Tự động hạ nhãn sau masking không kiểm chứng.** Dữ liệu vẫn có thể liên kết hoặc tái nhận diện.
15. **Không kết nối với enforcement.** Nhãn `SECRET` có trong catalog nhưng exporter và dashboard vẫn mở.
16. **Không có tiêu chí retention/xóa.** Asset đã được phân loại nhưng bản sao tiếp tục tồn tại vô thời hạn.

## 19. Bài tập thực hành

**Bối cảnh:** Một ứng dụng đặt lịch có bảng `appointments`, API Spring Boot, email hỗ trợ, tệp PDF, ảnh scan, log, data warehouse và môi trường staging. Tổ chức muốn thiết lập classifier dựa trên luật để bảo vệ dữ liệu, đồng thời cho phép dashboard thống kê số lịch theo ngày.

Hệ thống có các tài sản giả lập sau:

- Bảng `appointments` có `appointment_id`, `contact_email`, `contact_phone`, `appointment_date`, `notes` và `status`.
- Ticket hỗ trợ chứa đoạn email giả lập, có thể chứa ghi chú tự do.
- PDF scan có số liên hệ trong ảnh, không có text layer.
- File cấu hình thử chứa chuỗi token giả lập.
- Log hiện ghi URL đầy đủ và một số HTTP headers.
- Dataset báo cáo hiện nhận toàn bộ bảng `appointments` dù chỉ cần số lịch hoàn tất theo ngày.

Hãy hoàn thành các nhiệm vụ:

1. Xác định **data category**, mức phân loại sơ bộ và mục đích cho từng asset/field. Giải thích những trường hợp cần xác minh ngữ cảnh.
2. Viết ít nhất năm **rule definitions** với `rule_id`, `scope`, điều kiện, category/level đề xuất, priority và review action.
3. Phân biệt rule phát hiện thông tin nhạy cảm với rule **chặn field không cần cho mục đích báo cáo**.
4. Thiết kế precedence khi một field nguồn đã được gắn `CONFIDENTIAL` nhưng một scanner chỉ phát hiện “văn bản thông thường”.
5. Xây dựng trạng thái và quy trình khi PDF scan không OCR được, file mã hóa hoặc dữ liệu thiếu provenance.
6. Đề xuất cấu trúc YAML cho một bản ghi classification result gồm rule version, evidence metadata, nguồn và review status.
7. Thiết kế data map để nhãn đi cùng bản sao sang log, export, BI, staging và các file dẫn xuất.
8. Sửa thiết kế log để không ghi raw URL query hoặc HTTP header chứa credential; đưa ra hai bài test cho đường lỗi.
9. Thiết kế dataset báo cáo tối thiểu gồm ngày và số lịch hoàn tất; đánh giá khả năng suy luận từ nhóm nhỏ trước khi hạ nhãn.
10. Xây ít nhất mười test dương tính/âm tính, conflict, schema drift, export, backup/restore và xóa.
11. Nêu vai trò của data owner, security owner, data steward và engineering trong thay đổi rule/hạ nhãn.

**Gợi ý hướng giải:** Tên field `contact_email` và `contact_phone` là tín hiệu mạnh nhưng cần kiểm tra nguồn/schema để quyết định mức chính thức. `notes` là trường tự do: không thể coi an toàn chỉ vì không khớp pattern phổ biến. PDF scan cần OCR hoặc review; OCR thất bại thì không hạ mức. Mã token giả trong fixture giúp test quy tắc phát hiện mà không đưa bí mật thật vào bài học. Report theo ngày không cần địa chỉ liên hệ hoặc ghi chú; luồng báo cáo nên có giới hạn trường, quyền và retention riêng. Khi thay luật, phải chạy regression test và ghi version trước khi triển khai.

**Ghi nhớ:** *Rule-based classification* sử dụng các quy tắc minh bạch và có phiên bản để phát hiện và gắn nhãn dữ liệu dựa trên schema, nội dung, metadata, provenance và ngữ cảnh. Kết quả tốt gồm **category, level, trạng thái, bằng chứng và nguồn**; không chỉ một cờ `sensitive`. Cần xử lý xung đột, sai số và dữ liệu chưa biết một cách an toàn, rồi kết nối nhãn với quyền truy cập, purpose limitation, masking, DLP, retention, xóa và các bản sao. Chỉ khi chính sách được thực thi và kiểm thử trong luồng thật thì phân loại tự động mới góp phần giảm rủi ro dữ liệu.
