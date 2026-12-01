# Conflicting source

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Giải thích **conflicting source (nguồn dữ liệu mâu thuẫn)** trong quản trị độ chính xác và chất lượng dữ liệu: hai hay nhiều nguồn đưa ra những khẳng định **khác nhau về cùng một thuộc tính, đối tượng và ngữ cảnh**, khiến hệ thống không thể sử dụng an toàn nếu chưa làm rõ.
- Phân biệt **mâu thuẫn thật** với sai khác hợp lệ do **mục đích, thời điểm hiệu lực, mức độ chi tiết, đơn vị đo, chuẩn hóa, quyền cập nhật hoặc trạng thái xử lý**.
- Xây dựng quy tắc **nguồn có thẩm quyền theo field – mục đích – đối tượng – khoảng thời gian**, không dùng máy móc “nguồn mới nhất luôn đúng” hay “nguồn có cấp quyền cao nhất luôn đúng”.
- Thiết kế metadata **data provenance/lineage** đủ để biết giá trị đến từ đâu, ai xác nhận, được ghi nhận và có hiệu lực lúc nào, qua phép biến đổi gì, đang ở trạng thái xác minh nào.
- Phát hiện, phân loại và điều phối **reconciliation** bằng quy trình có owner, tác động, bằng chứng, lựa chọn giữ nguyên/tách bối cảnh/chờ xác minh/sửa có kiểm soát và cách thông báo downstream.
- Áp dụng các cơ chế **field projection, object-level authorization, consent/preference provenance, versioning, event idempotency, out-of-order handling, audit, masking, pseudonymization** đúng phạm vi.
- Phân tích tác động của nguồn mâu thuẫn tới **privacy by design**, tối thiểu hóa thu thập/lưu trữ/chia sẻ, dữ liệu cá nhân, log, bản sao, backup, đối tác và quy trình sửa/xóa.
- Xây dựng ví dụ bằng **Java/Spring Boot, SQL minh họa, YAML metadata, bảng quyết định, test matrix và bài thực hành**, có khả năng kiểm chứng mà không sao chép dữ liệu khách hàng thật.

## 1. Conflicting source là gì?

Trong một hệ thống có nhiều nguồn dữ liệu, **conflicting source** xảy ra khi các nguồn cung cấp những phát biểu không thể đồng thời được xem là giá trị đúng cho **cùng một sự kiện, thuộc tính hoặc trạng thái trong cùng ngữ cảnh cần sử dụng**.

Ví dụ, một đơn đang giao có:

- **Order DB:** địa chỉ đã được người mua xác nhận lúc tạo đơn.
- **Customer Profile:** địa chỉ mặc định được người mua sửa sau khi tạo đơn.
- **Shipping Provider:** địa chỉ giao hàng đã được điều phối viên xác nhận sau cuộc gọi.
- **Analytics Warehouse:** địa chỉ snapshot cũ do ETL đồng bộ chậm.

Nếu tất cả cùng nằm trong một trường tên `address`, hệ thống dễ kết luận “địa chỉ không nhất quán”. Tuy nhiên, **địa chỉ hồ sơ dùng cho đơn trong tương lai** và **địa chỉ thực hiện đơn hiện tại** có thể cùng hợp lệ. Trái lại, hai giá trị khác nhau cùng được tuyên bố là **địa chỉ giao chính thức của chính vận đơn tại cùng thời điểm** có thể là mâu thuẫn cần xử lý.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, giải quyết nguồn mâu thuẫn phải tuân thủ nguyên tắc: **chỉ đối chiếu dữ liệu cần thiết cho mục đích được phê duyệt; không thu thêm hoặc sao chép hồ sơ của mọi nguồn chỉ để tìm một “bản đúng nhất” chung cho toàn hệ thống**.

> **Quy tắc nền tảng:** Muốn kết luận hai nguồn xung đột, trước hết phải xác định chúng có thực sự mô tả **cùng subject, field, purpose và thời điểm hiệu lực** hay không.

### 1.1. Mâu thuẫn không phải cứ hai chuỗi khác nhau

| Giá trị nguồn A | Giá trị nguồn B | Kết luận ban đầu |
|---|---|---|
| Số điện thoại định dạng nội địa | Số có mã quốc gia và định dạng hợp lệ tương đương | Có thể là khác biệt biểu diễn |
| Địa chỉ hồ sơ mới | Địa chỉ trên đơn đã chốt trước đó | Có thể khác bối cảnh/thời điểm |
| `marketing_preference=UNSET` | `marketing_preference=OPTED_IN` do backend mặc định | Có thể có lỗi provenance hoặc default |
| Carrier báo `DELIVERED` | Order DB vẫn `IN_TRANSIT` | Có thể là đồng bộ chậm; cần kiểm tra event và mốc |
| Hai khách có cùng tên | Hai customer ID khác nhau | Không đủ căn cứ nói cùng người |
| Hệ thống A lưu `null` | Hệ thống B không có field | Chưa đủ căn cứ nói một bên sai |
| `total_amount=100000` VND | `total_amount=100` nghìn VND | Có thể khác đơn vị |
| Dữ liệu theo giờ UTC | Dữ liệu theo múi giờ khác | Cần quy đổi trước khi đối chiếu |

Việc chuẩn hóa có thể loại bỏ **xung đột giả**, nhưng cũng có thể tạo ra lỗi nếu làm mất thông tin. Không dùng normalize/trim/lowercase bừa bãi cho những trường mà chữ hoa, dấu hoặc định dạng có ý nghĩa nghiệp vụ.

### 1.2. Một nguồn không có giá trị chưa chắc là nguồn sai

`MISSING`, `NULL`, chuỗi rỗng và giá trị **chưa được xác minh** có ngữ nghĩa riêng. Đối với API PATCH, thiếu key có thể nghĩa là “không thay đổi”; `null` có thể nghĩa là “yêu cầu bỏ giá trị” nếu contract quy định. Một hệ thống khác không có dữ liệu không chứng minh giá trị ở nguồn A là sai.

Không biến “không biết” thành “đã xác nhận không có” rồi lan truyền như một dữ kiện.

## 2. Tại sao conflicting source là bài toán accuracy và data quality?

**Accuracy (độ chính xác)** hỏi giá trị có mô tả đúng thực tế nghiệp vụ trong ngữ cảnh áp dụng hay không. **Data quality (chất lượng dữ liệu)** còn bao gồm tính đầy đủ, hợp lệ, nhất quán, kịp thời, khả năng truy vết và mức thích hợp cho mục đích sử dụng.

Nguồn mâu thuẫn có thể tác động nhiều chiều:

| Chiều chất lượng | Câu hỏi | Ví dụ |
|---|---|---|
| **Accuracy** | Thông tin phản ánh đúng điều cần biết không? | Địa chỉ giao chính thức bị ghi sai |
| **Consistency** | Những bản đại diện cho cùng thuộc tính/ngữ cảnh có nhất quán? | Order và Carrier cùng nhận là trạng thái hiện hành nhưng khác |
| **Timeliness/Freshness** | Giá trị còn hiệu lực và được cập nhật đúng lúc? | Warehouse chậm đồng bộ hai giờ |
| **Completeness** | Có thiếu dữ liệu bắt buộc cho quyết định? | Chưa có xác nhận đổi địa chỉ |
| **Validity** | Giá trị phù hợp schema/đơn vị/quy tắc nghiệp vụ? | Mã vùng không thuộc format được hỗ trợ |
| **Uniqueness/Identity** | Có trộn hoặc tách sai chủ thể? | Hai khách cùng số điện thoại bị gộp |
| **Provenance** | Có biết nguồn, actor, thời điểm và phép biến đổi? | Không biết `opt_in=true` do người dùng hay default |
| **Fit for purpose** | Dữ liệu phù hợp quyết định sắp thực hiện? | Địa chỉ mới trong profile không dùng để đổi đơn đã giao |

**Consistency không đồng nghĩa accuracy.** Hai hệ thống có thể cùng giữ một địa chỉ sai vì chúng đồng bộ từ một nguồn sai. Ngược lại, hai giá trị khác nhau có thể **đều chính xác với mục đích hoặc thời điểm riêng**.

### 2.1. “Single source of truth” có giới hạn

Cụm từ **single source of truth (SSOT)** hữu ích khi xác định nơi chịu trách nhiệm cho một loại thông tin. Nhưng hiếm khi một hệ thống luôn có thẩm quyền tuyệt đối đối với **mọi field, mục đích, thời gian và quy trình**.

Ví dụ:

- Hồ sơ khách có thể là nguồn được người dùng quản lý cho **địa chỉ ưu tiên trong tương lai**.
- Bản chụp của đơn là bằng chứng về **địa chỉ đặt hàng lúc xác nhận**.
- Quy trình giao nhận được xác minh có thể là nguồn cho **địa chỉ giao đã điều chỉnh của chính vận đơn**.
- Hệ thống analytics nhận **dữ liệu dẫn xuất** và không nên tự sửa địa chỉ nguồn chỉ vì ETL thấy sai khác.

Vì vậy, nên thiết kế **field-level hoặc purpose-scoped authority**, không áp một câu “CRM luôn thắng Order DB”.

## 3. Phân loại các dạng mâu thuẫn thường gặp

### 3.1. Mâu thuẫn do biểu diễn

Hai nguồn cùng ý nghĩa nhưng khác định dạng, múi giờ, đơn vị đo, mã quốc gia, ký tự khoảng trắng, chuẩn địa chỉ hoặc version schema.

**Xử lý:** đối chiếu contract, canonicalization theo field, giữ nguyên giá trị đầu vào ở phạm vi cần thiết, kiểm thử độ chính xác của phép chuyển đổi. Không mặc định mọi chuỗi “trông gần giống” là đồng nhất.

### 3.2. Mâu thuẫn theo thời gian

Một nguồn giữ snapshot tại `t1`, nguồn khác ghi thay đổi tại `t2`. Nếu hai nguồn phục vụ các quyết định khác nhau, không nên ghi đè snapshot lịch sử bằng dữ liệu mới.

**Xử lý:** phân biệt **effective time**, **recorded/observed time**, event order và trạng thái nghiệp vụ; đặt câu hỏi “giá trị đúng tại thời điểm nào?”.

### 3.3. Mâu thuẫn nguồn cập nhật

Người dùng, nhân viên hỗ trợ, service hoặc đối tác đều có thể cập nhật cùng field, nhưng **không phải ai cũng có thẩm quyền trong mọi tình huống**.

**Xử lý:** quy định workflow, owner, điều kiện phê duyệt, scope bản ghi và quyền sửa; không cho “nguồn gửi sau cùng” tự ghi đè khi không có thẩm quyền.

### 3.4. Mâu thuẫn ngữ nghĩa

Hai hệ thống dùng tên field giống nhau nhưng nghĩa khác:

- `customer_status`: tình trạng tài khoản hay trạng thái giao dịch?
- `verified_at`: xác minh email hay xác minh người nhận?
- `address`: địa chỉ hồ sơ, giao hàng hay xuất hóa đơn?
- `active`: đang mở đơn, đang giao hay tài khoản còn hoạt động?

**Xử lý:** data dictionary và contract theo purpose, không hòa trộn các giá trị chỉ vì trùng tên trường.

### 3.5. Mâu thuẫn do event đến sai thứ tự

Một sự kiện `DELIVERED` đến trước `IN_TRANSIT` vì retry hoặc độ trễ broker. Nếu consumer ghi trạng thái theo **thời điểm nhận**, nó có thể đưa trạng thái quay lùi.

