# Legal obligation: Nghĩa vụ pháp lý và trách nhiệm giải trình khi xử lý dữ liệu

> **Chương:** Cơ sở và trách nhiệm  
> **Phạm vi:** Thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm, xác định mục đích và phạm vi chia sẻ đến masking, hạn chế thu thập, retention, xóa và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **legal obligation** (nghĩa vụ pháp lý) như một lý do hoặc, trong những khung pháp lý phù hợp, một căn cứ xử lý dữ liệu; phân biệt nó với hợp đồng thương mại và chính sách nội bộ.
2. Xác định các yếu tố phải kiểm tra trước khi viện dẫn nghĩa vụ: quy định áp dụng, chủ thể có nghĩa vụ, hoạt động bắt buộc, dữ liệu cần thiết, nơi nhận và thời điểm thực hiện.
3. Chứng minh việc có nghĩa vụ lưu giữ hoặc báo cáo **không đồng nghĩa** được thu thập, sao chép hay sử dụng mọi dữ liệu.
4. Thiết kế ma trận `obligation → purpose → data → recipient → retention` liên kết với phân loại, masking, giới hạn quyền và xóa dữ liệu.
5. Xử lý xung đột có vẻ xảy ra giữa yêu cầu xóa, lịch retention, yêu cầu cung cấp dữ liệu và nhu cầu vận hành.
6. Tạo bằng chứng có thể kiểm toán: nguồn nghĩa vụ, quyết định pháp lý/nghiệp vụ, chính sách và kết quả kiểm soát thực tế.
7. Áp dụng nguyên tắc này vào API, báo cáo, log, backup, môi trường test và hệ thống đối tác.

## 1. Legal obligation là gì?

**Legal obligation** là một **nghĩa vụ do nguồn pháp luật có hiệu lực và áp dụng cho một chủ thể nhất định đặt ra**. Nghĩa vụ có thể đòi hỏi tổ chức ghi nhận, xử lý, bảo quản hoặc cung cấp một số dữ liệu cho một nhiệm vụ được xác định. Trong một số hệ thống pháp luật về bảo vệ dữ liệu, việc xử lý *cần thiết để tuân thủ nghĩa vụ pháp lý áp dụng cho bên chịu trách nhiệm xử lý* có thể là một căn cứ xử lý riêng.

Ví dụ khái niệm: doanh nghiệp có thể phải giữ những chứng từ và trường thông tin nhất định để thực hiện nghĩa vụ kế toán, thuế hoặc báo cáo theo quy định áp dụng. Điều đó không tự tạo quyền lưu toàn bộ lịch sử duyệt web, mọi nội dung trao đổi với khách hàng hoặc dữ liệu không liên quan tới chứng từ phải giữ.

Điểm mấu chốt là **xác định chính xác nghĩa vụ và chứng minh từng hoạt động xử lý thực sự cần để tuân thủ nghĩa vụ đó**. Chỉ ghi `legal_obligation=true` trong catalog không đủ để giải thích dữ liệu nào bắt buộc, ai được xem và khi nào có thể xóa.

### 1.1. Tại sao chủ đề này thuộc phân loại và tối thiểu hóa dữ liệu?

Trong vòng đời dữ liệu, một tổ chức thường cần ra các quyết định:

- Có **bắt buộc phải thu thập** trường nào không, hay chỉ có nghĩa vụ lưu những thông tin đã phát sinh hợp lệ?
- Thông tin phải lưu ở **dạng gốc**, dưới dạng chứng từ, bản tóm tắt hay bản ghi đã giảm độ chi tiết?
- Nghĩa vụ áp dụng cho **mọi người dùng**, hay chỉ trường hợp, sản phẩm, loại giao dịch hoặc đối tượng cụ thể?
- Có phải **chuyển dữ liệu** cho một cơ quan, tổ chức nhận hoặc đối tác nào không, với quy trình xác minh thẩm quyền ra sao?
- Nếu mục đích dịch vụ đã kết thúc, dữ liệu nào **vẫn phải giữ** vì nghĩa vụ khác và dữ liệu nào nên xóa?
- Log, cache, bản sao lưu và dữ liệu kiểm thử có thực sự thuộc **phạm vi phải giữ** không?

Mỗi câu trả lời giúp giảm phạm vi dữ liệu mà vẫn bảo đảm hoàn thành nghĩa vụ phù hợp.

## 2. Phân biệt legal obligation với các khái niệm gần nhau

| Khái niệm | Bản chất | Ví dụ | Lưu ý khi thiết kế |
| --- | --- | --- | --- |
| **Nghĩa vụ pháp lý** | Trách nhiệm do nguồn pháp luật có hiệu lực áp dụng cho tổ chức/chủ thể | Lưu một loại chứng từ bắt buộc theo luật áp dụng | Ghi nguồn, điều kiện và đúng dữ liệu cần thiết |
| **Nghĩa vụ hợp đồng** | Cam kết giữa các bên trong một thỏa thuận | Nhà cung cấp yêu cầu gửi toàn bộ hồ sơ khách hàng | Hợp đồng tự thân không biến mọi yêu cầu của nhà cung cấp thành nghĩa vụ pháp lý theo căn cứ này |
| **Chính sách nội bộ** | Quy tắc tự tổ chức ban hành | “Giữ tất cả log trong 5 năm để tiện tra cứu” | Phải đánh giá mục đích, tính cần thiết và điều kiện áp dụng; không viện dẫn như luật |
| **Căn cứ xử lý** | Điều kiện cho phép xử lý theo khuôn khổ pháp lý liên quan | Nghĩa vụ pháp lý có thể là một căn cứ trong một số khuôn khổ | Không đồng nhất với mục đích hoặc việc có quyền truy cập |
| **Mục đích xử lý** | Kết quả cụ thể cần đạt | Lập và lưu chứng từ phục vụ nghĩa vụ báo cáo | Phải đủ rõ để chọn dữ liệu và hệ thống liên quan |
| **Quyền truy cập** | Khả năng một vai trò đọc/sửa/xuất dữ liệu | Tài khoản bộ phận kế toán | Có quyền kỹ thuật chưa chứng minh nhu cầu ở từng giao dịch |
| **Yêu cầu cung cấp dữ liệu** | Một yêu cầu từ cơ quan/tổ chức/cá nhân | Văn bản đề nghị cung cấp hồ sơ | Phải kiểm tra căn cứ, thẩm quyền, phạm vi và thủ tục; yêu cầu không mặc nhiên hợp lệ |
| **Legal hold / tạm giữ** | Giữ dữ liệu vì một yêu cầu tố tụng/tranh chấp hoặc nghĩa vụ cụ thể | Tạm dừng xóa chứng cứ liên quan đến vụ việc | Phải có phạm vi, chủ sở hữu, điều kiện gỡ và kiểm soát truy cập riêng |

