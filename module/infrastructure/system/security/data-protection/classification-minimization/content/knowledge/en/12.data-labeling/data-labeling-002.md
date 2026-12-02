# Label hierarchy

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích **label hierarchy (phân cấp nhãn)** và vì sao một hệ thống chỉ có tên nhãn nhưng không có định nghĩa thứ tự, ranh giới áp dụng và quy tắc thực thi sẽ khó bảo vệ dữ liệu nhất quán.
- Thiết kế các mức bảo vệ dữ liệu theo **tác động khi tiết lộ**; phân biệt cấp nhãn với **nhóm dữ liệu**, **mức trọng yếu nghiệp vụ** và **điều kiện xử lý**.
- Hiểu mô hình **thứ tự toàn phần**, **thứ tự bộ phận**, **compartment** và quy tắc kết hợp nhãn khi dữ liệu được ghép, chuyển đổi hoặc tạo dữ liệu dẫn xuất.
- Gắn nhãn ở cấp tập dữ liệu, record, field, tài liệu và bản xuất; xử lý dữ liệu chưa có nhãn hoặc nhãn chưa được duyệt.
- Áp dụng nhãn cùng **role, resource, action, tenant, purpose, người nhận và context** để quyết định quyền truy cập, masking, redaction và chia sẻ.
- Xây dựng quy trình **nâng nhãn, hạ nhãn có thẩm quyền, truyền nhãn qua data lineage**, quản lý phiên bản chính sách và kiểm thử các tình huống sai quyền.
- Kết nối phân cấp nhãn với **tối thiểu hóa dữ liệu, retention, xóa dữ liệu, bảo vệ log, backup, test, processor và AI/RAG** trên toàn bộ vòng đời.

Bài thuộc chương **Label** của mô-đun **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Trong mô-đun này, phân loại và gắn nhãn là nền tảng để tổ chức kiểm kê đúng dữ liệu, xác định mục đích xử lý và phạm vi chia sẻ, giảm dữ liệu thu thập không cần thiết, rồi kiểm soát masking, lưu giữ và xóa từ nguồn tới các bản sao.

## 1. Label hierarchy là gì?

**Label** là một giá trị hoặc tập thuộc tính gắn với tài sản dữ liệu nhằm mô tả **yêu cầu bảo vệ**, nguồn gốc, điều kiện sử dụng hoặc trạng thái đã đánh giá. **Label hierarchy** là cách tổ chức các nhãn theo quan hệ thứ tự hoặc mức ràng buộc để hệ thống và người dùng biết **nhãn nào yêu cầu kiểm soát mạnh hơn** và khi nào một tập dữ liệu phải kế thừa giới hạn của dữ liệu nguồn.

Một ví dụ dễ hiểu là bốn cấp độ bí mật do tổ chức tự định nghĩa:

```text
RESTRICTED
    ^
CONFIDENTIAL
    ^
INTERNAL
    ^
PUBLIC
```

Mũi tên biểu thị **mức độ kiểm soát tăng dần** trong ví dụ này. Một tài liệu `RESTRICTED` thường đòi hỏi kiểm soát chặt hơn `INTERNAL`, nhưng **“cao hơn” không đồng nghĩa “mọi người có clearance cao đều được xem tất cả”**. Việc xem còn phải kiểm tra nhiệm vụ, tenant, mục đích và quyền được giao.

Cách đặt tên và số cấp là **chính sách của từng tổ chức**, không phải một thang bắt buộc áp dụng chung cho mọi ngành, luật hay hệ thống. Nếu tổ chức dùng ba hoặc năm cấp, cần định nghĩa rõ mục tiêu, ranh giới và những hành động được phép với từng cấp.

### Vì sao cần hierarchy thay vì chỉ gắn chuỗi?

Nếu các hệ thống dùng riêng `private`, `confidential`, `sensitive`, `secret` mà không có từ điển chính sách chung, chúng có thể đưa ra quyết định trái ngược:

- Dịch vụ A coi `sensitive` cao hơn `confidential`; dịch vụ B coi hai giá trị tương đương.
- Pipeline ghép hai bảng và lấy nhãn thấp hơn vì chỉ dựa vào nhãn của cột đầu tiên.
- Một file được chuyển sang PDF và bị mất nhãn, khiến endpoint tải cho phép xuất rộng hơn.
- Hệ thống log chỉ dựa vào nhãn của tài nguyên gốc mà không phân loại nội dung của payload bị ghi.
- Bộ máy RAG lưu chunk không có nhãn rồi trả nội dung cho người không có quyền trên tài liệu nguồn.

Hierarchy chung giúp thiết kế **quy tắc so sánh, kế thừa, kiểm tra quyền và kiểm toán**, nhưng phải đi kèm metadata đầy đủ và nơi thực thi thực sự.

## 2. Phân biệt label với những thuộc tính quản trị khác