**Xử lý:** version/sequence/event time và state-transition validation; kiểm soát idempotency, replay và điều kiện chấp nhận event.

### 3.6. Mâu thuẫn do định danh sai

Những bản ghi được gộp vào cùng `customer_id` dù thực ra là hai người; hoặc một người có nhiều ID và bị coi là các chủ thể khác nhau. **Đây có thể nguy hiểm hơn sai khác một field** vì tác động đến mọi phép join và quyền truy cập.

**Xử lý:** phân tích identity/tenant scope, không auto merge trên email/điện thoại/tên chung; review có thẩm quyền khi evidence chưa đủ.

### 3.7. Mâu thuẫn do default và dữ liệu giả

Backend tạo `newsletter=true`, database tự điền `UNKNOWN` hoặc staging fixture có chuỗi giống dữ liệu thật; downstream có thể coi đó là **lựa chọn đã xác nhận**.

**Xử lý:** provenance và trạng thái `UNSET`/`SYSTEM_DEFAULT`/`USER_CONFIRMED`, kiểm tra contract create/PATCH và ngăn default giả được dùng làm chứng cứ hành động.

### 3.8. Mâu thuẫn do dữ liệu bị sửa trái phép

Nhãn, trạng thái hoặc giá trị bị thay qua API không có object-level authorization, token bị lạm dụng, hoặc thao tác nội bộ không được kiểm toán. Đây là **rủi ro an ninh và toàn vẹn**, không chỉ data quality.

**Xử lý:** phân loại incident khi có dấu hiệu, giữ bằng chứng an toàn, xem quyền, audit, integrity, nguồn phát và phạm vi downstream; không tự “sửa cho khớp” rồi bỏ qua nguyên nhân.

## 4. Các khái niệm thời gian bắt buộc phân biệt

Một câu “Nguồn B cập nhật sau nên đúng hơn” có thể sai nếu không biết **đồng hồ và ngữ nghĩa cập nhật**.

| Thuộc tính thời gian | Ý nghĩa | Ví dụ |
|---|---|---|
| `event_time` | Thời điểm sự kiện nghiệp vụ xảy ra | Đơn được giao lúc 10:00 |
| `effective_from` | Khi một giá trị bắt đầu có hiệu lực trong nghiệp vụ | Địa chỉ mới chỉ dùng cho đơn tạo từ ngày mai |
| `effective_to` | Khi giá trị hết hiệu lực | Mã địa chỉ tạm hết hiệu lực sau khi giao |
| `recorded_at` | Khi hệ thống nguồn ghi nhận | Carrier ghi vào hệ thống lúc 10:05 |
| `ingested_at` | Khi pipeline nhận dữ liệu | Warehouse đồng bộ lúc 11:30 |
| `processed_at` | Khi consumer xử lý | Worker xử lý retry lúc 11:45 |
| `verified_at` | Khi nguồn được kiểm chứng theo quy trình | Support xác minh thay đổi lúc 10:15 |
| `source_version` | Phiên bản trạng thái ở nguồn | Đơn từ version 8 lên version 9 |

### 4.1. Temporal conflict hay temporal difference?

Giả sử Order DB ghi “Giao tới địa chỉ A” lúc 09:00, Carrier ghi “Đã xác nhận đổi sang B” lúc 10:00, Customer Profile được cập nhật thành C lúc 10:10.

Không thể chỉ chọn C vì **mới nhất**. Cần biết liệu địa chỉ profile C áp dụng cho **đơn hiện tại** không; liệu B đã được xác thực/cho phép thay đổi; và địa chỉ A còn cần giữ như lịch sử đơn không.

### 4.2. Bitemporal thinking

Một số bài toán cần hai góc thời gian:

- **Valid/effective time:** khi một sự thật được coi là có hiệu lực trong nghiệp vụ.
- **System/transaction time:** khi một hệ thống biết hoặc ghi lại sự thật ấy.

Ví dụ, thông tin “địa chỉ đổi hiệu lực lúc 10:00” có thể chỉ được nhập lúc 10:30. Giữ hai trục thời gian có thể giúp giải thích vì sao một báo cáo tạo lúc 10:15 khác báo cáo chạy lại sau đó.

Không phải mọi bảng đều cần triển khai cơ sở dữ liệu bitemporal đầy đủ. Cần chọn metadata theo **tác động của việc ra quyết định dựa trên dữ liệu cũ/sai** và chi phí vận hành; tránh thu/gắn lịch sử chi tiết vô hạn chỉ vì có thể.

### 4.3. Clock skew và mất thứ tự

Timestamp đến từ thiết bị, đối tác hoặc máy có đồng hồ lệch có thể không đủ tin cậy để quyết định. Khi cần thứ tự chặt, cân nhắc **sequence/version từ nguồn có thẩm quyền**, event causality hoặc state-transition validation.

Không dùng thuật toán `max(updated_at)` như quy tắc hòa giải chung cho mọi field.

## 5. Data provenance: biết giá trị đến từ đâu

**Data provenance** là thông tin mô tả nguồn gốc và quá trình tạo, biến đổi hoặc xác minh dữ liệu. Đây là nền tảng để quyết định khi nguồn mâu thuẫn.

Một record có thể cần:

- `asset_id`, `field_id`, `subject_ref` hoặc `business_object_ref`.
- `purpose_id`, ngữ nghĩa field và đơn vị đo.
- `source_system`, `source_event_ref`, `source_version`.
- `source_actor_type`, quyền cập nhật đã kiểm tra và kênh thu thập.
- `observed_at`, `effective_at`, `recorded_at` theo nhu cầu.
- `transform_ref`, phiên bản normalize/mapping.
- `verification_state`, `verified_by_role` nếu cần.
- `classification` và chính sách bảo vệ/giữ metadata.
- `conflict_state`, `review_ref`, quyết định/owner.
- `retention_reference` và deletion path.

**Provenance không có nghĩa lưu nguyên request body mãi mãi.** Một ID của sự kiện đã được kiểm soát, tên nguồn, version và trạng thái xác minh có thể đủ; không cần sao chép email/điện thoại/địa chỉ thật vào risk ticket hoặc event audit.

### 5.1. Ví dụ metadata cho một dữ kiện

```yaml
claim_id: CLAIM-SHIPMENT-TEST-007
asset_id: shipping.shipment_address
field_id: delivery_address
business_object_ref: SHIP-TEST-007
purpose_id: P-DELIVERY-FULFILLMENT

source:
  system: approved_carrier_adapter
  source_event_ref: CARRIER-EVENT-TEST-022
  actor_role: carrier_dispatcher
  source_version: 12
  authenticated_source: true

temporal:
  event_time: "2026-11-30T03:00:00Z"
  recorded_at: "2026-11-30T03:03:00Z"
  effective_from: "2026-11-30T03:00:00Z"

quality:
  verification_state: needs_business_validation
  normalization_version: address-format-v2
  conflict_state: detected
  conflict_reason: DIFFERENT_ACTIVE_DELIVERY_ADDRESS

governance:
  business_owner: logistics-operations
  technical_owner: shipping-platform
  classification_reference: organization-classification-policy
  resolution_policy_ref: shipment-address-authority-v1
  review_case_ref: REVIEW-TEST-017
  evidence_ref: controlled-metadata-only
  retention_reference: shipment-data-lifecycle
```

Đây là **metadata giả định**; không có địa chỉ thật, khóa, token hoặc kết luận pháp lý. `authenticated_source: true` chỉ có giá trị khi cơ chế xác thực và quyền được triển khai/kiểm chứng, không phải cờ do bên gửi tự khai.

### 5.2. Đặc tính nguồn không bằng độ tin cậy tuyệt đối

Một hệ thống có tên “master” hoặc “golden record” có thể lỗi, chậm đồng bộ, bị nhập sai hay chịu tác động từ nguồn ngoài. Metadata provenance cần hỗ trợ **kiểm tra và phản biện**, không biến một label tên hệ thống thành sự thật không thể sửa.

### 5.3. Những metadata nhạy cảm

`subject_ref`, địa điểm, thời gian chính xác, actor ID, nguồn xử lý đặc thù và token có thể cho phép liên kết cá nhân hoặc tiết lộ nghiệp vụ. Phân loại và hạn quyền của metadata phải xét **khả năng nhận diện gián tiếp**, không chỉ có/không có tên thật.

## 6. Nguồn có thẩm quyền theo field, purpose và thời điểm

Một **authority matrix** nên trả lời “trong điều kiện nào, nguồn nào có quyền tạo hoặc xác nhận giá trị cho field này”.

| Thuộc tính và ngữ cảnh | Nguồn thường cần xem xét | Không tự chấp nhận | Cách xác minh |
|---|---|---|---|
| Địa chỉ ưu tiên cho **đơn tương lai** | Customer Profile do chủ tài khoản quản lý qua workflow hợp lệ | Snapshot đơn cũ | Provenance cập nhật hồ sơ, phiên bản |
| Địa chỉ trên **đơn khi được chốt** | Order snapshot tại thời điểm đặt | Profile vừa thay sau đó | Order version và thời điểm chốt |
| Địa chỉ giao đã điều chỉnh cho **vận đơn hiện tại** | Shipping workflow có xác minh/chấp thuận phù hợp | Mọi thông báo text từ vendor | Assignment, trạng thái, actor, verification |
| Trạng thái thanh toán của một giao dịch | Payment system/confirmation theo contract | UI “thanh toán thành công” chưa được xác thực | Transaction ref, event version, idempotency |
| Trạng thái giao theo mốc | Carrier event đã xác thực và state machine | Event cũ đến chậm hoặc consumer bất kỳ | Event sequence, transition, shipment assignment |
| Email liên hệ hiện tại | Account/profile workflow phù hợp | Email từng dùng trong một đơn cũ | Verification state, effective time |
| Preference dùng dữ liệu tùy chọn | Luồng lựa chọn/điều kiện xử lý được quản trị | `true` do database default | State `UNSET/OPTED_IN/OPTED_OUT`, evidence |
| Mã số thống kê | Aggregator theo định nghĩa metric | Bản raw ở client với cùng tên cột | Metric definition, version và phạm vi |

Ma trận chỉ là **ví dụ học tập**. Không được suy rằng mọi giá trị từ Carrier luôn ưu tiên hoặc mọi yêu cầu người dùng luôn phải ghi đè bản ghi có nghĩa vụ giữ lịch sử. Quyền, mục đích, điều kiện xử lý và workflow cần do tổ chức xác định.

### 6.1. Authority là quan hệ có điều kiện

Có thể hình dung:

```text
authority(
  field,
  business_object,
  purpose,
  effective_period,
  source_role,
  verified_workflow
) -> permitted_claims_and_resolution_rules
```

Mã này chỉ mô tả ý tưởng. Một policy có thể kết luận “không nguồn nào tự đủ thẩm quyền, cần đối chiếu/human review” đối với hành động có tác động lớn.

### 6.2. Không “chọn nguồn thắng” khi đang nói về hai sự thật khác nhau

Ví dụ hóa đơn cần **địa chỉ tại thời điểm phát hành**, còn đơn mới cần **địa chỉ hiện tại**. Cố ép cả hai vào một field `address_current` có thể làm mất lịch sử cần thiết hoặc tạo lỗi khi phát hành lại.

Giải pháp thường là **tách field/record/scope** thành những khái niệm chính xác hơn, không phải ép đồng bộ bằng cách ghi đè lẫn nhau.

