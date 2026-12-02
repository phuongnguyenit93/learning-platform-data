# Bảng kiểm đánh giá vendor

Một nền tảng học tập muốn tích hợp dịch vụ gửi email, phân tích hành vi và AI hỗ trợ phản hồi bài tập. Nhóm mua sắm đã có báo giá; nhóm kỹ thuật đã có API key; vendor gửi bản mô tả bảo mật với các cụm từ “mã hóa”, “tuân thủ chuẩn quốc tế” và “quyền riêng tư là ưu tiên hàng đầu”. Vậy có đủ điều kiện bật tích hợp và gửi dữ liệu người học không?

**Chưa thể kết luận chỉ từ thông tin tiếp thị hoặc một vài chứng chỉ.** Mỗi vendor có thể nhận những loại dữ liệu khác nhau, cho các mục đích và vai trò khác nhau, ở nhiều địa điểm, qua chuỗi bên xử lý phụ khác nhau. Điều quan trọng không phải bảng kiểm có thật nhiều dấu tích, mà là tổ chức có **câu trả lời kiểm chứng được, phạm vi phê duyệt cụ thể, điểm chưa rõ được xử lý và kiểm soát kỹ thuật hoạt động thực tế**.

**Bảng kiểm đánh giá vendor** (*vendor privacy due-diligence checklist*) là công cụ giúp nhóm sản phẩm, dữ liệu, bảo mật, pháp chế/quyền riêng tư, mua sắm và vận hành **đặt câu hỏi nhất quán trước khi chọn, thử nghiệm, triển khai hoặc gia hạn** một đối tác xử lý dữ liệu. Một mục checklist tốt gồm **câu hỏi – phạm vi – bằng chứng – người chịu trách nhiệm – mức rủi ro – quyết định – cách kiểm chứng**. Nó không phải một tập ô “Yes” dùng để bỏ qua điều kiện pháp lý.

Bài thuộc chương **Bên xử lý và bên thứ ba** của module **SECURITY_DATA_PROTECTION_PRIVACY**, trong lộ trình bảo vệ quyền riêng tư suốt vòng đời dữ liệu cá nhân: từ xác định mục đích, giảm thu thập, thông báo minh bạch, thực hiện quyền của chủ thể dữ liệu, *Privacy by Design*, quản lý chia sẻ, lưu giữ và xóa dữ liệu đến đánh giá tác động quyền riêng tư.

> **Giới hạn pháp lý:** Những thuật ngữ như *controller*, *processor*, *subprocessor*, cơ sở xử lý, điều kiện cho dữ liệu nhạy cảm, chuyển dữ liệu qua biên giới, yêu cầu hợp đồng và ngưỡng thực hiện PIA/DPIA được xác định bởi **luật và bối cảnh áp dụng**. Không có một mẫu checklist hay mức điểm nào tự chứng minh tuân thủ pháp luật ở mọi quốc gia. Bài cung cấp phương pháp quản trị, thiết kế và ví dụ kỹ thuật; quyết định pháp lý cụ thể cần được xác định bởi người có thẩm quyền dựa trên hoạt động thực tế.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Giải thích mục đích của bảng kiểm vendor và phân biệt **sàng lọc, thẩm định, kiểm thử, phê duyệt có điều kiện, giám sát và chấm dứt**.
2. Thiết lập checklist theo **từng dịch vụ, mục đích xử lý và luồng dữ liệu**, không chỉ theo tên pháp nhân cung cấp.
3. Xác định các nhóm bằng chứng cần thu về vai trò các bên, căn cứ/điều kiện xử lý, thông báo, dữ liệu tối thiểu, quyền của cá nhân, hợp đồng và địa điểm xử lý.
4. Đánh giá subprocessor, chia sẻ tiếp, AI/model, SDK, log, backup và dữ liệu dẫn xuất.
5. Phân biệt **điều kiện bắt buộc phải đáp ứng** với **điểm rủi ro có thể quản lý bằng kiểm soát bù đắp phù hợp**, không để điểm trung bình che lỗi nghiêm trọng.
6. Thiết kế thử nghiệm kỹ thuật chứng minh payload/API/SDK thực tế khớp lời cam kết.
7. Ghi nhận câu trả lời **đã chứng minh, chưa rõ, không áp dụng có giải thích, chưa đạt** thay vì ép mọi thứ thành có/không.
8. Xây dựng hồ sơ quyết định có owner, phiên bản, điều kiện, hạn hiệu lực, hành động khắc phục và cơ chế tái đánh giá.
9. Vận dụng bảng kiểm với nhà cung cấp email, phân tích, hạ tầng, hỗ trợ từ xa và AI của một nền tảng học tập.
10. Kết nối đánh giá vendor với quyền của chủ thể, thời hạn lưu, sự cố dữ liệu và offboarding.

## 2. Bảng kiểm không phải “giấy chứng nhận tuân thủ”

### 2.1. Bốn câu hỏi mà checklist phải giúp trả lời

1. **Có nên chia sẻ dữ liệu với vendor này không?** Nhu cầu, mục đích, tính cần thiết và điều kiện áp dụng có rõ không?
2. **Được chia sẻ loại dữ liệu gì, bằng đường nào và trong phạm vi nào?** Input, output, log, bên nhận phụ, môi trường và thời hạn.
3. **Điều gì ngăn vendor dùng sai, giữ thừa hoặc tiết lộ tiếp?** Hợp đồng, quản trị, bảo mật, data contract, phân quyền và giám sát thực tế.
4. **Nếu thay đổi, xảy ra sự cố hoặc chấm dứt, tổ chức làm gì?** Kill switch, thông báo, xử lý quyền, điều tra, xóa/trả, kiểm chứng.

### 2.2. Ba sai lầm của checklist hình thức

- **Tích đủ ô:** ghi “Có” mà không có bằng chứng hoặc không biết câu trả lời áp dụng với sản phẩm nào.
- **Lấy điểm trung bình:** 95% mục đạt nhưng 5% còn lại là không có căn cứ xử lý, không rõ dữ liệu đi đâu hoặc gửi nhầm tenant.
- **Đánh giá một lần:** hồ sơ được duyệt khi ký hợp đồng nhưng vendor thêm SDK theo dõi, bên xử lý phụ hoặc mô hình AI mới mà không được xem lại.

**Bảng kiểm tốt hỗ trợ quyết định có điều kiện và có thể kiểm toán**, không biến điều kiện bắt buộc thành chỉ tiêu phần trăm.

### 2.3. Một mục checklist hoàn chỉnh

| Thành phần | Ví dụ |
| --- | --- |
| **Mã mục** | `PRIV-DATA-03` |
| **Câu hỏi** | Vendor có nhận nội dung bài tập tự do không? |
| **Phạm vi** | Dịch vụ gợi ý AI, phiên bản API v2, production, tenant doanh nghiệp. |
| **Bằng chứng cần thu** | Data map, JSON schema, network trace bằng dữ liệu giả, hợp đồng dùng tiếp. |
| **Trạng thái** | `pending_evidence` |
| **Owner** | Data engineer và Privacy reviewer. |
| **Điều kiện quyết định** | Không mở dữ liệu thật khi chưa làm rõ phạm vi input và xử lý. |
| **Kiểm chứng** | Test serializer/egress, xác minh field allowlist. |
| **Lần rà soát tiếp** | Khi payload hoặc vendor API đổi, và theo kỳ đánh giá tương xứng. |

Một dòng “Vendor có bảo vệ dữ liệu? Có.” **không đủ** để vận hành.

## 3. Sử dụng bảng kiểm ở những giai đoạn nào?

| Giai đoạn | Mục tiêu | Dữ liệu nên dùng | Đầu ra |
| --- | --- | --- | --- |
| **Sàng lọc ban đầu** | Phân loại nhu cầu và phát hiện vấn đề chặn rõ ràng. | Kiến trúc dự kiến; ưu tiên chưa gửi dữ liệu thật. | Danh sách câu hỏi, mức rủi ro sơ bộ, quyết định tiếp tục/từ chối. |
| **Thiết kế giải pháp** | Mô tả purpose, data flow, vai trò và phương án ít dữ liệu hơn. | Schema, mẫu giả, flowchart. | Processing/data map, scope dự kiến. |
| **Due diligence** | Đánh giá nghĩa vụ pháp lý, hợp đồng, vendor và subprocessor. | Tài liệu/điều kiện được cung cấp qua kênh phù hợp. | Các điểm đạt, thiếu, điều kiện, hành động khắc phục. |
| **Pilot có kiểm soát** | Kiểm chứng tính năng và luồng kỹ thuật. | Ưu tiên dữ liệu giả; dữ liệu thật chỉ khi đủ điều kiện. | Kết quả test, sai lệch, rủi ro còn lại. |
| **Trước production** | Kiểm tra các điều kiện chặn được giải quyết. | Payload test, bản hợp đồng, cấu hình thực tế. | Release decision có scope, owner, version. |
| **Trong vận hành** | Theo dõi thay đổi, yêu cầu quyền, lỗi và điều kiện còn hiệu lực. | Log metadata tối thiểu, vendor notice, đánh giá định kỳ. | Review, remediation, tạm dừng khi cần. |
| **Gia hạn hoặc thay vendor** | So sánh với điều kiện ban đầu. | Luồng và dữ liệu hiện hành. | Quyết định tiếp tục/điều chỉnh/từ chối. |
| **Chấm dứt** | Thu hồi quyền, xử lý bản sao, kiểm chứng nghĩa vụ. | Inventory, xác nhận có phạm vi, test revocation. | Hồ sơ offboarding/closure. |

**Không để PoC thành vùng không kiểm soát.** Một thử nghiệm đã sử dụng dữ liệu cá nhân thật vẫn phải đáp ứng các điều kiện áp dụng ngay từ lúc xử lý.

## 4. Phân loại vendor để chọn độ sâu đánh giá

Không nên đưa mọi đối tác qua cùng một bảng hỏi dài nếu họ **không xử lý dữ liệu cá nhân**; cũng không thể coi nhà cung cấp rủi ro cao tương đương dịch vụ chỉ nhận trạng thái kỹ thuật.

### 4.1. Nhóm tình huống

| Tình huống | Ví dụ | Điểm cần ưu tiên |
| --- | --- | --- |
| Không nhận dữ liệu cá nhân theo luồng đã xác minh. | Dịch vụ tổng hợp tình trạng hệ thống chỉ dùng số liệu không nhận diện. | Xác nhận SDK/log/metadata không làm phát sinh dữ liệu cá nhân ngoài dự kiến. |
| Có dữ liệu liên lạc thông thường. | Dịch vụ gửi email tài khoản. | Mục đích/kênh, nội dung, bên nhận, suppression, lưu/xóa, log. |
| Có dữ liệu hành vi hoặc theo dõi. | Analytics, session replay, fraud detection. | Thời điểm thu, định danh, mục đích riêng, profiling, quyền và retention. |
| Có nội dung tự do hoặc dữ liệu nhạy cảm. | AI chấm bài, lưu file, hỗ trợ qua ticket. | Giảm dữ liệu, quyền người thứ ba, subprocessor, dùng tiếp và tác động. |
| Có quyền quản trị production. | Vendor bảo trì hạ tầng, hỗ trợ SRE. | JIT, PAM, giám sát, hạn quyền, khả năng xuất dữ liệu. |
| Có quyết định/suy luận tác động lớn. | Chấm điểm năng lực, hồ sơ nhân sự. | Mục đích, chính xác, minh bạch, rủi ro quyền và PIA/DPIA khi cần. |

### 4.2. Các tín hiệu làm mức đánh giá sâu hơn

- Trẻ em, nhân viên, nhóm dễ bị tổn thương hoặc dữ liệu có độ nhạy cảm cao theo luật áp dụng.
- Quy mô lớn, dữ liệu liên tục, quyền export hoặc thời hạn dài.
- Kết hợp dữ liệu nhiều nguồn và khả năng tái nhận diện.
- Vendor dùng dữ liệu cho mục đích riêng, training hoặc chuyển tiếp rộng.
- Nhiều vùng xử lý hoặc khó xác định người được truy cập từ xa.
- Khó sửa/xóa, có embedding, bản sao, backup hoặc dữ liệu được công khai.
- Tác động tới quyền, cơ hội, đánh giá hiệu suất, chứng nhận hoặc quyết định quan trọng.

### 4.3. Risk tier không thay nghĩa vụ bắt buộc

Nếu một hoạt động **không có căn cứ/điều kiện cần thiết** hoặc **không xác định được bên nhận**, đừng cho điểm “medium” rồi phê duyệt vì ít người dùng. Rủi ro vận hành có thể được phân cấp; điều kiện chặn về pháp lý và scope **không được giải bằng phép cộng điểm**.