Một thỏa thuận giữa doanh nghiệp và nhà cung cấp dịch vụ có thể chứa điều khoản ràng buộc về mặt hợp đồng, nhưng **không nên tự suy** rằng nghĩa vụ hợp đồng đó đủ để dùng căn cứ “legal obligation” trong mọi khuôn khổ bảo vệ dữ liệu. Tương tự, một quyết định kinh doanh như “giữ toàn bộ dữ liệu để tránh rủi ro” không phải bản mô tả một nghĩa vụ pháp lý cụ thể.

### 2.1. Ví dụ về khuôn khổ GDPR

Trong GDPR của Liên minh châu Âu, **Điều 6(1)(c)** đề cập việc xử lý cần thiết để tuân thủ nghĩa vụ pháp lý áp dụng cho **controller** (bên kiểm soát dữ liệu). **Điều 6(3)** liên quan đến cơ sở trong luật Liên minh hoặc luật quốc gia thành viên, tùy trường hợp. Đây là ví dụ để hiểu cách một khung pháp lý mô hình hóa căn cứ; không thể dùng nhãn `GDPR_6_1_C` để hợp thức hóa một nghĩa vụ không đáp ứng các điều kiện đó.

Đối với hệ thống triển khai ở Việt Nam hoặc nhiều quốc gia, phải đánh giá **quy định có hiệu lực tại thời điểm xử lý, phạm vi lãnh thổ, lĩnh vực và vai trò của tổ chức**. Cấu trúc, quyền, thời hạn và điều kiện áp dụng có thể khác; không sao chép máy móc một căn cứ từ GDPR sang hệ thống pháp luật khác.

## 3. Điều kiện cần kiểm tra trước khi viện dẫn nghĩa vụ

Một nghĩa vụ chỉ có ý nghĩa thiết kế khi trả lời được từng câu hỏi:

1. **Nguồn:** Quy định, quyết định hoặc yêu cầu có giá trị pháp lý nào tạo ra nghĩa vụ? Phiên bản và ngày hiệu lực?
2. **Chủ thể:** Nghĩa vụ áp dụng cho pháp nhân/bộ phận/vai trò nào? Tổ chức là bên kiểm soát, bên xử lý hay chỉ là nhà cung cấp dịch vụ?
3. **Điều kiện kích hoạt:** Loại giao dịch, người dùng, vùng lãnh thổ, sự kiện, kỳ báo cáo hoặc tình huống nào làm nghĩa vụ phát sinh?
4. **Hành động bắt buộc:** Thu thập, ghi nhận, bảo quản, xác minh, báo cáo hay cung cấp theo yêu cầu? Không nên nhập các hành động này thành một.
5. **Dữ liệu tối thiểu:** Trường nào cần để thực hiện hành động; có bắt buộc bản gốc hay một bản tổng hợp/chứng từ phù hợp đã đủ?
6. **Người nhận và quyền:** Cơ quan, vai trò hoặc đơn vị nào được nhận; kênh và giới hạn tiếp cận ra sao?
7. **Thời gian:** Bắt đầu, thời hạn, mốc kết thúc, ngoại lệ hợp lệ và điều kiện xóa?
8. **Trách nhiệm giải trình:** Ai phê duyệt cách diễn giải, ai triển khai, bằng chứng nào xác nhận tuân thủ?

Nếu thiếu nguồn hoặc chưa xác định được điều kiện áp dụng, ghi trạng thái `pending_legal_review` thay vì tự gán chắc chắn một căn cứ cho toàn bộ dữ liệu.

### 3.1. Cần thiết để tuân thủ không đồng nghĩa hữu ích về sau

Tính cần thiết phải gắn với **nghĩa vụ đã xác định**. Ví dụ, nghĩa vụ lưu chứng từ giao dịch có thể đòi hỏi các thuộc tính chứng từ cụ thể, nhưng không nhất thiết cần:

- ảnh đại diện và ngày sinh của mọi người mua;
- vị trí GPS liên tục của khách hàng;
- nội dung từng request/response và token truy cập trong log;
- toàn bộ bản sao hồ sơ khách sang môi trường thử nghiệm;
- quyền truy cập chung cho mọi nhân viên của tổ chức.

Một tập dữ liệu rất rộng có thể thuận tiện cho bộ phận vận hành nhưng vẫn vượt khỏi điều kiện cần để thực hiện nghĩa vụ.

## 4. Từ nghĩa vụ pháp lý đến mục đích xử lý tường minh

**Nghĩa vụ** là yêu cầu phải đáp ứng; **mục đích xử lý** diễn tả hoạt động và kết quả cần tạo từ dữ liệu.

Ví dụ mô tả chưa đủ: “Lưu thông tin theo luật”.  
Mô tả đủ cụ thể hơn: “Lưu loại chứng từ giao dịch và các trường bắt buộc trong khoảng thời gian do quy định áp dụng yêu cầu, để phục vụ lập báo cáo và cung cấp chứng từ theo đúng thẩm quyền.”

Tuyên bố mục đích có thể liên kết với **mã nghĩa vụ**, **sự kiện kích hoạt**, **đối tượng**, **phạm vi xử lý** và **chính sách lưu giữ**.

```text
Nguồn nghĩa vụ có hiệu lực
    -> Chủ thể và điều kiện áp dụng
    -> Hành động bắt buộc
    -> Mục đích xử lý tường minh
    -> Dữ liệu đủ và cần thiết
    -> Người dùng / người nhận được phép
    -> Vòng đời và cách kết thúc
    -> Kiểm chứng và bằng chứng giải trình
```

Một hệ thống có thể xử lý cùng một trường cho nhiều mục đích, chẳng hạn email để gửi xác nhận giao dịch và địa chỉ liên hệ cho chứng từ bắt buộc trong một trường hợp cụ thể. Các mục đích phải có **đánh giá và vòng đời riêng**. Đừng gắn “nghĩa vụ pháp lý” cho toàn bộ hồ sơ chỉ vì một phần nhỏ của hồ sơ phải lưu.