| Thuộc tính | Trả lời câu hỏi | Ví dụ | Vì sao không nên trộn? |
| --- | --- | --- | --- |
| **Data category** | Đây là loại dữ liệu gì? | Identity data, giao dịch, log, tài liệu hợp đồng | Hai tài sản cùng loại có thể có rủi ro khác nhau |
| **Confidentiality label** | Hậu quả nếu thông tin được tiết lộ sai phạm vi là gì? | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` | Thang bí mật không diễn đạt toàn bộ mục đích và quyền |
| **Business criticality** | Nếu dữ liệu mất, sai hoặc không sẵn sàng thì nghiệp vụ bị ảnh hưởng thế nào? | `MISSION_CRITICAL` | Dữ liệu công khai vẫn có thể cực kỳ quan trọng với giao dịch |
| **Processing purpose** | Dữ liệu được xử lý để làm gì? | Xác minh tài khoản, giao hàng, tổng hợp báo cáo | Có clearance không có nghĩa được dùng sai mục đích |
| **Access entitlement** | Ai có thể làm hành động nào trên tài nguyên? | `read_masked`, `export_original` | Quyền phụ thuộc role, quan hệ, tenant, resource và context |
| **Compartment / scope** | Dữ liệu bị giới hạn trong vùng hoặc nhóm nào? | Dự án A, khách hàng X, tenant Y | Hai tài sản cùng cấp vẫn có thể không chia sẻ được cho nhau |
| **Retention policy** | Giữ dữ liệu đến khi nào và xử lý kết thúc ra sao? | Chính sách lưu hồ sơ sau kết thúc nghiệp vụ | Nhãn cao không tự động có thời hạn lưu cố định |
| **Review status** | Việc đánh giá/duyệt nhãn đã hoàn tất chưa? | `UNASSESSED`, `REVIEW_REQUIRED`, `APPROVED` | “Chưa đánh giá” không phải mức bí mật thấp hơn `PUBLIC` |

Ví dụ một bảng giá công khai phục vụ checkout có thể là `PUBLIC` nhưng **mission-critical** về tính toàn vẹn và sẵn sàng. Một ảnh giấy tờ định danh có thể là `RESTRICTED` nhưng chỉ cần giữ trong phạm vi xác minh được phép. Hai tài sản cần kiểm soát khác nhau; không thể mô tả đúng chỉ bằng một số thứ tự.

## 3. Thiết kế thang cấp nhãn bí mật

Trong ví dụ sau, các nhãn có thứ tự:

```text
PUBLIC < INTERNAL < CONFIDENTIAL < RESTRICTED
```

Trong giao diện thực tế, có thể hiển thị thành tên tiếng Việt tương ứng với mức bảo vệ nội bộ. Điểm quan trọng không nằm ở con số mà ở **tiêu chí gán, hành động và người ra quyết định**.

| Cấp | Mô tả minh họa | Tài sản có thể gặp | Kiểm soát thường xem xét |
| --- | --- | --- | --- |
| `PUBLIC` | Dữ liệu được phê duyệt để công bố theo phạm vi xác định | Tài liệu hướng dẫn công khai, bảng giá đã phát hành | Quy trình duyệt phát hành, tính toàn vẹn, không vô tình kèm dữ liệu ẩn |
| `INTERNAL` | Dành cho hoạt động nội bộ hoặc người được xác định, không mặc định công khai | Quy trình vận hành, mã ticket, thông báo nội bộ | Đăng nhập, kiểm tra quyền công việc, giới hạn chia sẻ |
| `CONFIDENTIAL` | Rò rỉ có thể ảnh hưởng đáng kể tới tổ chức hoặc cá nhân | Điều khoản hợp đồng chưa công bố, hồ sơ hỗ trợ nhạy cảm | Need-to-know, phân quyền chi tiết, bảo vệ export, log, hạn chế bên nhận |
| `RESTRICTED` | Rủi ro cao khi lộ, dùng sai hoặc chia sẻ sai đối tượng | Ảnh giấy tờ định danh, secret, dữ liệu cá nhân rủi ro cao theo chính sách | Quyền và mục đích chặt, masking/redaction, kiểm tra egress, audit phù hợp |

Không tự quy mọi dữ liệu cá nhân vào duy nhất một nhãn. Một email cá nhân trong ticket, một số định danh trên giấy tờ và một mã giả chưa chắc có cùng rủi ro. Phân loại dựa trên nội dung, ngữ cảnh, khả năng liên kết, tác động và quy định áp dụng.

### Định nghĩa tối thiểu cho mỗi label

Mỗi nhãn cần bản định nghĩa chuẩn gồm:

1. **Mã định danh ổn định:** ví dụ `C0`–`C3`, tách khỏi tên hiển thị có thể đổi.
2. **Mô tả và tiêu chí:** dấu hiệu nào buộc nâng cấp hoặc cần rà soát.
3. **Ai được phép gán, xác nhận hoặc thay đổi:** data owner, steward, privacy/security reviewer khi phù hợp.
4. **Các kiểm soát mặc định:** chế độ truy cập, chia sẻ, log, export, môi trường test và nơi lưu.
5. **Cơ chế ngoại lệ:** phạm vi, lý do, người phê duyệt, thời hạn và bằng chứng.
6. **Phiên bản chính sách:** những thay đổi về thứ tự và quy tắc phải có đường di chuyển tài sản cũ.
7. **Tương tác với thuộc tính khác:** purpose, tenant, compartment, retention và loại dữ liệu.

Không nên gắn số `RESTRICTED = 3` rồi dùng `3` làm căn cứ duy nhất cho mọi quyết định. Thứ tự chỉ giúp xử lý **một trục độ bí mật**; các điều kiện khác phải kiểm tra riêng.

## 4. Thứ tự toàn phần và thứ tự bộ phận

### 4.1. Thứ tự toàn phần cho mức độ bí mật

Một thang đơn giản có quan hệ toàn phần: với hai giá trị `A` và `B`, luôn có thể xác định `A ≤ B` hoặc `B ≤ A`. Điều này hữu ích khi hợp nhất các mức nhạy cảm trên **cùng một trục**.

Ví dụ khi kết hợp một trường `INTERNAL` với một trường `RESTRICTED` thành một file không thể tách trường, quy tắc bảo thủ là gắn file theo mức bảo vệ ít nhất tương đương phần `RESTRICTED`, trừ khi đã có quá trình giảm nhạy cảm và phê duyệt bản xuất.

### 4.2. Thứ tự bộ phận khi có compartment

Thực tế có những nhãn **không thể so sánh chỉ bằng mức bí mật**. Xét hai tài liệu cùng `CONFIDENTIAL`:

- Tài liệu A chỉ dành cho **Dự án Alpha**.
- Tài liệu B chỉ dành cho **Dự án Beta**.

Người được phép xem Alpha không mặc nhiên được xem Beta. Nếu biểu diễn nhãn bằng cặp `(level, compartments)` và xác định quan hệ thống trị của ví dụ là:

```text
(L1, C1) dominates (L2, C2)
  khi L1 >= L2
  và C1 bao hàm tất cả phần tử của C2
```

thì nhãn `(CONFIDENTIAL, {Alpha})` và `(CONFIDENTIAL, {Beta})` **không so sánh được** theo quan hệ này. Cặp `(RESTRICTED, {Alpha, Beta})` có thể bao hàm cả hai về **mức và tập compartment**, nhưng vẫn chưa đủ để suy ra quyền thực tế của một người: phải kiểm tra mục đích, quan hệ nghiệp vụ, tenant và chính sách hành động.

Đây là **mô hình khái niệm** của phân cấp theo tập thuộc tính. Không bắt buộc mọi hệ thống dùng đúng quan hệ thống trị hoặc trộn compartment và tenant thành một tập duy nhất.

### 4.3. Join khi hợp nhất nhiều nguồn

Trong một cấu trúc thứ tự/lattice phù hợp, phép **join** tìm giới hạn kết hợp bao phủ các nguồn. Ví dụ:

```text
Input A = (CONFIDENTIAL, {Alpha})
Input B = (RESTRICTED, {Beta})

Combined = (RESTRICTED, {Alpha, Beta})
```

Kết quả ở đây là **mức hạn chế bảo thủ để tiếp tục xử lý**, không phải giấy phép xuất tập hợp Alpha và Beta cho bất kỳ người nào có nhãn `RESTRICTED`. Nếu chính sách cấm kết hợp hai nguồn vì mục đích hoặc tenant, hoạt động phải **DENY/REVIEW**, chứ không phải đơn giản gắn nhãn cao hơn rồi cho phép.

Cũng không được lấy `MAX(label)` khi các nhãn nằm ở những chiều không cùng trật tự, chẳng hạn `EMPLOYEE_PRIVACY` và `FINANCIAL_PRIVILEGED` nếu chính sách định nghĩa chúng thành các ràng buộc độc lập.

## 5. Các trục metadata ngoài label hierarchy

Một thiết kế thực tế nên biểu diễn nhiều chiều:

```yaml
# Mô hình ví dụ: không phải cấu hình của sản phẩm cụ thể.
classification:
  level: CONFIDENTIAL
  scheme_version: "CLASSIFICATION-V2"
  status: APPROVED

scope:
  tenant_id: "TENANT-EXAMPLE-A"
  compartments:
    - "PROJECT-ALPHA"

processing:
  permitted_purposes:
    - "resolve_customer_case"
  prohibited_purposes:
    - "unrelated_marketing"
  allowed_actions:
    - "read_masked"
    - "update_status"

governance:
  data_owner_role: "support-data-owner"
  retention_policy_ref: "SUPPORT-RETENTION"
  evidence_ref: "REVIEW-EXAMPLE"