## 5. Cấu trúc chuẩn của bảng kiểm đánh giá vendor

Một workbook hoặc hồ sơ quản trị có thể có các cột:

| Cột | Cách dùng |
| --- | --- |
| `item_id` | Mã tiêu chí ổn định; dùng cho audit, test, remediation. |
| `category` | Nhóm chủ đề: purpose, data, legal, vendor, security, rights, lifecycle. |
| `question` | Câu hỏi kiểm tra một điều cụ thể. |
| `applicability` | Áp dụng/không áp dụng và lý do có thể kiểm chứng. |
| `risk_if_unmet` | Hệ quả nếu không đạt; đánh giá theo bối cảnh. |
| `required_evidence` | Tài liệu, cấu hình, test hoặc giải thích cần có. |
| `status` | Chưa xem, đang thu chứng cứ, đạt, chưa đạt, chưa rõ, N/A. |
| `reviewer` | Người chịu trách nhiệm kết luận tiêu chí. |
| `evidence_ref` | Liên kết đến bằng chứng trong hệ thống được phân quyền. |
| `remediation` | Việc cần sửa, owner và điều kiện đóng. |
| `decision_gate` | Có chặn pilot, dữ liệu thật hoặc production không. |
| `review_trigger` | Mốc/điều kiện phải đánh giá lại. |

**Không sao chép file người học, prompt, giấy tờ và secret vào bảng kiểm** chỉ để làm “bằng chứng”. Dùng metadata, kết quả test với dữ liệu giả và tham chiếu an toàn.

### 5.1. Trạng thái có ý nghĩa hơn Yes/No

- `not_started`: chưa đánh giá.
- `pending_evidence`: đã hỏi nhưng chưa có bằng chứng.
- `needs_clarification`: thông tin mâu thuẫn hoặc chưa rõ.
- `met_verified`: đạt trong **phạm vi đã xem**, có bằng chứng.
- `partially_met`: đạt một phần, còn điều kiện.
- `not_met`: không đáp ứng.
- `not_applicable_documented`: không áp dụng **kèm lý do**.
- `retest_required`: thay đổi làm bằng chứng cũ không còn đủ.

Trạng thái `N/A` không nên được chọn chỉ vì vendor chưa phản hồi.

## 6. Nhóm A — Mục đích, nhu cầu và cơ sở xử lý

Đây là nhóm nên kiểm tra **trước khi đi sâu vào tính năng kỹ thuật**.

| Mã | Câu hỏi phải trả lời | Bằng chứng/điểm quyết định |
| --- | --- | --- |
| A01 | Nhu cầu nghiệp vụ nào bắt buộc cần vendor? | Use case, người được hưởng lợi, phương án thay thế đã so sánh. |
| A02 | Có thể đạt mục tiêu mà không gửi dữ liệu cá nhân không? | Đánh giá dữ liệu giả, tính toán nội bộ, tổng hợp hoặc giảm trường. |
| A03 | Mục đích nào được đề nghị cho từng loại dữ liệu? | Purpose registry, mapping use case → field → action. |
| A04 | Bên nào quyết định mục đích/phương tiện quan trọng? | Phân tích vai trò theo hoạt động, không chỉ tên hợp đồng. |
| A05 | Căn cứ và điều kiện xử lý theo luật áp dụng đã được đánh giá? | Ý kiến/phê duyệt chuyên môn với phạm vi và ngày hiệu lực. |
| A06 | Có mục đích riêng của vendor ngoài phục vụ khách hàng? | Hợp đồng, terms, chính sách training/analytics/marketing. |
| A07 | Có nguy cơ dùng dữ liệu cho mục đích mới (*function creep*)? | Quy định cấm dùng tiếp, dataflow và trigger review. |
| A08 | Có điều kiện về người lao động, trẻ em hoặc dữ liệu nhạy cảm? | Đánh giá đối tượng và quy định áp dụng, không giả định chung. |
| A09 | Mục đích có giới hạn thời gian/chức năng rõ? | Đầu mối, phạm vi chương trình, điểm kết thúc. |
| A10 | Khi một điều kiện mất hiệu lực, hệ thống dừng ra sao? | Policy gate, kill switch, workflow điều chỉnh quyền. |

**Cờ đỏ:** vendor yêu cầu “toàn bộ dữ liệu khách hàng cho mọi cải tiến hiện tại và tương lai” hoặc không thể giải thích hoạt động dùng riêng.

### 6.1. Kiểm tra cùng một vendor, nhiều mục đích

Một dịch vụ có thể xử lý **thư xác thực**, **marketing** và **analytics**. Không gộp ba hoạt động thành một ô “email provider đã duyệt”. Phải xác định scope và điều kiện **cho từng mục đích**.

### 6.2. Khi có ý kiến “chỉ xử lý dữ liệu có sẵn”

Dữ liệu đã được thu cho việc học **không tự chuyển thành dữ liệu được phép chia sẻ với AI/HR/marketing**. Bảng kiểm phải ghi lại **đánh giá mục đích sử dụng tiếp**, không chỉ trạng thái tồn tại của dữ liệu.

## 7. Nhóm B — Dữ liệu đầu vào, nguồn và mức tối thiểu

| Mã | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| B01 | Loại dữ liệu cá nhân nào thực sự được gửi? | Schema, network payload, source map. |
| B02 | Có dữ liệu nào tự thu ngoài request body không? | SDK/network test, headers, cookies, device metadata. |
| B03 | Mỗi trường có mục đích cần thiết cụ thể không? | Field-to-purpose table, phương án giảm dữ liệu. |
| B04 | Có gửi dữ liệu nhạy cảm, file, bài làm, chat, vị trí? | Data classification và mẫu payload giả. |
| B05 | Có thể dùng định danh theo phạm vi thay email/mã toàn hệ thống? | Test thiết kế pseudonymous scoped ID; phân tích liên kết. |
| B06 | Có gửi dữ liệu của người khác trong nội dung tự do? | Tình huống upload/prompt, quy tắc redaction và hướng dẫn. |
| B07 | Có bị lộ thông tin qua URL, trace, exception và log? | Egress/log review. |
| B08 | Có giới hạn tenant, tập bản ghi và khoảng thời gian? | Row filter, API contract, negative test chéo tenant. |
| B09 | Có gửi full snapshot khi chỉ cần delta hoặc thống kê? | Phân tích mức cần thiết và reconciliation. |
| B10 | Khi schema nguồn thêm trường mới, serializer có chặn? | Strict allowlist test và schema versioning. |
| B11 | Vendor có yêu cầu dữ liệu production cho môi trường test? | Data test policy, khả năng dùng synthetic data. |
| B12 | Dữ liệu đi tới vendor trước khi người dùng thao tác/lựa chọn? | Startup/SDK telemetry test theo điều kiện xử lý. |

### 7.1. Field allowlist thay vì xuất nguyên object

Một lời gọi như `JSON.stringify(learner)` có thể vô tình gửi thêm `phone`, `birth_date` hoặc `assessment_note` khi object phát triển. Thay vào đó, xây payload **từ danh sách trường đã được kiểm chứng**, và kiểm tra không có trường ngoài hợp đồng dữ liệu.

### 7.2. Nội dung tự do là trường hợp đặc biệt

Ngay cả khi schema chỉ có `message: string`, người dùng có thể nhập giấy tờ, số điện thoại, tên bạn học hoặc thông tin sức khỏe. Cần đánh giá **khả năng xuất hiện dữ liệu ngoài dự kiến**, hướng dẫn giảm dữ liệu, kiểm soát nội dung phù hợp và điều kiện với vendor.

### 7.3. Mã giả danh không luôn là dữ liệu vô danh

ID thay tên vẫn có thể được liên kết với tài khoản qua bảng ánh xạ, timestamp hoặc đặc tính hiếm. Phân loại dữ liệu dựa trên **khả năng nhận diện trong bối cảnh**, không chỉ hình thức trường.

## 8. Nhóm C — Vai trò các bên và dùng tiếp

| Mã | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| C01 | Vai trò pháp lý của bên gửi và vendor được xác định theo từng hoạt động? | Role analysis, thực tế phân quyền quyết định. |
| C02 | Vendor có xử lý theo chỉ dẫn hay tự quyết mục đích? | Terms, cấu hình, cơ chế chỉ dẫn. |
| C03 | Bên nào có quyền sử dụng dữ liệu sau khi dịch vụ chính hoàn tất? | Điều khoản onward use, retention, bản copy. |
| C04 | Vendor có được kết hợp dữ liệu khách hàng với tập khác? | Chính sách matching, analytics, training, fraud. |
| C05 | Vendor có bán/chia sẻ lại hoặc cho bên khác truy cập? | Danh sách bên nhận, điều khoản chuyển tiếp. |
| C06 | Có thể cấm những mục đích không cần như marketing/training? | Điều khoản có hiệu lực và cấu hình được kiểm chứng. |
| C07 | Khi cần xử lý theo quyền của chủ thể, bên nào làm gì? | DSR workflow, liên hệ, phân công nhiệm vụ. |
| C08 | Có hoạt động mới phát sinh do thay đổi sản phẩm/vendor? | Change notice và review trigger. |

**Không coi nhãn “processor” trong proposal là bằng chứng xác định vai trò.** Một vendor có thể xử lý theo chỉ dẫn ở chức năng A và tự quyết định mục đích ở chức năng B; điều đó cần được đánh giá theo luật áp dụng.

## 9. Nhóm D — Minh bạch, lựa chọn và quyền của cá nhân

| Mã | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| D01 | Người có dữ liệu có được thông tin đúng về loại bên nhận, mục đích khi bắt buộc? | Notice và luồng màn hình đã review, thông tin theo luật áp dụng. |
| D02 | Khi tích hợp dùng dữ liệu ở điểm nhập, lời giải thích có xuất hiện đúng lúc? | UX test, thời điểm SDK/API bắt đầu thu. |
| D03 | Một hoạt động dựa trên consent có đáp ứng điều kiện và phạm vi? | Phân tích căn cứ, lựa chọn, bản ghi theo mục đích khi cần. |
| D04 | Việc người dùng không chọn/rút lại khi áp dụng có dừng xử lý? | End-to-end test, queue/job và vendor coordination. |
| D05 | Có xử lý yêu cầu truy cập, sửa, xóa, phản đối/hạn chế theo phạm vi? | DSR flow, API và trách nhiệm phối hợp. |
| D06 | Có xác minh đại diện/giám hộ phù hợp khi cần? | Quy trình và giảm thông tin xác minh. |
| D07 | Có dữ liệu người thứ ba do người dùng tải lên? | Hướng dẫn giảm nội dung, phân tích thu gián tiếp. |
| D08 | Có ngoại lệ giữ hợp lệ hoặc dữ liệu khác mục đích? | Retention/rights matrix, người quyết định. |
| D09 | Có cách giải thích/đánh giá dữ liệu suy luận hoặc quyết định ảnh hưởng? | AI/assessment review, quyền liên quan khi áp dụng. |
| D10 | Thông tin tới chủ thể có khớp luồng thật và subprocessor? | Data map ↔ notice ↔ network test. |

### 9.1. Một checkbox không giải quyết mọi điều kiện

“Đồng ý chính sách” không tự tạo sự đồng ý hợp lệ cho **mọi mục đích, bên nhận, loại dữ liệu và thời hạn**. Ngược lại, không phải mọi hoạt động xử lý đều dựa trên consent; cần xác định căn cứ và điều kiện đúng.

### 9.2. Khi người dùng phản đối hoặc thay đổi lựa chọn

Một job AI được enqueue lúc dữ liệu còn đủ điều kiện nhưng chạy sau khi trạng thái thay đổi có thể cần **kiểm tra lại ở thời điểm thực thi**. Bảng kiểm phải bao gồm cả worker, queue, retry và việc phối hợp bên nhận; không chỉ chuyển nút UI sang “Tắt”.

### 9.3. Người không dùng trực tiếp sản phẩm

Quản trị viên doanh nghiệp có thể import danh sách nhân viên vào nền tảng. Bảng kiểm phía vendor phải tính đến dữ liệu **thu gián tiếp** và những nghĩa vụ thông báo/quyền áp dụng đối với người có dữ liệu, chứ không chỉ người bấm nút tích hợp.

## 10. Nhóm E — Subprocessor, bên nhận tiếp và vị trí xử lý