## 5. Mô hình ma trận obligation → purpose → data → retention

Một bảng tham chiếu làm rõ cách chọn dữ liệu:

| Thuộc tính | Câu hỏi phải trả lời | Ví dụ minh họa |
| --- | --- | --- |
| `obligation_id` | Nghĩa vụ được nhận diện bằng mã nào? | `FINANCIAL_RECORD_KEEPING` |
| `source_reference` | Nguồn pháp lý và phiên bản nào? | Tham chiếu văn bản/điều khoản đã được đánh giá |
| `applicable_entity` | Tổ chức hoặc nhóm giao dịch nào chịu nghĩa vụ? | Pháp nhân và loại giao dịch áp dụng |
| `trigger` | Khi nào nghĩa vụ phát sinh? | Giao dịch hoàn tất và phát sinh chứng từ |
| `purpose_id` | Xử lý để tạo ra kết quả cụ thể nào? | `RETAIN_REQUIRED_TRANSACTION_RECORD` |
| `required_records` | Chứng từ/trường thông tin tối thiểu nào? | Những trường thực sự được quy định hoặc cần cho chứng từ |
| `sensitivity` | Dữ liệu thuộc nhóm nhạy cảm nào? | Nhãn theo taxonomy nội bộ |
| `recipient` | Ai được truy cập/nhận theo điều kiện nào? | Vai trò kế toán được phân quyền; nơi nhận hợp lệ khi có yêu cầu |
| `retention_rule` | Điều kiện tính hạn, thời gian giữ và ngoại lệ? | Quy tắc đã được bộ phận có trách nhiệm phê duyệt |
| `deletion_action` | Sau khi hết cần xử lý thì làm gì? | Xóa, giảm chi tiết hoặc giữ tiếp theo ngoại lệ hợp lệ |
| `owner` / `reviewed_at` | Ai chịu trách nhiệm và lần xem gần nhất? | Chủ nghĩa vụ; ngày rà soát |
| `evidence_ref` | Bằng chứng nào hỗ trợ quyết định? | Mã hồ sơ đánh giá và kiểm tra kiểm soát |

Đừng lưu toàn văn hồ sơ cá nhân vào ma trận chỉ để chứng minh một trường thuộc nhóm nào. Metadata về tên trường, lý do, nguồn và tham chiếu bằng chứng thường đủ cho công việc quản trị.

### 5.1. Ví dụ policy metadata bằng YAML

Đây là **cấu trúc minh họa** để bàn về thiết kế. Nó không phải file cấu hình thực thi của một engine và không đại diện cho quy định pháp luật tại một quốc gia cụ thể.

```yaml
obligation_id: FINANCIAL_RECORD_KEEPING
obligation_state: legal_review_required
source_reference: "REGULATION-REFERENCE-TO-BE-CONFIRMED"
applicable_to:
  entity: "relevant_legal_entity"
  transactions: "qualifying_transactions_only"
purpose:
  id: RETAIN_REQUIRED_TRANSACTION_RECORD
  description: "Lưu chứng từ bắt buộc cho nghĩa vụ được xác nhận"
data:
  required_fields_ref: "approved_record_schema"
  classification_ref: "transaction_record_classification"
recipients:
  - role: "authorized_finance"
    condition: "assigned_accountability_task"
retention:
  policy_ref: "approved_record_retention_schedule"
  trigger: "defined_record_event"
  exception_review: true
controls:
  prevent_reuse_for_unrelated_analytics: true
  exclude_raw_record_from_debug_logs: true
  prohibit_unreviewed_production_copy_to_test: true
accountability:
  owner: "finance_and_legal_reviewers"
  status: "pending_confirmation"
```

Khi chưa xác minh nguồn và hiệu lực, việc để trạng thái chờ đánh giá quan trọng hơn việc điền số năm hoặc điều khoản đoán định.

## 6. Ví dụ xuyên suốt: đơn hàng, chứng từ và vận chuyển

Giả sử một nền tảng bán hàng xử lý ba hoạt động:

1. **Giao hàng** theo đơn đặt mua sản phẩm vật lý.
2. **Lập và lưu chứng từ giao dịch** theo nghĩa vụ áp dụng.
3. **Tổng hợp số đơn theo khu vực** để lập báo cáo vận hành.

Mỗi hoạt động có mục đích và tập dữ liệu riêng:

| Hoạt động | Dữ liệu có thể đủ | Lý do có thể phù hợp | Không nên chuyển theo mặc định |
| --- | --- | --- | --- |
| Giao hàng | Mã đơn, tên người nhận, địa chỉ đủ giao; liên hệ nếu có điều kiện | Thực hiện việc giao kiện hàng | Toàn bộ lịch sử truy cập, dữ liệu nhân khẩu học |
| Lưu chứng từ bắt buộc | Những trường chứng từ mà nguồn nghĩa vụ áp dụng yêu cầu | Đáp ứng nghĩa vụ đã được xác nhận | Payload giao hàng thô, token đăng nhập, chat hỗ trợ không liên quan |
| Thống kê theo khu vực | Mã vùng, thời điểm và số liệu tổng hợp | Hoạch định năng lực | Họ tên, số liên hệ, địa chỉ chi tiết của mọi người mua |

Các trường của chứng từ bắt buộc phải được xác định **từ nghĩa vụ thực sự áp dụng**, không suy ra theo ví dụ này. Trường phù hợp cho giao hàng không tự động bắt buộc trong chứng từ kế toán và ngược lại.

### 6.1. Tách dữ liệu phục vụ nghĩa vụ khỏi hồ sơ rộng

Có thể thiết kế một tập dữ liệu lưu chứng từ được chuẩn hóa, có quyền truy cập và lịch giữ riêng. Chỉ những bản ghi/trường đã xác nhận là cần cho nghĩa vụ mới được chuyển vào luồng này.

```mermaid
flowchart LR
    A[Đơn hàng được tạo] --> B[Service giao hàng]
    A --> C[Luồng chứng từ theo nghĩa vụ đã xác nhận]
    A --> D[Thống kê theo khu vực]
    B --> E[Đối tác vận chuyển nhận trường được duyệt]
    C --> F[(Kho chứng từ có retention và phân quyền)]
    D --> G[Báo cáo tổng hợp]
    A --> H[Log có schema và dữ liệu chẩn đoán tối thiểu]
```