```

Trong mẫu, `level` xác định vị trí trên thang mức bí mật; `compartments` giới hạn phạm vi chia sẻ theo dự án; `tenant_id` ngăn dữ liệu đi giữa khách hàng; `permitted_purposes` giới hạn mục đích; `allowed_actions` giới hạn hành động. Các giá trị là **giả lập**, chỉ có hiệu lực kỹ thuật khi được kết nối với bộ thực thi.

**Không dùng một nhãn duy nhất để bao hàm toàn bộ nghĩa vụ pháp lý hoặc trạng thái đồng ý.** Những quy định riêng về loại dữ liệu, người có dữ liệu liên quan, địa điểm xử lý và cơ sở xử lý phải được đánh giá theo pháp luật/chính sách áp dụng.

## 6. Gắn label ở cấp nào?

| Đối tượng | Ưu điểm | Rủi ro/giới hạn | Gợi ý |
| --- | --- | --- | --- |
| **Dataset/table** | Dễ quản lý hàng loạt, hỗ trợ policy mặc định | Mọi trường/record bị coi giống nhau | Dùng nhãn tổng bảo thủ, bổ sung field-level khi cần |
| **Column/field** | Giảm trường khi xuất; masking chính xác | Trường mới có thể chưa được gắn nhãn | Duy trì data dictionary, schema checks |
| **Row/record** | Phân loại khác nhau theo từng hồ sơ hoặc tenant | Chính sách phức tạp, hiệu năng và caching | Gắn metadata resource/owner và tenant từ nguồn đáng tin cậy |
| **Document/file** | Phù hợp PDF, ảnh, hợp đồng, email | Nhiều nội dung trong một file, lớp ẩn/attachment | Kiểm tra text layer, metadata, embedded objects |
| **Field trong tài liệu** | Tạo bản redaction theo nhu cầu | OCR sai, redaction chưa triệt để | Kiểm thử bản xuất; giữ file gốc theo nhãn nguồn |
| **Object/event/message** | Có thể kiểm soát ở API, queue, webhook | Payload mới, header và retry có thể mang dữ liệu khác | Contract tests và schema allowlist |
| **Chunk/embedding/summary** | Phù hợp search, RAG và dữ liệu dẫn xuất | Mất metadata nguồn; nguy cơ suy luận hoặc cache | Gắn lineage, source ACL, tenant, purpose |
| **Bản export** | Có thể cấp nhãn và quyền riêng cho bản đã giảm dữ liệu | Nhầm bản đã duyệt với bản khác hoặc version mới | Gắn output ID/version và bằng chứng hạ nhãn |

Một tài liệu có trang `RESTRICTED` không thể coi toàn bộ file là `PUBLIC` chỉ vì tiêu đề là công khai. Có thể tạo **bản xuất được redaction** rồi đánh giá riêng bản mới, thay vì hạ nhãn file gốc.

### Nhãn nguồn và nhãn hiển thị

Cần phân biệt:

- **Nhãn của tài sản gốc:** xác định yêu cầu bảo vệ nội dung lưu trữ.
- **Nhãn của bản xem/đầu ra:** có thể khác sau khi masking, redaction hoặc tổng hợp được kiểm chứng.
- **Nhãn dự kiến của job:** nhãn bảo thủ khi pipeline mới sinh đầu ra chưa được review.

Một người có quyền `read_masked` không tự có quyền `read_original` hoặc `export_original`. Giao diện có thể hiển thị nhãn đơn giản cho người dùng, nhưng backend vẫn phải dùng **metadata đáng tin cậy** và phân quyền theo từng action.

## 7. Kế thừa nhãn từ nguồn tới dữ liệu dẫn xuất

Khi một phép biến đổi nhận dữ liệu từ nhiều nguồn, output là một tài sản mới có **lineage**. Đầu ra có thể giữ nguyên, giảm hoặc làm tăng thông tin nhạy cảm so với nguồn.

```mermaid
flowchart TD
    A["Nguồn A: INTERNAL"] --> JOB["Join / OCR / Summary / Aggregation"]
    B["Nguồn B: RESTRICTED"] --> JOB
    JOB --> PROV["Đầu ra tạm: bảo vệ bảo thủ, ghi lineage"]
    PROV --> DEC{"Đánh giá nội dung và ngữ cảnh"}
    DEC -- "Chưa đủ" --> HOLD["REVIEW_REQUIRED / không mở chia sẻ"]
    DEC -- "Giữ rủi ro hoặc tăng rủi ro" --> HIGH["Gắn nhãn/ràng buộc tương ứng"]
    DEC -- "Đã giảm và có bằng chứng" --> REVIEW["Đề xuất nhãn bản xuất"]
    REVIEW --> APPROVE{"Được duyệt đúng thẩm quyền?"}
    APPROVE -- "Không" --> HOLD
    APPROVE -- "Có" --> OUT["Phân loại bản xuất theo scope được duyệt"]
```

### Các nguyên tắc thực hành

1. **Copy, OCR, ASR, dịch hoặc thay định dạng:** thường giữ thông tin nhạy cảm của nguồn; không tự hạ nhãn.
2. **JOIN/làm giàu:** có thể tăng khả năng định danh hoặc suy luận; đầu ra có thể cần kiểm soát mạnh hơn từng nguồn riêng.
3. **AI summary:** ngắn hơn không đồng nghĩa ít nhạy cảm hơn; summary có thể tái hiện dữ liệu hoặc tạo suy luận nhạy cảm.
4. **Embedding/chunk:** không thể mặc định là anonymous. Gắn source ID, tenant, ACL và điều kiện dùng.
5. **Aggregation:** có thể giảm tính định danh, nhưng cần đánh giá nhóm nhỏ, bộ lọc liên tiếp, dữ liệu đối chiếu và khả năng suy ra cá nhân.
6. **Masked/redacted version:** chỉ nên có nhãn khác sau khi kiểm tra nội dung, metadata và khả năng khôi phục thông tin từ bản xuất.
7. **Output mới từ nguồn bị thiếu nhãn:** không tự gắn `PUBLIC`; đánh dấu cần đánh giá hoặc áp bảo vệ tạm phù hợp.

### Bảo vệ khi có nguồn không cùng tenant

Nếu job JOIN dữ liệu `TENANT-A` với `TENANT-B`, không đủ để kết luận output là `RESTRICTED` và cho hiển thị. Phải xác nhận **việc kết hợp có hợp lệ theo purpose, hợp đồng và quyền hay không**. Chính sách có thể cấm hẳn việc kết hợp, hoặc chỉ cho phép tạo thống kê tổng hợp đã kiểm chứng không còn gắn với từng tenant/cá nhân. Việc nâng nhãn không tự giải quyết vấn đề ranh giới tenant.

## 8. Declassification: khi nào được hạ nhãn?

**Declassification** là quyết định cho phép **một tài sản hoặc bản xuất cụ thể** được xử lý theo mức hạn chế thấp hơn, dựa trên đánh giá nội dung và điều kiện chấp thuận. Nó phải khác với việc một người sửa trực tiếp `classification: PUBLIC` trong metadata để dễ chia sẻ.

Ví dụ một báo cáo `RESTRICTED` chứa hồ sơ cá nhân được biến đổi thành **thống kê tổng hợp**, có thể được xem xét chia sẻ rộng hơn nếu mức độ tổng hợp đủ để giảm nguy cơ nhận dạng và đã đáp ứng chính sách. Tuy vậy, hạ nhãn không xảy ra tự động: kết quả nhóm nhỏ hoặc điều kiện truy vấn vẫn có thể lộ thông tin.

### Quy trình hạ nhãn có kiểm soát

1. **Xác định đúng đầu ra:** `asset_id`, `version`, nguồn, người nhận, mục đích.
2. **Mô tả phép biến đổi:** bỏ trường, redaction, aggregation hoặc biện pháp khác; lưu phiên bản mã/cấu hình.
3. **Đánh giá rủi ro còn lại:** khả năng khôi phục từ PDF text layer, metadata, mapping, dữ liệu ngoài, truy vấn lặp, AI inference.
4. **Kiểm thử bằng dữ liệu phù hợp:** dùng dữ liệu giả hoặc phương thức kiểm tra hợp lệ; không để quá trình kiểm thử tạo thêm điểm xuất dữ liệu thật.
5. **Phê duyệt bởi người có thẩm quyền:** theo chính sách và loại dữ liệu; ghi điều kiện và thời hạn nếu có.
6. **Cấp nhãn mới cho bản xuất, không sửa nhãn nguồn:** lưu chứng cứ, scope và nơi chia sẻ.
7. **Giám sát thay đổi:** đầu ra phát hành lại, source/schema/model mới, hoặc phép biến đổi mới phải được đánh giá lại khi ảnh hưởng quyết định.

Nếu bản PDF chỉ phủ một hình chữ nhật lên số định danh nhưng người đọc vẫn có thể chọn/copy text ở dưới, **không đạt redaction**, nên không đủ điều kiện hạ nhãn. Nếu một report có thể lọc cho ra dữ liệu của đúng một người, việc bỏ tên vẫn chưa đủ chứng minh an toàn.

### Nâng nhãn (reclassification) và điều chỉnh lỗi

Nâng nhãn có thể cần khi phát hiện dữ liệu nhạy cảm bị bỏ sót, nguồn mới có rủi ro cao, hoặc phép JOIN tạo khả năng định danh. Khi nâng:

- Cập nhật metadata của đúng tài sản/field và version.
- Xác định downstream bằng lineage, đánh giá nhãn của bản dẫn xuất và bản export.
- Thu hồi quyền/link/cache không còn phù hợp và kiểm tra lịch sử chia sẻ.
- Rà soát mục đích, người nhận, nơi xử lý, log và những bản đã phát sinh.
- Ghi rõ người phê duyệt, lý do, thời điểm và biện pháp khắc phục.

Không hạ nhãn để “phù hợp với quyền của hệ thống đích”; phải điều chỉnh hệ thống đích hoặc giới hạn dữ liệu đầu ra.

## 9. Label hierarchy và access control

Một sự nhầm lẫn phổ biến là “người có clearance `RESTRICTED` được đọc toàn bộ dữ liệu các cấp thấp hơn”. Mô hình phân cấp có thể dùng thứ tự để kiểm tra **một điều kiện cần**, nhưng quyền sử dụng thực tế phải xét nhiều thành phần:

```text
ALLOW(subject, resource, action, context) chỉ khi:
  1) subject đã xác thực và có trạng thái hợp lệ;
  2) level/compartment được thỏa theo policy;
  3) tenant, quan hệ nghiệp vụ, phạm vi hồ sơ được thỏa;
  4) action được phép: read, export, edit, delete, restore...;
  5) purpose/workflow được phê duyệt;
  6) destination/processor được phép nếu dữ liệu rời hệ thống;
  7) mọi điều kiện bổ sung (MFA, approval, thời gian...) được đáp ứng.