| Mã | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| E01 | Danh sách subprocessor/bên nhận phụ có đúng dịch vụ đang dùng? | Danh mục cập nhật, sản phẩm và phạm vi. |
| E02 | Bên phụ nhận nội dung gốc, metadata hay chỉ hạ tầng? | Dataflow và vai trò từng bên. |
| E03 | Có cơ chế thông báo/phê duyệt thay đổi phù hợp? | Hợp đồng, quy trình thay đổi và ví dụ thực tế. |
| E04 | Điều kiện bảo vệ được chuyển tiếp theo chuỗi ở mức cần thiết? | Hợp đồng, hướng dẫn và assurance phù hợp. |
| E05 | Dữ liệu chính lưu và xử lý ở vùng nào? | Cấu hình, sơ đồ region, terms dịch vụ. |
| E06 | Log, backup, support hoặc mô hình dùng vùng khác không? | Mô hình vận hành và dataflow. |
| E07 | Có quyền truy cập từ xa từ nơi khác? | Support/access model và các nghĩa vụ liên quan. |
| E08 | Điều kiện chuyển dữ liệu theo luật áp dụng đã được đánh giá khi cần? | Kết luận chuyên môn và tài liệu thực tế. |
| E09 | Có khả năng hạn chế vùng hoặc bên nhận khi có yêu cầu? | Test/configuration, scope hợp đồng. |
| E10 | Khi bên phụ thay đổi, việc gửi dữ liệu có thể được tạm dừng? | Trigger/kill switch và người chịu trách nhiệm. |

### 10.1. Region được chọn không chứng minh toàn bộ đường đi

Một cấu hình “region A” có thể chỉ áp dụng cho primary storage; log, backup, support, CDN hoặc bên phụ vẫn cần kiểm tra. Câu trả lời tốt phải nêu **loại dữ liệu và thao tác tương ứng với từng nơi**, không dùng tên vùng như bảo đảm tuyệt đối.

### 10.2. Không suy tính hợp pháp từ tên quốc gia

Địa điểm, pháp nhân và phương thức chuyển có ý nghĩa theo luật, nhưng không có quy tắc áp dụng thống nhất cho mọi dữ liệu/hoạt động. Bảng kiểm cần lưu **kết luận theo bối cảnh**, không đánh dấu “quốc gia X luôn an toàn” hay “Y luôn bị cấm”.

## 11. Nhóm F — Hợp đồng, cam kết và bằng chứng độc lập

| Mã | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| F01 | Hợp đồng/DPA hoặc thỏa thuận phù hợp đã được xem xét? | Bản hiệu lực và phân tích vai trò/điều khoản. |
| F02 | Mục đích và loại dữ liệu được mô tả đủ cụ thể? | Điều khoản và annex/data contract. |
| F03 | Quyền sử dụng dữ liệu cho mục đích riêng được làm rõ? | Terms/onward-use/training clauses. |
| F04 | Có điều kiện subprocessor và chuyển tiếp phù hợp? | Điều khoản và danh mục bên phụ. |
| F05 | Nghĩa vụ hỗ trợ quyền, sự cố và xóa/trả rõ? | SLA/flow phối hợp theo nghĩa vụ thực tế. |
| F06 | Vendor có bằng chứng kiểm toán/chứng nhận liên quan? | Báo cáo kèm phạm vi, thời kỳ, ngoại lệ. |
| F07 | Báo cáo bảo mật có đúng sản phẩm/module đang tích hợp? | Service scope, version, audit dates. |
| F08 | Có ngoại lệ/chưa khắc phục và kế hoạch phù hợp? | Finding register, remediation evidence. |
| F09 | Hợp đồng có điều khoản thay đổi, chấm dứt và kiểm tra? | Mốc review, quyền, cơ chế yêu cầu bằng chứng. |
| F10 | Điều khoản thương mại có mâu thuẫn với cam kết privacy? | Đối chiếu proposal, DPA, terms, config thực tế. |

### 11.1. Chứng chỉ giúp gì và không giúp gì?

Chứng chỉ hoặc báo cáo độc lập có thể cung cấp **bằng chứng về một số kiểm soát trong phạm vi, thời kỳ cụ thể**. Nó không tự chứng minh vendor **không lưu prompt, không dùng marketing, đáp ứng mọi yêu cầu xóa hoặc được phép xử lý dữ liệu trẻ em**.

### 11.2. Nếu tài liệu và network trace mâu thuẫn

Ví dụ hợp đồng nói “không ghi nội dung”, nhưng service log chứa prompt đầy đủ. Bảng kiểm phải đánh dấu **không đạt/chưa rõ và yêu cầu khắc phục**, không ưu tiên câu trả lời vendor chỉ vì văn bản được ký.

### 11.3. Điều khoản có thể khác theo gói và cấu hình

Một tùy chọn “không dùng dữ liệu để cải tiến mô hình” có thể chỉ có ở gói hoặc cấu hình nhất định. Bằng chứng phải gắn với **tài khoản, dịch vụ, môi trường và phiên bản thật**.

## 12. Nhóm G — An toàn thông tin và phân quyền

| Mã | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| G01 | Dữ liệu được bảo vệ khi truyền/lưu theo rủi ro? | Kiến trúc, cấu hình, test phù hợp. |
| G02 | Khóa/token/secret có được quản lý và quay vòng? | Secret management, rotation policy, test. |
| G03 | Có cô lập khách hàng/tenant và kiểm thử truy cập chéo? | Access model, negative tests, incident history khi phù hợp. |
| G04 | Nhân viên vendor có quyền tối thiểu và danh tính riêng? | Role/access policy, joiner/mover/leaver, review. |
| G05 | Hỗ trợ khẩn cấp có giới hạn thời gian, phê duyệt và hậu kiểm? | JIT/break-glass runbook, audit. |
| G06 | Có giám sát truy cập và phát hiện bất thường? | Mẫu log metadata, alert, quy trình điều tra. |
| G07 | Có kiểm soát export, tải hàng loạt và quyền xem nội dung? | IAM/API permissions, export tests. |
| G08 | Có quản lý lỗ hổng, cập nhật và cấu hình bảo mật? | Báo cáo phù hợp và quy trình khắc phục. |
| G09 | Có kế hoạch khôi phục, backup và thử nghiệm? | BCP/DR evidence, phạm vi dữ liệu. |
| G10 | Có phân cách môi trường dev/test/prod và giảm dữ liệu test? | Data handling policy, test fixtures. |
| G11 | Có cách thu hồi tài khoản/vendor support khi kết thúc? | Offboarding test và evidence. |
| G12 | Bản ghi audit có kiểm soát truy cập, hạn lưu và bảo vệ? | Log policy, mẫu đã được giảm dữ liệu. |

### 12.1. Bảo mật mạnh chưa đủ cho privacy

Mã hóa, MFA và phân cách tenant giúp giảm rủi ro, nhưng nếu **mục đích không phù hợp hoặc dữ liệu không cần**, việc gửi dữ liệu vẫn có thể không nên thực hiện.

### 12.2. Ghi hình phiên cũng là một hoạt động xử lý

Vendor hỗ trợ có thể ghi lại màn hình chứa tên người học và bài làm. Bảng kiểm phải hỏi **ai xem bản ghi, có cần ghi toàn bộ không, giữ ở đâu/bao lâu và có che dữ liệu không**.

## 13. Nhóm H — Retention, xóa, trả dữ liệu và vòng đời

| Mã | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| H01 | Dữ liệu đầu vào lưu bao lâu và vì mục đích gì? | Data retention schedule theo từng loại dữ liệu. |
| H02 | Log, error trace, ticket support có thời hạn riêng? | Logging policy, config và test. |
| H03 | Cache, queue, dead-letter và file tạm được xử lý ra sao? | TTL, cleanup job và kiểm thử. |
| H04 | Backup/snapshot có chu kỳ và điều kiện restore rõ? | Backup/restore policy, cơ chế giới hạn. |
| H05 | Output, embedding, vector và dữ liệu suy luận lưu thế nào? | Inventory dữ liệu dẫn xuất, rule xóa/hạn chế. |
| H06 | Có thể truy vấn dữ liệu theo chủ thể để xử lý quyền phù hợp? | DSAR API/process và khả năng xác minh. |
| H07 | Cách sửa/xóa ở nguồn có được phối hợp sang vendor? | Hợp đồng, job, sự kiện, xác nhận theo scope. |
| H08 | Khi hợp đồng kết thúc, vendor phải trả/xóa/hạn chế thế nào? | Termination clauses, runbook. |
| H09 | Có cách kiểm chứng sau offboarding? | Test token, xác nhận chi tiết và evidence. |
| H10 | Có bản nào phải giữ hợp lệ với giới hạn sử dụng riêng? | Legal-hold/retention exception analysis. |

### 13.1. Phân biệt xóa nguồn với xóa downstream

Xóa hồ sơ trong database của nền tảng **không đồng nghĩa** prompt, file, log hoặc output của vendor biến mất. Cần xác định **từng lớp bản sao và trách nhiệm kiểm chứng**.

### 13.2. Không hứa “xóa tuyệt đối ngay”

Backup và một số nghĩa vụ giữ dữ liệu có thể có điều kiện riêng. Bảng kiểm nên ghi **khả năng kỹ thuật, tiêu chí lưu, ngoại lệ và điều kiện xử lý sau restore**, thay vì ghi một lời hứa không thể chứng minh.

## 14. Nhóm I — Sự cố, hỗ trợ điều tra và ứng phó

| Mã | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| I01 | Vendor phát hiện truy cập/sử dụng trái phép thế nào? | Incident process, alert, test khi phù hợp. |
| I02 | Có đầu mối, kênh và vai trò xử lý sự cố rõ? | Contact matrix, escalation. |
| I03 | Điều kiện báo sự cố và phối hợp theo luật/hợp đồng được xác định? | Điều khoản, quy trình và trách nhiệm. |
| I04 | Có thể xác định dữ liệu, thời điểm, số người và bên phụ liên quan? | Audit/inventory và khả năng truy vấn sự kiện. |
| I05 | Có thể dừng việc gửi dữ liệu mới ngay khi cần? | Kill switch, egress rule, token revocation. |
| I06 | Vendor có thể ngăn chuyển tiếp, cách ly bản sao hoặc giới hạn quyền? | Containment runbook. |
| I07 | Có bằng chứng cho điều tra mà không chép dữ liệu thừa? | Metadata, bảo toàn bằng chứng có kiểm soát. |
| I08 | Có quy trình sửa nguyên nhân, test lại và theo dõi? | CAPA, post-incident review, retest. |

### 14.1. “Thông báo ngay” phải được cụ thể hóa theo nghĩa vụ

Không tự dùng một số giờ chung cho mọi luật/vai trò. Tổ chức cần xác định **mốc, nội dung, đầu mối và trách nhiệm thực tế** theo phạm vi áp dụng.

### 14.2. Vendor không thể giải thích data lineage là rủi ro

Nếu không biết log, bên phụ hoặc bản sao nào nhận dữ liệu, tổ chức khó xác định tác động khi xảy ra sự cố và khó thực hiện quyền. **Khả năng truy vết cần được đánh giá từ trước**, không đợi sự cố mới hỏi.

## 15. Nhóm J — Rủi ro riêng của AI và dữ liệu suy luận

Các câu hỏi dưới đây **bổ sung** các nhóm A–I, không thay thế chúng.

| Mã | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| J01 | AI nhận chính xác những trường, tài liệu và context nào? | Prompt builder, retrieval trace, schema. |
| J02 | Có gửi dữ liệu người thứ ba hoặc thông tin nhạy cảm từ input tự do? | Input risk assessment, test bằng dữ liệu giả. |
| J03 | Vendor được phép dùng input/output cho training hoặc cải tiến riêng? | Hợp đồng, terms và cấu hình đúng gói. |
| J04 | Có log prompt, file, response hoặc embedding? | Retention/usage documentation và kiểm chứng. |
| J05 | Dữ liệu retrieval có được lọc theo tenant/role/purpose? | Test cross-tenant và unauthorized retrieval. |
| J06 | Có bên cung cấp mô hình nền hoặc subprocessor mới? | Vendor chain và quyền dùng tiếp. |
| J07 | Output có gắn nhãn/đánh giá liên quan đến cá nhân? | Model/data inventory, impact analysis. |
| J08 | Có nguy cơ output sai, thiên lệch, tiết lộ dữ liệu hoặc gây quyết định bất lợi? | Evaluation plan, kiểm tra tác động theo bối cảnh. |
| J09 | Có đường sửa/điều chỉnh/xóa dữ liệu dẫn xuất khi áp dụng? | DSR/retention workflow. |
| J10 | Khi đổi model, prompt policy hoặc region, có trigger review? | Change control, versioning, kill switch. |
| J11 | Có thể đạt mục tiêu mà không dùng full learner history? | Kiểm thử phương án ít dữ liệu hơn. |
| J12 | Có cơ chế đánh giá/human oversight phù hợp khi kết quả tác động lớn? | Mô tả quyết định, thẩm quyền, quyền khi áp dụng. |

### 15.1. Câu hỏi “dùng để training không?” chưa đủ