### 6.3. Quyền ghi và quyền xác nhận khác nhau

Một API đối tác được phép gửi thông báo tình trạng giao hàng không tự được phép **thay đổi địa chỉ nguồn** hoặc cờ sử dụng dữ liệu tùy chọn. Cần tách:

- `submit_observation`;
- `propose_correction`;
- `verify_correction`;
- `approve_effective_value`;
- `publish_reconciled_state`.

Đối với thay đổi có tác động lớn, có thể cần phê duyệt hoặc kiểm tra bổ sung; không bắt mọi trường nhỏ phải qua cùng quy trình nặng nề.

## 7. Nhận diện mâu thuẫn trước khi quyết định sửa

### 7.1. Xác định đúng khóa đối tượng

Đối chiếu `shipment_ref` chỉ khi bảo đảm đó là cùng vận đơn và cùng tenant/đối tác; không lấy tên, điện thoại hoặc email trùng để mặc định là cùng người.

Một sai lệch identity có thể khiến sửa thông tin của **người khác**, vi phạm privacy và integrity.

### 7.2. Xác định cùng field có cùng ngữ nghĩa không

Trước khi so sánh `address`, xem data dictionary:

- Địa chỉ giao, địa chỉ hồ sơ hay địa chỉ hóa đơn?
- Ở thời điểm nào và trạng thái nào?
- Dữ liệu đã được người dùng xác nhận, nhân viên đề xuất hay máy suy ra?
- Field nào chứa mã vùng, field nào chứa địa chỉ đầy đủ?
- Đơn vị và chuẩn version nào đang áp dụng?

### 7.3. Chuẩn hóa theo rule có version

Ví dụ các bước có thể gồm:

- Chuẩn hóa định dạng số điện thoại theo quốc gia/ngữ cảnh.
- Chuẩn hóa mã currency/unit và timezone.
- Loại whitespace kỹ thuật không có ý nghĩa theo field.
- Kiểm tra alias mã trạng thái trong schema mới/cũ.
- Chuẩn hóa địa chỉ **chỉ ở những phần đã được xác minh** và không tự thay nội dung người nhận.

Không xóa dấu, gộp từ gần giống hoặc biến đổi số giấy tờ bằng thuật toán tùy ý. **Normalize không được tự biến thông tin thiếu hoặc không chắc chắn thành dữ liệu đã xác nhận**.

### 7.4. Phân biệt loại đối chiếu

| Phép so | Khi phù hợp | Hạn chế |
|---|---|---|
| **Exact match** | Enum, mã trạng thái, ID đã chuẩn hóa | Dữ liệu biểu diễn khác nhưng cùng nghĩa có thể bị coi khác |
| **Canonical match** | Đơn vị, timezone, format được contract định nghĩa | Phải kiểm soát normalization version |
| **Semantic comparison** | Văn bản hoặc địa chỉ nhiều thành phần | Có thể nhầm dữ liệu của người khác; cần review |
| **Temporal comparison** | Trạng thái theo thời điểm | Cần event/effective time đáng tin |
| **Rule-based state check** | Trạng thái vận đơn hoặc giao dịch | Phải có state machine nghiệp vụ |
| **Human verification** | Claim tác động cao, chứng cứ mâu thuẫn | Chi phí/thời gian; cần kiểm soát quyền tiếp xúc |

Một mô hình ML hoặc heuristic có thể **đề xuất** khả năng tương đương, nhưng không nên tự quyết định hợp nhất danh tính hoặc thay đổi dữ liệu nhạy cảm nếu không có chính sách và kiểm chứng thích hợp.

## 8. Kiến trúc phát hiện và hòa giải nguồn mâu thuẫn

Một luồng minh họa có thể gồm:

```mermaid
flowchart LR
    A[Customer / Order Source] --> I[Ingest contract + identity validation]
    B[Carrier / Partner Source] --> I
    C[Support verified update] --> I
    I --> N[Normalize có version]
    N --> D[Compare theo field, purpose, effective time]
    P[(Authority / Purpose Registry)] --> D
    D --> Q{Conflict hoặc uncertainty?}
    Q -->|Không| S[Publish state phù hợp]
    Q -->|Có| R[Case + restricted review]
    R -->|Đã đủ chứng cứ| S
    R -->|Chưa đủ chứng cứ| H[Giữ nguyên/trì hoãn hành động rủi ro]
    S --> X[Purpose-bound API / Event]
    S --> L[(Audit metadata tối thiểu)]
    R --> L
```

Đường đi thực tế còn có queue, retry, DLQ, cache, index, backup, export và vendor. Mỗi hop phải được kiểm kê vì một bản dữ liệu **chưa xác minh** có thể bị chép sang nhiều consumer nếu publish sớm.

### 8.1. Không đưa raw bản ghi của mọi nguồn vào “conflict hub”

Một cách làm dễ gây hại là tạo kho trung tâm nhận **toàn bộ hồ sơ khách, địa chỉ, giao dịch, ghi chú hỗ trợ và lịch sử hành vi** chỉ để phát hiện sai khác ở một field.

Phương án giảm dữ liệu:

1. Chọn đúng **business object và field** theo mục đích đối chiếu.
2. Lọc **row scope** trước khi đưa vào pipeline.
3. So sánh tại vùng tin cậy phù hợp; chỉ gửi **result/status + reference** xuống nơi không cần bản rõ.
4. Không log raw values của các nguồn.
5. Giữ provenance metadata tối thiểu với vòng đời rõ.
6. Xóa dữ liệu tạm và không giữ snapshot đối chiếu vô hạn.

### 8.2. Các trust boundary cần xét

| Boundary | Nguy cơ | Kiểm soát |
|---|---|---|
| Client → API | Khai sai nguồn, purpose hoặc thời điểm | Identity/server validation, không tin client metadata |
| Partner → Adapter | Gửi claim giả, sai tenant hoặc replay | AuthN/AuthZ, assignment, event/version validation |
| Ingest → Reconciliation | Merge nhầm subject, field hoặc semantic | ID scope, contract và data dictionary |
| Reconciliation → Source | Ghi đè không có quyền | Authority matrix, optimistic locking, review |
| Source → Analytics | Phát dữ liệu chưa xác minh thành sự thật | Quality state, projection và consumer contract |
| Service → Logs/APM | Lộ raw địa chỉ, token, exception | Structured logging, field allowlist, kiểm thử error path |
| Production → Test | Bản copy chứa dữ liệu thật | Synthetic fixtures, tách khóa/quyền |
| Backup → Restore | Khôi phục bản sai hoặc đã hết hạn | Version/reconciliation và lifecycle workflow |

## 9. Trạng thái conflict và quyết định giải quyết

### 9.1. Không gộp tất cả vào true/false

Một workflow hữu ích có thể có:

- `UNASSESSED`: chưa đối chiếu.
- `CONSISTENT`: phù hợp theo policy ở scope đang xét.
- `APPARENT_CONFLICT`: có sai khác thô, cần normalize và xét ngữ nghĩa.
- `CONFLICT_CONFIRMED`: đã xác nhận mâu thuẫn cùng scope.
- `PENDING_VERIFICATION`: cần nguồn hoặc người có thẩm quyền xác minh.
- `RESOLVED`: có quyết định được ghi nhận theo policy.
- `DISPUTED`: có bằng chứng khiếu nại/chưa thống nhất; không xem resolved là tuyệt đối.
- `SUPERSEDED`: claim cũ đã hết hiệu lực nhưng có thể vẫn cần giữ theo mục đích/lịch sử.
- `REOPENED`: bằng chứng mới hoặc kết quả downstream khiến phải review lại.

Một `RESOLVED` ở release/version trước có thể trở thành `STALE` nếu schema/authority policy đổi. Không dùng một boolean `verified=true` cho mọi loại xác minh.

### 9.2. Những hành động giải quyết khác nhau

| Hành động | Khi phù hợp | Điều cần chú ý |
|---|---|---|
| **Tách ngữ nghĩa** | Hai giá trị đúng cho các purpose khác nhau | Không ghi đè một snapshot lịch sử |
| **Chọn claim có thẩm quyền** | Chính sách đủ rõ, nguồn/actor/version hợp lệ | Ghi policy version và evidence |
| **Chờ xác minh** | Mâu thuẫn tác động lớn, chưa đủ thông tin | Hạn chế quyết định rủi ro; tránh chặn toàn hệ thống |
| **Yêu cầu bổ sung từ chủ thể/owner** | Chỉ người có quyền hoặc chủ thể mới xác nhận được | Không chuyển nhiều dữ liệu hơn cần |
| **Sửa có version** | Một giá trị thực sự sai theo quy trình | CAS/optimistic lock, audit, downstream correction |
| **Loại/không dùng field** | Mục đích không thật sự cần field | Ưu tiên minimization, không cần tìm “golden value” |
| **Giảm độ chính xác** | Nhu cầu chỉ cần mã vùng/aggregate | Không tự tổng quát hóa nếu làm sai nghiệp vụ |
| **Giữ cả claim có provenance** | Cần điều tra/quyết định theo thời điểm | Quyền/retention riêng, không tạo kho raw vô hạn |
| **Escalate security incident** | Có dấu hiệu sửa trái phép/tampering | Bảo toàn bằng chứng có kiểm soát, không xóa sạch dấu vết |

### 9.3. Trạng thái không chắc chắn phải được giữ đúng nghĩa

Nếu hai nguồn cung cấp ngày sinh khác nhau, không nên tạo giá trị trung bình. Nếu hai địa chỉ giao khác nhau mà chưa được xác minh, không nên lấy một địa chỉ theo `MAX(updated_at)` để xuất sang carrier.

Với một số báo cáo thống kê, có thể **loại bản ghi chưa xác minh khỏi phép tính**, hoặc hiển thị tỷ lệ `unknown` theo policy; nhưng phải đánh giá sai lệch phân tích do bỏ dữ liệu và truyền đạt tính không chắc chắn phù hợp.

## 10. Các quy tắc precedence: khi nào dùng và không dùng

### 10.1. “Latest write wins” (LWW)

LWW có thể phù hợp với một số trường ít rủi ro, nguồn đồng nhất và quy tắc cập nhật rõ. Nhưng với địa chỉ giao, trạng thái thanh toán, preference hoặc xóa dữ liệu, nó có thể làm **dữ liệu cũ ghi đè dữ liệu đã được xác minh**.

Ví dụ event `DELIVERED` phát ra trước nhưng đến sau không được xem là sai chỉ vì `received_at`; cần dựa vào **source sequence và state transition**.

### 10.2. “Highest-ranked source wins”

Một ranking cố định như `CRM > Order > Carrier` có thể hợp với một field và sai với field khác. Một nguồn được coi là tin cậy về **trạng thái giao hàng** không tự có quyền xác nhận **preference tiếp thị của người dùng**.

### 10.3. “Majority vote”

Ba nguồn cùng trả địa chỉ A, một nguồn trả B không chứng minh A đúng: ba nguồn có thể đều **sao chép từ một bản gốc sai**. Đếm số nguồn mà không xét **quan hệ nguồn gốc/lineage** tạo độ tin cậy giả.

### 10.4. “Merge all”

Gộp mọi bản ghi thành hồ sơ “đủ nhất” có thể kết hợp thông tin từ **hai người khác nhau** hoặc gom dữ liệu ngoài purpose, làm tăng rủi ro riêng tư. Không tự động điền field thiếu từ nguồn khác khi chưa xác minh identity, quyền và nhu cầu.

### 10.5. “Never overwrite”