Khi đơn hàng hoàn tất, một số trường có thể hết cần cho giao nhận, nhưng những bản ghi chứng từ khác có thể tiếp tục được lưu theo nghĩa vụ hợp lệ. Cần quản lý **đúng bản ghi và bản sao phải giữ**, không kéo dài vòng đời toàn bộ bảng chỉ vì một mục đích khác còn hiệu lực.

### 6.2. Lưu đúng lượng dữ liệu

Nếu hệ thống chỉ cần mã chứng từ, ngày lập và các thành phần đã được quy định, một bản dump đầy đủ `Customer` là sai lệch thiết kế. Với ORM và database, sử dụng projection/hợp đồng dữ liệu rõ ràng, tránh `SELECT *` hoặc serialize nguyên entity vào kho lưu chứng từ.

Ví dụ pseudocode về ranh giới:

```text
eligible = applicabilityPolicy.applies(transaction, legalEntity)
if eligible:
    approvedFields = obligationCatalog.getRequiredFields(obligationId)
    record = projectAndValidate(transaction, approvedFields)
    retainedRecordStore.save(record, retentionRuleId)
else:
    skipLegalObligationRetentionForThisPurpose()
```

Logic trên chỉ minh họa mối liên hệ; muốn triển khai cần định nghĩa chính xác rule, thời gian, quyền và kiểm soát lỗi. Một rule trả về `false` chưa chắc cho phép xóa dữ liệu nếu còn mục đích/ nghĩa vụ hợp lệ khác.

## 7. Cần dữ liệu gì và với độ chi tiết nào?

Một nghĩa vụ có thể quy định rõ trường, loại tài liệu, mẫu chứng từ hoặc chỉ kết quả cần báo cáo. Khi đó phải đánh giá mức chi tiết cần thiết theo nguồn áp dụng.

| Câu hỏi | Ví dụ điều chỉnh |
| --- | --- |
| Có cần thông tin cá nhân trực tiếp không? | Nếu báo cáo chỉ cần tổng số, ưu tiên số liệu tổng hợp, trừ khi nghĩa vụ yêu cầu bản ghi chi tiết |
| Có cần bản scan giấy tờ hay một trạng thái xác minh? | Chỉ lưu bản scan khi thực sự có yêu cầu hoặc căn cứ riêng và kiểm soát phù hợp |
| Có cần toàn bộ lịch sử hay chỉ kỳ báo cáo? | Chọn đúng kỳ và loại chứng từ, tránh kéo tất cả |
| Có cần lưu bản dữ liệu chưa xử lý? | Nếu một chứng từ đã xác thực đủ, hạn chế lưu thêm raw request hoặc bản sao tạm |
| Có phải nêu rõ nơi nhận không? | Chỉ cấp quyền cho chức năng/bên được phép nhận theo điều kiện cụ thể |
| Có cần định danh cả dữ liệu thử nghiệm không? | Thường có thể dùng dữ liệu giả lập, không đồng nhất môi trường test với nghĩa vụ lưu hồ sơ |

Với trường **thực sự bắt buộc nhưng nhạy cảm**, giải pháp là kết hợp thu thập đúng nhu cầu và biện pháp bảo vệ: phân loại, hạn chế quyền, mã hóa phù hợp, masking khi hiển thị, kiểm toán và thời hạn lưu được quản lý.

## 8. Legal obligation và phân loại dữ liệu

Nhãn có thể mang nhiều thuộc tính độc lập:

| Chiều metadata | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `data_category` | `transaction.financial` | Dữ liệu thuộc nhóm nào |
| `sensitivity` | `confidential` | Mức bảo vệ theo taxonomy tổ chức |
| `purpose_id` | `RETAIN_REQUIRED_TRANSACTION_RECORD` | Hoạt động cần dùng dữ liệu |
| `legal_basis_ref` | `obligation_registry:FINANCIAL_RECORD_KEEPING` | Tham chiếu hồ sơ nghĩa vụ đã được xác minh |
| `retention_rule` | `finance_record_schedule` | Lịch giữ/xóa theo điều kiện |
| `allowed_recipients` | `authorized_finance` | Người nhận có điều kiện |
| `classification_state` | `confirmed` / `pending_review` | Độ tin cậy và trạng thái quyết định |

Nhãn `legal_basis_ref` không tự đủ chứng minh nguồn quy định đang có hiệu lực hay đang áp dụng cho một bản ghi. Khi các điều kiện thay đổi, hệ thống phải đánh giá lại trên **đúng người dùng, loại giao dịch, thời điểm và khu vực pháp lý**.

### 8.1. Gắn nhãn căn cứ không cho phép thay đổi mục đích

Một record lưu để đáp ứng nghĩa vụ pháp lý không mặc nhiên được phép tái sử dụng cho **tiếp thị, phân tích hành vi, huấn luyện mô hình hoặc thử nghiệm sản phẩm**. Những hoạt động mới phải được đánh giá riêng về mục đích, điều kiện xử lý và mức dữ liệu cần thiết.

Kể cả khi hệ thống có quyền truy cập database, chức năng xuất báo cáo chỉ nên nhận tập trường cần cho báo cáo đó. **Có thể lưu hợp lệ không đồng nghĩa mọi cách dùng đều hợp lệ.**

## 9. Legal obligation và quyền truy cập, chia sẻ dữ liệu

Cần phân biệt ba trường hợp:

1. **Người trong tổ chức dùng dữ liệu để hoàn thành nghĩa vụ:** cấp quyền theo công việc, tài sản và tình trạng xử lý.
2. **Bên nhận được pháp luật chỉ định hoặc được xác định theo thủ tục hợp lệ:** kiểm tra yêu cầu, thẩm quyền, phạm vi, thời hạn, kênh truyền và bằng chứng cung cấp.
3. **Bên thứ ba thực hiện dịch vụ kỹ thuật:** hợp đồng xử lý hoặc hoạt động hỗ trợ không mặc nhiên biến họ thành người có quyền nhận mọi thông tin; giới hạn tập trường và mục đích.

Nếu một văn bản đề nghị cung cấp “toàn bộ thông tin khách hàng”, không nên lấy yêu cầu đó làm chỉ thị kỹ thuật chạy `SELECT *` ngay. Bộ phận có thẩm quyền của tổ chức cần xác minh căn cứ, phạm vi pháp lý, đối tượng, khoảng thời gian, tính phù hợp của yêu cầu và quy trình phê duyệt.