Vendor có thể nói không dùng cho training nhưng vẫn giữ **log chẩn đoán, đánh giá chống lạm dụng hoặc dữ liệu dẫn xuất**. Cần phân biệt các hoạt động và điều kiện cụ thể.

### 15.2. Không mặc định output AI là phi cá nhân

Nhãn “học chậm”, “nguy cơ bỏ học” hoặc `engagement_score` gắn với ID người học có thể là dữ liệu cá nhân và ảnh hưởng quyền/cơ hội. Bảng kiểm phải quản lý **dữ liệu được tạo ra**, không chỉ input.

## 16. Nhóm K — SDK, analytics, quảng cáo và tracking

| Mã | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| K01 | SDK chạy ngay lúc mở app hay chỉ khi bật chức năng? | Runtime/network trace ở trạng thái khởi động. |
| K02 | Có tự thu IP, ID thiết bị, cookie, URL và event form? | Payload capture với dữ liệu test. |
| K03 | Có theo dõi liên màn hình, thiết bị hoặc sản phẩm? | SDK feature config, terms. |
| K04 | Có advertising attribution/marketing ngoài nhiệm vụ vận hành? | Feature toggle và purpose analysis. |
| K05 | Có cách giới hạn từng event và field? | Event allowlist/denylist, test. |
| K06 | Điều kiện lựa chọn/quyền có được áp dụng trước khi SDK thu? | Timing test theo luật/luồng. |
| K07 | Tắt tính năng có ngừng network request và downstream job? | Negative test, vendor state reconciliation. |
| K08 | SDK update có thêm endpoint hay metadata? | Dependency/egress version diff. |
| K09 | Có session replay hoặc ảnh chụp nội dung nhạy cảm? | Masking config, replay test với dữ liệu giả. |
| K10 | Có thể xóa/sửa dữ liệu lưu ở vendor theo phạm vi? | DSR and retention process. |

### 16.1. Nút “tắt analytics” không đủ

UI có thể hiển thị OFF nhưng SDK vẫn gửi event do cache, khởi tạo sớm hoặc thiếu điều kiện gate. Cần **test network trước và sau trạng thái thay đổi**.

### 16.2. Đừng gọi mọi telemetry là dữ liệu phi cá nhân

IP, ID thiết bị hoặc chuỗi sự kiện có thể liên kết đến cá nhân tùy ngữ cảnh. Phải đánh giá dựa trên thực tế và luật áp dụng.

## 17. Nhóm L — Nhà cung cấp hạ tầng và hỗ trợ kỹ thuật

| Mã | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| L01 | Vendor có quyền đọc nội dung hay chỉ vận hành hạ tầng? | IAM/access map, hợp đồng, test. |
| L02 | Có quyền support từ xa vào production? | JIT/PAM procedure và session scope. |
| L03 | Có dữ liệu khách hàng thật ở staging hoặc môi trường hỗ trợ? | Environment inventory và test. |
| L04 | Log/APM có thu nội dung request, token, email, file? | Redaction/config/trace test. |
| L05 | CDN/cache/proxy giữ bản sao ở những nơi nào? | Dataflow/TTL và quyền. |
| L06 | Có quyền export/snapshot dữ liệu hàng loạt? | API roles, điều kiện riêng và audit. |
| L07 | Backup restore có làm sống lại dữ liệu/quyền đã thu hồi? | Restore runbook, state reconciliation test. |
| L08 | Có phân cách tenant và truy cập theo tài nguyên? | Negative tests, config scope. |
| L09 | Khi vendor kết thúc hợp đồng, token/session còn tồn? | Offboarding checklist và test revocation. |
| L10 | Có phương án khôi phục vận hành mà không cấp quyền đọc mọi hồ sơ? | Runbook quyền hạ tầng tách quyền dữ liệu. |

## 18. Bằng chứng: mạnh đến đâu và mới đến mức nào?

Không phải mọi bằng chứng có giá trị như nhau.

| Cấp độ bằng chứng | Ví dụ | Ý nghĩa/giới hạn |
| --- | --- | --- |
| **Tuyên bố chưa kiểm chứng** | “Chúng tôi rất coi trọng privacy.” | Chưa đủ để kết luận kiểm soát cụ thể. |
| **Tài liệu mô tả** | Chính sách retention hoặc kiến trúc vendor. | Cho biết quy trình được tuyên bố; cần xem phạm vi/ngày hiệu lực. |
| **Hợp đồng/điều kiện có hiệu lực** | Điều khoản mục đích, subprocessor, xóa/trả. | Xác định nghĩa vụ; không tự chứng minh hệ thống làm đúng. |
| **Bằng chứng cấu hình** | Cấu hình không dùng prompt cho training. | Hữu ích nếu đúng tài khoản/gói/sản phẩm/phiên bản. |
| **Kiểm thử trên tích hợp** | Trace xác nhận payload chỉ có trường đã duyệt. | Chứng minh một nhánh và thời điểm; cần test nhiều trạng thái. |
| **Bằng chứng độc lập** | Báo cáo kiểm tra có phạm vi và kỳ rõ. | Có thể củng cố assurance; không bao phủ mọi luật/mục đích. |
| **Bằng chứng vận hành liên tục** | Alert drift, kết quả offboarding, diễn tập sự cố. | Cho biết hiệu lực theo thời gian, vẫn cần đánh giá khi thay đổi. |

### 18.1. Những thuộc tính cần lưu cho bằng chứng

- `evidence_id`: định danh.
- `artifact_type`: hợp đồng, policy, test, screenshot cấu hình, report.
- `scope`: vendor, sản phẩm, tenant, môi trường, mục đích.
- `effective_at` và ngày được kiểm chứng.
- `owner` và người review.
- `result`, giới hạn và ngoại lệ chưa xử lý.
- `restricted_location_ref`: nơi lưu có phân quyền.
- `revalidation_trigger`: điều kiện khiến bằng chứng cũ.

### 18.2. Mẫu sai lệch giữa cam kết và thực tế

Vendor nói “không thu email”. Test API qua nhiều nhánh cho thấy một header chứa email đã được thêm bởi proxy. **Dòng checklist phải phản ánh kết quả test**, mở remediation và chặn luồng ngoài scope; không chỉ đánh dấu đạt nhờ lời hứa vendor.

### 18.3. Chứng cứ mới không xóa lịch sử

Khi vendor khắc phục, ghi một lần test mới và kết quả đóng finding. Đừng sửa ngược bản ghi “đã có trường thừa” thành “chưa từng có vấn đề”; lịch sử cần đủ để điều tra khi cần.

## 19. Cổng chặn và mức độ ưu tiên xử lý

### 19.1. Hai lớp quyết định khác nhau

**Lớp 1 — Điều kiện không được bỏ qua bằng điểm số:** căn cứ/điều kiện bắt buộc, scope nhận dữ liệu, vai trò/bên nhận, hợp đồng cần thiết, yêu cầu về quyền và chuyển giao theo luật áp dụng, những rủi ro không được phê duyệt trong thẩm quyền.

**Lớp 2 — Rủi ro cần biện pháp:** log quá chi tiết, thời hạn token, một cấu hình masking, kiểm soát export, tài liệu chưa đủ rõ, cơ chế giám sát cần hoàn thiện. Các mục này có thể cần khắc phục trước launch hoặc chấp thuận có điều kiện theo **thẩm quyền và mức rủi ro**, nhưng không có nghĩa mọi lỗi đều được phép hoãn.

### 19.2. Mức phát hiện minh họa

| Mức | Mô tả | Ví dụ | Xử lý tham khảo |
| --- | --- | --- | --- |
| **Blocking / unresolved requirement** | Điều kiện cần thiết chưa được chứng minh hoặc scope chưa được cho phép. | Không biết vendor dùng dữ liệu cho mục đích riêng; luồng dữ liệu nhạy cảm thiếu đánh giá bắt buộc. | **Không mở luồng dữ liệu thật** liên quan cho đến khi giải quyết/đưa ra quyết định hợp lệ. |
| **High** | Tác động lớn hoặc kiểm soát quan trọng không hiệu quả. | SDK gửi bài làm vào log ngoài phạm vi. | Chặn scope bị ảnh hưởng, sửa và kiểm thử trước triển khai. |
| **Medium** | Có rủi ro cần kiểm soát với owner và mốc rõ. | Có thiếu sót ở báo cáo giám sát, nhưng dữ liệu tối thiểu và kiểm soát khác đã được xác minh. | Khắc phục theo mức rủi ro; phê duyệt có điều kiện khi phù hợp. |
| **Low** | Vấn đề nhỏ, ảnh hưởng hạn chế trong bối cảnh đã xem. | Mô tả metadata trong inventory chưa đồng nhất dù luồng đã được kiểm chứng. | Theo dõi và hoàn thiện. |
| **Not applicable with justification** | Không áp dụng thực chất. | Không có model AI nên câu hỏi riêng về training không liên quan. | Ghi lý do, xem lại nếu tính năng đổi. |

**Bảng mức này là ví dụ quản trị, không thay tiêu chuẩn, nghĩa vụ hay ngưỡng pháp lý.**

### 19.3. Không cho “bù trừ” nghĩa vụ pháp lý

Nếu điều kiện pháp lý bắt buộc chưa được đáp ứng, không thể dùng **10 điểm cộng** từ TLS, MFA và uptime để bù. Security tốt là một kiểm soát, không phải giấy phép xử lý mọi dữ liệu.

### 19.4. Kết quả quyết định nên rõ

- `rejected`: không phù hợp/không đủ điều kiện.
- `redesign_required`: cần giảm dữ liệu hoặc đổi mô hình.
- `pilot_synthetic_only`: chỉ thử với dữ liệu giả hoặc phạm vi không xử lý dữ liệu cá nhân đã xác minh.
- `conditional_hold`: chưa cấp dữ liệu thật cho đến khi điều kiện được kiểm chứng.
- `approved_limited_scope`: được vận hành **đúng phạm vi và phiên bản**, có điều kiện.
- `suspended`: điều kiện thay đổi hoặc sự cố cần dừng.
- `renewal_review`: cần đánh giá lại trước tiếp tục.

Không dùng trạng thái “approved” chung không có dữ liệu, mục đích, thời gian và bên nhận cụ thể.

## 20. Chấm điểm rủi ro để ưu tiên, không để hợp thức hóa

Một số tổ chức dùng ma trận **khả năng xảy ra × mức tác động**, nhưng nên lưu ý:

- Điểm số có thể khác theo **nhóm người, dữ liệu, mục đích và bên nhận**.
- Bằng chứng chưa đủ không phải bằng chứng rủi ro thấp.
- Các sự kiện hiếm nhưng tác động lớn không nên bị che bởi điểm trung bình.
- Độ nhạy cảm pháp lý và điều kiện bắt buộc không thể quy đổi trọn vẹn thành số.
- Rủi ro còn lại chỉ có ý nghĩa nếu **biện pháp thực tế đã được triển khai và kiểm chứng**.

### 20.1. Ma trận minh họa, không bắt buộc

| Khả năng / tác động | Thấp | Vừa | Cao |
| --- | --- | --- | --- |
| Thấp | Xem theo quy trình | Xem biện pháp tương xứng | Cần xem kỹ tác động |
| Vừa | Xem biện pháp tương xứng | Ưu tiên xử lý | Cần kiểm soát tăng cường |
| Cao | Ưu tiên xử lý | Cần kiểm soát tăng cường | Thường cần dừng/thiết kế lại cho đến khi có quyết định phù hợp |

Chú ý: bảng này **không phải phép tính phê duyệt**. Những câu hỏi thuộc điều kiện bắt buộc phải được giải quyết **trước**, sau đó mới dùng ma trận để ưu tiên phần rủi ro còn lại.

### 20.2. Trạng thái chưa rõ không tự là “pass”

Nếu chưa biết subprocessor nào xử lý prompt, không nên chọn “N/A” hay “low” để đủ điểm. Ghi `needs_clarification`, nêu chủ sở hữu và quyết định có **chặn dữ liệu thật hay chỉ chặn một chức năng**.

## 21. Mẫu YAML quản lý checklist và kết luận

Mẫu sau dành cho **đào tạo**, cố ý chưa có phê duyệt production.

~~~yaml
vendor_review_id: VENDOR-CHECK-DEMO-010
vendor_ref: proposed-learning-ai-vendor
service_ref: course-recommendation-api
review_version: draft-1
review_status: open
business_owner: learning-product
technical_owner: learning-engineering
privacy_owner: privacy-review
service_scope:
  purposes:
    - optional-course-recommendation
  environments:
    - sandbox
  recipient_scope: proposed-service-endpoint
  data_categories:
    - selected_learning_topics
  excluded_categories:
    - email
    - phone
    - full_learning_history
    - raw_assessment_answers
    - unrelated_third_party_content