```

Những mục trên có thể được thực thi bởi **PDP (Policy Decision Point)**, **PEP (Policy Enforcement Point)** và dịch vụ metadata/IAM đáng tin cậy. Không cần sử dụng một framework cụ thể để áp dụng các nguyên tắc.

| Người yêu cầu/hành động | Dữ liệu | Quyết định minh họa |
| --- | --- | --- |
| Nhân viên hỗ trợ được phân công xem trạng thái ticket | `INTERNAL`, đúng tenant | Có thể `ALLOW` theo workflow |
| Nhân viên được phân công xem ảnh định danh bị che | `RESTRICTED`, bản masked | Có thể `ALLOW_MASKED` nếu có quyền và purpose |
| Nhân viên xem masked muốn tải file gốc | `RESTRICTED` | `DENY` nếu thiếu `export_original` |
| Quản trị viên vận hành backup muốn đọc hồ sơ khách hàng | `RESTRICTED` | Không tự `ALLOW`; cần xét nhiệm vụ và quyền nội dung |
| Nhân viên dự án Alpha yêu cầu file `CONFIDENTIAL` thuộc Beta | Cùng level, khác compartment | `DENY` nếu không được cấp quyền Beta |
| Tài khoản thuộc tenant A gọi API của tenant B | Bất kỳ level | `DENY` nếu sai tenant/quan hệ |
| Job thống kê đã duyệt xuất số lượng theo tháng | Dữ liệu gốc `CONFIDENTIAL` | Chỉ gửi bản aggregate đã được đánh giá, đúng mục đích |
| Processor mới nhận tài liệu nhạy cảm chưa có đánh giá | `RESTRICTED` | `DENY/REVIEW` trước khi mở luồng |

### Lý thuyết MAC không thay thế nghiệp vụ

Các mô hình **mandatory access control (MAC)** truyền thống có thể sử dụng quan hệ mức clearance và compartment để hạn chế dòng thông tin. Chẳng hạn Bell–LaPadula dùng các nguyên tắc về đọc/ghi nhằm bảo vệ tính bí mật trong mô hình của nó. Tuy nhiên, các chính sách nghiệp vụ thường cần **ABAC/RBAC, mục đích, quan hệ hồ sơ và quyền export**; không nên sao chép máy móc một quy tắc lý thuyết sang hệ thống API rồi coi như đã giải quyết tenant isolation hoặc consent.

Với dữ liệu có yêu cầu **integrity cao** và **mission-critical**, còn cần các ràng buộc ghi sửa, phê duyệt, transaction và đối soát. Hierarchy nhạy cảm là một trục, không giải quyết mọi rủi ro dữ liệu.

## 10. Ví dụ metadata và chính sách gắn nhãn

Một record data catalog cần tách **định nghĩa nhãn** với **quyết định áp dụng nhãn cho tài sản**.

### Định nghĩa hierarchy (YAML minh họa)

```yaml
classification_scheme:
  scheme_id: CONFIDENTIALITY-V1
  axis: confidentiality
  version: 1
  labels:
    - code: PUBLIC
      rank: 0
      name: "Công khai"
    - code: INTERNAL
      rank: 1
      name: "Nội bộ"
    - code: CONFIDENTIAL
      rank: 2
      name: "Bí mật"
    - code: RESTRICTED
      rank: 3
      name: "Hạn chế cao"
  unknown_status_action: REVIEW_REQUIRED
  label_change_requires_evidence: true

dimensions:
  compartments: "separate_authorization_check"
  tenant_scope: "separate_authorization_check"
  processing_purpose: "separate_authorization_check"
  action_and_destination: "separate_authorization_check"
  retention: "independent_governance_policy"
```

Mục `rank` chỉ là thứ tự **trên trục confidentiality**. `unknown_status_action` thể hiện ý tưởng bảo vệ khi chưa xác định được nhãn; cách xử lý thực tế phụ thuộc mức rủi ro và chính sách nghiệp vụ.

### Bản ghi đã gắn nhãn cho tài sản

```yaml
asset_id: SUPPORT-IDENTITY-IMAGE-001
asset_type: document
owner_team: support-data-owner
processing_activity_id: ACT-VERIFY-IDENTITY
source_system: support-portal

classification:
  scheme_id: CONFIDENTIALITY-V1
  level: RESTRICTED
  status: REVIEW_REQUIRED
  reason: "identity_document_with_direct_identifiers"
  assessed_by_role: "privacy-reviewer"
  last_assessed_ref: null

scope:
  tenant_id: TENANT-EXAMPLE-A
  compartments: [CUSTOMER-IDENTITY]
  allowed_purposes: [verify_sensitive_case]
  prohibited_reuses: [marketing, general_model_training]

access:
  masked_view_roles: [assigned_support_agent]
  original_view_roles: [authorized_identity_reviewer]
  original_export: separate_approval_required
  service_readers: [approved_verification_service]
  audit_payload: forbidden

lineage:
  source_asset_refs: [CASE-UPLOAD-ORIGINAL]
  derived_asset_refs: [OCR-TEXT, MASKED-PREVIEW, VERIFICATION-STATUS]
  propagate_changes: true

sharing:
  approved_processors_ref: "PROCESSOR-REVIEW-PENDING"
  external_destinations: []
  region_review_ref: "REGION-REVIEW-PENDING"

lifecycle:
  retention_policy_ref: "SUPPORT-IDENTITY-RETENTION"
  end_trigger: "case_completion_subject_to_policy"
  derived_copy_review_required: true