Giữ vĩnh viễn tất cả claim để tránh mất bằng chứng cũng có nhược điểm: tạo bản sao nhạy cảm, tăng truy cập và không thực hiện vòng đời dữ liệu. Cần phân biệt **lịch sử tối thiểu có cơ sở lưu** với raw payload thừa.

### 10.6. Rule precedence có thể dùng được

Một rule đáng tin nên ghi:

```text
Chỉ có thể chọn claim C khi:
- business object + tenant đúng;
- field semantics và purpose khớp;
- nguồn/caller được ủy quyền cập nhật trong workflow;
- effective time và source version hợp lệ;
- state transition hợp lệ;
- claim chưa bị thu hồi/hết hiệu lực;
- không có tín hiệu xung đột cần human review;
- bản ghi được cập nhật atomic/version-safe.
```

Đây là nguyên tắc, không phải logic có sẵn từ framework. Kết quả có thể là **không chọn claim nào** cho tới khi xác minh.

## 11. Các trường liên quan quyền riêng tư cần chú ý đặc biệt

### 11.1. Marketing preference và lựa chọn của người dùng

Giả sử:

- UI không hiển thị lựa chọn nhận tin.
- Backend đặt mặc định `marketing_opt_in=true`.
- Preference Service có trạng thái `UNSET`.
- CRM có `true` sau batch migration.

Không thể lấy “giá trị xuất hiện nhiều nhất” để kết luận người dùng **đã chủ động đồng ý**. Phải phân biệt **dữ liệu do người dùng xác nhận, giá trị hệ thống suy ra, trạng thái chưa chọn và điều kiện xử lý thực tế**.

Nếu nghiệp vụ/điều kiện pháp lý yêu cầu một hành động rõ, metadata phải phản ánh đúng hành động đó. Đồng thời, không kết luận rằng **mọi hoạt động xử lý** luôn cần consent: căn cứ và nghĩa vụ cụ thể phải được thẩm định theo bối cảnh.

### 11.2. Dữ liệu cá nhân được chủ thể yêu cầu sửa

Một nguồn lịch sử có thể vẫn cần lưu theo nghĩa vụ xác định, trong khi hệ thống vận hành phải dùng giá trị đã được sửa. Nên tách **current operational view**, **historical record** và **correction/rectification state**.

Không dùng lý do “hệ thống cũ chưa đồng bộ” để mặc định tiếp tục chia sẻ một trường đã có xác minh sai, nếu rủi ro và nghĩa vụ yêu cầu xử lý. Cần workflow thông báo/đồng bộ downstream theo phạm vi.

### 11.3. Pseudonym và identity mapping

Hai pseudonym giống nhau ở **hai scope** khác nhau không tự chứng minh là cùng người. Một global hashed email có thể vô tình nối dữ liệu nhiều purpose; một phone number chung gia đình không phải định danh người duy nhất.

Một conflict ở identity resolution cần review đặc biệt vì có thể dẫn tới **trộn quyền truy cập, lịch sử hành vi hoặc yêu cầu xóa/sửa của hai chủ thể**.

### 11.4. Dữ liệu nhạy cảm trong văn bản tự do

Ghi chú giao hàng, ticket hỗ trợ hoặc mô tả sự cố có thể chứa dữ liệu cá nhân mà schema không thể dự đoán. Không gửi raw notes sang hệ reconciliation hoặc log để “so sánh semantic” nếu mục đích có thể hoàn thành bằng trạng thái/flag an toàn hơn.

## 12. Privacy by design khi đối chiếu và sửa dữ liệu

Giải quyết conflicting source có thể **làm tăng thu thập** nếu team quyết định sao chép mọi data store vào một “golden record hub”. Phải áp tối thiểu hóa **ngay trong reconciliation**.

### 12.1. Phương pháp ưu tiên

1. **Xác định đúng quyết định cần đưa ra:** giao vận đơn nào? báo cáo metric nào? sửa preference nào?
2. **Chọn đúng field/subject/time** cần đối chiếu, không lấy hồ sơ đầy đủ.
3. **So sánh tại nguồn hoặc vùng xử lý hạn quyền** khi có thể; trả trạng thái/conflict code cho nơi không cần bản rõ.
4. **Chỉ giữ provenance metadata cần thiết** để giải trình; không lưu raw bản sao mãi.
5. **Tách quyền** đọc claim, chọn claim, sửa record, tra danh tính, xuất dữ liệu và đóng case.
6. **Giới hạn retention** của case evidence, raw samples, cache, retry và bản xuất; đánh giá ngoại lệ.
7. **Tái áp dụng dữ liệu đúng** ở downstream theo purpose, không fan-out toàn bộ lịch sử nếu chỉ cần cập nhật một field.

### 12.2. Mã hóa không thay giải quyết chất lượng

Mã hóa địa chỉ sai vẫn tạo địa chỉ sai. Một service có quyền giải mã có thể gửi **bản sai** cho đối tác. Cần validation, authority rules, correction workflow và provenance cùng với IAM/mã hóa.

### 12.3. Masking và pseudonymization có giới hạn

Masking ở dashboard giúp người vận hành chỉ nhìn vài ký tự, nhưng bản nguồn vẫn cần kiểm tra tính chính xác. Pseudonymization làm giảm tiếp xúc định danh trong phân tích, nhưng một pseudonym gắn với người sai sẽ làm join nhầm và có thể gây hậu quả lớn.

Không dùng hash không khóa của email/điện thoại làm “đối chiếu vô danh” mặc định; rủi ro dictionary attack và liên kết vẫn tồn tại.

### 12.4. Nguồn sai có thể gây tác hại không đo bằng số dòng

Sai địa chỉ của một người có thể gây lộ nơi ở hoặc giao nhầm hàng; sai preference của một nhóm có thể dẫn tới tiếp thị ngoài kỳ vọng; sai identity mapping có thể lộ lịch sử của người này cho người khác. Đừng dùng **mức khớp phần trăm cao** để bỏ qua các trường hợp cá nhân có tác động nghiêm trọng.

## 13. Workflow xử lý xung đột có owner

### Bước 1 — Phát hiện có kiểm chứng

Nhận cảnh báo từ contract test, comparison job, event consumer, đối tác, người dùng hoặc bộ phận hỗ trợ. Ghi `conflict_ref` và loại sai khác, không đính kèm toàn bộ raw payload.

### Bước 2 — Khoanh phạm vi

Xác minh subject/tenant, field, purpose, time và source lineage; loại bỏ sai khác do format/đơn vị/thời gian. Không để một người có quyền ở tenant A xem claim của tenant B chỉ vì cùng conflict queue.

### Bước 3 — Xác định tác động

Có quyết định nghiệp vụ đang dựa trên trường này không? Có dữ liệu bị chia sẻ cho bên ngoài, đưa vào log, tạo báo cáo hoặc dùng để xác minh danh tính không? Có rủi ro sửa trái phép cần escalation an ninh không?

### Bước 4 — Áp trạng thái bảo vệ tạm

Đối với hành động rủi ro cao, có thể **giữ lại xuất dữ liệu hoặc yêu cầu xác minh**; đối với tính năng không cần field xung đột, có thể tiếp tục xử lý bằng projection đã giảm dữ liệu. Không áp `fail open` hoặc `fail closed` máy móc cho toàn hệ thống; thiết kế theo mức tác động và nhu cầu thiết yếu.

### Bước 5 — Chọn người/nguồn có thẩm quyền

Dựa trên authority matrix được phê duyệt, xác minh actor, workflow và chứng cứ. Những trường hợp không đủ căn cứ phải để `PENDING_VERIFICATION` thay vì đoán.

### Bước 6 — Quyết định có version

Ghi lựa chọn và lý do: tách bối cảnh, chấp nhận claim, yêu cầu sửa, giữ lịch sử, loại field không cần hoặc escalation. Thực thi concurrency control để tránh một update mới làm mất kết quả đã xác minh.

### Bước 7 — Phát sự kiện correction tối thiểu

Đối với downstream thực sự dùng field này, phát event/command có scope rõ và quyền thích hợp. Không tự gửi toàn bộ hồ sơ cho mọi consumer chỉ để “đồng bộ cho chắc”.

### Bước 8 — Kiểm tra bản sao và tác động trước đó

Xác định analytics, cache, search index, export, log, vendor, backup và bản test nào đã nhận dữ liệu sai. Không kết luận đã sửa chỉ vì primary DB đổi giá trị.

### Bước 9 — Theo dõi và đóng case

Ghi trạng thái thực hiện, kết quả xác minh, exception, owner, thời điểm review và residual risk. Nếu nguồn có quyền cung cấp chứng cứ mới, workflow cho phép reopen.

```mermaid
flowchart TD
    A[Detect conflicting claim] --> B[Kiểm tra cùng identity/field/purpose/time?]
    B -->|Không| C[Tách ngữ nghĩa hoặc scope, không ghi đè]
    B -->|Có| D[Normalize/version/provenance]
    D --> E{Quy tắc authority đủ kết luận?}
    E -->|Có| F[Chọn state theo policy và version]
    E -->|Chưa| G[Pending verification + giảm hành động rủi ro]
    G --> H[Owner/reviewer đánh giá evidence]
    H --> F
    F --> I[Publish correction đúng consumer]
    I --> J[Kiểm tra cache/export/log/vendor/retention]
    J --> K[Audit metadata + verification]
    K --> L{Có chứng cứ hoặc drift mới?}
    L -->|Có| B
    L -->|Không| M[Close case có residual risk]
```

## 14. Thiết kế API và service trong Java/Spring Boot

Mục tiêu ví dụ là **các quyết định có thể kiểm chứng**, không xây một bộ hòa giải tự động thay thế mọi logic nghiệp vụ.

### 14.1. Mô hình claim tối thiểu

```java
// Minh họa Java: chưa bao gồm validation, storage, auth hoặc crypto.
public record FieldClaim(
    String businessObjectRef,
    String fieldId,
    String purposeId,
    String sourceId,
    long sourceVersion,
    java.time.Instant effectiveFrom,
    java.time.Instant recordedAt,
    String protectedValueRef,
    VerificationState verificationState
) {}

public enum VerificationState {
    UNASSESSED,
    VERIFIED,
    REJECTED,
    DISPUTED
}

public enum ResolutionDecision {
    SAME_SEMANTIC_VALUE,
    DIFFERENT_CONTEXT,
    APPLY_AUTHORIZED_CLAIM,
    PENDING_VERIFICATION,
    REJECT_UNAUTHORIZED_SOURCE
}
```

`protectedValueRef` là tham chiếu minh họa tới giá trị được bảo vệ. Không đặt raw địa chỉ, email hoặc token trong một object dùng làm log/metric. Giá trị cần so sánh phải được đọc **ở môi trường/luồng có quyền**, đúng scope.

### 14.2. Quy tắc giải quyết theo policy