### 9.1. Mô hình luồng cung cấp dữ liệu có kiểm soát

```mermaid
flowchart TD
    A[Nhận yêu cầu báo cáo/cung cấp dữ liệu] --> B[Xác minh nguồn và thẩm quyền]
    B --> C[Đối chiếu nghĩa vụ, chủ thể, thời điểm và phạm vi]
    C --> D{Yêu cầu hợp lệ và đủ thông tin?}
    D -->|Không| E[Chuyển đánh giá hoặc yêu cầu làm rõ]
    D -->|Có| F[Chọn đúng tập bản ghi và trường cần thiết]
    F --> G[Người có thẩm quyền duyệt theo quy trình]
    G --> H[Truyền qua kênh được kiểm soát]
    H --> I[Ghi bằng chứng tối thiểu về quyết định và phạm vi]
```

Bằng chứng kiểm toán nên ghi **mã yêu cầu, căn cứ đã kiểm tra, người duyệt, danh mục dữ liệu, thời điểm, nơi nhận và kết quả**, thay vì nhân bản toàn bộ hồ sơ cá nhân vào audit log.

## 10. Nghĩa vụ lưu giữ và quyền yêu cầu xóa

Một yêu cầu xóa dữ liệu không nên được xử lý bằng hai cực đoan: **xóa mọi thứ ngay bất kể nghĩa vụ** hoặc **từ chối toàn bộ vì “cần lưu theo luật”**.

Cần đánh giá theo từng nhóm dữ liệu, mục đích và nguồn nghĩa vụ:

- Trường nào cần cho nghĩa vụ đã xác định, ở bản ghi nào và trong bao lâu?
- Mục đích dịch vụ ban đầu đã kết thúc chưa?
- Có ngoại lệ lưu giữ được pháp luật liên quan cho phép/yêu cầu không?
- Có thể **hạn chế sử dụng** trong thời gian giữ bắt buộc không?
- Dữ liệu nào ở cache, bản sao phân tích, hệ thống thử nghiệm và log **không thuộc phần phải giữ**?
- Khi hết điều kiện giữ, làm thế nào kích hoạt xóa/giảm chi tiết và kiểm tra bản sao?

Quy trình xử lý quyền của người có dữ liệu và các ngoại lệ phụ thuộc khung pháp lý áp dụng. **Không nên tuyên bố rằng mọi yêu cầu xóa đều phải được chấp nhận hoặc đều được miễn trừ** nếu chưa kiểm tra căn cứ và loại dữ liệu.

### 10.1. Phân tách dữ liệu theo nhu cầu lưu

Giả sử:

- Một bản ghi chứng từ bắt buộc cần tiếp tục giữ.
- Số điện thoại trong cache giao hàng đã hết tác dụng.
- Dữ liệu lịch sử thao tác trong dashboard vận hành đã vượt mức cần thiết.
- Một bản sao production ở test không có lý do hợp lệ tiếp tục tồn tại.

Đáp án có thể là **giữ chứng từ đúng phạm vi, giảm quyền truy cập và cấm dùng ngoài mục đích**, đồng thời **xóa hoặc giảm chi tiết các bản sao không còn cần**. Không cần kéo dài cùng một retention cho mọi dữ liệu liên quan tới đơn hàng.

## 11. Retention và hồ sơ ngoại lệ

Lịch retention chỉ có thể chính xác khi xác định được:

| Yếu tố | Nội dung cần ghi |
| --- | --- |
| **Nguồn** | Điều khoản/nghĩa vụ và phiên bản đã được xác minh |
| **Đối tượng** | Loại hồ sơ, giao dịch, chủ thể và hệ thống liên quan |
| **Mốc bắt đầu** | Sự kiện bắt đầu tính thời hạn, chẳng hạn lập chứng từ hoặc kết thúc kỳ |
| **Thời hạn** | Quy định cụ thể được phê duyệt sau đánh giá, không phải con số mặc định |
| **Ngoại lệ** | Trường hợp tạm giữ, tranh chấp hoặc nghĩa vụ khác còn hiệu lực |
| **Hành động cuối** | Xóa, giảm chi tiết, chuyển archive hoặc ngừng truy cập theo điều kiện |
| **Bản sao** | Cơ sở dữ liệu, file xuất, cache, DLQ, log, backup, môi trường test |
| **Bằng chứng** | Nhật ký thực thi, kết quả kiểm tra và người chịu trách nhiệm |

### 11.1. Legal hold không phải giữ vô hạn

Khi có yêu cầu tạm giữ hợp lệ cho một vụ việc, hệ thống cần ghi nhận: **vụ việc, bản ghi/tài sản liên quan, người yêu cầu có thẩm quyền, lý do, ngày áp dụng, điều kiện gỡ giữ và quyền truy cập**. Giữ theo phạm vi; tránh “đóng băng” toàn bộ kho dữ liệu vì một yêu cầu hẹp.

Sau khi kết thúc yêu cầu tạm giữ, cần đánh giá các lịch giữ còn hiệu lực khác trước khi xóa. Không mặc định xóa ngay mọi thứ hoặc mặc định kéo dài vô thời hạn.

### 11.2. Bản sao lưu và phục hồi

Một hệ thống có thể không sửa/xóa từng bản ghi trong backup bất biến ngay lập tức. Điều đó không có nghĩa backup được giữ tùy ý; cần xác định vòng đời riêng, giới hạn người truy cập, quy trình hủy backup khi hết hạn và cách **ngăn dữ liệu đã hết hạn hoặc bị hạn chế sử dụng quay lại hệ thống hoạt động sau restore**.

Khi áp dụng nghĩa vụ lưu giữ, phải phân biệt **bản ghi chứng từ bắt buộc** với backup toàn hệ thống chứa nhiều dữ liệu không liên quan. Chỉ viện dẫn nghĩa vụ ở phần thực sự thuộc phạm vi.

## 12. Nghĩa vụ pháp lý không hợp thức hóa log quá mức

Một hệ thống có thể cần audit để chứng minh việc cung cấp dữ liệu, xử lý giao dịch hoặc kiểm soát truy cập. Tuy nhiên, mục đích audit **không tự yêu cầu lưu nguyên nội dung mọi request/response**.

Ví dụ log sự kiện kiểm tra chứng từ:

```json
{
  "event": "record.access.authorized",
  "recordRef": "DOC-DEMO-001",
  "actorRole": "finance_reviewer",
  "obligationRef": "FINANCIAL_RECORD_KEEPING",
  "decision": "ALLOW",
  "correlationId": "CORR-DEMO-017",
  "occurredAt": "2026-01-01T08:00:00Z"
}
```

Đây chỉ là ví dụ dữ liệu giả và mô hình log. Các trường `recordRef` hoặc `correlationId` vẫn có thể liên kết tới cá nhân, nên cần quyền truy cập và retention phù hợp.

| Nguồn phụ | Sai lệch thường gặp | Hướng kiểm soát |
| --- | --- | --- |
| Application log | Log body chứa thông tin nhận dạng/chứng từ đầy đủ | Event schema allowlist, loại giá trị không cần |
| API gateway / proxy | URL, query, token trong access log | Tránh thông tin nhạy cảm trên URL, giới hạn header/log |
| APM / tracing | Span attribute hoặc baggage chứa PII | Chỉ dùng metadata chẩn đoán cần thiết |
| Error tracking | Exception message chép nguyên dữ liệu người dùng | Chuẩn hóa mã lỗi, không phản chiếu dữ liệu đầu vào |
| DLQ / retry | Lưu nhiều bản payload và giữ lâu | Giảm trường và TTL, giới hạn replay |
| File export | Lưu hồ sơ hoàn chỉnh dù chỉ cần danh mục báo cáo | Projection theo nghĩa vụ, quyền và thời hạn |
| Data test | Sao chép chứng từ production để kiểm thử | Dữ liệu tổng hợp hoặc quy trình đặc biệt có đánh giá |

Nếu một quy định thực sự yêu cầu giữ loại audit record cụ thể, cần định nghĩa dữ liệu phải lưu theo quy định đó; không biến audit thành lý do thu thập mọi loại dữ liệu không liên quan.

## 13. Dữ liệu kiểm thử, phân tích và các mục đích khác

### 13.1. Môi trường test

Nghĩa vụ lưu chứng từ production không có nghĩa phải sao chép chứng từ thật sang dev/test. Một bộ kiểm thử thường chỉ cần dữ liệu **giả lập đúng cấu trúc và các tình huống nghiệp vụ**.

Nếu vì lý do được phê duyệt phải dùng dữ liệu thực, cần đánh giá mục đích kiểm thử riêng, phạm vi giảm định danh, quyền truy cập, bản sao, log, thời hạn và điều kiện xóa. Đổi tên giả nhưng vẫn giữ các thuộc tính có thể liên kết về cá nhân **chưa chắc tạo ra dữ liệu ẩn danh**.

### 13.2. Phân tích và báo cáo

Một báo cáo chỉ yêu cầu số lượng giao dịch theo tháng có thể dùng dữ liệu tổng hợp. Nếu quy định hoặc nghiệp vụ hợp lệ đòi hỏi bản ghi chi tiết, phải có lý do và quyền tương ứng. Không lấy sự tồn tại của kho chứng từ bắt buộc làm căn cứ để tạo pipeline marketing hoặc huấn luyện mô hình trên toàn bộ kho.

### 13.3. Đối tác xử lý dữ liệu

Nhà cung cấp lưu trữ, sao lưu hay xử lý chứng từ có thể tham gia thực hiện nghĩa vụ. Cần xác định **vai trò, hợp đồng xử lý, trường được nhận, vùng lưu, quyền vận hành, thời gian giữ và quy trình trả/xóa dữ liệu khi kết thúc dịch vụ** tùy điều kiện áp dụng.

## 14. Accountability: Chứng minh việc xử lý đúng nghĩa vụ

**Accountability** (trách nhiệm giải trình) trong bối cảnh này là khả năng nêu rõ **ai đưa ra quyết định, dựa trên nguồn nào, chính sách nào đã được áp dụng và có bằng chứng gì chứng minh hệ thống hoạt động đúng phạm vi**.

Các bằng chứng hữu ích gồm:

1. Hồ sơ đánh giá nghĩa vụ, nguồn và phạm vi áp dụng, ngày và người phê duyệt.
2. Purpose catalog và bảng ánh xạ loại hồ sơ/trường dữ liệu tới hoạt động bắt buộc.
3. Nhãn phân loại nhạy cảm, người sở hữu dữ liệu, quyền truy cập và danh sách nơi nhận.
4. Hợp đồng API/event/export và field allowlist phù hợp với mục đích.
5. Cấu hình retention, ngoại lệ, phiên bản rule và kết quả chạy job.
6. Quy trình cung cấp dữ liệu có kiểm tra căn cứ, phê duyệt và ghi nhận phạm vi.
7. Kiểm thử đường thành công/thất bại cho logging, masking, xóa và phục hồi backup.
8. Hồ sơ thay đổi khi nguồn quy định, nghiệp vụ, nguồn dữ liệu hoặc đối tác thay đổi.

Để hồ sơ giải trình không tạo rủi ro mới, chỉ ghi **bằng chứng đủ để truy vết quyết định**, không gắn bản sao dữ liệu thô vào mọi ticket, dashboard hay pipeline kiểm toán.

### 14.1. Gợi ý phân vai

| Vai trò | Trách nhiệm điển hình |
| --- | --- |
| **Pháp chế/tuân thủ** | Xác minh nguồn, phạm vi áp dụng, ngoại lệ và thay đổi pháp lý |
| **Chủ nghiệp vụ** | Diễn giải thao tác thực tế, hồ sơ nào cần giữ/báo cáo và điều kiện kích hoạt |
| **Chủ dữ liệu / data steward** | Liên kết inventory, phân loại, nhãn mục đích và chủ sở hữu |
| **Bảo mật/quyền riêng tư** | Rà soát quyền, chia sẻ, bảo vệ dữ liệu và sai lệch |
| **Kỹ sư hệ thống** | Triển khai schema, policy, egress, retention và khả năng chứng minh bằng kiểm thử |
| **Vận hành** | Giám sát job, backup, log, yêu cầu cung cấp dữ liệu và trạng thái xử lý ngoại lệ |

Mỗi nghĩa vụ nên có người chịu trách nhiệm xác nhận cuối cùng; phân vai có thể khác theo tổ chức.

## 15. Xử lý khi quy định thay đổi hoặc chưa rõ

Một nguồn nghĩa vụ có thể được sửa đổi, thay thế, chấm dứt hiệu lực hoặc áp dụng khác cho từng loại giao dịch. Do đó cần xem nghĩa vụ như **metadata có phiên bản và thời điểm hiệu lực**.