review:
  status: PENDING
  evidence_ref: null
```

**Lưu ý quan trọng:** trong mẫu, `classification.status: REVIEW_REQUIRED` và `review.status: PENDING` cho biết **chưa có phê duyệt cuối cùng**. Không được xem các giá trị vai trò, policy hoặc processor là bằng chứng hệ thống đã cấp quyền hoặc đã triển khai. Phải xác minh metadata, cấu hình, hợp đồng và kiểm thử đúng phiên bản.

`retention_policy_ref` chỉ tham chiếu chính sách; không tự đặt thời hạn giữ vì data label `RESTRICTED`.

## 11. Pseudocode: tổng hợp nhãn và kiểm tra chia sẻ

Mã giả dưới đây minh họa **hai giai đoạn tách biệt**: sinh nhãn cho output và ra quyết định có được xuất output hay không.

```python
# Pseudocode minh họa, không dùng trực tiếp cho production.
RANK = {
    "PUBLIC": 0,
    "INTERNAL": 1,
    "CONFIDENTIAL": 2,
    "RESTRICTED": 3,
}

def provisional_classification(source_metadata):
    if not source_metadata:
        return {"status": "REVIEW_REQUIRED"}

    if any(s.classification_status != "APPROVED" for s in source_metadata):
        return {"status": "REVIEW_REQUIRED"}

    # Chỉ lấy rank cao nhất trong cùng thang confidentiality.
    level = max(source_metadata, key=lambda s: RANK[s.level]).level

    # Không chỉ gộp level; giữ các hạn chế nguồn.
    compartments = set().union(*(s.compartments for s in source_metadata))
    tenant_ids = {s.tenant_id for s in source_metadata}
    allowed_purposes = set.intersection(
        *(set(s.allowed_purposes) for s in source_metadata)
    )

    # Việc kết hợp khác tenant không được mặc nhiên hợp lệ.
    if len(tenant_ids) != 1 or not allowed_purposes:
        return {"status": "REVIEW_REQUIRED"}

    return {
        "status": "PROVISIONAL",
        "level": level,
        "compartments": compartments,
        "tenant_id": next(iter(tenant_ids)),
        "allowed_purposes": allowed_purposes,
    }


def can_release(subject, asset, action, destination, purpose):
    if not subject.authenticated:
        return False

    if asset.classification_status != "APPROVED":
        return False

    if not clearance_policy.permits(subject, asset.level, asset.compartments):
        return False

    if not tenant_policy.permits(subject, asset.tenant_id):
        return False

    if purpose not in asset.allowed_purposes:
        return False

    if not resource_policy.permits(subject, asset, action):
        return False

    if not recipient_policy.permits(asset, destination, action, purpose):
        return False

    return True
```

### Giới hạn của ví dụ

- `max(...)` chỉ áp dụng cho **cùng hệ phân cấp mức bí mật** và không xét độ nhạy cảm mới do suy luận; output có thể cần **nâng mức** sau review.
- `set.intersection(...)` là một ví dụ bảo thủ về purpose của nhiều nguồn. Quy tắc đúng cần phản ánh chính sách và quan hệ pháp lý, không nhất thiết là phép giao đơn giản trong mọi hệ thống.
- `compartments` hợp nhất không có nghĩa mọi người có quyền trong cả hai dự án được phép JOIN hai nguồn. Chính sách kết hợp phải xét rõ trước khi tạo output.
- Nhãn `PROVISIONAL` **không phải trạng thái được phép chia sẻ rộng**. Chỉ sau đánh giá/phê duyệt mới có `APPROVED` cho scope cụ thể.
- Thuộc tính `tenant_id`, `classification` và `purpose` phải lấy từ nguồn có thẩm quyền, không tin những giá trị do client tự gửi.
- Production còn phải xử lý thay đổi quyền giữa lúc kiểm tra và sử dụng, giới hạn cache, lỗi từ metadata/PDP, audit và các đường truy cập trực tiếp vào object.

## 12. Nhãn đi qua data map và điểm xuất như thế nào?

Phân cấp nhãn phải xuất hiện tại **mọi nơi có thể thay đổi người nhận hoặc phạm vi truy cập**: UI, API, file export, webhook, message broker, ETL, analytics, AI, log và backup.

```mermaid
flowchart LR
  SRC["Data source / record / field có nhãn"] --> MIN["Minimize / filter / project"]
  MIN --> TRANS["Transform / derive"]
  TRANS --> META["Gắn source lineage và output label"]
  META --> PDP{"PDP: nhãn + scope + purpose + action + đích?"}
  PDP -- "Deny / review" --> STOP["Chặn xuất hoặc giữ kiểm soát"]
  PDP -- "Allow" --> PEP["PEP tại API/job/event/export"]
  PEP --> DEST["Người nhận / processor được duyệt"]
  PEP -. "Audit metadata tối thiểu" .-> LOG["Log và trace đã làm sạch"]
  DEST --> LIFE["Retention, quyền, bản sao và xóa"]