```java
public ResolutionDecision evaluate(
        AuthenticatedWorkload caller,
        FieldClaim oldClaim,
        FieldClaim newClaim,
        ResolutionPolicy policy) {

    authorization.requireCanSubmitClaim(caller, newClaim);

    if (!sameTenantAndObject(oldClaim, newClaim)) {
        return ResolutionDecision.REJECT_UNAUTHORIZED_SOURCE;
    }
    if (!samePurposeAndFieldSemantics(oldClaim, newClaim)) {
        return ResolutionDecision.DIFFERENT_CONTEXT;
    }
    if (!policy.canSourceUpdate(
            newClaim.sourceId(),
            newClaim.fieldId(),
            newClaim.purposeId())) {
        return ResolutionDecision.REJECT_UNAUTHORIZED_SOURCE;
    }
    if (!hasValidSourceVersionAndTime(oldClaim, newClaim)) {
        return ResolutionDecision.PENDING_VERIFICATION;
    }
    if (!isApprovedTransition(oldClaim, newClaim, policy)) {
        return ResolutionDecision.PENDING_VERIFICATION;
    }
    return policy.requiresHumanVerification(newClaim)
        ? ResolutionDecision.PENDING_VERIFICATION
        : ResolutionDecision.APPLY_AUTHORIZED_CLAIM;
}
```

Đây là **pseudocode Java**: `AuthenticatedWorkload`, `ResolutionPolicy`, `authorization` và helper functions không phải API mặc định của Spring. Một implementation thực tế còn cần xác thực actor, tenant, input contract, dữ liệu so sánh, transaction, lỗi, idempotency, concurrency và audit.

**Không để policy được chọn chỉ vì client gửi `sourceId=trusted` hoặc `verified=true`.** Nguồn/actor/version phải được xác thực qua hạ tầng và workflow đáng tin.

### 14.3. Kiểm soát optimistic concurrency

Nếu reviewer xác nhận trạng thái ở version 8, nhưng trong lúc xử lý một event hợp lệ đã đưa sang version 9, thao tác `UPDATE` dựa trên dữ liệu cũ phải bị phát hiện:

```sql
-- SQL minh họa; truyền tham số đúng kiểu và kiểm tra affected rows.
UPDATE shipment_current_state
SET status_code = :new_status,
    state_version = state_version + 1
WHERE shipment_ref = :shipment_ref
  AND tenant_ref = :authorized_tenant
  AND state_version = :expected_version;
```

Nếu số dòng cập nhật bằng **0**, hệ thống không nên coi update thành công. Có thể cần đọc lại trạng thái đã được phân quyền và đánh giá conflict mới. Đối với các nghiệp vụ phức tạp, transaction, uniqueness và isolation phải được thiết kế theo database và workflow thực tế.

### 14.4. Không trả raw claims cho mọi người dùng

API dashboard vận hành có thể chỉ cần:

```json
{
  "conflict_ref": "CONFLICT-TEST-032",
  "asset_ref": "shipping.shipment_address",
  "field_id": "delivery_address",
  "reason_code": "DIFFERENT_ACTIVE_DELIVERY_ADDRESS",
  "verification_state": "PENDING_VERIFICATION",
  "owner_role": "logistics-reviewer"
}
```

Đây là fixture giả lập. Không có địa chỉ thật hoặc hai bản raw trong response. Người có thẩm quyền xác minh có thể được cấp **luồng riêng với trường đủ cần**, hạn quyền và audit.

### 14.5. Xử lý thiếu nguồn và lỗi registry

Nếu authority registry hoặc upstream service không sẵn sàng, không tự chọn giá trị mới nhất để ghi đè hoặc coi dữ liệu chưa xác minh là chính thức. Có thể:

- Giữ state hiện hành nếu vẫn phù hợp và **không hành động rủi ro**.
- Đưa request vào queue hạn chế có TTL, retry và idempotency.
- Chuyển case `PENDING_VERIFICATION`.
- Từ chối export hoặc thay đổi nhạy cảm cho tới khi xác minh.
- Tiếp tục những tác vụ không cần field đang xung đột.

Chọn fallback phải dựa vào mục đích, an toàn của người sử dụng và khả năng vận hành, không mặc định khóa toàn bộ dịch vụ.

## 15. SQL và dữ liệu dẫn xuất: tìm sai khác có kiểm soát

### 15.1. So sánh những trường có cùng ý nghĩa

Một truy vấn đối chiếu cần **join trên khóa đã xác minh**, scope theo tenant và purpose, tránh `SELECT *`:

```sql
-- Ví dụ sơ đồ giả định trong vùng reconciliation hạn quyền.
SELECT
    o.shipment_ref,
    o.state_version AS order_version,
    c.source_version AS carrier_version
FROM order_shipping_state o
JOIN carrier_shipping_state c
  ON c.shipment_ref = o.shipment_ref
 AND c.tenant_ref = o.tenant_ref
WHERE o.tenant_ref = :authorized_tenant
  AND o.purpose_code = 'P-DELIVERY'
  AND c.purpose_code = 'P-DELIVERY'
  AND o.status_code <> c.status_code;
```

Kết quả này chỉ nêu **bất đồng trạng thái thô**, không chứng minh giá trị nào đúng. Phải kiểm tra effective time, phiên bản sự kiện và state transition; dữ liệu thay đổi hoặc `NULL` có thể cần logic so sánh riêng. Không nên đưa raw địa chỉ hoặc thông tin cá nhân vào kết quả báo cáo rộng quyền.

### 15.2. Không biến `NULL` thành “không xung đột”

Trong SQL, `A <> B` thường trả về UNKNOWN khi có `NULL` và có thể không hiện trong `WHERE`. Nếu mục tiêu là kiểm tra trường chưa biết, cần quy định rõ:

- Hai giá trị `NULL` có cùng nghĩa “không có thông tin” trong workflow không?
- Một `NULL` có nghĩa “chưa được nhập” hay “đã yêu cầu xóa”?
- Có sự kiện correction hoặc deletion cần xử lý riêng không?

Một số DB có toán tử so sánh null-safe như `IS DISTINCT FROM`; không tự dùng tùy tiện nếu contract ngữ nghĩa khác hoặc database không hỗ trợ. **So sánh dữ liệu là quyết định nghiệp vụ, không chỉ là toán tử SQL.**

### 15.3. Normalization và log đối chiếu

Chạy batch normalize trên trường cá nhân có thể tạo bảng tạm chứa raw địa chỉ/điện thoại. Nên giới hạn thời gian, quyền, loại trường, lưu tạm và logging; chỉ giữ những bản raw cần cho xử lý có cơ sở. **Hash không khóa** của email/phone không mặc nhiên biến bảng đối chiếu thành anonymous.

### 15.4. Change Data Capture (CDC)

Một hệ thống CDC truyền thay đổi từ nguồn sang warehouse, nhưng:

- Dữ liệu dẫn xuất có thể chậm hơn nguồn.
- Event retry có thể đến lại nhiều lần.
- Schema mới có thể thêm trường nhạy cảm vào stream.
- Snapshot ban đầu và incremental event có thể đè lên nhau.
- Đồng hồ producer và consumer có thể không đồng bộ.

Cần phân biệt **replication lag** với **source conflict**. Consumer nên dùng source version/ordering trong scope và duy trì phép biến đổi đúng version, không xem `ingested_at` là thời điểm sự thật có hiệu lực.

## 16. Distributed systems: eventual consistency và out-of-order event

### 16.1. Ví dụ trạng thái vận đơn

Một carrier phát:

```text
event #101: PICKED_UP at 09:00
event #102: IN_TRANSIT at 09:20
event #103: DELIVERED at 10:15
```

Do retry, consumer có thể nhận `#103` rồi mới `#102`. Nếu consumer cập nhật state theo thời điểm nhận, trạng thái có thể quay từ `DELIVERED` về `IN_TRANSIT`.

**Control:** kiểm tra event identity, source/tenant/shipment, sequence, state transition và idempotency. Nếu event chưa rõ ordering, giữ `PENDING_VERIFICATION` hoặc tái đồng bộ theo API đã được duyệt thay vì đoán.

### 16.2. Duplicates khác conflicts

Hai event **cùng event ID và nội dung** đến hai lần có thể là retry/idempotent duplicate, không phải hai claim xung đột. Hai event khác nhau nhưng cùng source version và payload khác nhau có thể là tình huống nghiêm trọng cần điều tra tính toàn vẹn.

Không hợp nhất bằng cách chỉ bỏ những bản có cùng `shipment_ref`, vì một vận đơn có nhiều sự kiện hợp lệ.

### 16.3. Idempotency không thay authorization

Một event có ID duy nhất nhưng phát từ **nguồn không có quyền** vẫn không được phép cập nhật. Cần xác thực producer, quyền và scope **trước** hoặc trong quá trình ghi trạng thái.

### 16.4. Hòa giải sau outage

Khi consumer bị gián đoạn, backlog có thể gồm sự kiện cũ và mới. Thay vì phát lại tất cả raw customer data tới mọi hệ, có thể đồng bộ **những state/field cần thiết** theo source version và purpose đã được kiểm chứng.

Đồng bộ lại phải kiểm tra yêu cầu xóa/hạn chế đã phát sinh trong lúc outage để tránh hồi sinh dữ liệu không còn được phép dùng.

## 17. Bên nhận, export và sửa sai downstream

Một record đã được chia sẻ có thể còn tồn tại **ngoài khả năng ghi đè trực tiếp của hệ thống nguồn**.

### 17.1. Correction event có phạm vi

Nếu một địa chỉ giao của **một vận đơn đang thực hiện** được sửa hợp lệ, sự kiện correction có thể chỉ cần:

```json
{
  "event_name": "shipment_delivery_details_corrected",
  "schema_version": 2,
  "shipment_ref": "SHIP-TEST-007",
  "purpose_ref": "P-DELIVERY",
  "correction_ref": "CORR-TEST-011",
  "source_version": 14,
  "recipient_scope": "assigned_carrier_only"
}
```

Ví dụ này **không chứa raw địa chỉ**. Carrier được xác thực có thể truy xuất phần dữ liệu cần trong workflow được phép. Một hệ thống khác có thể cần payload được bảo vệ gửi trực tiếp; thiết kế phụ thuộc tích hợp và khả năng vận hành, nhưng **không mặc định broadcast toàn bộ hồ sơ khách**.

### 17.2. Onward sharing và sử dụng sai mục đích

Nếu đối tác vận chuyển đã chia sẻ dữ liệu cho đơn vị chặng cuối, việc sửa đúng ở hệ thống nguồn chưa chắc lan tới bên nhận tiếp theo. Cần biết:

- Recipient chính và những onward recipients được phép.
- Contract và phương thức correction/revocation.
- Tập trường nhận, row scope và thời điểm sử dụng.
- Retention, cache, export, backup và quyền còn hiệu lực.
- Bằng chứng xác nhận bản cần sửa đã được xử lý theo thỏa thuận và nghĩa vụ áp dụng.

### 17.3. BI và báo cáo lịch sử

Một chỉ số trong báo cáo tuần trước có thể khác sau khi một giao dịch được sửa hồi tố. Cần quyết định **report-as-known-at-time** so với **report-restated-with-corrections** theo định nghĩa metric và nhu cầu giải trình.

Không âm thầm ghi đè lịch sử báo cáo nếu điều đó làm mất khả năng giải thích số liệu; cũng không nhất thiết giữ vĩnh viễn raw dữ liệu cá nhân chỉ để phục vụ đối soát.

### 17.4. Dừng chia sẻ khi trạng thái không chắc chắn

Nếu mâu thuẫn có thể dẫn tới gửi địa chỉ của **người không liên quan** cho carrier hoặc gửi preference sai cho marketing vendor, nên cân nhắc **chặn chính hành động chia sẻ rủi ro** cho tới khi xác minh, thay vì phát giá trị được chọn bằng một heuristic không có cơ sở.

## 18. Log, audit và bằng chứng: không nhân bản conflict thành dữ liệu thừa

### 18.1. Dòng log tốt hơn

Tránh:

```text
ERROR Conflict found:
sourceA={"email":"...", "address":"...", "phone":"..."}
sourceB={"email":"...", "address":"...", "phone":"..."}
```

Ưu tiên:

```text
WARN event=data_conflict_detected
     conflict_ref=CONFLICT-TEST-032
     asset_ref=shipping.shipment_address
     field_id=delivery_address
     reason_code=DIFFERENT_ACTIVE_DELIVERY_ADDRESS
     decision=PENDING_VERIFICATION
     source_count=2
     schema_version=3
```

Nếu `conflict_ref` nối được với người thật, log vẫn là metadata cần hạn quyền, phân loại và retention. Không sử dụng log như kho lưu **hai bản raw** để thuận tiện debug.

### 18.2. Audit sự kiện sửa cần gì?

- Actor/service được xác thực và role hợp lệ.
- Business object/field và purpose.
- Conflict/review reference, source version và policy version.
- Quyết định, trạng thái, thời điểm, kết quả và downstream correction reference.
- Bằng chứng kiểm tra quyền và cách khôi phục theo quy định.
- Lý do thay đổi **dưới dạng mã hoặc metadata được kiểm soát**, không chứa ghi chú riêng tư ngoài nhu cầu.

Với một số tình huống điều tra, có thể cần bảo tồn bằng chứng chi tiết hơn trong kho hạn quyền có thời hạn và quy trình riêng. Nhưng **không mặc định giữ raw mọi claim vĩnh viễn** trong log ứng dụng.

### 18.3. Không bỏ qua log của framework và SDK

Even when business service logs only metadata, HTTP middleware, gateway, ORM SQL parameters, tracing baggage, exception message, collector error logs và APM có thể ghi raw claim. Test cả **happy path, conflict path, timeout, retry, DLQ và exception**.

### 18.4. Báo cáo dữ liệu sai không nên chứa dữ liệu thật

Để chứng minh reconciliation engine phát hiện mâu thuẫn, dùng **synthetic fixture** và thống kê theo field/reason/version. Khi cần kiểm tra production, chỉ người có quyền trong workflow được phép xem giá trị thật; không dán ảnh raw hồ sơ vào ticket.

## 19. Retention, bản sao và xóa sau correction

### 19.1. “Chọn nguồn đúng” không tự xóa nguồn sai

Một cập nhật thành công ở Order DB có thể chưa thay:

- Cache của Shipping Service.
- Search index và data warehouse.
- Queue retry/DLQ chứa payload cũ.
- CSV export đã tải hoặc gửi đối tác.
- Error log, APM và archive.
- Backup, snapshot và bản restore.
- Production dump dùng trong test.
- Mapping hoặc hồ sơ pseudonym khác liên kết từ dữ liệu sai.

Cần data map và workflow correction riêng cho những nơi thực sự có bản sao.

### 19.2. Phân biệt dữ liệu lịch sử và dữ liệu thừa

Một bản địa chỉ tại thời điểm đặt đơn có thể cần giữ để giải thích quyết định nghiệp vụ theo mục đích/điều kiện được duyệt. Nhưng file tạm copy toàn bộ hồ sơ khách để debug xung đột có thể không cần giữ.

Không dùng khẩu hiệu “accuracy” để mặc định lưu mãi mọi phiên bản dữ liệu. Retention phải được đánh giá theo **mục đích, nghĩa vụ, quyền truy cập, tác động và khả năng xóa**.

### 19.3. Xử lý yêu cầu sửa/xóa hợp lệ

Một quy trình tham khảo:

1. Xác minh yêu cầu, chủ thể/phạm vi và những điều kiện/ngoại lệ áp dụng.
2. Tìm đúng asset, field và những claim có thể liên quan theo purpose/time.
3. Xác định current state, lịch sử cần thiết và các bản sao/recipient.
4. Thực hiện correction/deletion hoặc biện pháp phù hợp theo chính sách.
5. Ghi event tối thiểu, đồng bộ downstream và kiểm tra kết quả.
6. Xử lý failure/retry, theo dõi ngoại lệ và bằng chứng thực hiện.
7. Khi restore backup cũ, tái áp dụng trạng thái đã sửa/xóa/hết hạn trước khi phục vụ bình thường.

Không giả định mọi yêu cầu đều dẫn tới xóa ngay mọi nơi; một số nghĩa vụ lưu giữ, ngoại lệ hoặc giới hạn kỹ thuật có thể cần thẩm định. **Không tuyên bố hoàn tất khi chưa có bằng chứng ở những điểm lưu quan trọng.**

### 19.4. Khôi phục backup có thể tái tạo mâu thuẫn

Backup ngày trước có thể giữ claim cũ và authority policy version cũ. Sau restore:

- Không để snapshot cũ ghi đè state/correction hợp lệ của giai đoạn sau.
- Tái áp dụng event hoặc mapping correction cần thiết từ nguồn đáng tin.
- Kiểm tra vòng đời và những dữ liệu đã hết hạn/xóa hợp lệ.
- Kiểm tra key/version, quyền và consumer reprocessing.
- Có runbook và thử nghiệm restore bằng dữ liệu giả lập.

## 20. Quản lý nguồn mâu thuẫn trong analytics và dashboard

### 20.1. Đừng biến “golden record” thành hồ sơ cá nhân không giới hạn

Một pipeline analytics ghép CRM, shipping, payment và support để tạo hồ sơ “đầy đủ nhất” có thể vượt mục đích của báo cáo. Chọn **projection/aggregate theo câu hỏi phân tích**, không tạo bảng định danh hợp nhất chỉ vì có thể join.

### 20.2. Phân biệt thiếu dữ liệu, mâu thuẫn và không hợp lệ

Một bảng thống kê có thể hiển thị:

- `valid_records`;
- `missing_field_count`;
- `conflict_count`;
- `pending_verification_count`;
- `out_of_scope_count`.

Những đếm số này **không cần log danh sách tên/địa chỉ** cho mọi người xem. Cần cân nhắc nhóm nhỏ và khả năng suy ra cá nhân từ các tổ hợp filter.

### 20.3. Không tự xóa khỏi báo cáo mà không báo ảnh hưởng

Nếu 10% bản ghi bị loại do thiếu thông tin, tỷ lệ giao thành công tính trên phần còn lại có thể bị lệch. Một quality gate phải nêu **nguyên tắc xử lý missing/conflict**, phạm vi số liệu và mức không chắc chắn để người sử dụng không suy ra kết quả quá chắc chắn.

### 20.4. Metric definition là một nguồn ngữ nghĩa

Hai dashboard “tỷ lệ đơn giao thành công” khác nhau có thể dùng **mẫu số, thời điểm cắt hoặc trạng thái** khác nhau. Đây là xung đột định nghĩa metric, không nhất thiết dữ liệu nguồn sai.

Giải pháp: metric contract/version, lineage tới nguồn và phân biệt report-as-of time, không ép một metric thắng mà không đánh giá purpose.

## 21. Đánh giá rủi ro và ưu tiên xử lý

Không phải mọi conflict cần dừng dịch vụ hoặc escalate cùng mức. Đánh giá:

| Tiêu chí | Câu hỏi |
|---|---|
| **Data category** | Field có chứa dữ liệu cá nhân, nhạy cảm theo bối cảnh, secret hay dữ liệu kinh doanh quan trọng? |
| **Decision impact** | Giá trị có dẫn tới giao nhầm, mất quyền, chia sẻ nhầm, thanh toán sai, quyết định ảnh hưởng cá nhân? |
| **Propagation** | Đã đi tới bao nhiêu hệ thống/recipient/bản sao? |
| **Time sensitivity** | Quyết định cần ngay, hay có thể chờ xác minh? |
| **Confidence/evidence** | Nguồn/provenance có xác thực, version và thời điểm đáng tin không? |
| **Reversibility** | Sửa sai hoặc thu hồi có dễ không? |
| **Likelihood** | Đường lỗi có đang xảy ra thường xuyên hoặc exposed không? |
| **Privacy impact** | Có nguy cơ profiling, lộ địa chỉ, nhầm chủ thể, xử lý ngoài purpose không? |
| **Availability** | Chặn quyết định có ảnh hưởng dịch vụ thiết yếu không? |
| **Obligations** | Có điều kiện xử lý, yêu cầu sửa hoặc nghĩa vụ liên quan cần review không? |

### 21.1. Phân mức minh họa

- **Thấp:** khác biểu diễn không ảnh hưởng nghiệp vụ, có canonicalization được kiểm chứng.
- **Trung bình:** khác trạng thái dẫn xuất, có thể trì hoãn báo cáo hoặc tái đồng bộ.
- **Cao:** khác địa chỉ đang giao, thay đổi quyền, preference hoặc dữ liệu chia sẻ cho bên ngoài mà thiếu nguồn xác minh.
- **Nghiêm trọng theo bối cảnh:** có dấu hiệu trộn identity/tenant, lộ dữ liệu người khác hoặc thay đổi trái phép ở phạm vi lớn.

Đây là **rubric minh họa**, không phải bảng điểm pháp lý hoặc công thức bắt buộc. Một trường hợp tác động cá nhân lớn có thể ưu tiên xử lý cao dù chỉ một record.

### 21.2. Risk register nên tách inherent và residual risk

Ghi threat scenario, control được đề xuất, trạng thái đã triển khai, bằng chứng kiểm chứng và rủi ro còn lại. Không giảm mức rủi ro chỉ vì policy viết “ưu tiên nguồn CRM” trong khi chưa test nguồn có thẩm quyền theo field và purpose.

## 22. Test matrix cho conflicting source

| Kiểm tra | Tình huống | Kết quả mong đợi |
|---|---|---|
| **Same semantics, different format** | Số điện thoại hợp lệ có hai dạng biểu diễn | Không sinh conflict giả sau normalize theo version |
| **Different purpose** | Địa chỉ profile khác snapshot đơn | Tách context; không tự ghi đè snapshot |
| **Effective time** | Địa chỉ đổi sau khi chốt đơn | Dùng giá trị đúng cho từng giai đoạn |
| **Out-of-order events** | `DELIVERED` đến trước `IN_TRANSIT` | Không rollback trạng thái hợp lệ |
| **Duplicate event** | Cùng event ID gửi lại | Idempotent; không nhân bản correction |
| **Invalid actor** | Caller giả `verified=true` | Không nâng claim thành verified |
| **Wrong tenant/object** | Claim tenant A trỏ đơn tenant B | Bị từ chối, không rò dữ liệu B |
| **Missing/null/empty** | Field không có, `null` hoặc chuỗi rỗng | Xử lý theo contract, không đoán nghĩa |
| **Consent/default** | Backend default true nhưng preference UNSET | Không tạo bằng chứng khẳng định giả |
| **Simultaneous updates** | Hai bản update dựa trên version 8 | CAS/optimistic lock phát hiện conflict |
| **Source compromise** | Metadata/event đến từ nguồn không có quyền | Không chọn theo timestamp, ghi security finding khi phù hợp |
| **Identity collision** | Hai người dùng tên/điện thoại giống nhau | Không tự merge danh tính |
| **Schema evolution** | Thêm field nhạy cảm vào DTO | Không tự copy sang reconciliation/analytics |
| **Source outage** | Authority registry/partner không sẵn sàng | Fallback không fail-open hoặc ghi đè sai |
| **Audit/log** | Error có marker nhạy cảm giả | Không thấy raw payload ở app/gateway/collector |
| **Recipient correction** | Địa chỉ sửa đúng khi đã gửi Carrier A | Chỉ bên nhận hợp lệ được thông báo theo contract |
| **Warehouse lag** | CDC chậm 2 giờ | Phân biệt stale replica với conflict chính thức |
| **Export** | Download quality report | Không chứa nguyên PII khi chỉ cần counts/reasons |
| **Backup restore** | Restore snapshot trước correction | Tái áp dụng state correction và retention/deletion |
| **Staging/test** | Chạy case mâu thuẫn với fixture | Không dùng production dump hoặc khóa production |
| **Retention** | Case đã đóng và hết purpose | Dữ liệu tạm/copy được xử lý theo policy |
| **Reopen case** | Evidence mới đến sau khi resolved | Có workflow version để đánh giá lại không ghi đè mù |