risk:
  tier: needs_assessment
  impact_assessment_ref: pending_if_required
  blocking_requirements:
    - lawful_basis_and_conditions
    - recipient_and_role_confirmed
    - field_allowlist_verified
    - relevant_contract_reviewed
items:
  - item_id: A03
    question: Is each data field linked to an approved purpose?
    applicability: applicable
    status: pending_evidence
    owner: privacy-review
    evidence_refs: []
    remediation: complete_field_to_purpose_mapping
    gate: no_personal_data
  - item_id: B10
    question: Does serialization reject fields outside allowlist?
    applicability: applicable
    status: pending_evidence
    owner: learning-engineering
    evidence_refs: []
    remediation: run_negative_payload_tests
    gate: no_personal_data
  - item_id: E01
    question: Are subprocessors identified for this service?
    applicability: applicable
    status: needs_clarification
    owner: vendor-management
    evidence_refs: []
    remediation: request_current_service_specific_list
    gate: no_personal_data
  - item_id: H06
    question: Can relevant rights requests be handled?
    applicability: applicable
    status: pending_evidence
    owner: privacy-review
    evidence_refs: []
    remediation: verify_dsar_and_deletion_workflow
    gate: no_personal_data
approval:
  decision: conditional_hold
  authorized_approver_ref: null
  decision_scope_ref: null
  effective_until: null
  conditions_verified: false
change_triggers:
  - purpose_changed
  - new_data_category
  - service_or_sdk_version_changed
  - new_subprocessor_or_location
  - new_ai_training_or_logging_use
  - rights_or_retention_handling_changed
example_only: true
~~~

### 21.1. Không nhầm `pending` với dữ liệu mặc định để sản xuất

Tất cả trường `pending` hoặc `needs_clarification` là **việc chưa hoàn tất**, không phải chỗ được tự động điền “yes”. Chỉ người/nhóm có trách nhiệm và bằng chứng hợp lệ mới được kết luận.

### 21.2. Tách quyết định vendor và quyết định một use case

Một vendor có thể **được chấp thuận cho gửi email xác thực** nhưng chưa được duyệt để **phân tích hành vi hoặc dùng AI**. Hồ sơ cần khóa bởi **vendor + service + purpose + data scope + environment + version**, không chỉ tên vendor.

## 22. Mẫu JSON cho một finding và biện pháp khắc phục

~~~json
{
  "finding_id": "FINDING-DEMO-010",
  "vendor_review_ref": "VENDOR-CHECK-DEMO-010",
  "item_id": "B10",
  "finding_type": "unexpected_field_in_egress",
  "observed_scope": "synthetic-test-only",
  "severity": "high_for_proposed_scope",
  "expected_fields": ["selected_learning_topics"],
  "observed_unexpected_fields": ["demo_email_field"],
  "example_data_only": true,
  "blocking_effect": "no_production_personal_data",
  "owner": "learning-engineering",
  "remediation": "Use strict field allowlist and retest all request branches",
  "evidence_ref": "TEST-TRACE-DEMO-010",
  "status": "open",
  "closure_verified_at": null
}
~~~

**Không đưa email hoặc tệp thật vào finding** nếu mục đích có thể đạt bằng tên trường, dữ liệu giả và trace bảo vệ. Severity phản ánh rủi ro của **scope đang đề xuất**, không phải một quy định chung cho mọi trường.

## 23. Pseudocode cho release gate theo checklist

Chỉ số “100% ô đạt” không đủ để phát hành. Hệ thống có thể hỗ trợ kiểm tra rằng những điều kiện cần thiết **đã được xác minh trong phạm vi phù hợp**, nhưng không thay quyết định pháp lý.

~~~typescript
type ChecklistStatus =
  | "not_started"
  | "pending_evidence"
  | "needs_clarification"
  | "met_verified"
  | "partially_met"
  | "not_met"
  | "not_applicable_documented"
  | "retest_required";

type ReviewItem = {
  id: string;
  status: ChecklistStatus;
  mustPassBeforePersonalData: boolean;
  evidenceVerified: boolean;
  applicable: boolean;
  nonApplicabilityJustified: boolean;
};

type ReleaseDecision =
  | { effect: "block"; reasons: string[] }
  | { effect: "review"; reasons: string[] }
  | { effect: "eligible_for_authorized_decision" };

function evaluateVendorGate(input: {
  items: ReviewItem[];
  approvedScopeMatchesRuntime: boolean;
  legalAndPrivacyConditionsConfirmed: boolean;
  currentVendorAndContractValidated: boolean;
  dataFlowTestsPass: boolean;
  remediationHasOpenBlockingFindings: boolean;
  responsibleApproverAvailable: boolean;
}): ReleaseDecision {
  // Đây chỉ là kiểm tra tình trạng hồ sơ và kỹ thuật.
  // Không suy luận pháp luật từ checkbox hoặc điểm trung bình.
  const blockers: string[] = [];
  if (!input.approvedScopeMatchesRuntime) blockers.push("scope_mismatch");
  if (!input.legalAndPrivacyConditionsConfirmed) blockers.push("conditions_missing");
  if (!input.currentVendorAndContractValidated) blockers.push("vendor_not_validated");
  if (!input.dataFlowTestsPass) blockers.push("data_flow_test_failed");
  if (input.remediationHasOpenBlockingFindings) blockers.push("open_blocking_findings");

  for (const item of input.items) {
    if (!item.mustPassBeforePersonalData) continue;
    if (!item.applicable) {
      if (!item.nonApplicabilityJustified) blockers.push(item.id + "_na_unjustified");
      continue;
    }
    if (item.status !== "met_verified" || !item.evidenceVerified) {
      blockers.push(item.id + "_not_verified");
    }
  }

  if (blockers.length > 0) return { effect: "block", reasons: blockers };
  if (!input.responsibleApproverAvailable) {
    return { effect: "review", reasons: ["authorized_decision_pending"] };
  }
  return { effect: "eligible_for_authorized_decision" };
}
~~~

### 23.1. Ý nghĩa của kết quả cuối

`eligible_for_authorized_decision` **không phải** một lệnh tự động mở egress. Người có thẩm quyền còn phải quyết định **đúng scope, mục đích, môi trường, thời điểm và điều kiện**. Backend vẫn phải dùng chính sách truy cập/egress đáng tin cậy tại lúc gửi dữ liệu.

### 23.2. Không tin trạng thái do client gửi

Frontend không được phép gửi `legalApproved=true` hoặc `vendorCleared=true` để bỏ qua đánh giá. Những thông tin này phải lấy từ **nguồn quản trị có quyền, phiên bản và cơ chế xác thực**.

### 23.3. Chặn không nhất thiết toàn bộ sản phẩm

Nếu chỉ tính năng **AI chấm bài** chưa đạt, có thể chặn đường xử lý đó trong khi **đăng nhập và học tập thông thường** vẫn hoạt động nếu không phụ thuộc vào tích hợp và đủ điều kiện. Tránh giải quyết một lỗi quyền riêng tư bằng cách xóa dữ liệu hoặc dừng các mục đích khác không liên quan.

## 24. Quy trình sàng lọc và phê duyệt qua các nhóm

~~~mermaid
flowchart TD
    A["Product đề xuất vendor và use case"] --> B["Xác định purpose, vai trò và phương án ít dữ liệu"]
    B --> C["Data map và chọn checklist áp dụng"]
    C --> D["Privacy/Legal review căn cứ, rights, thông báo"]
    D --> E["Vendor/Contract review: vai trò, subprocessor, transfers"]
    E --> F["Security/Engineering review: IAM, logs, egress, retention"]
    F --> G{"Có điều kiện chặn chưa giải quyết?"}
    G -- "Có" --> H["Sửa thiết kế, yêu cầu bằng chứng hoặc từ chối"]
    H --> B
    G -- "Không" --> I["Pilot kiểm soát, ưu tiên dữ liệu giả"]
    I --> J["Test runtime: payload, SDK, tenant, rights, lỗi"]
    J --> K{"Bằng chứng và luồng đúng scope?"}
    K -- "Không" --> L["Mở finding, remediation và retest"]
    L --> J
    K -- "Có" --> M["Quyết định của người có thẩm quyền"]
    M --> N{"Scope và điều kiện được chấp thuận?"}
    N -- "Không" --> O["Không bật dữ liệu thật"]
    N -- "Có" --> P["Bật giới hạn, theo dõi và re-review theo trigger"]
    P --> Q["Gia hạn / thay đổi / chấm dứt có bằng chứng"]
~~~

### 24.1. Ai có trách nhiệm?

Người viết SDK không tự phê duyệt căn cứ xử lý. Nhóm pháp lý không tự đảm bảo network payload đúng. Người mua hàng không tự đánh giá cách xóa embedding. Cần **phân vai rõ và kết hợp bằng chứng**, không để một bộ phận đơn độc chịu toàn bộ.

## 25. RACI khi đánh giá vendor

RACI là mẫu quản trị: **R** thực hiện, **A** chịu trách nhiệm kết quả trong phạm vi, **C** tham vấn, **I** được thông tin. Vai trò pháp lý thực tế vẫn phụ thuộc luật và mô hình tổ chức.

| Hoạt động | Product | Data/Engineering | Privacy/Legal | Security/Vendor | QA/Compliance |
| --- | --- | --- | --- | --- | --- |
| Mô tả nhu cầu, mục đích, phương án thay thế | **A/R** | C | C | I | I |
| Inventory field/dataflow và giảm dữ liệu | C | **A/R** | C | C | C |
| Phân tích căn cứ, vai trò, notice, quyền | C | C | **A/R** chuyên môn | C | I |
| Thẩm định vendor, subprocessor, contract | C | C | C | **A/R** theo phạm vi | C |
| Sàng lọc PIA/DPIA khi cần | R cung cấp mục đích | R cung cấp luồng | **A** điều phối chuyên môn theo mô hình | C | C |
| Xây adapter/SDK/tenant/purpose gate | C | **A/R** | C | C | C |
| Kiểm thử payload, SDK, log, quyền, export | I | **R** | C | R kiểm soát | **A** điều phối thử nghiệm |
| Đánh giá finding và remediation | **A** tác động nghiệp vụ | R sửa kỹ thuật | C điều kiện | C | R theo dõi |
| Quyết định release | **A** hoặc người được phân cấp | C | C | C | R ghi nhận |
| Theo dõi thay đổi/định kỳ | C | R kỹ thuật | C | **A/R** vendor change | R kiểm chứng |
| Sự cố liên quan vendor | A hoặc incident owner | R khắc phục | R nghĩa vụ | R phối hợp | R bằng chứng |
| Offboarding | **A** chủ chương trình | R dừng luồng | C | R xác nhận bên nhận | R kiểm chứng |

**Không tự biến chữ ký DPO thành “DPO chịu mọi trách nhiệm”.** Vai trò, thẩm quyền, tính độc lập và trách nhiệm của các bên phải được hiểu đúng theo pháp luật/mô hình áp dụng.

## 26. Quy trình hỏi vendor mà không gửi thừa dữ liệu

### 26.1. Gửi câu hỏi theo use case

Thay vì bảng hỏi chung “Có GDPR compliant không?”, hãy mô tả **dịch vụ và dữ liệu định gửi**, rồi hỏi rõ về:

- Những loại dữ liệu sẽ nhận trong request và telemetry.
- Những mục đích vendor thực sự xử lý.
- Log, bản sao, nơi lưu và subprocessor.
- Quyền dùng dữ liệu cho mục đích riêng.
- Khả năng dừng, xóa, sửa và hỗ trợ quyền.
- Hợp đồng, vùng xử lý và thay đổi.
- Bằng chứng kỹ thuật có thể đối chiếu.

### 26.2. Câu hỏi nào nên yêu cầu minh chứng?

Các câu như “Không lưu payload” nên hỏi thêm **trên endpoint nào, trong bao lâu, có log chống lạm dụng không, có backup không, có thể xóa không, test hoặc bằng chứng nào xác nhận**.

### 26.3. Không gửi file người dùng thật để “vendor tự kiểm tra”

Bảng hỏi và ticket phải dùng **schema, dữ liệu mẫu giả hoặc tệp đã giảm thông tin có điều kiện phù hợp**. Nếu cần dùng dữ liệu cá nhân thật để giải thích lỗi, đó là **một hoạt động chia sẻ riêng** phải được đánh giá và kiểm soát.

### 26.4. Khi vendor không thể trả lời

Câu “chúng tôi không chia sẻ thông tin về subprocessor hoặc nơi lưu” có thể là **rủi ro không thể đánh giá** đối với scope dự kiến. Kết quả có thể là thu hẹp dữ liệu, đổi dịch vụ, yêu cầu điều kiện bổ sung hoặc không triển khai, chứ không tự đánh dấu đạt.