```

Một API có thể lấy object nhãn `RESTRICTED`, tạo response chỉ chứa `verification_status` rồi cung cấp cho đối tác đã được phép. Cần đánh giá **bản response** và mục đích; không nên gửi luôn ảnh giấy tờ và hy vọng đối tác bỏ qua phần dư. Ngược lại, nếu backend trả đủ thông tin định danh nhưng frontend chỉ che khi hiển thị, **điểm xuất đã bị vượt qua với dữ liệu gốc**.

### Mã hóa không thay thế nhãn và purpose

HTTPS/TLS hoặc mã hóa lưu trữ bảo vệ dữ liệu trong một số giai đoạn, nhưng không tự trả lời ai được giải mã, có được dùng cho mục đích mới hoặc có được giữ bản sao trong hệ thống BI. Label hierarchy phải gắn với **quyết định cho phép và biện pháp giảm dữ liệu**.

## 13. Label hierarchy và data minimization

**Nâng nhãn** không phải phương án duy nhất để giảm rủi ro. Nếu bộ phận nhận chỉ cần hai trường, hãy **giảm dữ liệu** thay vì yêu cầu cấp quyền rộng hơn cho toàn bộ nguồn.

| Mục đích | Dữ liệu sẵn có | Đầu ra tối thiểu hợp lý | Vai trò của nhãn |
| --- | --- | --- | --- |
| Gửi thông báo giao hàng | Hồ sơ khách hàng đầy đủ | Địa chỉ nhận phù hợp, mã đơn, nội dung cần gửi | Ngăn đưa giấy tờ định danh sang provider thông báo |
| Xem trạng thái xác minh | File scan, OCR text và trạng thái | Mã hồ sơ, trạng thái đã kiểm chứng | Bản scan giữ nhãn cao; bản trạng thái đánh giá riêng |
| Báo cáo hiệu suất hỗ trợ | Ticket, file, thông tin liên hệ | Số lượng ticket theo thời gian/nhóm | Kiểm tra aggregation, nhóm nhỏ và quyền xuất |
| Chẩn đoán lỗi ứng dụng | Request body, token, user ID | Correlation ID, mã lỗi, thời điểm | Không log raw dữ liệu nhạy cảm; bảo vệ log theo nội dung |
| RAG trả câu trả lời trợ giúp | Hàng nghìn tài liệu các tenant | Chunk đúng quyền và cần cho câu hỏi | Lọc quyền nguồn trước retrieval và giữ nhãn trên chunk |
| Test phân quyền | Hồ sơ production | Danh tính giả, dữ liệu tổng hợp có rủi ro thấp | Không hạ nhãn production copy chỉ vì đổi môi trường |

Minimization cần thực hiện **trước khi dữ liệu rời ranh giới tin cậy**. Masking ở giao diện đích không xóa được raw input mà processor đã nhận. Redaction phải xóa thực nội dung khỏi bản xuất, bao gồm text layer, metadata và object nhúng nếu liên quan.

### Khi dữ liệu kết hợp làm tăng rủi ro

Một báo cáo tính tổng có thể làm giảm chi tiết, nhưng JOIN thêm bảng định danh có thể làm tăng rủi ro. Vì vậy:

- Xem xét **source fields thực tế**, không chỉ tên dataset.
- Kiểm tra những ràng buộc purpose, tenant, consent/cơ sở xử lý theo quy định áp dụng.
- Đánh giá nội dung output và suy luận có thể thực hiện từ output.
- Hạn chế filter/export và các truy vấn kết hợp có thể tiết lộ nhóm nhỏ.
- Ghi phiên bản transform/model để tái đánh giá khi đầu ra thay đổi.

## 14. Nhãn, retention và xóa dữ liệu

Một hiểu lầm phổ biến là “`RESTRICTED` phải giữ lâu nhất” hoặc “`PUBLIC` có thể giữ vô thời hạn”. **Nhãn bí mật không quyết định retention.** Thời hạn lưu phụ thuộc mục đích, nghĩa vụ, nhu cầu nghiệp vụ đã xác định, sự kiện kết thúc và chính sách được phê duyệt.

Một hồ sơ quản trị nên lưu:

- **Mục đích hiện hành và đầu mối:** activity ID, business owner, data owner.
- **Sự kiện bắt đầu và kết thúc:** hoàn tất yêu cầu, đóng giao dịch, hết nghĩa vụ liên quan.
- **Retention policy reference:** quy tắc nào áp dụng cho dữ liệu nguồn và từng bản dẫn xuất.
- **Bản sao liên quan:** log, cache, OCR, search index, báo cáo, backup, processor/subprocessor.
- **Quyền xóa và restore:** ai được thực hiện, cơ chế xác minh, ngoại lệ hợp lệ.
- **Tác động của đổi nhãn:** chuyển quyền, giới hạn export, thay đổi người nhận; retention chỉ đổi khi có lý do/chính sách tương ứng.

Khi nguồn được xóa hoặc sửa, hệ thống cần tra lineage để xác định những dẫn xuất phải xóa, cập nhật, hạn chế hoặc tiếp tục lưu trong phạm vi nghĩa vụ hợp lệ. Không tự khẳng định tất cả bản sao được xóa ngay nếu backup có lịch giữ riêng hoặc file đã tải ra khỏi hệ thống nằm ngoài khả năng thu hồi trực tiếp.

### Cơ chế sau restore

Backup có thể khôi phục lại dữ liệu gốc hoặc nhãn cũ. Runbook restore cần **tái áp dụng các quyết định phân loại, quyền, xóa và retention** đã thay đổi sau thời điểm snapshot. Không được để dữ liệu bị thu hồi hoặc đã xóa theo chính sách xuất hiện lại ở endpoint public chỉ vì phục hồi từ backup.

## 15. Label hierarchy cho log, backup và môi trường kiểm thử

### Log và telemetry

Log có thể chứa ID, query, cookie, token, file path, OCR text, request body hoặc prompt. Một log `INTERNAL` không nên được giữ nhãn thấp nếu nội dung thực tế chứa dữ liệu `RESTRICTED`. Nên:

- Loại bỏ payload/secret tại nguồn trước khi gửi collector.
- Ghi metadata audit đủ dùng, như actor ID được bảo vệ, resource ID, action, policy version, decision và thời điểm.
- Phân loại log theo nội dung có thể tồn tại, người nhận và khả năng liên kết.
- Giới hạn quyền nhóm vận hành, retention của log và khả năng export của provider monitoring.
- Kiểm thử đường lỗi, debug mode, retry và tracing vì chúng dễ ghi thông tin bị bỏ sót.

### Backup, snapshot và archive

Backup thường là **bản sao** nên phải có kiểm soát tương xứng với nội dung nguồn. Mã hóa, quản lý khóa, quyền restore/download, khu vực lưu, retention và khả năng xóa theo chính sách cần được kiểm tra. Nhãn chỉ có giá trị nếu có **quyền được cưỡng chế** ở kho backup, không phải chỉ một tag trong catalog.

### Test/staging và dữ liệu giả

Đưa bảng `RESTRICTED` từ production sang staging không làm dữ liệu trở thành `INTERNAL`. Môi trường có thể có nhân sự và vendor khác, nên cần đánh giá mục đích và điểm xuất riêng. Ưu tiên **synthetic data** với schema, điều kiện nghiệp vụ và phân phối phù hợp; nếu dùng bản đã biến đổi từ production, phải đánh giá khả năng tái định danh và mapping còn tồn tại.

### Processor/subprocessor

Khi chia sẻ dữ liệu với SaaS, OCR, AI hoặc monitoring, cần liên kết nhãn và mục đích với **bên nhận thực tế, dữ liệu tối thiểu, vùng xử lý, quyền hỗ trợ, retention, log và xóa**. Chứng nhận của vendor không chứng minh mọi luồng đã được phê duyệt; hợp đồng và bằng chứng kỹ thuật phải phù hợp hoạt động xử lý cụ thể.

## 16. Nhãn trong RAG, embedding và nội dung do AI tạo

Một ứng dụng RAG có thể biến tài liệu `RESTRICTED` thành các chunk và embedding. Nếu chunk mất nhãn, công cụ retrieval có thể trả nội dung dù người dùng không có quyền trên tài liệu gốc.

### Truyền nhãn và kiểm tra trước retrieval

```mermaid
flowchart TD
  DOC["Tài liệu nguồn: nhãn, owner, tenant, ACL, purpose"] --> CHUNK["Chunking / embedding"]
  CHUNK --> INDEX["Index: source ID, version, label, ACL và scope"]
  USER["Người dùng + workflow"] --> QUERY["Query / retrieval request"]
  QUERY --> CHECK["Xác thực và kiểm tra tenant/purpose"]
  INDEX --> FILTER["Lọc chunk và xác minh quyền nguồn"]
  CHECK --> FILTER
  FILTER --> CONTEXT["Chỉ nội dung đã được phép vào prompt"]
  CONTEXT --> MODEL["Model sinh câu trả lời"]
  MODEL --> OUTPUT["Đánh giá output, trích dẫn và cache"]
  OUTPUT --> AUDIT["Audit metadata / retention / xử lý xóa"]