Quy trình cập nhật:

1. Theo dõi nguồn chính thức và xác định quy định mới/thay đổi.
2. Kiểm tra thời điểm hiệu lực, phạm vi chuyển tiếp, chủ thể chịu nghĩa vụ, loại dữ liệu và yêu cầu lưu giữ.
3. Liệt kê purpose, schema, policy, retention, quyền, log và đối tác đang liên kết tới nghĩa vụ cũ.
4. Đánh giá xem cần tăng/giảm trường thu thập, điều chỉnh biểu mẫu, thay thời hạn hoặc xử lý bản ghi đã tồn tại ra sao.
5. Phê duyệt thay đổi theo chức năng có thẩm quyền, version metadata và cập nhật kiểm thử.
6. Đối soát cấu hình/đường dữ liệu thực tế với quyết định mới và theo dõi sai lệch.
7. Lưu bằng chứng tại thời điểm quyết định để có thể giải thích việc áp dụng cho bản ghi lịch sử.

Khi nguồn chưa rõ, không bịa căn cứ, điều khoản hay thời hạn. Có thể **tạm hạn chế truy cập hoặc xuất dữ liệu theo mức rủi ro** trong khi chờ xem xét, nhưng lựa chọn cụ thể phải phù hợp nghĩa vụ và tính liên tục của hệ thống.

## 16. Kiểm thử tính đúng phạm vi nghĩa vụ

Một test case có thể kiểm tra việc hệ thống giữ đúng hồ sơ nhưng không mở rộng phạm vi sang các kho không liên quan.

```text
Given:
  - một giao dịch thuộc loại đã được xác nhận phát sinh nghĩa vụ lưu chứng từ
  - hệ thống có các thuộc tính giao hàng và thông tin khách hàng khác
When:
  - giao dịch hoàn tất và workflow lưu chứng từ chạy
Then:
  - chỉ các trường bắt buộc trong approved_record_schema được lưu
  - quyền đọc chỉ cấp cho vai trò/người nhận có nhiệm vụ phù hợp
  - giá trị nhạy cảm không bị ghi thêm vào application log hoặc trace
  - retention được gắn với sự kiện, chính sách và ngoại lệ tương ứng
  - cache/test/export không tự nhận cùng thời hạn giữ của chứng từ
  - có bằng chứng tối thiểu để kiểm tra workflow đã chạy
```

Nên có thêm các ca:

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Giao dịch không thuộc loại chịu nghĩa vụ | Không gắn chính sách lưu theo nghĩa vụ này; vẫn xét các mục đích khác nếu có |
| Trường mới xuất hiện trong hồ sơ nguồn | Không tự mở rộng tập chứng từ; tạo yêu cầu review |
| Người không có nhiệm vụ cố xem bản lưu | Quyền bị từ chối hoặc xử lý theo chính sách, có audit phù hợp |
| Yêu cầu cung cấp dữ liệu thiếu thông tin thẩm quyền | Chưa xuất dữ liệu, chuyển bước làm rõ/xác minh |
| Yêu cầu xóa phát sinh khi còn nghĩa vụ giữ một phần hồ sơ | Đánh giá theo từng tập dữ liệu, giữ đúng phần cần và xử lý phần còn lại |
| Kết thúc legal hold | Kiểm tra các lịch giữ khác, bỏ hold và áp dụng hành động phù hợp |
| Job xóa lỗi hoặc restore backup cũ | Phát hiện sai lệch, kiểm tra/khắc phục và tránh tái sử dụng dữ liệu quá hạn |
| Developer bật debug log ghi nguyên record | Kiểm thử/giám sát phát hiện và sửa cấu hình |
| Bản dữ liệu production được đề xuất cho test | Yêu cầu dữ liệu tổng hợp hoặc đánh giá riêng nếu thật sự cần |
| Thay đổi nguồn pháp lý hoặc ngày hiệu lực | Kích hoạt review phiên bản policy và ảnh hưởng tới bản ghi |

Một tỉ lệ “100% hồ sơ có nhãn legal obligation” không đủ chứng minh hệ thống tuân thủ. Cần xác minh **nhãn đúng phạm vi, dữ liệu thực tế đúng trường, thời hạn phù hợp và đường phụ không nhân bản quá mức**.

## 17. Những sai lầm thường gặp

**Sai lầm 1 — “Pháp luật yêu cầu lưu dữ liệu” nhưng không xác định nguồn.**  
Cần tham chiếu quy định, chủ thể, loại bản ghi và điều kiện áp dụng; thiếu căn cứ thì chuyển đánh giá, không tự ghi `legal_obligation` vào mọi trường.

**Sai lầm 2 — Nhầm nghĩa vụ pháp lý với yêu cầu hợp đồng của đối tác.**  
Một điều khoản nhà cung cấp muốn thêm dữ liệu không tự trở thành căn cứ xử lý “legal obligation” trong mọi khuôn khổ. Đánh giá tính cần thiết và điều kiện pháp lý riêng.

**Sai lầm 3 — Nghĩa vụ áp dụng cho một tập chứng từ nhưng giữ nguyên toàn bộ hồ sơ khách.**  
Tách projection, phân quyền và retention đúng nhóm dữ liệu; trường dư không trở nên cần thiết vì nó nằm cùng bản ghi.

**Sai lầm 4 — Có nghĩa vụ lưu thì mọi nhân viên được xem.**  
Cần quyền dựa trên nhiệm vụ, trạng thái và loại tài sản. Trách nhiệm lưu không mở rộng phạm vi người dùng hay mục đích sử dụng.

**Sai lầm 5 — Dùng nghĩa vụ làm lý do ghi raw log hoặc sao chép sang test.**  
Audit, debug và kiểm thử là các hoạt động khác nhau; phải đánh giá mức dữ liệu đủ cho từng hoạt động.

**Sai lầm 6 — Từ chối mọi yêu cầu xóa bằng một câu “phải lưu theo luật”.**  
Xác định đúng phần dữ liệu phải giữ, lịch giữ và quyền/xử lý tương ứng; phần không còn nhu cầu có thể cần được xóa hoặc giảm chi tiết theo quy định áp dụng.