## 27. Kiểm thử kỹ thuật gắn với dòng checklist

Một checklist chỉ đáng tin khi các khẳng định thực thi được **kiểm tra bằng tình huống thật của hệ thống** (ưu tiên dữ liệu giả).

| Tiêu chí | Kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| B02: không thu ngầm ngoài scope | Mở web/mobile khi chưa bật tính năng. | Không có request dữ liệu ngoài điều kiện được đánh giá. |
| B10: field allowlist | Thêm `demo_email` vào object nguồn. | Serializer không gửi trường ngoài allowlist. |
| B08: tenant scope | Dùng ID của tenant khác. | Backend chặn trước khi gọi vendor. |
| D04: lựa chọn theo mục đích | Tắt tính năng, gửi lại request và xử lý job trễ. | Luồng liên quan dừng đúng điều kiện. |
| D05/H06: quyền/xóa | Dùng tài khoản thử yêu cầu xử lý dữ liệu. | Truy ra nguồn, vendor, output và kết quả trong phạm vi. |
| E05/E06: nơi xử lý | Đối chiếu config, egress, support/log/backup docs. | Không có đường ngoài phạm vi chưa được đánh giá. |
| G03: tenant isolation | Test retrieval/API chéo tenant. | Không lộ nội dung tenant khác. |
| G04: quyền support | Tài khoản không được phép thử truy cập. | Bị từ chối, có audit phù hợp. |
| H02: log minimization | Tạo lỗi có test email trong payload giả. | Log không ghi nội dung không cần. |
| H09: offboarding | Thu hồi token và gọi endpoint cũ. | Không còn quyền ngoài scope. |
| J03/J04: prompt & training | Kiểm tra terms/config đúng môi trường, phản hồi vendor. | Tình trạng phù hợp điều kiện được ghi nhận. |
| J05: retrieval | Dữ liệu vector giả từ hai tenant. | Chỉ context được phép vào model. |
| K07: SDK disabled | Đổi trạng thái và theo dõi network. | Không tiếp tục luồng phụ thuộc lựa chọn khi điều kiện không còn. |
| I05: kill switch | Tắt egress và xử lý queue/test retry. | Không gửi thêm dữ liệu sau điểm dừng được xác định. |

### 27.1. Không dùng test UI đơn độc

Nút “OFF” trên giao diện không chứng minh network request ngừng. API trả HTTP 403 không chứng minh dữ liệu **chưa bị log hoặc enqueue trước khi kiểm tra**. Cần nhìn **toàn tuyến**.

### 27.2. Không dùng dữ liệu thật để “kiểm tra có lộ không”

Dữ liệu giả có thể chứa trường và cấu trúc mô phỏng rủi ro mà không tiết lộ hồ sơ thật. Nếu một thử nghiệm đặc biệt cần dữ liệu cá nhân, phải có **mục đích, căn cứ, scope, môi trường và kiểm soát phù hợp** trước thử.

## 28. Bảng kiểm phát hành production

Đây là phần **có thể dùng như release gate** sau khi checklist chuyên môn và test đã hoàn thành.

### 28.1. Gating checklist

- [ ] Mục đích và dữ liệu cần thiết được xác định, có owner.
- [ ] Các điều kiện pháp lý và quyền riêng tư bắt buộc đã được xác minh theo scope.
- [ ] Vai trò thực tế của bên gửi/vendor/bên nhận phụ đã được đánh giá.
- [ ] Điều kiện hợp đồng/DPAs/chuyển dữ liệu đã được xem và có hiệu lực khi cần.
- [ ] Không còn hoạt động dùng dữ liệu riêng của vendor chưa rõ đối với scope triển khai.
- [ ] Đã xác định mọi field, file, metadata, log, output và retention quan trọng.
- [ ] Bên nhận, môi trường và mục đích khớp request thực tế.
- [ ] Phân quyền tenant, resource, purpose và action có test.
- [ ] Notice/lựa chọn/quyền chủ thể có cơ chế thực thi theo luật áp dụng.
- [ ] Có thể dừng, thu hồi, xử lý dữ liệu tạm và phối hợp vendor.
- [ ] Mọi finding chặn scope đã được sửa và kiểm chứng hoặc scope bị loại bỏ.
- [ ] Người có thẩm quyền đã ra **quyết định rõ phạm vi và phiên bản**.
- [ ] Quyết định không được coi là hiệu lực cho dữ liệu/mục đích mới ngoài phạm vi.

### 28.2. Sau release cần có ai theo dõi?

Một release gate không thể tự duy trì mãi. Phải có **người sở hữu tích hợp, lịch review, cảnh báo thay đổi, quy trình sự cố và offboarding**.

## 29. Khi nào cần đánh giá lại vendor?

### 29.1. Trigger theo dữ liệu và chức năng

- Thêm loại dữ liệu mới, nhất là nội dung tự do, dữ liệu trẻ em hoặc dữ liệu có độ nhạy cảm cao.
- Mở rộng số người dùng, tenant, thị trường hoặc môi trường.
- Đổi mục đích từ dịch vụ sang marketing, profiling hoặc quyết định ảnh hưởng.
- Thay cách lấy dữ liệu từ tổng hợp sang bản ghi chi tiết.
- Tạo embedding hoặc nhãn suy luận gắn cá nhân.
- Thêm quyền admin, export, truy cập thường trực hoặc support từ xa.

### 29.2. Trigger theo vendor

- Đổi điều khoản, vai trò, bên pháp nhân nhận hoặc mục đích dùng riêng.
- Thêm subprocessor hoặc vùng xử lý/backup/support.
- Thay model, API, SDK, thư viện tracking, cấu hình mặc định.
- Có sự cố hoặc finding chưa giải quyết.
- Hợp đồng sắp hết, renew hoặc đổi nhà cung cấp.
- Thay khả năng xóa, truy cập hoặc giám sát.

### 29.3. Trigger theo cá nhân và luật

- Phạm vi người có dữ liệu chuyển sang nhân viên, trẻ em hoặc nhóm mới.
- Quyền/lựa chọn được thiết kế lại hoặc một luồng cần ngừng.
- Có thay đổi luật/hợp đồng liên quan.
- Kết quả đánh giá tác động cho thấy rủi ro mới.

**Tần suất đánh giá định kỳ** nên dựa vào rủi ro và nghĩa vụ, không áp một số tháng chung cho mọi vendor.

## 30. Quy trình giám sát và ứng phó thay đổi

### 30.1. Từ thông báo vendor đến quyết định kỹ thuật

~~~mermaid
flowchart TD
    A["Vendor thông báo thay đổi hoặc hệ thống phát hiện drift"] --> B["Xác định use case, data scope và phiên bản bị ảnh hưởng"]
    B --> C{"Có thay mục đích, dữ liệu, bên nhận, vị trí, quyền?"}
    C -- "Không rõ" --> D["Yêu cầu bằng chứng, giới hạn hoạt động rủi ro"]
    D --> B
    C -- "Có" --> E["Đánh giá privacy/legal, hợp đồng và impact khi cần"]
    C -- "Không" --> F["Test tương thích và xác minh scope"]
    E --> G{"Tiếp tục trong điều kiện hiện hành?"}
    G -- "Không" --> H["Dừng/thu hẹp/đổi vendor và xử lý dữ liệu"]
    G -- "Có" --> F
    F --> I{"Test và finding đã đạt?"}
    I -- "Không" --> J["Remediation, retest, quyết định stop"]
    J --> F
    I -- "Có" --> K["Cập nhật hồ sơ, phê duyệt theo thẩm quyền"]
    K --> L["Theo dõi vận hành và lịch review"]
~~~

### 30.2. Egress drift

Nếu code mới gọi một endpoint chưa duyệt hoặc gửi trường mới, điều đó phải tạo **finding và có thể chặn gửi** tùy mức tác động. Không chỉ cập nhật data inventory sau khi đã chạy lâu ngày.

### 30.3. Thay đổi cấu hình một cách âm thầm

Vendor có thể bật mặc định tính năng thu telemetry mới. Nên đánh giá **cập nhật phiên bản và config drift**; “chưa sửa code” không có nghĩa dataflow không đổi.

## 31. Offboarding vendor cũng cần checklist riêng

Một tích hợp “đã tắt” có thể vẫn còn API key, token trong CI, job queue, file export, webhook và dữ liệu ở bên nhận.

### 31.1. Các bước chấm dứt

1. Xác định quyết định kết thúc và phạm vi dịch vụ.
2. Dừng event, request mới, scheduler, đồng bộ và retry.
3. Thu hồi credential, quyền support, IAM, webhook, quyền dashboard.
4. Kiểm tra các request vẫn có thể chạy qua đường khác không.
5. Lập inventory dữ liệu đã chuyển, các bản sao, log, backup, output và bên phụ.
6. Thực hiện điều kiện trả/xóa/hạn chế theo luật và hợp đồng áp dụng.
7. Xác nhận kết quả có phạm vi, xử lý ngoại lệ giữ dữ liệu phù hợp.
8. Kiểm tra lại khả năng truy cập và những tác vụ còn tồn.
9. Bảo toàn bằng chứng tối thiểu có thời hạn, đóng hồ sơ theo kết quả thật.
10. Rút kinh nghiệm các sai lệch để cải tiến checklist.

### 31.2. Các câu hỏi kiểm chứng

- [ ] Key/token cũ không thể dùng ngoài phạm vi.
- [ ] Có xác nhận vendor xử lý bản chính theo điều kiện.
- [ ] Log/backup/subprocessor/embedding được xem xét đúng thực tế.
- [ ] Bản sao nội bộ, tệp CSV và ticket đã được xử lý.
- [ ] Không còn job hoặc webhook đang chờ gửi.
- [ ] Ngoại lệ giữ hợp lệ có căn cứ, owner và hạn rà soát.
- [ ] Kết quả đóng được kiểm chứng; phần còn thiếu không bị ghi là đã xong.

**Không hứa “đã xóa mọi nơi” khi chỉ xóa local cache hoặc nhận một email chung không có phạm vi.**

## 32. Tình huống xuyên suốt: chọn vendor cho nền tảng học tập

### 32.1. Bối cảnh

Một sản phẩm đào tạo phục vụ cả học viên doanh nghiệp và một số chương trình có người học nhỏ tuổi. Nhóm muốn thêm ba dịch vụ:

- **Vendor E:** email xác thực và nhắc lịch.
- **Vendor A:** analytics đo hành vi mở bài, thời gian xem video.
- **Vendor G:** AI gợi ý khóa và tạo phản hồi bài viết.

Cả ba đều có API tài liệu tốt. Điều quan trọng là **mỗi dịch vụ có dữ liệu, mục đích và rủi ro riêng**; không nên ký một “bảng kiểm chung của vendor cloud” rồi coi toàn bộ đều được duyệt.

### 32.2. Bước 1 — Sàng lọc câu hỏi

| Câu hỏi | Vendor E | Vendor A | Vendor G |
| --- | --- | --- | --- |
| Dữ liệu dự kiến | Email và loại thông báo; nội dung tối thiểu. | ID sự kiện, hành vi, device/URL theo cấu hình. | Chủ đề học, có đề xuất gửi lịch sử và bài làm. |
| Mục đích | Gửi thông tin tài khoản/nhắc lịch theo điều kiện. | Đo hiệu quả tính năng; cần tách advertising nếu có. | Gợi ý và chấm bài; cần tách hai use case. |
| Thu khi người dùng không thao tác? | Thường theo job; kiểm tra luồng. | Có thể chạy khi mở app. | Theo lệnh gọi hoặc async, tùy thiết kế. |
| Dữ liệu nhạy cảm/người thứ ba? | Nội dung email có thể tiết lộ thông tin. | Sự kiện có thể chứa ID hoặc URL nhạy cảm. | Bài làm tự do có thể chứa người khác/dữ liệu nhạy cảm. |
| Rủi ro dùng tiếp | Marketing/suppression/list. | Attribution, profiling, dữ liệu liên kết. | Prompt retention, training, embedding, suy luận. |
| Thay đổi đáng chú ý | Template, nhà cung cấp gửi, mục đích thông báo. | SDK event và ad features. | Model, subprocessor, output và mục đích AI. |

### 32.3. Bước 2 — Tối thiểu hóa trước khi hỏi vendor

Đối với **E**, yêu cầu chỉ những dữ liệu cần gửi thông báo và template, tránh lộ nội dung bài kiểm tra trong subject.

Đối với **A**, xem liệu metric tổng hợp từ backend có đủ thay SDK theo dõi từng màn hình; nếu dùng SDK, phải xác định đúng thời điểm thu, mục đích và event allowlist.