```

Một người có clearance `RESTRICTED` nhưng không được phân công ticket vẫn không được xem chunk của ticket đó. Cần **filter theo tenant/ACL/purpose trước khi đưa nội dung vào prompt**; không thể dùng prompt instruction để thay thế phân quyền.

### Nhãn cho câu trả lời và cache

Câu trả lời AI có thể giữ hoặc suy ra thông tin nhạy cảm từ nhiều nguồn. Không tự gắn `PUBLIC` vì nội dung được model viết lại. Khi cache output, cần gắn phạm vi người dùng/tenant, nguồn, policy version và điều kiện hết hạn; một khóa cache dựa riêng vào câu hỏi có thể làm nội dung của người A hiện cho người B.

Khi tài liệu bị đổi nhãn, thu hồi quyền hoặc xóa, cần invalidation/reindex những chunk, embedding, snippet, summary và cache liên quan theo lineage. Vector không tự động là dữ liệu ẩn danh và phải được đánh giá về khả năng suy luận, truy vấn hoặc tái nhận dạng trong bối cảnh cụ thể.

### Dữ liệu gửi tới provider AI

Một cuộc gọi model có thể là **điểm xuất** tới processor hoặc bên nhận khác. Trước khi gửi cần xác minh mục đích, loại input, điều kiện lưu và sử dụng để huấn luyện/cải thiện dịch vụ, subprocessors, khu vực xử lý và khả năng xóa. Nhãn chỉ là **một điều kiện** của quyết định; phải áp minimization và chính sách bên nhận.

## 17. Quy trình xây dựng và vận hành label hierarchy

Một quy trình triển khai khả thi gồm:

1. **Xác định phạm vi:** nhóm dữ liệu, quy trình, hệ thống, ranh giới pháp lý và nghiệp vụ áp dụng.
2. **Định nghĩa các cấp:** tiêu chí nhận biết, tác động khi lộ, kiểm soát và ví dụ rõ ràng; tránh tên mơ hồ.
3. **Thiết kế thuộc tính bổ sung:** tenant, compartments, data category, purpose, action, processing location, retention.
4. **Quy định thẩm quyền:** ai gắn nhãn, xét lại, hạ nhãn, phê duyệt export và xử lý ngoại lệ.
5. **Đăng ký taxonomy version:** mã label ổn định, migration và khả năng tương thích giữa hệ thống.
6. **Đưa nhãn vào inventory:** gắn nguồn, owner, trường/tài liệu, nhãn và trạng thái đánh giá.
7. **Kết nối lineage/data map:** nguồn → transform → output → điểm xuất → processor/bản sao.
8. **Triển khai PEP:** API, job, queue, data warehouse, search và nơi phục vụ file phải cưỡng chế quyền.
9. **Thiết lập tối thiểu hóa:** chọn trường, masking/redaction và điều kiện duyệt bản xuất.
10. **Kiểm thử:** dữ liệu giả có nhiều nhãn/tenant, trường hợp nâng/hạ nhãn, direct object access và log.
11. **Giám sát:** báo sai nhãn, thiếu nhãn, output không có ACL, thay schema/provider, dữ liệu lọt qua log.
12. **Tái đánh giá:** khi mục đích, loại dữ liệu, người nhận, luật/chính sách hoặc công nghệ thay đổi.

### Quy trình xử lý dữ liệu chưa có nhãn

Những trạng thái quản trị ví dụ:

| Trạng thái | Ý nghĩa | Cách xử lý khuyến nghị |
| --- | --- | --- |
| `UNASSESSED` | Chưa xác định nhãn | Giới hạn chia sẻ nhạy cảm; lên lịch đánh giá |
| `DETECTED` | Bộ quét đề xuất loại dữ liệu/nhãn | Xác minh ngữ cảnh, độ tin cậy, nguồn |
| `REVIEW_REQUIRED` | Có mâu thuẫn, thiếu bằng chứng hoặc rủi ro cao | Không tự hạ nhãn; yêu cầu reviewer có thẩm quyền |
| `APPROVED` | Đã có quyết định gắn nhãn phù hợp phạm vi | Cưỡng chế policy phiên bản tương ứng |
| `DISPUTED` | Có phản đối/sai lệch về nhãn | Tạm dùng kiểm soát bảo thủ và xử lý xung đột |
| `SUPERSEDED` | Quyết định/phiên bản cũ bị thay thế | Migration tài sản và cập nhật downstream |

Trạng thái này **không** phải các cấp trong hierarchy, và không thể sắp xếp `REVIEW_REQUIRED < PUBLIC`. Nó là chiều trạng thái đánh giá độc lập.

## 18. Kiểm thử cho label hierarchy

Bộ kiểm thử cần kết hợp các trường hợp được phép và bị từ chối, thay vì chỉ xác nhận có nhãn trong UI.

| Kịch bản | Kết quả kỳ vọng |
| --- | --- |
| Dữ liệu `CONFIDENTIAL` gắn với tenant A được tài khoản tenant B đọc | `DENY`, dù clearance tương đương |
| Người dự án Alpha đọc tài liệu cùng cấp của Beta | `DENY` nếu không có compartment Beta |
| File kết hợp `INTERNAL` và `RESTRICTED` mà chưa được kiểm chứng giảm nhạy cảm | Output không tự hạ dưới `RESTRICTED` và phải đánh giá ràng buộc khác |
| JOIN hai nguồn khác purpose/tenant | `DENY/REVIEW` nếu không có cơ sở xử lý kết hợp |
| Đầu ra OCR từ ảnh giấy tờ | Giữ bảo vệ tương xứng, không tự thành `PUBLIC` |
| Summary ngắn chứa thông tin cá nhân nhạy cảm | Đánh giá nội dung thực; nhãn có thể vẫn cao |
| PDF được che bằng hình vẽ nhưng text layer còn số định danh | Kiểm thử redaction thất bại; không hạ nhãn |
| Báo cáo tổng hợp có thể lọc xuống nhóm một người | Không tự công bố; kiểm tra rủi ro suy luận |
| Người được phân công xem bản masked | `ALLOW_MASKED` nếu mọi điều kiện đúng |
| Cùng người tải file raw nhưng thiếu quyền export | `DENY` dù đã xem bản masked |
| Thiếu nhãn hoặc metadata nguồn không đọc được | `REVIEW_REQUIRED/DENY` theo kênh rủi ro, không mặc định `PUBLIC` |
| API thêm một trường nhạy cảm sau nâng cấp schema | Contract test phát hiện; review nhãn/field allowlist |
| Job gửi log chứa token hoặc identity document | Sanitizer/chính sách log phát hiện và ngăn raw nội dung đi tiếp |
| RAG trả chunk không thuộc quyền người dùng | Chặn trước prompt, không tiết lộ snippet/citation |
| Nguồn bị nâng nhãn, cache/downstream vẫn phục vụ bản cũ | Invalidation/review policy, giới hạn truy cập đúng |
| Processor/subprocessor mới nhận dữ liệu nhạy cảm | Review dữ liệu, hợp đồng, purpose và đích trước khi mở egress |
| Báo cáo đã redaction đúng bản/version được phê duyệt | `ALLOW` đúng người nhận và phạm vi chia sẻ |
| Khôi phục backup làm sống lại nhãn/ACL cũ | Phải áp lại trạng thái phân loại/quyền hiện hành và xử lý xóa |
| Dữ liệu đã hết retention nhưng thuộc mức cao | Xử lý lưu/xóa theo policy, không giữ vĩnh viễn vì nhãn |
| Dữ liệu công khai nhưng mission-critical bị sửa trái phép | Phát hiện qua kiểm soát integrity/ghi sửa riêng, không chỉ confidentiality |

### Chỉ số chất lượng chính sách

- Tỷ lệ tài sản có level, version, owner, trạng thái review và lý do gán.
- Tỷ lệ schema/field nhạy cảm có gắn nhãn và kiểm tra khi thay đổi.
- Tỷ lệ dẫn xuất có lineage và chính sách kế thừa/đánh giá lại nhãn.
- Số điểm xuất, query hoặc job sử dụng label nhưng bỏ qua purpose/tenant.
- Tỷ lệ dữ liệu `REVIEW_REQUIRED` được xử lý và thời gian xử lý.
- Số lỗi hạ nhãn không có phê duyệt hoặc thiếu chứng cứ kiểm tra bản xuất.
- Tỷ lệ log/backup/test/AI index được kiểm kê và phân loại tương ứng.
- Số lần kiểm thử phát hiện trả dữ liệu sai nhãn hoặc ACL.

Các số đo có thể giúp theo dõi độ phủ nhưng **không thay thế kiểm chứng nội dung thực tế** và đánh giá rủi ro. Việc điền giá trị `APPROVED` vào catalog không đồng nghĩa đã áp quyền ở API hoặc storage.

## 19. Sai lầm thường gặp

1. **Chỉ tạo một enum nhãn:** không có mô tả, tiêu chí, chủ sở hữu và policy thực thi thống nhất.
2. **Dùng số rank cho mọi điều kiện:** bỏ qua compartment, tenant, purpose và ràng buộc bên nhận.
3. **Cho người có clearance cao đọc toàn bộ dữ liệu:** quên need-to-know, quan hệ nghiệp vụ và quyền hành động.
4. **Coi chưa gắn nhãn là `PUBLIC`:** hệ thống mất metadata sẽ mở chia sẻ rộng hơn.
5. **Tự động hạ nhãn sau OCR, dịch, summary hoặc embedding:** đầu ra có thể giữ và suy ra thông tin nguồn.
6. **Hạ nhãn bản gốc khi chỉ bản redaction an toàn:** làm hỏng quyền trên nguồn và các bản copy khác.
7. **Masking chỉ ở frontend:** response API, export khác và log vẫn chứa dữ liệu raw.
8. **Bỏ quên metadata của file:** comment, text layer, thumbnail hoặc file nhúng chứa dữ liệu không được làm sạch.
9. **Dùng label làm retention:** giữ quá lâu hoặc xóa sai dữ liệu còn có mục đích/nghĩa vụ.
10. **Không truyền nhãn qua ETL, event và RAG:** output mất ACL và trở thành đường rò rỉ.
11. **Không kiểm tra nhãn ở backup/test:** restore hoặc bản sao staging mở dữ liệu trái phép.
12. **Gộp nhiều dự án/tenant bằng nhãn cao hơn:** vẫn có thể vi phạm phạm vi chia sẻ và mục đích.
13. **Tin metadata từ client:** người gọi sửa `classification`, `tenant_id` hoặc `purpose` để vượt quyền.
14. **Không quản lý version:** dữ liệu được gắn theo thang cũ nhưng policy mới thay đổi ý nghĩa.
15. **Dùng chứng nhận vendor thay cho kiểm tra luồng:** không biết processor nhận gì, có log, retention và subprocessor nào.
16. **Gọi nhãn bảo mật là mức độ trọng yếu:** bỏ sót kiểm soát tính toàn vẹn, sẵn sàng và phục hồi.

## 20. Bài thực hành tổng hợp

Một công ty xây dựng nền tảng hỗ trợ và bán hàng có những tài sản:

- **A — Tài liệu hướng dẫn công khai:** nội dung đã được phê duyệt xuất bản.
- **B — Ticket hỗ trợ:** có mã hồ sơ, trạng thái và nội dung trao đổi với khách hàng.
- **C — Ảnh giấy tờ định danh:** chỉ thu trong quy trình xác minh đặc biệt.
- **D — OCR text:** trích xuất từ C để nhân viên rà soát.
- **E — `verification_status`:** chỉ phản ánh kết quả xác minh cho hệ thống nghiệp vụ.
- **F — Báo cáo số lượng ticket:** tổng hợp theo tuần; hỗ trợ filter theo khách hàng.
- **G — `rag_chunks` và `embeddings`:** tạo từ B/C, chưa có nhãn và metadata tenant.
- **H — Log và môi trường test:** hiện lưu raw API payload và một bản sao database production.

Hệ thống dùng hai dự án Alpha/Beta và có nhiều tenant. Nhân viên Alpha được giao ticket của Alpha. Một đối tác chỉ cần trạng thái xác minh, trong khi nhóm BI cần số ticket theo tuần.

### Yêu cầu

1. Đề xuất thang nhãn và gán **nhãn tạm thời** cho A–H, giải thích trường hợp cần đánh giá thay vì tự chọn cấp thấp.
2. Nêu cách truyền level, compartment, tenant, purpose và quyền khi tạo D, E, F, G.
3. Thiết kế **điểm xuất tối thiểu** cho đối tác nhận E và dashboard F.
4. Mô tả trường hợp có thể xem xét hạ nhãn bản export sau redaction hoặc aggregation, cùng bằng chứng phải có.
5. Viết ít nhất ba test âm và hai test dương; xác định xử lý khi nguồn C bị nâng nhãn hoặc xóa.
6. Giải thích vì sao không thể gộp nhãn C và `MISSION_CRITICAL` thành một rank duy nhất.

### Gợi ý đáp án

| Tài sản | Đề xuất hướng đánh giá | Kiểm soát cần thực hiện |
| --- | --- | --- |
| **A** | `PUBLIC` nếu đúng bản đã duyệt công bố | Quản trị phát hành, tránh kèm metadata bí mật |
| **B** | Thường cần phạm vi nội bộ/hạn chế hơn tùy nội dung ticket | Phân quyền theo ticket, tenant, purpose, giảm trường |
| **C** | Có thể `RESTRICTED` vì nhiều định danh nhạy cảm | Quyền xem bản gốc, export riêng, OCR processor, retention |
| **D** | Giữ bảo vệ tương xứng với C vì OCR vẫn chứa định danh | Gắn source ID, tenant, ACL, xóa đầu ra và log |
| **E** | Đầu ra ít thông tin hơn nhưng vẫn liên quan hồ sơ | Chỉ chia sẻ mã yêu cầu và trạng thái; review quyền/nhãn bản xuất |
| **F** | Có thể phù hợp nhãn thấp hơn nếu tổng hợp an toàn và được duyệt | Chặn filter nhóm nhỏ/tái định danh, kiểm soát người nhận |
| **G** | Không tự hạ nhãn vì là chunk/vector; chưa có ACL là rủi ro | `REVIEW_REQUIRED`, gắn nguồn, tenant, nhãn; filter trước RAG |
| **H** | Log/test có thể giữ dữ liệu mức cao/secret | Ngăn raw log, xử lý dữ liệu đã tồn tại, ưu tiên synthetic test |

**Test âm:** nhân viên Alpha đọc ticket Beta; người được xem bản masked tải C gốc; RAG đưa chunk ngoài tenant vào prompt; log đưa token sang monitoring. **Test dương:** người được phân công xem đúng trường ticket theo quyền; đối tác đã duyệt nhận đúng bản E không chứa số giấy tờ; báo cáo F tổng hợp chỉ được phát hành sau kiểm tra dữ liệu suy luận và phê duyệt.

Khi C bị nâng nhãn hoặc xóa, phải tra lineage tới D, E, G, cache, log, processor và backup. Không mặc định tất cả dẫn xuất được xóa ngay hoặc đều phải giữ: đánh giá purpose/retention riêng và nghĩa vụ áp dụng. Không để dữ liệu vẫn truy xuất được qua chunk hoặc bản export cũ nếu quyền hiện hành không cho phép.

**Vì sao tách mission-critical?** Một bộ dữ liệu có thể công khai nhưng cực kỳ quan trọng để checkout; một hồ sơ định danh có thể nhạy cảm cao nhưng không phải đầu vào giao dịch thời gian thực. Nhãn confidentiality và mức độ trọng yếu phục vụ **các quyết định bảo vệ khác nhau**.

## Ghi nhớ

**Label hierarchy là hệ thống quan hệ và quy tắc giữa các mức bảo vệ dữ liệu, không chỉ là danh sách tên nhãn.** Thang confidentiality có thể có thứ tự như `PUBLIC < INTERNAL < CONFIDENTIAL < RESTRICTED`, nhưng khi có compartment, tenant, purpose và điều kiện chia sẻ, quan hệ có thể là **thứ tự bộ phận** và không thể quyết định quyền bằng rank đơn lẻ. Tài sản nguồn, bản dẫn xuất, điểm xuất, log, backup, test và dữ liệu AI/RAG đều cần nhãn, lineage và kiểm soát thực thi. Chỉ hạ nhãn bản xuất sau biến đổi/kiểm chứng và phê duyệt có bằng chứng; còn retention và xóa dữ liệu phải theo mục đích, nghĩa vụ cùng vòng đời được xác định riêng.