### 22.1. Test phải xem cả output và bản sao

Một unit test cho hàm `resolve` không chứng minh event consumer, DLQ, log, vendor hoặc backup đã đúng. Cần integration/end-to-end test với **dữ liệu synthetic** và quyền ở từng boundary.

### 22.2. Positive và negative tests

- **Positive:** nguồn đã xác minh cập nhật đúng field trong đúng scope, downstream được phép nhận đúng projection.
- **Negative:** nguồn khác purpose/tenant, version cũ, claim không xác thực, export sai recipient bị từ chối.
- **Regression:** lỗi đã sửa không tái diễn khi schema/SDK/consumer thay đổi.
- **Lifecycle:** sửa và xóa không bị backup/restore làm sai trở lại.

### 22.3. Bằng chứng cần lưu

- Policy/authority matrix version.
- Data dictionary, contract, DFD và lineage trong phạm vi.
- Test cases, fixture, phiên bản code/schema và môi trường.
- Audit metadata quyết định, actor, owner và trạng thái downstream.
- Những điểm chưa kiểm tra/ngoại lệ và thời hạn đánh giá lại.

Không lưu tên, email, điện thoại hoặc địa chỉ khách thật trong test report nếu có thể dùng ID giả và metadata.

## 23. Quality metrics và ngưỡng cảnh báo

Một hệ thống cần phát hiện drift nhưng **đếm conflict không đủ giải thích độ chính xác**.

| Chỉ số | Diễn giải | Điều cần tránh |
|---|---|---|
| `conflict_rate` | Tỷ lệ đối tượng có conflict trong cùng scope/purpose | Tính gộp những field/nguồn không cùng nghĩa |
| `false_conflict_rate` | Tỷ lệ conflict do format/độ trễ/semantic | Không bỏ qua source tampering thật |
| `pending_verification_age` | Thời gian case chưa được quyết định | Đẩy auto-resolve bừa chỉ để giảm tuổi queue |
| `time_to_detect` | Thời gian phát hiện từ sự kiện liên quan | Timestamp không đồng bộ gây đo sai |
| `time_to_resolve` | Từ phát hiện đến quyết định kiểm chứng | Không coi “đóng ticket” là đã sửa downstream |
| `propagation_lag` | Độ trễ từ correction tới consumer | Xác định rõ nguồn/đích và version |
| `reopen_rate` | Case bị mở lại vì evidence/contract đổi | Không mặc định reopen là thất bại cá nhân |
| `unauthorized_claim_rejections` | Claim bị từ chối vì quyền/scope | Không ghi payload thật vào metric label |
| `downstream_correction_coverage` | Bên nhận bắt buộc đã xử lý correction | Không nhầm “event emitted” với “đã áp dụng” |
| `stale_backup_reappearance` | Lỗi tái xuất hiện sau restore | Có workflow lifecycle và quyền riêng |

### 23.1. Ngưỡng nên phụ thuộc field/purpose

Một tỷ lệ conflict 0,1% ở tên hiển thị khác với 0,1% ở **địa chỉ giao hiện hành, danh tính hoặc quyền**. Ngưỡng cảnh báo phải dựa trên tác động, SLA của pipeline, thời gian đối chiếu cho phép và evidence, không đặt một phần trăm cố định cho mọi tập.

### 23.2. Monitoring không được tạo kho PII thứ hai

Metric labels không nên chứa `email`, `phone`, `customer_id` hoặc raw `address`. Dùng `asset_id`, `field_id`, `reason_code`, `source_type` và các chiều đo đã review; tránh cardinality quá lớn và thông tin có khả năng nhận diện.

## 24. Case study xuyên suốt: bốn nguồn về địa chỉ giao hàng

### 24.1. Hệ thống và mục đích

Một nền tảng bán hàng có:

- **Customer Profile:** địa chỉ ưu tiên cho các đơn tương lai.
- **Order DB:** snapshot địa chỉ khi khách đặt đơn.
- **Shipping Workflow:** địa chỉ giao hiện hành, có thể thay đổi theo quy trình.
- **Carrier Adapter:** phản hồi điều chỉnh hoặc tình trạng thực hiện.
- **Analytics Warehouse:** chỉ số giao hàng, không cần toàn bộ địa chỉ.
- **Support Tool:** xác minh yêu cầu sửa khi có ticket.
- **Log/Backup/Staging:** bản sao phục vụ vận hành, phục hồi và kiểm thử.

Purpose chính cho xử lý địa chỉ là **giao đúng vận đơn và liên hệ đúng người nhận**. Một purpose khác là **thống kê tỷ lệ giao thành công** và có thể chỉ cần mã vùng/aggregate.

### 24.2. Tình huống theo thời gian

| Thời điểm minh họa | Nguồn | Claim | Ngữ cảnh |
|---|---|---|---|
| 09:00 | Order DB | Address A | Snapshot tại lúc tạo đơn |
| 09:20 | Customer Profile | Address B | Cập nhật địa chỉ mặc định cho tương lai |
| 09:40 | Carrier Adapter | Address C | Đối tác gửi yêu cầu điều chỉnh, chưa xác minh |
| 09:50 | Support Workflow | Address D | Nhân viên được phân quyền ghi nhận yêu cầu từ khách, còn chờ xác minh |
| 10:00 | Shipping Workflow | Address A | Địa chỉ giao chính thức vẫn đang được sử dụng |
| 10:10 | BI Warehouse | Address A | Bản sao snapshot; BI thật ra chỉ cần mã vùng |

Tất cả **Address A/B/C/D** là nhãn giả; không phải địa chỉ thật. Không thể tự kết luận **D mới nhất nên đúng**, hoặc **Carrier luôn biết thực địa nên C đúng**.

### 24.3. Phân loại các claim

- **A tại Order DB:** đúng ở ngữ cảnh snapshot, không nhất thiết đúng cho mọi bước sau.
- **B tại Profile:** có thể đúng cho đơn tương lai, không tự áp dụng cho đơn đang giao.
- **C từ Carrier:** là một **đề xuất** cần xác thực nguồn, assignment và workflow.
- **D từ Support:** có thể có thẩm quyền cập nhật, nhưng phải kiểm tra trạng thái **chưa xác minh**.
- **A tại Shipping Workflow:** là current state đang có hiệu lực theo policy hiện hành, cần đánh giá có nên chờ điều chỉnh trước khi giao.
- **A tại BI:** có thể là dữ liệu cũ, nhưng nếu BI chỉ cần thống kê thì nên **không truyền địa chỉ đầy đủ**.

### 24.4. Quyết định đề xuất

1. Giữ snapshot A ở Order History theo purpose/retention phù hợp.
2. Không dùng B để ghi đè đơn hiện tại.
3. Xác thực Carrier C là nguồn đúng đối tác và vận đơn; lưu claim metadata hạn quyền.
4. Đưa C và D qua workflow xác minh địa chỉ giao, trạng thái `PENDING_VERIFICATION`.
5. Tùy rủi ro, không gửi một địa chỉ chưa xác minh mới cho Carrier cho đến khi có quyết định.
6. Khi có quyết định hợp lệ, cập nhật Shipping Workflow với **source_version**.
7. Chỉ thông báo correction cho Carrier đang được phân công và consumer thực sự cần field.
8. Giữ BI ở dạng số liệu đã tổng hợp, không copy tất cả A/B/C/D để đối chiếu.
9. Kiểm tra log, retry/DLQ, export và bản lưu cũ; áp retention và correction workflow.
10. Ghi audit metadata, owner, giả định và cách giải quyết những claim tồn đọng.

### 24.5. Rủi ro cần ghi

| Risk ID | Kịch bản | Tác động | Control |
|---|---|---|---|
| `R-ADDR-01` | LWW lấy B từ Profile ghi đè địa chỉ đơn | Giao sai, mất tính toàn vẹn | Scope theo purpose, order snapshot |
| `R-ADDR-02` | Carrier C không thuộc vận đơn nhưng được chấp nhận | Lộ hoặc sửa địa chỉ không có quyền | Identity/assignment check |
| `R-ADDR-03` | D chưa xác minh vẫn được gửi ra ngoài | Chia sẻ giá trị sai | Verification gate theo risk |
| `R-ADDR-04` | BI giữ cả A/B/C/D và customer ID | Phơi lộ dữ liệu ngoài mục đích thống kê | Aggregate, field minimization |
| `R-ADDR-05` | Debug log raw cả hai bản địa chỉ | Tạo dữ liệu phụ trong collector/vendor | Log allowlist, test error/retry |
| `R-ADDR-06` | Restore snapshot cũ làm A thắng sau correction | Tái xuất hiện sai lệch | Restore reconciliation/versioning |

### 24.6. Bằng chứng chấp nhận thiết kế

- Data dictionary tách `profile_default_address`, `order_address_snapshot` và `active_delivery_address`.
- Authority matrix quy định nguồn và workflow cho từng field.
- Test Profile đổi sau khi đặt đơn không tự đổi snapshot.
- Test Carrier sai assignment bị từ chối.
- Test event mới đến sau/cũ đến sau không làm rollback.
- Test Support claim chưa verified không tự publish.
- Test analytics event không chứa raw địa chỉ.
- Test log/collector không có payload thật.
- Test correction chỉ tới recipient có quyền.
- Test backup restore và bản copy hết hạn theo chính sách.

## 25. Bài thực hành: giải quyết nguồn mâu thuẫn cho profile và giao hàng

**Tình huống:** Một hệ thống Spring Boot quản lý profile khách, vận đơn, thông báo email và data warehouse. Người dùng sửa email trong hồ sơ; một order cũ lưu email lúc đặt đơn; Support ghi một email khác theo ticket; Email Provider báo bounce; backend có `DEFAULT 'UNKNOWN'` trong trường liên hệ; job CDC chạy trễ và đẩy trạng thái cũ. Team BI muốn “chọn email đúng duy nhất” để gửi báo cáo.

### 25.1. Nhiệm vụ