Đối với **G**, bắt đầu bằng chủ đề do người học chọn; **không mặc định gửi toàn bộ lịch sử, bài làm, email và thuộc tính HR**. Việc chấm bài là một hoạt động riêng cần đánh giá nội dung tự do, tác động, quyền và chất lượng.

### 32.4. Bước 3 — Vendor E: thẩm định theo use case

Câu hỏi trọng tâm:

- Có tách được thông báo dịch vụ và bản tin marketing theo điều kiện không?
- Có log nội dung email hay chỉ metadata gửi?
- Bên nhận phụ nào tham gia gửi và nơi xử lý?
- Cách dừng kênh, sửa địa chỉ, xử lý bounce và suppression theo mục đích?
- Cách phân quyền template/API key giữa tenant?
- Có xử lý khi dữ liệu liên lạc bị xóa/điều chỉnh theo điều kiện?

**Kết quả học tập:** có thể xem xét một scope gửi thông báo với payload tối thiểu sau khi xác minh, **không tự duyệt marketing chỉ từ quyền gửi email**.

### 32.5. Bước 4 — Vendor A: phát hiện tracking ngoài phạm vi

Một test bằng tài khoản giả cho thấy SDK gửi `device_id` và full URL lúc mở màn hình, trước thời điểm mà nhóm sản phẩm nghĩ dữ liệu bắt đầu được thu. URL còn chứa ID khóa học có thể liên kết đến hồ sơ.

**Finding:** dataflow và thời điểm thu chưa khớp mô tả; cần đánh giá tính cần thiết, căn cứ/điều kiện, thông báo, config SDK, minimization và khả năng thay thiết kế. Không giải quyết bằng cách chỉ thêm một câu chung ở footer.

### 32.6. Bước 5 — Vendor G: bảng kiểm phát hiện mục đích khác

Nhóm AI muốn dùng cùng input cho:

1. Gợi ý khóa theo chủ đề.
2. Chấm bài viết tự do.
3. Dự đoán người học có nguy cơ bỏ học.
4. Báo cáo điểm gắn kết cho quản lý doanh nghiệp.

**Một tích hợp kỹ thuật có bốn hoạt động xử lý**. Phải tách scope, căn cứ/điều kiện, quyền, bên nhận và đánh giá tác động. Nếu chỉ đủ bằng chứng cho mục đích 1, **không suy ra mục đích 2–4 đã được duyệt**.

### 32.7. Bước 6 — Kiểm tra vai trò vendor G

Vendor quảng bá “không huấn luyện từ dữ liệu khách hàng”, nhưng tài liệu khác nói log prompt có thể được lưu cho giám sát và gửi qua nhà cung cấp hạ tầng phụ.

Cần làm rõ **loại dữ liệu, mục đích log, người truy cập, thời hạn, nơi xử lý, hợp đồng và quyền xóa**. “Không train” không đồng nghĩa “không lưu hoặc không có bên nhận khác”.

### 32.8. Bước 7 — Đặt điều kiện cho pilot

Một phương án pilot có thể là:

- Chỉ dùng dữ liệu giả và chủ đề mẫu.
- Kiểm thử chất lượng gợi ý và kiểm soát dữ liệu không cần.
- Chặn gửi tên, email, bài làm và full lịch sử học.
- Kiểm tra tất cả request, response, telemetry và lỗi.
- Chưa bật tính năng suy luận/ranking hay gửi HR.
- Thu bằng chứng vendor và kết luận đánh giá chưa rõ.

Chỉ khi đủ điều kiện thực tế mới **xem xét bước xử lý dữ liệu cá nhân**, trong đúng scope được phê duyệt.

### 32.9. Bước 8 — Kết quả quyết định mẫu

| Tích hợp | Kết quả học tập giả định | Điều kiện |
| --- | --- | --- |
| Vendor E | `approved_limited_scope` cho chức năng gửi thông báo đã được đánh giá. | Chỉ trường tối thiểu, template đúng mục đích, quyền và retention rõ. |
| Vendor A | `conditional_hold`. | Cần xử lý thu ngầm/URL/ID, test lại và đánh giá điều kiện. |
| Vendor G – gợi ý từ chủ đề giả | `pilot_synthetic_only`. | Chưa gửi hồ sơ thật, làm rõ contract/subprocessor/log. |
| Vendor G – chấm bài/điểm suy luận/HR | `redesign_required` hoặc đánh giá riêng. | Mục đích, dữ liệu, quyền và tác động khác, chưa đủ cơ sở. |

Đây là **kịch bản minh họa**, không có nghĩa các vendor ngoài đời có các đặc tính hoặc trạng thái đó.

### 32.10. Bước 9 — Ba tháng sau

Vendor G phát hành model mới, thay default logging và thêm subprocessor. Bảng kiểm cần tự động/tổ chức **kích hoạt lại những mục bị ảnh hưởng**: J03–J04, E01–E10, H01–H10, contract và network test.

Việc vendor từng được duyệt **không tự cho phép thay đổi phạm vi**.

### 32.11. Bước 10 — Chấm dứt

Khi nền tảng ngừng dùng vendor A:

- Tắt SDK/egress, token và các request còn chờ.
- Kiểm tra data warehouse/SDK logs/bản sao ở vendor.
- Xử lý dữ liệu và quyền theo hợp đồng/luật.
- Kiểm tra không tái khởi tạo SDK ở bản mobile cũ.
- Ghi bằng chứng và phần chưa giải quyết.

Offboarding là một **giai đoạn của checklist**, không chỉ việc bỏ dependency khỏi code.

## 33. Bộ test tình huống và kết quả mong đợi

| Tình huống | Kết quả đúng cần kiểm chứng |
| --- | --- |
| Vendor chưa xác định mục đích dùng tiếp. | Đánh dấu chưa rõ; không tự mở luồng dữ liệu thật. |
| Hợp đồng đủ nhưng network gửi thêm email. | Finding, sửa data contract và test lại. |
| Vendor có nhiều subprocessor nhưng chỉ gửi tên công ty mẹ. | Yêu cầu danh mục theo dịch vụ và loại dữ liệu thực nhận. |
| PoC muốn thử bằng file bài tập của học viên. | Xem phương án giả; dữ liệu thật cần điều kiện trước. |
| SDK khởi tạo trước notice/lựa chọn liên quan. | Đánh giá thời điểm thu và thay cấu hình khi cần. |
| Nhân viên tự thêm endpoint AI mới. | Không gửi dữ liệu khi endpoint chưa được duyệt. |
| Người dùng không chọn gợi ý tùy chọn nhưng job vẫn chạy. | Policy/runtime gate phải được sửa, queue được xử lý đúng. |
| Vendor gắn nhãn phân tích cá nhân mới. | Đánh giá output, mục đích, quyền và tác động. |
| Vendor thêm nơi xử lý/subprocessor. | Re-review phù hợp trước luồng mới. |
| Một role vendor có thể export toàn bộ tenant. | Thu hẹp quyền; kiểm tra access, log và phê duyệt export. |
| Vendor không thể xóa output ở mức chủ thể trong use case cần quyền đó. | Đánh giá nghĩa vụ/khả năng đáp ứng, đổi thiết kế hoặc không triển khai. |
| Tài liệu nói không lưu log nhưng trace có dữ liệu cá nhân. | Đánh dấu mâu thuẫn, làm rõ và khắc phục. |
| Hệ thống từ chối API nhưng đã enqueue dữ liệu. | Kiểm soát phải đặt trước điểm dữ liệu rời nguồn. |
| Kết thúc hợp đồng, token còn hiệu lực. | Offboarding chưa đạt; revocation và kiểm thử. |
| Backup restore khiến SDK cũ gửi lại event. | Reapply config và điều kiện hiện hành. |
| Một nhóm nhỏ có kết quả tổng hợp dễ đoán danh tính. | Đánh giá tái nhận diện trước khi chia sẻ. |
| Người dùng tải tài liệu có dữ liệu người thứ ba. | Giảm nội dung, điều kiện nguồn và bên nhận được đánh giá. |
| Vendor báo sự cố nhưng không biết subprocessor nhận gì. | Mở điều tra/rà hợp đồng và lineage, xử lý nghĩa vụ thực tế. |
| Sau review người dùng chuyển từ học viên sang nhân viên. | Recheck nhóm chủ thể và mục đích/điều kiện liên quan. |
| Một trường checklist có `N/A` nhưng không giải thích. | Không coi đạt; yêu cầu lý do và bằng chứng. |
| Số điểm vendor rất cao nhưng thiếu điều kiện pháp lý bắt buộc. | Block scope liên quan, không bù bằng điểm số. |
| Tool audit ghi nguyên prompt để minh chứng test. | Giảm log/bảo vệ bản ghi, ưu tiên dữ liệu giả và metadata. |

## 34. Bộ bảng kiểm tổng hợp để sử dụng trực tiếp

### A. Thiết lập phạm vi

- [ ] Đã xác định vendor **và dịch vụ cụ thể**, môi trường, phiên bản, endpoint.
- [ ] Có owner nghiệp vụ, kỹ thuật, privacy, security và vendor management.
- [ ] Đã xác định mục đích, lợi ích và lựa chọn ít dữ liệu hơn.
- [ ] Đã phân loại loại tích hợp và thời điểm dữ liệu rời hệ thống.
- [ ] Có data flow và danh mục dữ liệu đầu vào/đầu ra.
- [ ] Scope phê duyệt không gộp mọi use case/vendor product.

### B. Căn cứ, quyền và minh bạch

- [ ] Vai trò các bên được xác định từ hành vi thực tế theo luật áp dụng.
- [ ] Căn cứ/điều kiện xử lý theo mục đích có đánh giá thích hợp.
- [ ] Notice phản ánh đúng bên nhận/mục đích và điểm thu khi cần.
- [ ] Lựa chọn/consent khi áp dụng không bị gộp với mọi hoạt động khác.
- [ ] Có cơ chế xử lý quyền của chủ thể và phối hợp vendor.
- [ ] Có đánh giá dữ liệu trẻ em, nhân viên, người thứ ba và nhóm nhạy cảm.
- [ ] Có xem nhu cầu PIA/DPIA hoặc đánh giá tương đương.
- [ ] Không có hoạt động dùng riêng/marketing/training chưa xác định.

### C. Dữ liệu và luồng kỹ thuật

- [ ] Đã lập field-to-purpose allowlist và loại trường không cần.
- [ ] Có giới hạn tenant, resource, action, khối lượng và tần suất.
- [ ] Không tin `approved` hoặc `consent` do client tự gửi.
- [ ] Đã kiểm tra SDK khởi tạo, headers, URL, body, telemetry và lỗi.
- [ ] Đã kiểm tra dữ liệu tự do có thể chứa người khác/thông tin nhạy cảm.
- [ ] Không đưa file/bài làm thật vào pilot khi không cần.
- [ ] API adapter/egress gate có cơ chế dừng và phát hiện drift.
- [ ] Queue, retry và job trễ không tự bỏ qua quyền/purpose hiện hành.
- [ ] Output, embedding và dữ liệu suy luận được quản trị.
- [ ] Bản ghi kiểm toán không chép payload nhạy cảm ngoài nhu cầu.

### D. Vendor, hợp đồng, subprocessor

- [ ] Tài liệu vendor đúng dịch vụ/gói/phiên bản đang dùng.
- [ ] Hợp đồng và điều khoản liên quan được review theo phạm vi.
- [ ] Giới hạn dùng tiếp và chia sẻ lại được xác định rõ.
- [ ] Danh mục subprocessor và cơ chế thông báo thay đổi đã được xem.
- [ ] Nơi lưu, xử lý, support, backup và truy cập từ xa đã được xác định.
- [ ] Nghĩa vụ chuyển dữ liệu qua khu vực pháp lý đã được đánh giá khi cần.
- [ ] Security assurance có phạm vi, thời kỳ và finding rõ ràng.
- [ ] Có cơ chế xử lý sự cố, quyền chủ thể và chấm dứt theo vai trò.
- [ ] Không dùng chứng chỉ hoặc DPA để thay kiểm thử luồng thật.

### E. Vòng đời và giám sát

- [ ] Có retention cho input, log, cache, backup, output và bên phụ.
- [ ] Có cách xóa/sửa/hạn chế theo nghĩa vụ và kiểm chứng kết quả.
- [ ] Đã kiểm tra quyền support, token, API key, service identity.
- [ ] Có người chịu trách nhiệm theo dõi vendor/SDK/config changes.
- [ ] Có trigger review khi đổi dữ liệu, purpose, model, region, subprocessor.
- [ ] Có playbook sự cố và kill switch.
- [ ] Có offboarding cho job, webhook, tài khoản, dữ liệu và bản sao.
- [ ] Có kỳ review dựa trên rủi ro, không mặc định duyệt vô thời hạn.
- [ ] Finding chưa đạt có owner, hành động, mức chặn và bằng chứng.
- [ ] Quyết định phát hành có scope, thời hạn, reviewer, phiên bản và điều kiện.