**Sai lầm 7 — Đặt thời hạn mặc định cho mọi quốc gia, mọi hồ sơ.**  
Ngày hiệu lực, loại tài liệu, mốc bắt đầu và ngoại lệ có thể khác. Không đặt một con số đoán định làm tiêu chuẩn toàn hệ thống.

**Sai lầm 8 — Xóa DB chính rồi cho rằng toàn bộ vòng đời đã kết thúc.**  
Cần xem xét export, cache, DLQ, log, archive, backup và test; kiểm soát các bản sao có tồn tại sau restore.

**Sai lầm 9 — Hồ sơ policy đã được duyệt thì không cần kiểm chứng runtime.**  
Schema, event, logging, API đối tác và job có thể thay đổi. Đối soát thực tế và kiểm thử là bằng chứng để chứng minh chính sách còn hiệu lực.

## 18. Bài tập tình huống có hướng giải

Một công ty bán thiết bị điện tử có các dữ liệu: `order_id`, `invoice_ref`, `buyer_name`, `delivery_address`, `recipient_phone`, `product_items`, `payment_reference`, `support_chat` và `web_activity`. Đội kế toán nói “chúng ta phải giữ hồ sơ giao dịch theo quy định”, rồi yêu cầu ứng dụng lưu **toàn bộ các trường trên trong 10 năm** ở database, gửi bản CSV hằng tháng cho nhà cung cấp lưu trữ, đồng thời giữ nguyên bản sao production trong staging để điều tra lỗi. Khi người mua yêu cầu xóa thông tin, nhóm vận hành dự định từ chối toàn bộ.

**Yêu cầu:** Xác định những điều chưa được chứng minh; đề xuất phương án thiết kế có thể kiểm toán, thực hiện được nghĩa vụ thực sự và vẫn tối thiểu hóa dữ liệu.

### Hướng giải

1. **Xác minh nghĩa vụ.** Yêu cầu pháp chế/tuân thủ ghi nguồn quy định đang áp dụng, loại chứng từ, pháp nhân, đối tượng giao dịch, ngày hiệu lực, mốc bắt đầu tính hạn và ngoại lệ. Không chấp nhận số “10 năm” như một tham số đúng chỉ vì đội kế toán đề xuất.
2. **Tách mục đích.** Giao hàng, lưu chứng từ, chăm sóc khách, điều tra lỗi và phân tích hành vi là các hoạt động khác nhau, cần mục đích/điều kiện riêng.
3. **Lập approved record schema.** Chỉ chọn trường được xác nhận cần để lập/lưu chứng từ; `support_chat` và `web_activity` không mặc nhiên nằm trong nghĩa vụ chỉ vì chúng có trong hệ thống.
4. **Phân loại và kiểm soát truy cập.** Nhãn các trường định danh/giao dịch theo mức nhạy cảm; giới hạn người xem chứng từ và kiểm soát việc truy cập hồ sơ gốc.
5. **Đánh giá bên lưu trữ.** Nếu dùng bên xử lý ngoài, xác định vai trò, loại dữ liệu họ cần, điều kiện chia sẻ, bảo vệ và kết thúc hợp đồng; không xuất CSV rộng hơn cần thiết.
6. **Xử lý staging.** Dùng dữ liệu giả lập phù hợp điều tra; trường hợp thực sự phải dùng dữ liệu thật cần lý do, quyền, giới hạn, mức giảm định danh và thời hạn được phê duyệt.
7. **Thiết kế retention riêng.** Kho chứng từ có quy tắc được xác nhận. Cache giao hàng, log, backup, file export và chat hỗ trợ có lịch giữ theo mục đích riêng; không kéo tất cả lên cùng thời hạn.
8. **Xử lý yêu cầu xóa.** Đánh giá từng nhóm dữ liệu: phần còn nghĩa vụ giữ được xử lý theo ngoại lệ phù hợp, giới hạn sử dụng; phần không còn mục đích/nghĩa vụ được xử lý theo quy tắc xóa hoặc giảm chi tiết áp dụng.
9. **Định nghĩa bằng chứng.** Lưu hồ sơ nguồn nghĩa vụ, schema, quyền, quyết định chia sẻ, kết quả job và đối soát bản sao; không sao chép giá trị cá nhân thô vào ticket kiểm toán.
10. **Kiểm thử trước triển khai.** Xác minh cả giao dịch thuộc/không thuộc nghĩa vụ, trường mới, lỗi log, export, backup restore và yêu cầu xóa có ngoại lệ.

### Câu hỏi tự kiểm tra

1. Vì sao một điều khoản hợp đồng không tự động trở thành “legal obligation” trong mọi khung pháp lý bảo vệ dữ liệu?
2. Khi một trường cần được giữ vì nghĩa vụ pháp lý, liệu một bộ phận khác có thể tái dùng nó để tiếp thị không?
3. Nếu nghĩa vụ yêu cầu lưu chứng từ, phải làm gì để chứng minh lựa chọn từng trường và thời hạn lưu?
4. Khi nhận yêu cầu từ cơ quan bên ngoài, cần xác minh gì trước khi xuất dữ liệu?
5. Vì sao giữ một chứng từ bắt buộc không đồng nghĩa có quyền giữ mã token, raw log và bản sao test vô hạn?
6. Legal hold ảnh hưởng thế nào đến job xóa và khi nào phải gỡ hold?
7. Khi luật hoặc điều kiện áp dụng thay đổi, những metadata và kiểm soát runtime nào phải được đánh giá lại?

## 19. Điểm ghi nhớ

**Legal obligation** phải là một nghĩa vụ **xác định được nguồn, chủ thể, điều kiện và hành động bắt buộc**, được đánh giá theo khuôn khổ pháp lý thực sự áp dụng. Nếu nó được sử dụng làm căn cứ xử lý, vẫn phải chứng minh **mục đích rõ ràng, tính cần thiết, dữ liệu đủ nhưng không thừa, người nhận phù hợp và vòng đời có kiểm soát**.

Trong hệ thống phân loại và tối thiểu hóa dữ liệu, cách làm hiệu quả là **ghi nghĩa vụ vào catalog có chủ sở hữu → ánh xạ tới loại hồ sơ và trường dữ liệu → thực thi bằng schema, quyền và retention riêng → bảo vệ log/bản sao/test → kiểm chứng bằng kết quả vận hành**. Trách nhiệm giải trình được tạo ra bởi sự nhất quán giữa nguồn nghĩa vụ, quyết định thiết kế và dữ liệu thực tế đang tồn tại.