1. Viết **purpose statement** cho: đăng nhập/liên hệ tài khoản, thông báo đơn cũ, liên hệ hỗ trợ và BI báo cáo.
2. Liệt kê những claim nào có thể **khác nhau nhưng cùng hợp lệ theo thời gian/mục đích**, và claim nào cần verification.
3. Thiết kế **data dictionary** cho `account_email`, `order_notification_email_snapshot`, `support_contact_email_proposal`, `email_delivery_status`.
4. Lập **authority matrix** theo field, actor, effective time và workflow; không dùng ranking một nguồn cho mọi field.
5. Vẽ DFD từ Profile/Order/Support/Email Provider tới reconciliation, notification, BI, logs, backups và staging.
6. Phân biệt `MISSING`, `NULL`, `UNSET`, `UNKNOWN`, địa chỉ được xác minh và email bị bounce; tránh biến dấu hiệu giao thất bại thành bằng chứng email không thuộc người dùng.
7. Thiết kế dữ liệu **provenance tối thiểu** cho hai claim, bao gồm source ID/version, time, purpose, trạng thái xác minh và owner; không chứa email thật.
8. Đề xuất xử lý khi event CDC đến sai thứ tự hoặc gửi trùng.
9. Đề xuất endpoint/DTO **chỉ trả phần cần thiết** cho Notification Service và dữ liệu aggregate cho BI.
10. Viết tám đến mười hai test case cho wrong account, outdated event, default, concurrency, source spoofing, raw logging, correction, vendor và restore.
11. Phân tích tác động privacy nếu một email cũ của người khác bị dùng để gửi nội dung đơn.
12. Lập **risk register** có likelihood/impact định tính, control, residual risk, owner, unknowns và bằng chứng.
13. Đề xuất cách xử lý dữ liệu đã gửi sai trong log, export, vendor và backup theo quy trình có thẩm quyền.

### 25.2. Gợi ý lời giải

**Không có “email đúng duy nhất” cho mọi mục đích.**

- Email hiện tại của tài khoản có thể thuộc **workflow xác minh profile**.
- Email ghi trên đơn ở thời điểm tạo có thể là **snapshot lịch sử**.
- Email Support đề xuất chưa chắc đã **được xác minh hoặc có quyền sửa account**.
- Bounce event chỉ chứng minh **một lần gửi không thành công theo trạng thái của provider**, không tự chứng minh địa chỉ không thuộc người dùng.
- BI tổng hợp tỷ lệ bounce không cần lấy **toàn bộ email thật** hoặc hợp nhất định danh khách.

**Ma trận rút gọn:**

| Field/purpose | Giá trị cần dùng | Dữ liệu tránh dùng |
|---|---|---|
| Đăng nhập/xác minh account | Email được quản trị và xác minh theo workflow | Email chỉ thấy trong ticket nếu chưa có quyền/verification |
| Thông báo một đơn | Người nhận theo policy thông báo đơn và trạng thái liên hệ phù hợp | Toàn bộ email của mọi order khách |
| Hỗ trợ một case | Claim/provenance có quyền, trạng thái cần xác minh | Auto merge hai account cùng tên |
| Báo cáo bounce | Thời gian, loại lỗi, số lượng hoặc nhóm cần thiết | Danh sách email/raw payload |
| Reconciliation | Source/version/purpose/time/status | Full customer profile không liên quan |

### 25.3. Test ví dụ

```text
Given:
  Account A đã xác minh email hiện tại E2.
  Order O có email snapshot E1 từ trước.
  Support tạo claim E3 nhưng verification=PENDING.
  Provider báo bounce cho một lần gửi tới E1.

When:
  Email update event v11 đến trước event v10;
  consumer được retry và BI yêu cầu số liệu.

Then:
  current account email vẫn là E2 theo nguồn đã xác minh;
  snapshot O không bị viết lại chỉ vì account đổi;
  E3 không tự thành verified;
  bounce không tự sửa account email;
  Notification Service dùng recipient theo purpose/policy;
  BI chỉ nhận thống kê cần, không có raw E1/E2/E3;
  log không chứa email, token hoặc nội dung đơn;
  trạng thái correction/retention có owner và bằng chứng.
```

Các email `E1/E2/E3` là tên giả, không phải giá trị liên hệ thực. Đáp án cuối phải phụ thuộc **policy/authority/điều kiện xử lý** của hệ thống, không coi ví dụ là nghĩa vụ áp dụng phổ quát.

### 25.4. Tiêu chí tự chấm

Bài làm được xem là đạt khi:

- Không nhầm **giá trị mới nhất, giá trị nhiều nguồn giống nhau và giá trị có thẩm quyền**.
- Tách được scope theo subject, purpose, time và field semantics.
- Có workflow `PENDING_VERIFICATION`, source provenance và version-safe update.
- Đề xuất tối thiểu hóa **cả công đoạn đối chiếu**, không sao chép raw mọi nguồn.
- Có test sai quyền/tenant, event order, logging, export, backup và correction downstream.
- Không tự suy một thời hạn pháp lý, một cách xin consent hoặc một “nguồn thật” cho mọi trường hợp.

## 26. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý đúng hơn |
|---|---|---|
| “Giá trị mới nhất luôn đúng.” | Event cũ/retry hay profile mới có thể ghi đè snapshot hợp lệ | Dùng effective time, authority và source version |
| “Nguồn master thắng tất cả.” | Sai purpose/field ownership | Authority matrix theo ngữ cảnh |
| “Đa số nguồn khớp thì đúng.” | Các nguồn có thể đều copy từ một bản sai | Xét lineage và nguồn độc lập |
| “Trùng tên/email/phone nghĩa là cùng người.” | Merge nhầm identity, lộ dữ liệu người khác | Xác minh chủ thể/tenant và matching có kiểm soát |
| “Hai giá trị khác nhau luôn là conflict.” | Khác snapshot, đơn vị hoặc ngữ nghĩa | Data dictionary, temporal context |
| “NULL nghĩa là người dùng yêu cầu xóa.” | Sai ngữ nghĩa PATCH/CREATE | Contract presence và provenance |
| “Default true là người dùng đã xác nhận.” | Tạo evidence sai | Tri-state và nguồn xác nhận phù hợp |
| “Một warehouse có mọi bản raw giúp đối chiếu dễ.” | Thu và giữ dữ liệu vượt purpose | So sánh scope hẹp, lưu metadata tối thiểu |
| “Hash email nghĩa là có thể join công khai.” | Khả năng đoán và liên kết còn | Bảo vệ định danh, purpose-scoped linkage |
| “Có TLS/TDE thì giá trị được coi chính xác.” | Encryption không giải quyết integrity nghiệp vụ | Verification, authorization, state transition |
| “Chỉ cần sửa row nguồn.” | Cache, export, log, vendor và backup vẫn sai | Lineage và downstream correction |
| “Đã phát event correction là mọi nơi đã sửa.” | Consumer lỗi, DLQ, offline hay quyền cũ | Theo dõi acknowledgement/verification |
| “Conflict log phải chứa cả hai bản raw.” | Nhân đôi dữ liệu nhạy cảm | Reason code và audit metadata |
| “Chỉ sửa dữ liệu cũ bằng overwrite.” | Mất provenance/history cần thiết | Tách current view, history và retention |
| “Để analyst tra mọi hồ sơ tìm lỗi.” | Over-access và mục đích quá rộng | Role/field/row controls, aggregate |
| “Đóng ticket = conflict đã hết.” | Dữ liệu sai ở downstream hoặc mới tái xuất | Test end-to-end và residual risk |
| “Không có nguồn thì coi là PUBLIC/UNVERIFIED đã đúng.” | Bypass phân loại hoặc publish thiếu xác minh | Fallback thận trọng theo risk |
| “Một ngưỡng conflict rate đủ cho mọi dữ liệu.” | Bỏ qua trường hợp cá nhân nghiêm trọng | Impact theo field/purpose |
| “Backup encrypted không cần thử restore.” | Khôi phục sai state hoặc không có khóa | Restore drill + correction/deletion reconciliation |
| “Staging dùng production dump đã đổi email là an toàn.” | Hành vi/vị trí vẫn có thể nhận diện | Synthetic fixtures và ngoại lệ được review |
| “Đã sửa lỗi tương lai thì log cũ tự mất.” | Archive, index, vendor/export vẫn còn | Historical remediation theo policy |
| “Dữ liệu chất lượng cao nghĩa là phải giữ hết lịch sử.” | Vi phạm minimization/retention | Chỉ giữ provenance/evidence cần thiết |

## 27. Checklist triển khai Conflicting source

- [ ] Đã xác định **business object, tenant, field, purpose và effective time** trước khi đối chiếu.
- [ ] Có data dictionary tách rõ semantic của các field trùng tên.
- [ ] Có authority matrix theo field/purpose/time và workflow phê duyệt.
- [ ] Đã phân biệt data quality: accuracy, completeness, consistency, timeliness, validity và provenance.
- [ ] Không dùng máy móc LWW, nguồn master, majority vote hoặc merge toàn bộ để quyết định.
- [ ] Có nguồn/provenance đáng tin: source ID, actor/role, version, event/effective/recorded time.
- [ ] Không tin `verified`, `tenant`, `purpose` hoặc `source` do client tự khai thiếu xác thực.
- [ ] Có normalization version và test không làm mất ngữ nghĩa nghiệp vụ.
- [ ] Phân biệt `MISSING`, `NULL`, `EMPTY`, `UNSET`, default và lựa chọn thực.
- [ ] Đã xem nguy cơ trộn identity, cross-tenant và re-identification.
- [ ] Có trạng thái `PENDING_VERIFICATION`, `RESOLVED`, `DISPUTED` và workflow reopen phù hợp.
- [ ] Chọn control theo mức ảnh hưởng tới cá nhân, an ninh, nghiệp vụ và nghĩa vụ áp dụng.
- [ ] Chỉ dùng dữ liệu **tối thiểu** cho reconciliation, không copy nguyên hồ sơ không liên quan.
- [ ] Phân quyền riêng cho đọc claim, đề xuất, xác minh, sửa, export và kiểm toán.
- [ ] Có optimistic locking/idempotency, kiểm tra out-of-order, replay và CDC lag.
- [ ] API/event/BI có field/row/purpose projection, không serialize nguyên entity.
- [ ] Không log raw claim, credential hoặc thông tin cá nhân không cần trong conflict/error/retry path.
- [ ] Đã kiểm tra gateway, SQL debug, tracing/APM, collector, DLQ và vendor khi phát hiện conflict.
- [ ] Có correction path tới cache, index, analytics, export, bên nhận và các bản sao được duyệt.
- [ ] Backup/restore và deletion reconciliation không hồi sinh dữ liệu sai/đã hết hạn ngoài chính sách.
- [ ] Staging/test ưu tiên synthetic data và không dùng khóa/vault production mặc định.
- [ ] Retention của claim history, review record, evidence và bản sao có owner/điều kiện rõ.
- [ ] Có test dương, âm, concurrency, identity, wrong-purpose, source spoofing, recovery và lifecycle.
- [ ] Quality metrics không chứa PII trong labels và không coi điểm % khớp là bằng chứng tuyệt đối.
- [ ] Risk register ghi unknowns, owner, residual risk, version và điểm cần đánh giá lại.
- [ ] Review trigger bao gồm thêm nguồn/field, thay schema, consent/default, vendor, purpose, key, backup hoặc quyền.
- [ ] Quy trình sửa/xóa theo yêu cầu hợp lệ được thẩm định theo nghĩa vụ áp dụng, không suy kết luận pháp lý chung.

**Ghi nhớ:** **Conflicting source là xung đột giữa những khẳng định có nguồn gốc, thời điểm và mục đích khác nhau; không chỉ là hai ô có giá trị khác nhau.** Xử lý đúng bắt đầu bằng **data dictionary, provenance, authority theo field/purpose/time, xác minh identity và version**, sau đó **giải quyết có kiểm soát và kiểm tra downstream**. Trong một hệ thống chú trọng phân loại và tối thiểu hóa, việc nâng chất lượng dữ liệu **không được biến thành lý do tạo kho bản sao quá mức**: chỉ thu và đối chiếu phần cần thiết, bảo vệ quyền/metadata/log, quản lý retention, correction và xóa trên toàn bộ vòng đời.