### F. Chất lượng quyết định

- [ ] Mỗi dòng có trạng thái, bằng chứng và phạm vi kiểm tra.
- [ ] Mục `N/A` có lý do cụ thể, không dùng để lấp khoảng trống.
- [ ] Không lấy điểm trung bình để bỏ qua điều kiện bắt buộc.
- [ ] Không tự kết luận hoạt động hợp pháp từ cấu hình kỹ thuật.
- [ ] Có thể chọn **không tích hợp, giảm dữ liệu, pilot giả hoặc tạm dừng**.
- [ ] Hồ sơ không chứa mật khẩu/token/hồ sơ cá nhân không cần thiết.
- [ ] Có cơ chế mở lại đánh giá khi phát hiện mâu thuẫn.
- [ ] Kết quả đã được kiểm chứng trên dataflow thật trong scope.

## 35. Những ngộ nhận thường gặp

| Ngộ nhận | Vấn đề | Cách khắc phục |
| --- | --- | --- |
| “Vendor có thương hiệu lớn thì an toàn về privacy.” | Thương hiệu không chứng minh use case này. | Review đúng dịch vụ, dữ liệu, quyền và bên nhận. |
| “Có một chứng chỉ là đạt mọi mục.” | Chứng chỉ có phạm vi, thời kỳ và giới hạn. | Đọc phạm vi và kiểm chứng các điều chưa được bao phủ. |
| “DPA đã ký cho phép gửi tất cả dữ liệu.” | Hợp đồng không thay căn cứ/minimization. | Nối DPA với purpose, data contract và luồng thực. |
| “Chỉ là PoC, không cần privacy.” | Có thể đã xử lý dữ liệu thật. | Ưu tiên dữ liệu giả, đánh giá trước khi gửi thật. |
| “Bảng hỏi đủ ô xanh là được release.” | Ô xanh có thể thiếu bằng chứng hoặc sai phạm vi. | Condition gates, review và test runtime. |
| “Mã hóa mạnh bù việc chưa có mục đích.” | Bảo mật không tự hợp thức hóa xử lý. | Giải quyết điều kiện pháp lý/mục đích trước. |
| “Nhà cung cấp nói processor nên chắc vậy.” | Vai trò phụ thuộc thực tế và luật. | Đánh giá từng hoạt động và mục đích dùng riêng. |
| “Không train AI nghĩa là không giữ prompt.” | Có thể log/cache/backup. | Hỏi từng hoạt động lưu và nơi nhận. |
| “Server ở một vùng nên không có chuyển dữ liệu khác.” | Support, backup, log và bên phụ có thể khác. | Map vị trí và truy cập toàn tuyến. |
| “Dữ liệu đã bỏ tên là phi cá nhân.” | ID, timestamp hoặc nội dung còn liên kết. | Đánh giá khả năng nhận diện thực tế. |
| “SDK đã tắt trong UI nên không thu.” | SDK có thể chạy nền hoặc gửi từ lúc mở app. | Network/telemetry tests. |
| “Duyệt một vendor đủ cho mọi sản phẩm.” | Mỗi dịch vụ và purpose khác nhau. | Duyệt theo scope/version/dataflow. |
| “Lịch review hằng năm thay được change review.” | SDK/model/terms đổi giữa kỳ. | Trigger theo thay đổi quan trọng. |
| “Xóa API key là xong offboarding.” | Dữ liệu, token khác, job, backup còn. | Inventory, dừng, thu hồi, xác minh. |
| “Cứ tăng số câu hỏi là đánh giá sâu.” | Có thể thiếu trọng tâm và bằng chứng. | Ưu tiên câu hỏi theo dữ liệu/tác động/rủi ro. |
| “Bên nhận không trả lời thì N/A.” | Thiếu bằng chứng không phải không áp dụng. | Ghi pending, hạn chế dữ liệu và yêu cầu làm rõ. |
| “Vendor giúp chấm điểm nên output không cần quản trị.” | Dữ liệu suy luận có thể ảnh hưởng cá nhân. | Đánh giá output, quyền, độ chính xác và retention. |
| “Hậu kiểm có thể hợp thức hóa việc gửi sai.” | Việc đã xảy ra cần được ghi nhận và xử lý. | Incident response, khắc phục trung thực. |

## 36. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao không nên dùng một trạng thái “vendor approved” cho mọi dịch vụ và mục đích?

**Gợi ý:** Mỗi tích hợp có dữ liệu, vai trò, điều kiện, bên nhận và phạm vi khác nhau; approval phải gắn scope.

**Câu 2.** Một vendor đạt 98% checklist nhưng chưa xác định được mục đích dùng prompt cho training. Có thể phê duyệt nhờ điểm cao không?

**Gợi ý:** Không. Điều kiện chặn/chưa rõ không thể bù bằng điểm trung bình.

**Câu 3.** Bằng chứng tốt hơn cho tuyên bố “không gửi email” là gì?

**Gợi ý:** Data contract và test request/network/SDK/log bằng dữ liệu giả trên các nhánh, không chỉ lời hứa.

**Câu 4.** Khi nào chọn `not_applicable_documented`?

**Gợi ý:** Chỉ khi câu hỏi thực sự không liên quan tới scope, có lý do; không dùng thay cho chưa có bằng chứng.

**Câu 5.** Tại sao một chứng chỉ security không tự hoàn tất đánh giá privacy?

**Gợi ý:** Security và privacy khác trọng tâm; chứng chỉ có phạm vi và không thay phân tích mục đích, căn cứ, quyền.

**Câu 6.** Một vendor nói không lưu prompt nhưng có log hỗ trợ chứa request body. Cần làm gì?

**Gợi ý:** Ghi mâu thuẫn, làm rõ, thay config/hợp đồng/thiết kế và kiểm thử trước gửi dữ liệu thật.

**Câu 7.** Vì sao việc gắn một mã giả danh vẫn có thể là xử lý dữ liệu cá nhân?

**Gợi ý:** Vẫn có thể liên kết lại với cá nhân qua bảng nối hoặc metadata khác.

**Câu 8.** Có thể cho nhà cung cấp dùng dữ liệu của người lao động để xếp hạng hiệu suất chỉ vì tính năng phân tích đã được duyệt không?

**Gợi ý:** Không tự suy; đây có thể là mục đích và tác động mới, cần đánh giá riêng.

**Câu 9.** Vì sao cần hỏi vendor về subprocessor và support region?

**Gợi ý:** Dữ liệu có thể được xử lý/truy cập bởi bên nhận khác ngoài nơi lưu chính.

**Câu 10.** Khi SDK mở app đã gửi ID thiết bị, notice tại cuối form có vấn đề gì?

**Gợi ý:** Dữ liệu có thể đã được xử lý trước; cần xem thời điểm, điều kiện và cấu hình thu.

**Câu 11.** Khi người học thay đổi lựa chọn cho tính năng phụ, có đủ để đổi nút trên UI không?

**Gợi ý:** Phải xem backend, queue, job, vendor và trạng thái theo mục đích.

**Câu 12.** Vì sao bảng kiểm phải hỏi cả output/embedding của AI?

**Gợi ý:** Kết quả dẫn xuất có thể là dữ liệu cá nhân, ảnh hưởng quyết định và quyền.

**Câu 13.** Vendor có quyền hỗ trợ khẩn cấp. Có thể giữ tài khoản admin chung luôn mở không?

**Gợi ý:** Cần scope, danh tính, thời hạn, PAM/JIT khi phù hợp, giám sát và thu hồi.

**Câu 14.** Một yêu cầu xóa đã xử lý ở database nguồn. Vì sao chưa chắc hoàn tất khi có vendor?

**Gợi ý:** Bản sao, log, backup, output và bên phụ có thể còn; nghĩa vụ và ngoại lệ tùy vai trò/luật.

**Câu 15.** Đâu là sự khác nhau giữa “đủ tài liệu” và “đã kiểm chứng”?

**Gợi ý:** Tài liệu nêu điều kiện/tuyên bố; kiểm chứng cần xác nhận cấu hình và hành vi trên luồng thực tế.

**Câu 16.** Nếu vendor không công bố được bên nhận phụ theo scope, nên cho N/A không?

**Gợi ý:** Không. Ghi pending/needs clarification, quyết định có chặn hoặc đổi phương án.

**Câu 17.** Một release gate đã đạt nhưng vendor cập nhật model và bật logging mới. Có cần review lại?

**Gợi ý:** Có nếu thay dataflow, mục đích, loại dữ liệu, bên nhận, lưu/xóa hoặc rủi ro.

**Câu 18.** Vì sao offboarding gồm cả token, queue và file dữ liệu?

**Gợi ý:** Tắt chức năng chính không chặn mọi lần xử lý mới và không xóa bản sao cũ.

**Câu 19.** Mục nào trong checklist không thể được bỏ qua chỉ bằng điểm số?

**Gợi ý:** Các nghĩa vụ/điều kiện bắt buộc theo luật và scope, những rủi ro chặn chưa xử lý.

**Câu 20.** Một biểu mẫu yêu cầu upload ảnh có thông tin người khác. Vendor review cần thêm gì?

**Gợi ý:** Phân tích nguồn gián tiếp, quyền/thẩm quyền, minimization, dữ liệu tự do và bên nhận.

**Câu 21.** Số dòng trong báo cáo audit có đủ để chứng minh vendor không lộ dữ liệu không?

**Gợi ý:** Không. Cần xem độ bao phủ, dataflow, kiểm soát, phát hiện và giới hạn bằng chứng.

**Câu 22.** Nếu một use case chưa đủ điều kiện, có thể vẫn triển khai tính năng khác không?

**Gợi ý:** Có thể nếu tách được scope và chức năng khác đủ điều kiện; tránh chặn hoặc hợp thức hóa toàn bộ một cách cực đoan.

## 37. Những nguyên tắc để duy trì bảng kiểm đáng tin cậy

1. **Gắn với dịch vụ và hoạt động**, không chỉ tên vendor.
2. **Hỏi điều quan trọng trước**, nhất là mục đích, dữ liệu, bên nhận, quyền và khả năng dừng.
3. **Mỗi câu hỏi có bằng chứng**, không dùng tuyên bố marketing làm kết quả cuối.
4. **Giữ trạng thái chưa rõ trung thực**, không làm đẹp tỷ lệ hoàn thành.
5. **Không dùng điểm số để vượt yêu cầu bắt buộc**.
6. **Dữ liệu tối thiểu trước**, rồi mới chọn biện pháp bảo vệ đường truyền.
7. **Kiểm thử tại điểm thực thi**, không chỉ kiểm tra hợp đồng và UI.
8. **Không tin cờ do client tự gửi**, lấy quyết định từ nguồn đáng tin.
9. **Đánh giá toàn vòng đời**, từ thu, gửi, log, output đến dừng/xóa.
10. **Đánh giá lại khi thay đổi**, kể cả vendor không công bố lớn.
11. **Hậu kiểm không xóa lịch sử sai lệch**, cần khắc phục trung thực.
12. **Quyền riêng tư là trách nhiệm đa chức năng**, người có thẩm quyền quyết định trong phạm vi, kỹ thuật chứng minh thực thi.

## 38. Kết luận

Một **bảng kiểm đánh giá vendor** có giá trị khi biến lời hứa “nhà cung cấp an toàn” thành những câu hỏi có thể trả lời và kiểm chứng: **dịch vụ nào, mục đích gì, dữ liệu của ai, đi đến đâu, ai dùng tiếp, trên căn cứ/điều kiện nào, giữ bao lâu và quyền của cá nhân được thực hiện thế nào**.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, bảng kiểm phải nối các nguyên tắc **Privacy by Design, giới hạn mục đích, giảm thu thập, minh bạch, quyền của chủ thể, chia sẻ đúng phạm vi, lưu giữ/xóa và đánh giá tác động** với quyết định kỹ thuật thực tế. Một báo cáo bảo mật hay DPA có thể rất hữu ích, nhưng **không thay được việc xem API/SDK thật sự gửi gì và vendor thực sự xử lý ra sao**.

**Trước khi đánh dấu “vendor đã đạt”, hãy hỏi: “Chúng ta đã xác minh đúng dịch vụ và use case nào, còn điều kiện bắt buộc nào chưa rõ, bằng chứng nào chứng minh dữ liệu thật không vượt scope, và ai sẽ phát hiện, dừng, xử lý hoặc đánh giá lại khi điều kiện thay đổi?”**
