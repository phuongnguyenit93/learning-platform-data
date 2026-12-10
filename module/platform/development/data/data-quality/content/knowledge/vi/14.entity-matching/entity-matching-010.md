# Gom nhóm thực thể và xử lý liên kết gián tiếp gây ghép sai

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích khác biệt giữa **đối sánh từng cặp bản ghi** (pairwise entity matching) và **gom nhóm thành thực thể** (entity clustering/entity resolution).
2. Nhận biết lỗi **liên kết gián tiếp**: cạnh A–B có điểm cao, cạnh B–C có điểm cao nhưng A–C mâu thuẫn; hiểu vì sao **thành phần liên thông** không tự chứng minh tất cả bản ghi thuộc cùng một người/tổ chức.
3. Thiết lập **must-link, cannot-link**, khóa định danh mạnh, phạm vi tenant, thời gian, nguồn, chất lượng bằng chứng và chính sách ưu tiên trước khi nhập hai nhóm.
4. Chọn phương pháp gom nhóm phù hợp (single-link, complete-link, rule-based, constrained clustering), thiết kế vùng **cần người duyệt** thay vì tự merge các trường hợp mơ hồ.
5. Thực hành **PostgreSQL** để dựng đồ thị cặp ứng viên, xác định thành phần liên thông *chỉ để chẩn đoán*, phát hiện mâu thuẫn định danh và cạnh bị cấm trong nhóm; dùng **Java 17+** xây dựng Union-Find có kiểm tra ràng buộc khi gộp.
6. Thiết kế **phiên bản cluster, lịch sử nhập/tách, đường dẫn bằng chứng, chỉ số chất lượng và quy trình khôi phục** khi phát hiện ghép sai; tránh làm mất dữ liệu gốc.

**Bối cảnh:** Bài thuộc chương **Đối sánh thực thể** của module **DATA_QUALITY**. Module đánh giá chất lượng dữ liệu theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, không chỉ kiểm tra định dạng. Người học thực hành profiling, xây dựng quy tắc/chỉ số, phát hiện bất thường, xử lý dữ liệu lỗi, giám sát pipeline và kiểm soát chất lượng bằng SQL/Java.

**Trọng tâm:** Quan hệ “**thực sự là cùng một thực thể**” có tính bắc cầu về logic. Nếu A thực sự là B và B thực sự là C, thì A thực sự là C. Tuy nhiên, **điểm mô hình hoặc quyết định đối sánh cặp chỉ là bằng chứng/ước lượng**, có thể sai. Vì thế, hai cạnh A–B và B–C được hệ thống *dự đoán* là khớp **không đủ chứng minh** A và C cùng thực thể. Đây là nguồn gốc của **chain effect**, **transitive false merge** hay **bridge error**.

## 1. Tình huống thực tế: ba hồ sơ và một cầu nối nguy hiểm

Một hệ thống CRM nhận hồ sơ khách hàng từ nhiều nguồn. Trong một snapshot đã chốt của **tenant T1**, có ba bản ghi:

| Record | Mã định danh xác minh | Email | Điện thoại | Ghi chú |
| --- | --- | --- | --- | --- |
| A | `ID-001` | `an@example.test` | `0901-111-111` | Có định danh đã được xác minh |
| B | Chưa xác minh | `an@example.test` | `0902-222-222` | Email giống A, điện thoại giống C |
| C | `ID-002` | `c@example.test` | `0902-222-222` | Có định danh đã xác minh khác A |

Giả sử danh mục định danh nói rằng `ID-001` và `ID-002` là **hai mã cá nhân khác nhau**, cùng loại mã, cùng quốc gia/namespace, cùng thời điểm hiệu lực và đã được kiểm chứng. Theo chính sách của ví dụ, **không thể** gộp hai ID đó thành một khách hàng duy nhất. Đây là một **ràng buộc cannot-link** giữa A và C, có nguồn chứng cứ.

Bộ đối sánh trả về:

| Cặp | Điểm khớp minh họa | Bằng chứng chính | Nhận định ban đầu |
| --- | ---: | --- | --- |
| A–B | 0,96 | Email trùng và được nguồn báo đã xác minh | Ứng viên khớp mạnh |
| B–C | 0,93 | Số điện thoại trùng, địa chỉ gần giống | Ứng viên khớp mạnh nhưng cần xem xét |
| A–C | 0,08 | Hai định danh mạnh khác nhau | Không nên gộp theo chính sách |

**Hai cạnh điểm cao không đủ chứng minh cả ba hồ sơ cùng một người.** Email có thể được chia sẻ hoặc tái sử dụng; số điện thoại có thể là của gia đình, doanh nghiệp, người cũ hoặc SIM đổi chủ. Hồ sơ B có thể đã mang dữ liệu nhập nhầm từ hai người khác nhau. Dù cả điểm 0,96 và 0,93 đều vượt ngưỡng 0,90, việc nối A–B–C thành một nhóm sẽ **đưa hai định danh không tương thích vào cùng cluster**.

```mermaid
flowchart LR
    A["A: ID-001"] -- "điểm 0,96" --> B["B: chưa có ID xác minh"]
    B -- "điểm 0,93" --> C["C: ID-002"]
    A -. "cannot-link theo định danh" .- C
```

**Kết luận đúng ở giai đoạn này:** phải **ngăn việc nhập {A,B} với {C}** nếu A đã thuộc nhóm với B. Cạnh B–C cần được **lưu bằng chứng và đưa vào luồng xem xét**, không xóa B hay C. Nếu A–B cũng chưa được xác nhận đủ mạnh, cả hai cạnh có thể cần xét lại. Không coi “cạnh được giữ trước trong thuật toán” là sự thật nghiệp vụ.

### 1.1. Hai loại sai lầm có chi phí khác nhau

- **False merge (ghép sai):** Hai thực thể thật khác nhau bị nhập thành một, có thể lộ thông tin, nhầm giao dịch, sai hạn mức, sai quyết định cấp quyền hoặc quy trình chăm sóc khách hàng.
- **False split (tách nhầm):** Cùng một thực thể thật bị lưu thành nhiều cluster, gây đếm trùng khách hàng, phân mảnh lịch sử giao dịch hoặc gửi trùng thông báo.

Đối với tài chính/y tế/quản lý quyền truy cập, chi phí **false merge** thường rất lớn; nên ưu tiên vùng **review** và chứng cứ mạnh. Với một số ứng dụng gợi ý tìm kiếm, có thể chấp nhận tập ứng viên rộng hơn **nhưng không được coi kết quả dự đoán là một định danh đã xác minh**.

## 2. Từ đối sánh cặp sang gom nhóm thực thể

**Bản ghi (record)** là dữ liệu ở một nguồn cụ thể. **Thực thể (entity)** là đối tượng đời thực mà một hay nhiều bản ghi có thể nói đến. **Cluster** là **đề xuất tập bản ghi** được cho là đại diện cùng một thực thể theo một mô hình/quy tắc và thời điểm đánh giá.

Ví dụ:

```text
Nguồn CRM:       customer_ref = C-1007
Nguồn e-commerce: buyer_id     = B-887
Nguồn hỗ trợ:    requester_id = R-312

Cluster proposal: {C-1007, B-887, R-312}
```

Đề xuất này chỉ đủ tin cậy nếu **các liên kết, dấu hiệu trái chiều, ràng buộc và provenance** đều được xem xét. Không tự lấy **mã cluster** làm mã khách hàng pháp lý hoặc khóa cấp quyền.

### 2.1. Biểu diễn đồ thị

- **Đỉnh (vertex/node):** một phiên bản bản ghi trong phạm vi đánh giá, định danh bởi `(tenant_id, source_system, record_id, record_version)` khi cần.
- **Cạnh ứng viên (candidate edge):** một cặp bản ghi được so sánh, gồm điểm, bằng chứng, model/rule version.
- **Cạnh dương (proposed match):** cặp được dự đoán có khả năng cùng thực thể.
- **Cạnh âm (cannot-link):** cặp bị ngăn gộp theo ràng buộc có căn cứ.
- **Must-link:** cặp **bắt buộc thuộc cùng cluster** khi có chứng cứ có thẩm quyền, thường là kết quả quyết định nghiệp vụ mạnh hơn score; không gắn nhãn must-link chỉ vì điểm 0,99.
- **Cluster:** tập đỉnh sau khi áp thuật toán và các ràng buộc; ở production cần phân biệt **PROPOSED**, **REVIEW_REQUIRED**, **APPROVED** và **REVOKED**.

Những cạnh trong đồ thị **không đồng nhất về độ tin cậy**. Một số điện thoại giống nhau là bằng chứng liên hệ, không phải khóa định danh chắc chắn. Một `verified_person_id` trùng có thể mạnh hơn, nhưng vẫn phụ thuộc loại ID, quốc gia, hiệu lực và nguồn xác minh.

### 2.2. Khái niệm liên thông khác cùng thực thể

Trong đồ thị vô hướng, **connected component** là tập đỉnh có thể đi từ đỉnh này tới đỉnh khác bằng **một đường đi các cạnh**. Với A–B và B–C, A và C thuộc **cùng thành phần liên thông** dù **không có cạnh A–C**.

Điều này mô tả đúng **cấu trúc đồ thị cạnh dương**, không chứng minh **tính đồng nhất thực thể**. Nếu một cạnh sai duy nhất nối hai nhóm lớn, connected components sẽ gộp **toàn bộ hai nhóm** — đây là **single-link chaining effect**.

Giả sử:

```text
Nhóm thật X: 100 hồ sơ
Nhóm thật Y: 200 hồ sơ
Một cạnh sai giữa x42 và y18 vượt ngưỡng

Connected components: 300 hồ sơ thành một cluster.
```

Một lỗi **cấp cặp** có thể gây ảnh hưởng **300 dòng** và số lượng cặp hồ sơ bị coi là cùng thực thể tăng rất mạnh. Không đánh giá độ an toàn của cluster chỉ bằng **điểm trung bình các cạnh hiện có**.

### 2.3. Điểm 0,95 không luôn là xác suất 95%

Nếu mô hình trả `score=0.95`, đó có thể là:

1. Điểm similarity theo công thức tự thiết kế.
2. Giá trị đầu ra classifier nhưng **chưa hiệu chỉnh (calibration)**.
3. Xác suất ước lượng sau calibration trên tập đại diện **của một phân phối dữ liệu cụ thể**.

Chỉ trường hợp thứ ba, với điều kiện kiểm định phù hợp, mới nên đọc gần như “xác suất khớp 95%”. Ngay cả xác suất từng cặp tốt cũng **không làm cho phép lấy thành phần liên thông trở thành an toàn**. Các sai số có thể tương quan (địa chỉ dùng chung, họ phổ biến, số điện thoại tổng đài); việc gom nhóm làm rủi ro lan truyền.

## 3. Vì sao liên kết gián tiếp gây ghép sai?

### 3.1. Cầu nối bằng thuộc tính dùng chung

Các dấu hiệu **thường không duy nhất cho một cá nhân**:

| Tín hiệu | Vì sao dễ tạo cầu nối? | Bằng chứng bổ sung cần có |
| --- | --- | --- |
| Số điện thoại | Gia đình, hộ kinh doanh, số tổng đài, SIM chuyển chủ | Thời gian sở hữu/OTP/nguồn xác minh |
| Email | Hộ gia đình, mailbox chung, tài khoản đổi chủ | Mốc xác minh, login ownership, domain |
| Địa chỉ | Chung cư, ký túc xá, tòa nhà, hộ gia đình | Số căn/phòng, tên, định danh mạnh |
| Họ tên | Trùng tên, viết tắt, thay dấu, alias | Ngày sinh, địa chỉ, nguồn có thẩm quyền |
| Thiết bị/IP | Thiết bị dùng chung, NAT, quán Internet | Session, xác minh chủ thể, khoảng thời gian |
| Mã tổ chức | Chi nhánh/phòng ban khác cùng mã công ty | Grain công ty hay chi nhánh |
| Mã định danh ngoại bộ | Có thể chỉ duy nhất trong một nguồn/tenant | Namespace, source system, validity |

**Ví dụ:** A cùng email B, B cùng số điện thoại C; nếu chỉ nhìn **hai cạnh cao**, B trở thành chiếc cầu khiến A và C bị nhập. Cả hai thuộc tính có thể đúng ở từng cặp mà **không chứng minh danh tính trùng nhau**.

### 3.2. Bridge edge và điểm nghẽn

Trong lý thuyết đồ thị, **bridge** là cạnh mà nếu bỏ đi sẽ làm tăng số thành phần liên thông. Một cạnh B–C nối hai nhóm trước đó tách rời có thể là một bridge. Những cạnh như vậy là **điểm tập trung rủi ro**, nhất là khi:

- Cạnh dựa trên một trường dễ dùng chung, ví dụ số điện thoại.
- Hai phía có định danh xác minh mâu thuẫn.
- Đường đi từ hai phía chỉ có một hoặc vài cạnh.
- Cluster mới có kích thước tăng đột ngột sau một merge.
- Điểm similarity **trong toàn cluster** thấp dù cạnh bridge đạt threshold.

**Không phải mọi bridge đều sai**: một hồ sơ đổi số điện thoại có thể chỉ nối được qua một cạnh hợp lệ. Bridge là **tín hiệu ưu tiên review**, không phải quy tắc xóa cạnh vô điều kiện.

### 3.3. Single-link vs complete-link

Với hai nhóm `C_1` và `C_2`, và độ tương tự giữa từng cặp bản ghi `s(a,b)`:

\[
s_{\mathrm{single}}(C_1,C_2)
=\max_{a\in C_1,b\in C_2}s(a,b).
\]

\[
s_{\mathrm{complete}}(C_1,C_2)
=\min_{a\in C_1,b\in C_2}s(a,b).
\]

- **Single-link:** chỉ cần **một cặp** rất giống; dễ nối chuỗi và gộp nhóm sai.
- **Complete-link:** yêu cầu **mọi cặp liên nhóm** đạt điều kiện khi dùng ngưỡng similarity; giảm chaining nhưng có thể tách sai một thực thể thật có dữ liệu nguồn nhiễu hoặc thiếu.
- **Average-link:** dùng trung bình similarity liên nhóm; dễ phân tích hơn single-link nhưng trung bình có thể che một cặp xung đột nghiêm trọng.
- **Constrained clustering:** kết hợp scores với **cannot-link/must-link**, định danh mạnh, kích thước, rule và cơ chế review.

**Lưu ý:** Tính `min` hay `average` chỉ có ý nghĩa khi **đã tính hoặc có chính sách cho tất cả cặp cần thiết**. Không thể tự coi mọi cặp không được mô hình sinh ra là có score 0 hoặc 1. Với tập dữ liệu lớn, all-pairs rất tốn kém; sử dụng **blocking/candidate generation** làm trade-off recall–cost, cần đo coverage và giới hạn phương pháp.

## 4. Must-link, cannot-link và quy tắc có phạm vi

### 4.1. Must-link cần sự thật có thẩm quyền, không chỉ score

Một số ví dụ có thể hỗ trợ must-link:

- Hai bản ghi là **hai lần nạp cùng `source_event_id`** có nguồn/namespace đáng tin và chứng minh replay của cùng một event.
- Một chủ thể đã được nghiệp vụ **xác minh danh tính** và chủ sở hữu dữ liệu phê duyệt gộp hai record versions.
- Một mapping master có version được ký duyệt ghi hai mã nguồn tương đương.

Ngay cả ở đây phải kiểm tra **grain**: cùng event ID không đồng nghĩa hai phiên bản trạng thái khác nhau phải bị xóa; có thể chỉ xác nhận chúng cùng **event** hoặc cùng **thực thể**, tùy contract. Không tự biến match xác suất cao thành must-link bất khả đảo ngược.

### 4.2. Cannot-link cũng cần bằng chứng và thời điểm

Các ví dụ có thể dẫn tới cannot-link:

| Rule | Tiền đề bắt buộc | Ngoại lệ cần cân nhắc |
| --- | --- | --- |
| Hai định danh cá nhân đã xác minh khác nhau | Cùng loại/namespace, cùng chủ thể cần đối sánh, cùng thời hiệu lực | Đổi số giấy tờ, sai dữ liệu nhập, nhiều loại định danh |
| Khác tenant, không được phép hợp nhất | Data isolation/consent và contract tách tenant | Nghiệp vụ cross-tenant được phê duyệt có thể dùng scope khác |
| Khác pháp nhân/chi nhánh khi grain là pháp nhân/chi nhánh cụ thể | Định nghĩa entity rõ | Cùng tập đoàn nhưng không cùng pháp nhân |
| Owner xác nhận không cùng thực thể | Quyết định có reviewer, evidence, thời điểm | Cần lịch sử khi quyết định bị đảo |

**Một giá trị khác nhau không luôn là cannot-link.** Hai ngày sinh khác nhau có thể do một phía nhập lỗi; hai số giấy tờ khác loại không mâu thuẫn; một người đổi số điện thoại là bình thường. Ràng buộc âm cần có **rule ID, độ tin cậy, nguồn, phạm vi và hạn hiệu lực**.

### 4.3. Ràng buộc nhóm mạnh hơn ràng buộc trên cạnh mới

Khi cân nhắc nhập cluster `C_1` và `C_2`, không chỉ kiểm tra **hai đỉnh đại diện của cạnh đang xét**. Cần xét **toàn bộ các cặp xuyên nhóm**:

\[
\forall a\in C_1,\;\forall b\in C_2:
\quad (a,b)\notin\mathrm{CannotLink}.
\]

Nếu các nhóm chứa định danh mạnh khác nhau:

\[
\left|\bigcup_{r\in C_1\cup C_2}
\mathrm{VerifiedIdentityKeys}(r)\right|>1,
\]

và hợp đồng nói một cluster chỉ đại diện **một khóa định danh loại đó**, việc merge phải bị chặn hoặc đưa vào review. Công thức này **không** áp dụng nếu nguồn là lịch sử đổi giấy tờ hoặc chưa thống nhất namespace/kiểu ID; khi đó dùng quan hệ phiên bản định danh có thẩm quyền.

**Lỗi phổ biến:** Kiểm tra `cannot-link(A,C)` khi xét cạnh A–C trực tiếp, nhưng khi nhập qua B–C thì chỉ kiểm tra B với C. Như vậy ràng buộc A–C bị “đi vòng” và cluster vẫn chứa cả hai đỉnh mâu thuẫn.

### 4.4. Chu trình mâu thuẫn giữa must-link và cannot-link

Giả sử:

```text
must-link A--B
must-link B--C
cannot-link A--C
```

Tập quyết định này **không thể đồng thời thỏa mãn** nếu must-link đều có nghĩa cùng thực thể trong một scope. Hệ thống phải tạo `CONSTRAINT_CONFLICT`, khoanh vùng quyết định/nguồn bị sai, **không tùy tiện bỏ cạnh âm hoặc cộng điểm để ép gộp**. Quy trình giải quyết cần quyền phê duyệt và lịch sử sửa quyết định.

## 5. Hợp đồng gom nhóm: định nghĩa trước khi chạy thuật toán

| Trường hợp đồng | Câu hỏi cần trả lời |
| --- | --- |
| `entity_type` / `grain` | Gom người, hộ gia đình, pháp nhân, chi nhánh hay tài khoản? |
| `namespace` / `tenant_id` | ID có thể trùng giữa nguồn/tenant nào? |
| `source_snapshot_id` / `as_of` | Bản ghi và bằng chứng có hiệu lực tại thời điểm nào? |
| `blocking_rule_version` | Cặp nào được sinh làm ứng viên? Cặp nào bị bỏ qua vì tiết kiệm tính toán? |
| `normalization_version` | Tên, email, điện thoại, địa chỉ đã chuẩn hóa thế nào? |
| `pair_model_version` / `calibration_version` | Điểm cặp được tính và hiệu chỉnh theo mô hình nào? |
| `edge_decision_policy` | Cặp nào AUTO_LINK, REVIEW, REJECT hay chỉ là CANDIDATE? |
| `must_link_policy` / `cannot_link_policy` | Ràng buộc nào cứng, nguồn/hiệu lực nào? |
| `clustering_strategy_version` | Connected components, constrained union, complete-link hay khác? |
| `cluster_publish_policy` | Điều kiện được phát hành cluster chính thức? |
| `manual_review_policy` | Cặp/cluster có xung đột hoặc size tăng bất thường ai duyệt? |
| `evidence_retention_policy` | Lưu raw/feature/decision/lineage bao lâu và ai được xem? |

**Không tự dùng cùng một ngưỡng cho mọi nguồn.** Trong dữ liệu cùng hộ gia đình, số điện thoại có thể giúp *gợi ý* nhiều bản ghi, nhưng không đủ xác minh *cùng cá nhân*. Nguồn tích hợp mới có thể có tỷ lệ trùng tên khác hẳn tập đã huấn luyện. Cần kiểm định theo phân đoạn và chi phí false merge.

### 5.1. Các tầng quyết định có ý nghĩa khác nhau

```text
RAW RECORDS
    -> BLOCKED CANDIDATE PAIRS
    -> SCORED PAIRS
    -> PAIR DECISIONS (PROPOSED / REVIEW / REJECT)
    -> CONSTRAINT CHECKS
    -> PROPOSED CLUSTERS
    -> REVIEWED / APPROVED CLUSTERS
    -> ENTITY ID MAPPING FOR AUTHORIZED USE
```

Một điểm cặp cao **không có nghĩa** hệ thống được phép sửa `customer_id` hay gộp các tài khoản vào một entity ID có quyền truy cập. Chỉ cluster đã vượt **policy công bố** mới được downstream sử dụng cho mục đích nhạy cảm; cluster đề xuất có thể dùng cho dashboard điều tra hoặc tìm kiếm ứng viên với nhãn rõ ràng.

## 6. Biểu diễn kết quả đối sánh và bằng chứng

Một kết quả cạnh nên lưu:

```json
{
  "run_id": "er-run-20261210-01",
  "rule_id": "ER.CRM.CUSTOMER_PAIR_MATCH",
  "model_version": "pair-v5",
  "calibration_version": "calibration-v2",
  "snapshot_id": "crm-snapshot-20261210-1200",
  "scope_type": "PAIR",
  "tenant_id": "T1",
  "left_record_version_id": "A-v1",
  "right_record_version_id": "B-v1",
  "score": "0.9600",
  "score_kind": "CALIBRATED_PROBABILITY",
  "feature_evidence_refs": [
    "restricted:email-normalized-match",
    "restricted:source-email-verification"
  ],
  "normalization_version": "contact-v3",
  "decision": "PROPOSED_LINK",
  "decision_origin": "AUTO_POLICY",
  "as_of": "2026-12-10T05:00:00Z",
  "evaluated_at": "2026-12-10T05:01:00Z"
}
```

**Không log plaintext email, giấy tờ hoặc số điện thoại** chỉ để giải thích điểm. Dùng danh mục feature, cờ so sánh, nguồn bằng chứng hạn chế quyền và `record_version_ref`. Nếu cần audit một quyết định, xem **đúng phiên bản feature/canonicalization** mà mô hình đã sử dụng; lấy dữ liệu hiện tại của khách hàng để giải thích điểm quá khứ có thể tạo kết luận sai.

### 6.1. Kết quả cluster có revision

```json
{
  "run_id": "er-run-20261210-01",
  "cluster_version_id": "cluster-T1-001-v4",
  "cluster_id": "cluster-T1-001",
  "entity_type": "PERSON",
  "tenant_id": "T1",
  "snapshot_id": "crm-snapshot-20261210-1200",
  "member_record_version_ids": ["A-v1", "B-v1"],
  "member_count": 2,
  "status": "PROPOSED",
  "provenance_edges": ["pair-A-B-v5"],
  "blocked_external_edges": ["pair-B-C-v5"],
  "constraint_checks": {
    "cannot_link_violations": 0,
    "verified_identity_conflicts": 0
  },
  "review_status": "PENDING",
  "supersedes_cluster_version_id": "cluster-T1-001-v3",
  "as_of": "2026-12-10T05:00:00Z"
}
```

**Phân biệt `cluster_id` ổn định và `cluster_version_id`**: sau tách/gộp, cùng cluster có thể thay thành viên. Tuy nhiên việc dùng lại cluster ID cần **chính sách lịch sử**; có trường hợp sau split phải cấp **hai ID mới** và giữ mapping `supersedes` để không khiến downstream nhầm một cluster cũ vẫn đại diện đúng một người.

## 7. Chỉ số nào phát hiện clustering có vấn đề?

Gọi `N` là số **record versions đủ điều kiện** trong snapshot; `K` là số cluster đề xuất; `n_j` là số phần tử cluster `j`, với `N=\sum_j n_j`. Các chỉ số về quy mô:

\[
\text{Multi-member clusters}
=\sum_{j=1}^{K}\mathbb{1}(n_j\ge2).
\]

\[
\text{Rows in multi-member clusters}
=\sum_{j:n_j\ge2}n_j.
\]

\[
\text{Predicted same-entity pairs}
=\sum_{j=1}^{K}\binom{n_j}{2}.
\]

**Chú ý:** `\binom{n_j}{2}` là **số cặp mà membership trong cluster ngụ ý cùng thực thể**, gồm cả những cặp **chưa từng được mô hình chấm điểm trực tiếp**. Với cluster 100 dòng, có **4.950 cặp ngụ ý**; một cạnh sai nối nhóm 100 và 200 dòng sẽ tạo thêm **20.000 cặp xuyên nhóm** bị ngụ ý là cùng thực thể, dù chỉ thêm một cạnh.

### 7.1. Các số đo chất lượng clustering

| Metric | Ý nghĩa | Cảnh báo |
| --- | --- | --- |
| `cluster_count` | Số nhóm được đề xuất/duyệt | Tăng/giảm có thể do scope hoặc rule đổi |
| `multi_member_cluster_count` | Bao nhiêu nhóm có ít nhất 2 record | Không tự biểu thị đúng/sai |
| `largest_cluster_size` | Nhóm lớn nhất | Tăng mạnh có thể do bridge false merge |
| `p95_cluster_size` | Phân bố kích thước nhóm | Cần ghi có tính nhóm đơn hay không |
| `positive_edge_count` | Số cạnh dương sau quy tắc | Nhiều cạnh không bảo đảm nhóm chính xác |
| `blocked_merge_count` | Số merge bị chặn do ràng buộc | Cần kiểm tra policy và nguồn evidence |
| `cannot_link_violation_count` | Số cặp cannot-link cùng cluster | Phải bằng 0 trước publish theo policy cứng |
| `strong_identity_conflict_cluster_count` | Nhóm có nhiều khóa định danh mạnh không tương thích | Rủi ro false merge cần ưu tiên |
| `bridge_review_count` | Số cạnh/nhóm cần review vì cầu nối | Chỉ là tín hiệu rủi ro |
| `pairwise_precision/recall` | So dự đoán cùng nhóm với nhãn sự thật có kiểm định | Chỉ tính trên tập nhãn đại diện; tránh thiên lệch |
| `review_backlog_age` | Tuổi yêu cầu review chưa xử lý | Có thể ảnh hưởng SLA timeliness |
| `cluster_churn` | Tỷ lệ membership/ID thay giữa hai phiên bản | Phải so scope và snapshot tương thích |

### 7.2. Đo precision/recall đúng cấp cluster

Trên tập cặp có ground truth được phê duyệt, định nghĩa:

- `TP`: hai bản ghi **cùng cluster** và thực sự cùng thực thể.
- `FP`: hai bản ghi **cùng cluster** nhưng thực sự khác thực thể (**false merge pair**).
- `FN`: hai bản ghi **khác cluster** nhưng thực sự cùng thực thể (**false split pair**).

\[
\text{Pairwise Precision}=\frac{TP}{TP+FP},
\qquad
\text{Pairwise Recall}=\frac{TP}{TP+FN}.
\]

Một nhóm lớn bị nhập sai có thể tạo số `FP` cực lớn, ngay cả khi số cạnh mô hình dự đoán sai chỉ là một. **Pair-level classifier precision** trên các cạnh được xét **không** tương đương **cluster-level pairwise precision** trên mọi cặp cùng cluster.

**Cảnh báo về ground truth:** Nếu chỉ nhờ reviewer kiểm tra **cặp điểm cao** hoặc các cụm bị cảnh báo, mẫu kiểm định không đại diện cho toàn bộ dữ liệu và có thể đánh giá sai precision/recall. Cần chiến lược lấy mẫu theo score, phân khúc, kích thước cluster, nguồn và các cặp chưa được tạo do blocking; ghi rõ phạm vi/độ không chắc chắn.

### 7.3. Chỉ số “cohesion” không thay thế ràng buộc cứng

Một điểm nội nhóm trung bình 0,95 nghe rất tốt, nhưng nếu một cluster chứa **hai định danh có thẩm quyền không tương thích** thì vẫn không được tự publish khi hợp đồng cấm. Ràng buộc cứng phải được xét **trước** các ngưỡng average/cohesion.

Đồng thời, **thiếu cạnh A–C** không đồng nghĩa score A–C bằng 0: có thể do blocking không tạo cặp đó. Hãy phân biệt `UNSCORED_PAIR`, `SCORED_NEGATIVE_PAIR` và `CANNOT_LINK_BY_POLICY` khi kiểm tra nội nhóm.

## 8. PostgreSQL: mô hình lưu bản ghi, cạnh và ràng buộc

Ví dụ dùng PostgreSQL để **minh họa nguyên lý**, không phải schema có thể mang nguyên xi vào production. Một cluster thường còn cần lịch sử revision, quyền phê duyệt, lineage và phân vùng dữ liệu.

```sql
-- Bảng dữ liệu thử, chạy trong database thực hành.
CREATE TABLE er_record_versions (
    snapshot_id       TEXT NOT NULL,
    tenant_id         TEXT NOT NULL,
    record_version_id TEXT NOT NULL,
    source_system     TEXT NOT NULL,
    verified_id_type  TEXT,
    verified_id_key   TEXT,
    verification_state TEXT NOT NULL,
    PRIMARY KEY (snapshot_id, tenant_id, record_version_id)
);

CREATE TABLE er_pair_proposals (
    snapshot_id       TEXT NOT NULL,
    tenant_id         TEXT NOT NULL,
    left_record_version_id  TEXT NOT NULL,
    right_record_version_id TEXT NOT NULL,
    similarity_score NUMERIC(6,5) NOT NULL
        CHECK (similarity_score BETWEEN 0 AND 1),
    pair_decision     TEXT NOT NULL,
    model_version     TEXT NOT NULL,
    normalization_version TEXT NOT NULL,
    evidence_ref      TEXT,
    PRIMARY KEY (
        snapshot_id, tenant_id,
        left_record_version_id, right_record_version_id
    ),
    CHECK (left_record_version_id < right_record_version_id)
);

CREATE TABLE er_cannot_links (
    snapshot_id       TEXT NOT NULL,
    tenant_id         TEXT NOT NULL,
    left_record_version_id  TEXT NOT NULL,
    right_record_version_id TEXT NOT NULL,
    constraint_rule_id TEXT NOT NULL,
    evidence_ref      TEXT,
    constraint_state  TEXT NOT NULL,
    PRIMARY KEY (
        snapshot_id, tenant_id,
        left_record_version_id, right_record_version_id
    ),
    CHECK (left_record_version_id < right_record_version_id)
);
```

**Quy ước lưu cặp:** Đặt `left_record_version_id < right_record_version_id` theo thứ tự so sánh nhất quán để cặp A–B và B–A chỉ lưu **một lần**. Trong production, nên có khóa ngoại tổ hợp tới `er_record_versions` và ràng buộc tenant/snapshot để không tạo cạnh nối nhầm giữa hai không gian. Nếu ID raw không duy nhất toàn hệ thống, dùng **qualified record key** bao gồm namespace/source/version, không chỉ tên `A`, `B`.

### 8.1. Nhập dữ liệu bài toán A–B–C

```sql
INSERT INTO er_record_versions (
    snapshot_id, tenant_id, record_version_id, source_system,
    verified_id_type, verified_id_key, verification_state
) VALUES
('crm-snap-v1', 'T1', 'A', 'crm',
 'PERSON_ID_VN', 'ID-001', 'VERIFIED'),
('crm-snap-v1', 'T1', 'B', 'web',
 NULL, NULL, 'UNVERIFIED'),
('crm-snap-v1', 'T1', 'C', 'support',
 'PERSON_ID_VN', 'ID-002', 'VERIFIED'),
('crm-snap-v1', 'T1', 'E', 'crm',
 NULL, NULL, 'UNVERIFIED'),
('crm-snap-v1', 'T2', 'D', 'support',
 NULL, NULL, 'UNVERIFIED');

INSERT INTO er_pair_proposals (
    snapshot_id, tenant_id,
    left_record_version_id, right_record_version_id,
    similarity_score, pair_decision, model_version,
    normalization_version, evidence_ref
) VALUES
('crm-snap-v1', 'T1', 'A', 'B',
 0.96000, 'PROPOSED_LINK', 'pair-v5', 'contact-v3',
 'restricted:edge-A-B'),
('crm-snap-v1', 'T1', 'B', 'C',
 0.93000, 'PROPOSED_LINK', 'pair-v5', 'contact-v3',
 'restricted:edge-B-C'),
('crm-snap-v1', 'T1', 'A', 'C',
 0.08000, 'SCORED_NEGATIVE', 'pair-v5', 'contact-v3',
 'restricted:edge-A-C');

INSERT INTO er_cannot_links (
    snapshot_id, tenant_id,
    left_record_version_id, right_record_version_id,
    constraint_rule_id, evidence_ref, constraint_state
) VALUES (
    'crm-snap-v1', 'T1', 'A', 'C',
    'ER.PERSON.DISTINCT_VERIFIED_ID',
    'restricted:verified-id-conflict-A-C',
    'ACTIVE'
);
```

Đây là **dữ liệu hoàn toàn giả lập**, không phải giấy tờ hay khách hàng thực. Không dùng số ID mẫu để suy ra tính hợp lệ của định danh Việt Nam. `E` là một bản ghi riêng trong T1; `D` thuộc T2 và không được nối sang T1 chỉ vì cùng tên/phone ở nguồn khác.

### 8.2. Profiling số cạnh và điểm theo phân khúc

```sql
SELECT
    tenant_id,
    pair_decision,
    COUNT(*) AS pair_count,
    MIN(similarity_score) AS min_score,
    MAX(similarity_score) AS max_score,
    ROUND(AVG(similarity_score), 4) AS avg_score
FROM er_pair_proposals
WHERE snapshot_id = 'crm-snap-v1'
GROUP BY tenant_id, pair_decision
ORDER BY tenant_id, pair_decision;
```

**Cần thêm mẫu số của candidate generation.** Số cặp được chấm chỉ là số cặp đã qua blocking. Nếu một rule blocking bỏ mọi cặp xuyên tên viết tắt, classifier có thể không tạo ra false negative **trong các cặp nó đã chấm**, nhưng toàn hệ thống vẫn bỏ sót thực thể. Việc ước lượng recall cần ground truth và kiểm tra những cặp **không được sinh ra**, không chỉ profiling `er_pair_proposals`.

### 8.3. Không cộng nhầm các nguồn bằng chứng giống nhau

Một cặp có thể cùng email và cùng domain, nhưng hai feature đó **không độc lập**; cũng như cùng số điện thoại và cùng địa chỉ đăng ký có thể do một hộ gia đình. Khi đánh giá điểm, cần kiểm tra:

- Nguồn tính năng có được xác minh hay chỉ do người dùng tự khai?
- Các feature có liên quan/cùng nguồn, làm mô hình “đếm hai lần” một tín hiệu không?
- Email/phone có bị tái sử dụng qua thời gian không?
- Một thuộc tính có tần suất rất cao ở nhiều record (hot key) không?
- Dữ liệu được canonical hóa bằng policy/Unicode/phone parsing version nào?

Đây là vấn đề **chất lượng bằng chứng cho cạnh**, không thể sửa chỉ bằng một phép `GROUP BY`.

## 9. PostgreSQL: thành phần liên thông — phép chẩn đoán nguy cơ

Đoạn sau tạo bảng tạm `er_naive_components` theo thuật toán connected components trên những cặp được **đề xuất liên kết**, điểm ít nhất 0,90. Đây là **baseline cố tình chưa áp cannot-link** để nhìn thấy lỗi chain. **Không được công bố bảng này làm bản đồ thực thể được xác minh.**

```sql
-- PostgreSQL, chạy sau phần CREATE TABLE/INSERT ở mục 8.
-- Chỉ dùng cho dataset thử nhỏ, một snapshot đã chốt.
CREATE TEMP TABLE er_naive_components AS
WITH RECURSIVE
scoped_records AS (
    SELECT snapshot_id, tenant_id, record_version_id
    FROM er_record_versions
    WHERE snapshot_id = 'crm-snap-v1'
),
selected_edges AS (
    SELECT
        p.snapshot_id, p.tenant_id,
        p.left_record_version_id,
        p.right_record_version_id
    FROM er_pair_proposals AS p
    JOIN scoped_records AS l
      ON l.snapshot_id = p.snapshot_id
     AND l.tenant_id = p.tenant_id
     AND l.record_version_id = p.left_record_version_id
    JOIN scoped_records AS r
      ON r.snapshot_id = p.snapshot_id
     AND r.tenant_id = p.tenant_id
     AND r.record_version_id = p.right_record_version_id
    WHERE p.snapshot_id = 'crm-snap-v1'
      AND p.pair_decision = 'PROPOSED_LINK'
      AND p.similarity_score >= 0.90000
),
undirected AS (
    SELECT snapshot_id, tenant_id,
           left_record_version_id AS src,
           right_record_version_id AS dst
    FROM selected_edges
    UNION
    SELECT snapshot_id, tenant_id,
           right_record_version_id AS src,
           left_record_version_id AS dst
    FROM selected_edges
),
reach (snapshot_id, tenant_id, seed, member) AS (
    SELECT snapshot_id, tenant_id,
           record_version_id, record_version_id
    FROM scoped_records
    UNION
    SELECT r.snapshot_id, r.tenant_id, r.seed, e.dst
    FROM reach AS r
    JOIN undirected AS e
      ON e.snapshot_id = r.snapshot_id
     AND e.tenant_id = r.tenant_id
     AND e.src = r.member
)
SELECT snapshot_id, tenant_id,
       member AS record_version_id,
       MIN(seed) AS proposed_component_id
FROM reach
GROUP BY snapshot_id, tenant_id, member;

SELECT *
FROM er_naive_components
ORDER BY tenant_id, proposed_component_id, record_version_id;
```

**Dự kiến trên dữ liệu mẫu:**

| Tenant | Record | Component ID dạng baseline | Vì sao? |
| --- | --- | --- | --- |
| T1 | A | A | Đỉnh bắt đầu |
| T1 | B | A | Cạnh A–B |
| T1 | C | A | Đường đi A–B–C, **dù cannot-link A–C** |
| T1 | E | E | Không có cạnh đã chọn |
| T2 | D | D | Tenant khác, không có cạnh |

**Phần quan trọng của query:**

1. `scoped_records` xác định **tập đỉnh** trước. Nếu chỉ lấy đỉnh có cạnh sẽ bỏ sót các singleton như E và D.
2. `selected_edges` yêu cầu cả hai đầu tồn tại **trong cùng tenant và snapshot**; không nối bằng record ID trùng ngẫu nhiên ở scope khác.
3. `undirected` tạo hai chiều vì quan hệ ứng viên đồng nhất thực thể được coi là **vô hướng** (điểm cặp không có chiều).
4. `reach` dùng `UNION` (distinct), không dùng `UNION ALL` trên vòng đi-về vô hạn. Mỗi cặp `(seed, member)` chỉ được sinh một lần về mặt logic.
5. `MIN(seed)` chỉ là nhãn component **dựa trên ordering chuỗi của database** để trình bày; không phải entity ID bền vững. Khi thêm/bớt record, nhãn component có thể đổi.
6. Reachability theo từng seed có thể tốn chi phí **rất lớn**: với component `n` đỉnh, có tới `n²` cặp `(seed,member)` trong CTE. Không dùng query này cho hàng triệu hồ sơ, đặc biệt khi dữ liệu có siêu cluster. Với production, cân nhắc giải thuật phân tán, batch graph processing hoặc incremental union-find kèm kiểm tra ràng buộc.

**Lý do không publish:** Truy vấn cố ý bỏ qua `er_cannot_links` và kiểm tra verified ID, nên **A, B, C bị gộp sai** thành cùng component. Nó giúp người học **nhìn thấy hậu quả của bắc cầu**, không phải một cơ chế entity resolution hoàn chỉnh.

### 9.1. Phát hiện cannot-link bị vi phạm **sau** khi dựng component

```sql
SELECT
    c.snapshot_id,
    c.tenant_id,
    l.proposed_component_id,
    c.left_record_version_id,
    c.right_record_version_id,
    c.constraint_rule_id,
    c.evidence_ref
FROM er_cannot_links AS c
JOIN er_naive_components AS l
  ON l.snapshot_id = c.snapshot_id
 AND l.tenant_id = c.tenant_id
 AND l.record_version_id = c.left_record_version_id
JOIN er_naive_components AS r
  ON r.snapshot_id = c.snapshot_id
 AND r.tenant_id = c.tenant_id
 AND r.record_version_id = c.right_record_version_id
WHERE c.snapshot_id = 'crm-snap-v1'
  AND c.constraint_state = 'ACTIVE'
  AND l.proposed_component_id = r.proposed_component_id
ORDER BY c.tenant_id, l.proposed_component_id;
```

Kết quả dự kiến: một dòng **A–C trong component A của T1**. Đây là **vi phạm ràng buộc của cluster đề xuất**, không phải bằng chứng rằng A hoặc C là bản ghi sai. Cần tìm các cạnh nối tạo đường đi A–B–C, review cạnh và quyết định gộp.

**Không chỉ kiểm tra cannot-link có cạnh dương trực tiếp.** Trong ví dụ `pair_decision(A,C)='SCORED_NEGATIVE'` nên nếu chỉ scan những cạnh `PROPOSED_LINK`, kiểm tra sai sẽ không bao giờ gặp A–C. Ràng buộc phải được kiểm tra ở **mọi cặp thành viên trong cùng component**, kể cả khi không có cạnh dương trực tiếp.

### 9.2. Phát hiện một component chứa nhiều định danh mạnh

```sql
WITH verified AS (
    SELECT
        m.snapshot_id,
        m.tenant_id,
        m.proposed_component_id,
        r.verified_id_type,
        COUNT(DISTINCT r.verified_id_key)
            AS distinct_verified_ids,
        ARRAY_AGG(
            DISTINCT r.record_version_id
        ) AS evidence_record_refs
    FROM er_naive_components AS m
    JOIN er_record_versions AS r
      ON r.snapshot_id = m.snapshot_id
     AND r.tenant_id = m.tenant_id
     AND r.record_version_id = m.record_version_id
    WHERE m.snapshot_id = 'crm-snap-v1'
      AND r.verification_state = 'VERIFIED'
      AND r.verified_id_type IS NOT NULL
      AND r.verified_id_key IS NOT NULL
    GROUP BY
        m.snapshot_id, m.tenant_id,
        m.proposed_component_id, r.verified_id_type
)
SELECT *
FROM verified
WHERE distinct_verified_ids > 1
ORDER BY tenant_id, proposed_component_id, verified_id_type;
```

Ví dụ trả component A của T1, loại `PERSON_ID_VN` có **hai giá trị đã xác minh**. Việc query nhóm theo `verified_id_type` tránh coi **hai loại ID khác nhau** là tự động mâu thuẫn. Trong production còn cần định nghĩa **jurisdiction, recorded/valid time, quy tắc cấp lại ID** và nguồn xác minh, vì hai giá trị khác nhau vẫn có thể là lịch sử hợp lệ.

**Giới hạn của `COUNT(DISTINCT)`:** PostgreSQL bỏ qua `NULL`. Thành viên B chưa có ID không làm giảm mâu thuẫn A–C; số nhóm có ID thiếu cần đo riêng để không dùng kết quả “không xung đột” như bằng chứng đầy đủ.

### 9.3. Đếm nhóm, kích thước và số cặp ngụ ý

```sql
WITH sizes AS (
    SELECT snapshot_id, tenant_id,
           proposed_component_id,
           COUNT(*)::bigint AS member_count
    FROM er_naive_components
    WHERE snapshot_id = 'crm-snap-v1'
    GROUP BY snapshot_id, tenant_id, proposed_component_id
)
SELECT
    tenant_id,
    COUNT(*) AS component_count,
    COALESCE(SUM(member_count), 0) AS record_count,
    COUNT(*) FILTER (
        WHERE member_count >= 2
    ) AS multi_member_component_count,
    COALESCE(SUM(member_count) FILTER (
        WHERE member_count >= 2
    ), 0) AS records_in_multi_member_components,
    COALESCE(MAX(member_count), 0) AS max_component_size,
    COALESCE(
        SUM(member_count * (member_count - 1) / 2), 0
    ) AS implied_same_entity_pair_count
FROM sizes
GROUP BY tenant_id
ORDER BY tenant_id;
```

Với T1, naive component `{A,B,C}` có kích thước 3 và ngụ ý **3 cặp cùng thực thể** (`A–B`, `B–C`, `A–C`), dù chỉ có **hai cạnh dương được chọn** và **cặp A–C bị chặn bởi policy**. Đó là ví dụ trực tiếp vì sao đếm **positive_edge_count** không đủ để ước lượng tác hại của false merge.

### 9.4. Profiling cạnh có thể là “điểm nối mảnh”

Một phép ưu tiên review đơn giản là đếm số cạnh dương chạm vào mỗi đỉnh:

```sql
WITH positives AS (
    SELECT snapshot_id, tenant_id,
           left_record_version_id AS left_id,
           right_record_version_id AS right_id
    FROM er_pair_proposals
    WHERE snapshot_id = 'crm-snap-v1'
      AND pair_decision = 'PROPOSED_LINK'
      AND similarity_score >= 0.90000
),
endpoints AS (
    SELECT tenant_id, left_id AS record_version_id
    FROM positives
    UNION ALL
    SELECT tenant_id, right_id AS record_version_id
    FROM positives
)
SELECT
    tenant_id, record_version_id,
    COUNT(*) AS positive_degree
FROM endpoints
GROUP BY tenant_id, record_version_id
ORDER BY tenant_id, positive_degree DESC, record_version_id;
```

Trong ví dụ B có degree 2 và A/C có degree 1. **Degree cao không chứng minh B là bridge graph-theoretic hoặc bản ghi sai**. Muốn biết cạnh nào là bridge thật, cần phân tích kết nối trước/sau khi bỏ cạnh trong cùng snapshot, hoặc dùng thuật toán graph dành riêng cho bridge/articulation points. Đối với cluster lớn, hãy kết hợp **độ tin cậy bằng chứng** và **số phần tử có thể bị nhập**, không chỉ degree.

## 10. Chiến lược gộp nhóm có kiểm soát

Một pipeline entity resolution có thể:

```mermaid
flowchart TD
    A["Record versions + source snapshot"] --> B["Blocking + feature profiling"]
    B --> C["Pair score + evidence + model version"]
    C --> D["Proposed pair decisions"]
    D --> E["Must-link / cannot-link & identity constraints"]
    E --> F["Constrained clustering proposal"]
    F --> G{"Cluster validation"}
    G -->|"Contradiction / weak bridge"| H["REVIEW_REQUIRED + evidence"]
    G -->|"Satisfied constraints"| I["PROPOSED clusters"]
    I --> J{"Publish approval / purpose?"}
    J -->|"Approved"| K["Versioned entity membership"]
    J -->|"Not ready"| H
    H --> L["Reviewer decision + corrections"]
    L --> M["Recompute / split / merge with new version"]
    M --> G
    K --> N["DQ metrics + monitoring + lineage"]
```

### 10.1. Thứ tự kiểm tra trước một phép gộp

Khi có cạnh đề xuất `(u,v)`, không merge ngay:

1. Xác định **cùng snapshot, tenant, entity type, grain và ngữ cảnh**.
2. Kiểm tra hai record versions và **score/model evidence** còn hiệu lực.
3. Xác định thành viên hiện tại của `C_u` và `C_v`. Nếu cùng cluster, ghi edge theo mục đích nhưng không merge lại.
4. Kiểm tra tất cả **cannot-link xuyên hai cluster**; cần truy ngược nguồn chứng cứ khi có mâu thuẫn.
5. Kiểm tra **định danh mạnh** và các invariant không thể cùng tồn tại theo chính sách.
6. Đánh giá **rủi ro bridge, kích thước mới, coverage cặp chưa chấm và tín hiệu yếu**.
7. Nếu bị chặn hoặc chưa đủ căn cứ: trả `BLOCKED_CONSTRAINT` hoặc `NEEDS_REVIEW`, **không** sửa membership.
8. Nếu đủ điều kiện cho đề xuất: merge ở **tầng proposal**, lưu decision + lineage. Publish chỉ khi đạt **chính sách phê duyệt cluster**.

### 10.2. Tại sao chỉ sắp cạnh theo score là chưa tối ưu?

Một thuật toán greedy có thể:

```text
Sắp cạnh giảm dần score:
  A-B = 0,96  => đề xuất gộp {A,B}
  B-C = 0,93  => thử gộp {A,B} và {C}
               => chặn vì cannot-link A-C
Kết quả tạm: {A,B}, {C}
```

Nếu bằng chứng B–C sau này được reviewer xác nhận chắc chắn còn A–B bị phát hiện sai, cấu hình đúng có thể là `{A}` và `{B,C}`. **Greedy chọn A–B trước không chứng minh A–B đúng**. Tập kết quả thay đổi theo thứ tự cạnh và tiêu chí tie-break. Với hệ thống quan trọng, dùng giải pháp tối ưu/ràng buộc và review những vùng mâu thuẫn; đừng coi trình tự xử lý là nguồn sự thật.

### 10.3. Ba hướng xử lý liên kết gián tiếp mơ hồ

| Chiến lược | Cách làm | Trade-off |
| --- | --- | --- |
| **Constrained Union-Find** | Gộp từng cặp sau khi kiểm tra toàn cluster, giữ cannot-link và anchor | Dễ triển khai bản đề xuất; dễ phụ thuộc thứ tự |
| **Complete-link có ngưỡng** | Không gộp nếu một cặp xuyên nhóm thiếu tương đồng đã được đánh giá theo chính sách | Giảm chaining; tốn so sánh, có thể false split |
| **Constrained graph partitioning/correlation clustering** | Tối ưu thỏa/giảm vi phạm trên tập cạnh dương/âm và trọng số | Mạnh hơn nhưng chi phí, thuật toán xấp xỉ, cần giải thích và kiểm định |
| **Human-in-the-loop** | Giữ cạnh/cluster ở trạng thái cần duyệt, xin bằng chứng bổ sung | Chi phí vận hành nhưng an toàn khi hậu quả false merge lớn |

**Không có thuật toán nào xóa bỏ sự cần thiết của policy.** Nếu dữ liệu thiếu bằng chứng mạnh, một hệ thống tốt nên **thừa nhận chưa đủ căn cứ để gộp**, chứ không ép mọi record vào một thực thể duy nhất.

### 10.4. Một ràng buộc “không gộp” chưa đủ nếu áp quá trễ

Nếu đã gộp hàng nghìn record và downstream dùng cluster ID làm khóa, việc phát hiện cannot-link rồi bỏ một cạnh ở bảng `er_pair_proposals` **không tự tách cluster**. Phải:

- Xác định tất cả cluster versions từng sử dụng cạnh đó.
- Recompute membership dưới constraint version mới.
- Cấp mapping cluster IDs/version mới khi chia nhóm.
- Rà soát những output đã aggregate trên cluster cũ và có cần correction hay không.
- Lưu quyết định cũ và lý do revoke; kiểm soát quyền truy cập vào dữ liệu được ghép nhầm.

Đây là lý do không được ghi trực tiếp lên `customer_id` nguồn như thể clustering luôn là chân lý bất biến.

## 11. Java 17+: Union-Find có kiểm tra cannot-link ở cấp cluster

**Union-Find (Disjoint Set Union/DSU)** thường gom các đỉnh được nối bởi cạnh dương rất nhanh nếu chỉ cần thành phần liên thông. Nhưng DSU thuần:

```text
union(A, B);
union(B, C);
=> A, B, C cùng component.
```

Nó **không tự biết** A–C đang bị cấm, hay trong component mới có hai khóa định danh không tương thích. Vì vậy mã Java dưới đây minh họa **constrained union ở cấp nhóm**:

- Nhận danh sách record versions, cạnh đề xuất có điểm và cannot-link.
- Sắp cạnh giảm dần score, có tie-break ổn định để phép chạy thử có thể tái hiện.
- Trước mỗi union, lấy **toàn bộ thành viên hai nhóm**, kiểm tra **mọi cannot-link xuyên nhóm**, rồi kiểm tra verified identity keys theo loại.
- Nếu ràng buộc bị vi phạm, trả **`BLOCKED_CANNOT_LINK`** hoặc **`BLOCKED_VERIFIED_ID`**, **không** gộp.
- Ghi decision cho từng cạnh; kết quả chỉ là **`PROPOSED`**, **không phải cluster chính thức đã được chủ thể xác minh**.

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;

public class ConstrainedEntityClustering {
    record EntityRecord(
        String recordId,
        String tenantId,
        String verifiedIdType,
        String verifiedIdKey,
        boolean identityVerified
    ) {}

    // Bất kể caller đưa A,B hay B,A, biểu diễn một cặp có thứ tự.
    record Pair(String left, String right) {
        static Pair of(String a, String b) {
            Objects.requireNonNull(a);
            Objects.requireNonNull(b);
            if (a.equals(b)) {
                throw new IllegalArgumentException("Self pair");
            }
            return a.compareTo(b) < 0
                ? new Pair(a, b) : new Pair(b, a);
        }
    }

    record CandidateEdge(
        String left,
        String right,
        BigDecimal score,
        String evidenceRef
    ) {}

    record EdgeDecision(
        String left,
        String right,
        BigDecimal score,
        String outcome,
        String reason,
        String evidenceRef
    ) {}

    static final class Clusterer {
        private final Map<String, EntityRecord> records =
            new HashMap<>();
        private final Map<String, String> parent =
            new HashMap<>();
        private final Map<String, TreeSet<String>> members =
            new HashMap<>();
        private final Set<Pair> cannotLinks;

        Clusterer(
            List<EntityRecord> nodes,
            Set<Pair> cannotLinks
        ) {
            this.cannotLinks = Set.copyOf(cannotLinks);
            for (EntityRecord node : nodes) {
                Objects.requireNonNull(node);
                Objects.requireNonNull(node.recordId());
                Objects.requireNonNull(node.tenantId());
                if (records.putIfAbsent(node.recordId(), node)
                        != null) {
                    throw new IllegalArgumentException(
                        "Duplicate qualified record ID"
                    );
                }
                parent.put(node.recordId(), node.recordId());
                TreeSet<String> one = new TreeSet<>();
                one.add(node.recordId());
                members.put(node.recordId(), one);
            }
        }

        String find(String id) {
            String p = parent.get(id);
            if (p == null) {
                throw new IllegalArgumentException(
                    "Unknown record: " + id
                );
            }
            if (!p.equals(id)) {
                p = find(p);
                parent.put(id, p);
            }
            return p;
        }

        boolean hasCannotLink(
            String firstRoot, String secondRoot
        ) {
            for (String a : members.get(firstRoot)) {
                for (String b : members.get(secondRoot)) {
                    if (cannotLinks.contains(Pair.of(a, b))) {
                        return true;
                    }
                }
            }
            return false;
        }

        boolean hasVerifiedIdentityConflict(
            String firstRoot, String secondRoot
        ) {
            // Một loại định danh đã xác minh chỉ được có một key
            // trên toàn cluster, theo contract của bài toán.
            Map<String, Set<String>> keysByType =
                new HashMap<>();
            Set<String> both = new HashSet<>(
                members.get(firstRoot)
            );
            both.addAll(members.get(secondRoot));
            for (String id : both) {
                EntityRecord n = records.get(id);
                if (!n.identityVerified()
                        || n.verifiedIdType() == null
                        || n.verifiedIdKey() == null) {
                    continue;
                }
                keysByType.computeIfAbsent(
                    n.verifiedIdType(),
                    ignored -> new HashSet<>()
                ).add(n.verifiedIdKey());
            }
            return keysByType.values().stream()
                .anyMatch(keys -> keys.size() > 1);
        }

        void union(String firstRoot, String secondRoot) {
            // Root theo ID nhỏ hơn để kết quả ví dụ ổn định;
            // đây KHÔNG phải cluster ID bền vững của production.
            String keep = firstRoot.compareTo(secondRoot) <= 0
                ? firstRoot : secondRoot;
            String drop = keep.equals(firstRoot)
                ? secondRoot : firstRoot;
            parent.put(drop, keep);
            members.get(keep).addAll(members.get(drop));
            members.remove(drop);
        }

        EdgeDecision consider(
            CandidateEdge edge, BigDecimal threshold
        ) {
            EntityRecord left = records.get(edge.left());
            EntityRecord right = records.get(edge.right());
            if (left == null || right == null) {
                throw new IllegalArgumentException(
                    "Edge points outside the scoped snapshot"
                );
            }
            if (left.recordId().equals(right.recordId())) {
                return new EdgeDecision(
                    edge.left(), edge.right(), edge.score(),
                    "SKIP_SELF_EDGE", "SAME_RECORD",
                    edge.evidenceRef()
                );
            }
            if (!left.tenantId().equals(right.tenantId())) {
                return new EdgeDecision(
                    edge.left(), edge.right(), edge.score(),
                    "BLOCKED_SCOPE", "CROSS_TENANT",
                    edge.evidenceRef()
                );
            }
            if (edge.score().compareTo(threshold) < 0) {
                return new EdgeDecision(
                    edge.left(), edge.right(), edge.score(),
                    "BELOW_THRESHOLD", "LOW_PAIR_SCORE",
                    edge.evidenceRef()
                );
            }

            String ra = find(edge.left());
            String rb = find(edge.right());
            if (ra.equals(rb)) {
                return new EdgeDecision(
                    edge.left(), edge.right(), edge.score(),
                    "ALREADY_IN_PROPOSAL",
                    "SAME_TENTATIVE_COMPONENT",
                    edge.evidenceRef()
                );
            }
            if (hasCannotLink(ra, rb)) {
                return new EdgeDecision(
                    edge.left(), edge.right(), edge.score(),
                    "BLOCKED_CANNOT_LINK",
                    "CONSTRAINT_IN_COMPONENT_MEMBERS",
                    edge.evidenceRef()
                );
            }
            if (hasVerifiedIdentityConflict(ra, rb)) {
                return new EdgeDecision(
                    edge.left(), edge.right(), edge.score(),
                    "BLOCKED_VERIFIED_ID",
                    "CONFLICTING_AUTHORIZED_IDENTITIES",
                    edge.evidenceRef()
                );
            }

            union(ra, rb);
            return new EdgeDecision(
                edge.left(), edge.right(), edge.score(),
                "TENTATIVE_MERGE", "NO_CONSTRAINT_CONFLICT",
                edge.evidenceRef()
            );
        }

        List<EdgeDecision> evaluate(
            List<CandidateEdge> candidateEdges,
            BigDecimal threshold
        ) {
            Objects.requireNonNull(threshold);
            List<CandidateEdge> ordered =
                new ArrayList<>(candidateEdges);
            for (CandidateEdge e : ordered) {
                Objects.requireNonNull(e);
                Objects.requireNonNull(e.score());
            }
            ordered.sort(
                Comparator
                    .comparing(
                        CandidateEdge::score,
                        Comparator.reverseOrder()
                    )
                    .thenComparing(e ->
                        Pair.of(e.left(), e.right()).left())
                    .thenComparing(e ->
                        Pair.of(e.left(), e.right()).right())
            );
            List<EdgeDecision> results = new ArrayList<>();
            for (CandidateEdge edge : ordered) {
                results.add(consider(edge, threshold));
            }
            return List.copyOf(results);
        }

        Map<String, List<String>> proposedClusters() {
            Map<String, List<String>> groups =
                new TreeMap<>();
            for (String id : records.keySet()) {
                groups.computeIfAbsent(
                    find(id), ignored -> new ArrayList<>()
                ).add(id);
            }
            for (List<String> group : groups.values()) {
                group.sort(String::compareTo);
            }
            return groups;
        }
    }

    public static void main(String[] args) {
        List<EntityRecord> nodes = List.of(
            new EntityRecord(
                "A", "T1", "PERSON_ID_VN", "ID-001", true
            ),
            new EntityRecord(
                "B", "T1", null, null, false
            ),
            new EntityRecord(
                "C", "T1", "PERSON_ID_VN", "ID-002", true
            ),
            new EntityRecord(
                "E", "T1", null, null, false
            ),
            new EntityRecord(
                "D", "T2", null, null, false
            )
        );
        Set<Pair> cannot = Set.of(Pair.of("A", "C"));
        List<CandidateEdge> candidates = List.of(
            new CandidateEdge(
                "A", "B", new BigDecimal("0.96"), "edge-A-B"
            ),
            new CandidateEdge(
                "B", "C", new BigDecimal("0.93"), "edge-B-C"
            ),
            new CandidateEdge(
                "A", "C", new BigDecimal("0.08"), "edge-A-C"
            )
        );

        Clusterer c = new Clusterer(nodes, cannot);
        List<EdgeDecision> decisions = c.evaluate(
            candidates, new BigDecimal("0.90")
        );
        decisions.forEach(d -> System.out.println(
            d.left() + "-" + d.right()
                + ": " + d.outcome()
                + " (" + d.reason() + ")"
        ));
        System.out.println(c.proposedClusters());

        // A-B: TENTATIVE_MERGE
        // B-C: BLOCKED_CANNOT_LINK
        // A-C: BELOW_THRESHOLD
        // Proposal: {A=[A, B], C=[C], D=[D], E=[E]}
        // Chưa phải quyết định định danh được phê duyệt.
    }
}
```

### 11.1. Cách đọc mã Java

1. `Pair.of` chuẩn hóa cặp vô hướng để `cannot-link(A,C)` vẫn được phát hiện khi thử nhập cluster qua một cạnh B–C. Một record ID phải là **qualified unique ID** trên tập đưa vào; ví dụ dùng A/B/C vì scope rất nhỏ.
2. `members` giữ **toàn bộ thành viên** theo root. Khi xét merge, `hasCannotLink` duyệt **mọi cặp xuyên hai nhóm**, không chỉ hai node của `CandidateEdge`.
3. `hasVerifiedIdentityConflict` kiểm tra các **ID đã xác minh cùng loại**. Trong bài mô phỏng, hai khóa khác nhau của cùng một loại là không tương thích. Production còn cần jurisdiction, thời gian cấp lại, lịch sử sửa ID và nguồn có thẩm quyền.
4. `union` chỉ diễn ra sau khi hai kiểm tra ràng buộc đạt. Nếu có cannot-link, nhóm vẫn tách; cạnh bị chặn vẫn được ghi decision để reviewer xem.
5. Thứ tự giảm điểm và tie-break theo cặp là **cách tái hiện deterministic**, không bảo đảm tối ưu toàn cục. `A–B` được xét trước `B–C` vì 0,96 lớn hơn 0,93; điều đó **không chứng minh A–B đúng hơn về mặt nghiệp vụ**.
6. `proposedClusters` hiển thị membership tạm. Nó không tạo entity ID chính thức, không sửa bản ghi nguồn, không merge tài khoản hoặc quyền.
7. `BigDecimal` tránh sai lệch hiển thị điểm do `double` trong ví dụ, nhưng điểm mô hình vẫn phải ghi **score kind, model version và calibration**. Số 0,96 không tự là xác suất đã hiệu chỉnh.
8. Đây là **ví dụ chạy trên một tập nhỏ**. Lưu `TreeSet` thành viên và dò mọi cặp xuyên nhóm khiến mỗi lần merge có thể tốn `O(|C_1|\cdot|C_2|)` hoặc hơn. Với hàng triệu node, cần index cannot-link theo root, quản lý aggregate constraints/inverted IDs, batching, streaming state hoặc thuật toán phân tán có kiểm chứng.

### 11.2. Những kiểm tra production còn thiếu trong ví dụ

Mã được cố ý giữ đơn giản, không giải quyết tất cả các bài toán:

- **Không có must-link precedence.** Nếu có must-link mâu thuẫn cannot-link, phải trả `CONSTRAINT_CONFLICT` và chuyển owner, không âm thầm nhập.
- **Không phân biệt thời gian và nguồn của negative evidence.** `Set<Pair>` chứa cannot-link đã được xác nhận hợp lệ trong snapshot; production phải lọc theo valid/recorded time và rule version.
- **Không đánh giá complete-link giữa tất cả thành viên.** Điểm cao ở cạnh B–C không loại trừ điểm A–C rất thấp; ví dụ vẫn giữ A–B như đề xuất, còn review toàn nhóm là trách nhiệm lớp sau.
- **Không có persist transaction/outbox.** Khi ghi result, membership, edge evidence và review ticket, cần tính nguyên tử hoặc khả năng hồi phục.
- **Không có incremental split.** Union-Find dễ thêm liên kết nhưng không tự tách thành phần sau khi thu hồi một cạnh; phải rebuild vùng ảnh hưởng hoặc dùng cấu trúc dữ liệu/giải thuật chuyên dụng.
- **Không xác minh chất lượng blocking.** Cặp thật có thể chưa từng được tạo nên bộ cluster sẽ có false split.
- **Không xử lý score bị thiếu, model drift và feature bias.** Thí dụ chỉ giả định mọi candidate score là số `0≤s≤1` đáng dùng.

**Quy tắc quan trọng:** Kết quả Java là **tầng đề xuất có kiểm soát**. Nếu mục tiêu là hợp nhất hồ sơ pháp lý, số dư hay quyền truy cập, vẫn cần quy trình xác minh và phê duyệt phù hợp.

## 12. Bằng chứng để giải quyết một cạnh nối sai

Khi B–C bị chặn trong ví dụ, reviewer cần trả lời:

1. **Nguồn nào tạo cạnh B–C?** Phone của B đến từ đâu, khi nào được xác minh, có bị tái sử dụng?
2. **B có thật sự cùng người A?** Email có xác minh ownership không; thời gian xác minh trùng với thời gian record?
3. **A/C khác ID có phải khác người theo đúng contract?** Cùng loại ID và khu vực; có sự kiện cấp lại giấy tờ hay correction không?
4. **B có đang là bản ghi “hỗn hợp” không?** Một khách hàng dùng email A nhưng số điện thoại của C; một source row có thể chứa thuộc tính thuộc hai thực thể.
5. **Các cạnh được mô hình chấm theo version nào?** Thay đổi normalization hoặc nguồn feature có làm điểm đổi không?
6. **Ảnh hưởng nếu gộp sai là gì?** Chỉ tăng precision báo cáo hay làm lộ giao dịch và quyền của hai người khác nhau?

### 12.1. Evidence ở cấp cạnh và cấp nhóm

| Evidence | Cấp độ | Nội dung nên có |
| --- | --- | --- |
| `PAIR_SCORE` | Cặp A–B / B–C | Model/calibration, feature IDs, score, decision, timestamp |
| `NEGATIVE_CONSTRAINT` | Cặp A–C | Rule, nguồn đã xác minh, valid time, reviewer nếu cần |
| `CONNECTING_PATH` | Cầu A–B–C | Chuỗi edge refs khiến hai node vào cùng component |
| `CLUSTER_CONFLICT` | Cluster {A,B,C} | Tập member refs, conflict type, mức ảnh hưởng |
| `REVIEW_DECISION` | Ticket | Reviewer, quyết định, lý do, bằng chứng, effective/as-of |
| `CLUSTER_REVISION` | Phiên bản cluster | Membership cũ/mới, split/merge, nguồn correction |
| `DOWNSTREAM_IMPACT` | Bản đồ sử dụng | Datasets/báo cáo đã dùng cluster ID cũ và sửa đổi |

Một JSON minh họa cho lỗi cluster:

```json
{
  "run_id": "er-run-20261210-01",
  "rule_id": "ER.CLUSTER.INDIRECT_LINK_CONSTRAINT_CHECK",
  "rule_version": "1.0.0",
  "scope_type": "CLUSTER_PROPOSAL",
  "snapshot_id": "crm-snap-v1",
  "tenant_id": "T1",
  "proposed_members": ["A", "B", "C"],
  "connecting_path_edges": ["edge-A-B", "edge-B-C"],
  "blocked_pair": ["A", "C"],
  "negative_evidence_ref": "restricted:verified-id-conflict-A-C",
  "reason_codes": [
    "INDIRECT_LINK_BRIDGES_INCOMPATIBLE_IDENTITIES",
    "CANNOT_LINK_VIOLATION"
  ],
  "outcome": "REVIEW_REQUIRED",
  "publication_allowed": false,
  "as_of": "2026-12-10T05:00:00Z",
  "owner": "customer-identity-steward",
  "remediation_state": "OPEN"
}
```

**Điều không nên ghi vào log thông thường:** ảnh giấy tờ, plaintext email, đầy đủ số điện thoại, địa chỉ chi tiết hoặc payload chứa thông tin cá nhân chỉ để “giải thích một cạnh”. Giữ **source refs và feature evidence** tại vùng giới hạn quyền, có thời hạn lưu và audit truy cập theo chính sách.

### 12.2. Khi có hai cạnh đều được người duyệt xác nhận

Nếu reviewer A đã duyệt must-link A–B, reviewer B duyệt must-link B–C, nhưng rule hiện hành có cannot-link A–C, **không được âm thầm coi reviewer sau là đúng**. Cần:

- Xác định hai quyết định có **cùng entity type/tenant/time scope** không.
- Kiểm tra nguồn bằng chứng và độ mạnh của từng constraint.
- Phân loại `CONSTRAINT_CONFLICT`, tạm ngừng publish cluster liên quan.
- Có reviewer có thẩm quyền xử lý xung đột, ghi **decision supersession**.
- Recompute cluster tại version mới; không xóa lịch sử quyết định cũ.

Trong hệ thống có hậu quả cao, một xung đột không giải quyết được nên **để chưa gộp** và gắn trạng thái cần xác minh, thay vì ép chọn một trong hai cách gộp chỉ vì muốn giảm số cluster.

## 13. Gỡ ghép sai: tách cluster, giữ lịch sử và đánh giá lại

Một khi cluster đã được dùng trong sản phẩm dữ liệu, **tách lại hai thực thể** phức tạp hơn việc xóa một cạnh trong bảng pair scores. Có thể đã phát sinh:

- Hồ sơ tổng hợp chung gồm tên, ngày sinh, số điện thoại, địa chỉ từ hai người.
- Lịch sử giao dịch hoặc tương tác chăm sóc khách hàng bị gom vào một timeline.
- Dashboard đếm khách hàng duy nhất, doanh thu theo khách, phân khúc marketing bị sai.
- Quy trình phê duyệt/quyền xem thông tin dựa trên entity ID cũ.
- Chỉ mục tìm kiếm, cache, hệ thống bên ngoài lưu cluster ID và không tự nhận biết split.

Vì thế **entity clustering phải có bản đồ lịch sử**, và cluster ID phải được xem là **kết quả phiên bản hóa**, không phải mã định danh bất biến của một cá nhân trong mọi hoàn cảnh.

### 13.1. Minh họa vòng đời cụm bị ghép sai

```text
Run R1, snapshot S1, policy P1
    cluster CL-100 v1 = {A, B, C}
    decision = AUTO_PUBLISHED   [sai vì A cannot-link C]

Run R2, snapshot S1, policy P2, corrected constraint:
    CL-100 v1 -> REVOKED
    new cluster CL-201 v1 = {A, B} [PROPOSED/REVIEWED tùy bằng chứng]
    new cluster CL-202 v1 = {C}    [PROPOSED/REVIEWED tùy bằng chứng]

Lineage:
    CL-100 v1 --SPLIT_INTO--> CL-201 v1
    CL-100 v1 --SPLIT_INTO--> CL-202 v1

Downstream:
    snapshot S1_old => superseded, preserved for audit
    snapshot S1_corrected => new publication with impact notes
```

**Lưu ý:** Đề xuất `{A,B}` không tự thành sự thật chỉ vì cạnh A–B có 0,96. Nếu reviewer chưa đủ căn cứ, cách xử lý an toàn có thể là **{A}, {B}, {C}** hoặc B ở trạng thái chưa gán thực thể. Mục tiêu **không phải ép còn ít cluster nhất** mà là tránh hợp nhất sai.

### 13.2. Nên lưu lịch sử split/merge thế nào?

| Đối tượng | Metadata cần có |
| --- | --- |
| `clustering_run` | `run_id`, snapshot, `as_of`, policy/model/normalization versions, trạng thái chạy |
| `cluster_version` | `cluster_version_id`, cluster logical ID, status, effective/recorded time, owner |
| `cluster_membership` | `cluster_version_id`, `record_version_id`, vai trò, trạng thái gán |
| `cluster_decision` | Cạnh/đề xuất/constraint, reason code, score/evidence refs, decision source |
| `cluster_transition` | `from_version_id`, `to_version_id`, `MERGED_INTO`/`SPLIT_INTO`/`REVOKED` |
| `review_case` | Reviewer, quyết định, lý do, thời điểm, quyền phê duyệt |
| `downstream_impact` | Snapshot/báo cáo/quyền đã dùng membership cũ, correction status |

Một bảng membership nên đảm bảo **mỗi record version có tối đa một cluster hiệu lực ở một run và scope** khi nghiệp vụ là gom thực thể theo phân hoạch. Tuy nhiên có những hệ thống dùng **overlapping candidates** (một record có nhiều ứng viên trong giai đoạn review); không được áp ràng buộc một cluster/record lên **bảng candidate** nếu sản phẩm cho phép nhiều phương án. Phân biệt **proposal alternatives** với **published partition**.

### 13.3. Dùng source record version thay vì ID hiển thị

Một khách hàng đổi email có thể làm cạnh matching thay đổi dù vẫn cùng người. Khi dựng lại cluster từ run cũ, không lấy email **hiện tại** làm feature của snapshot quá khứ; cần dùng **record version và feature snapshot** đã có tại `as_of`. Nếu nguồn đã bị xóa hợp lệ theo retention, báo **giới hạn tái hiện** thay vì tạo lại bằng chứng không tồn tại.

### 13.4. Vì sao Union-Find không tự hỗ trợ split?

Union-Find tối ưu để trả lời “hai node đã thuộc cùng component?” và “gộp hai component”. Khi thu hồi cạnh B–C, cấu trúc DSU **không còn thông tin đầy đủ về các cạnh và đường đi cần thiết để đảo riêng một phép union**. Nếu B–C là bridge thì component có thể tách; nếu còn đường nối khác thì không.

Các phương án:

1. **Batch recompute:** giữ source edges/constraints, xây lại clustering từ snapshot và policy version đã chọn.
2. **Local affected-subgraph recompute:** xác định component liên quan, giải lại chỉ trên vùng có ảnh hưởng với biên/điều kiện đầy đủ.
3. **Dynamic graph structure:** cần thiết nếu streaming quy mô lớn có merge/split thường xuyên, nhưng phức tạp hơn.

Đối với phần lớn bài toán dữ liệu chất lượng, **batch recompute có lineage rõ** thường an toàn hơn “tự tách tại chỗ” trên một DSU không lưu lý do merge.

## 14. Quality gates trước khi công bố cluster

Một cluster đề xuất nên đi qua **hai lớp kiểm tra**:

**Lớp 1 — điều kiện cứng:**

- Không vi phạm `cannot-link` đang hiệu lực.
- Không chứa các khóa định danh mạnh không tương thích theo cùng namespace/time scope.
- Không có thành viên thuộc tenant/entity type bị cấm cross-link.
- Không có ràng buộc must-link/cannot-link tự mâu thuẫn chưa được giải quyết.
- Có đủ provenance, record version và rule/model versions để audit.

**Lớp 2 — điều kiện rủi ro theo mục đích sử dụng:**

- Có bao nhiêu cặp nội nhóm **chưa được chấm điểm**?
- Điểm nội nhóm thấp nhất, điểm cặp bridge, số feature độc lập xác minh được?
- Kích thước mới tăng bao nhiêu lần so với nhóm trước?
- Có “hot key” như số tổng đài/địa chỉ tập thể làm cầu nối không?
- Cụm có nhiều nguồn nhưng không có anchor đã xác minh không?
- Có đánh giá pairwise precision/false merge trên tập nhãn phù hợp không?
- Reviewer đã giải quyết các cạnh bị chặn và những mâu thuẫn quan trọng chưa?

**Không được đặt một `confidence=0.99` duy nhất cho cluster nếu không định nghĩa cách tính.** Có thể dùng `min pair similarity`, `average pair similarity`, `positive edge support` hoặc mô hình cluster-level, nhưng các chỉ số có ý nghĩa và hạn chế khác nhau. Đặc biệt, một cặp cannot-link không được xóa chỉ vì average score cao.

### 14.1. Pseudocode cho quality gate

```text
for each proposed_cluster:
    if source_snapshot_not_finalized:
        outcome = INDETERMINATE_REFERENCE
    else if has_scope_violation:
        outcome = BLOCKED_SCOPE
    else if has_active_cannot_link_inside_cluster:
        outcome = BLOCKED_CONSTRAINT
    else if has_conflicting_verified_identity:
        outcome = BLOCKED_VERIFIED_ID
    else if has_unresolved_must_link_conflict:
        outcome = CONSTRAINT_CONFLICT
    else if high_risk_bridge_or_low_pair_coverage:
        outcome = REVIEW_REQUIRED
    else:
        outcome = PROPOSED_FOR_APPROVAL

publish only if:
    approved_by_applicable_policy
    AND evidence_ready
    AND quality_checks_finalized
```

Mã giả không ngụ ý rằng mọi cluster phải có **bằng chứng trực tiếp giữa mọi cặp**; điều đó có thể bất khả thi ở quy mô lớn. Thay vào đó cần **quy tắc rõ ràng về độ bao phủ và xử lý cặp chưa được xét**, cân bằng chi phí với mức rủi ro.

## 15. SQL: đánh giá kết quả kiểm định trên các cặp có nhãn

Giả sử một run clustering đã lưu:

```text
er_published_memberships(
    run_id,
    snapshot_id,
    tenant_id,
    record_version_id,
    cluster_version_id
)

er_pair_ground_truth(
    review_set_id,
    snapshot_id,
    tenant_id,
    left_record_version_id,
    right_record_version_id,
    gold_label   -- SAME / DIFFERENT / UNCERTAIN
)
```

**Điều kiện đầu vào:** Mỗi record thuộc đúng một cluster đã được chọn cho `run_id` và `snapshot_id`. Ground truth do reviewer đủ quyền phê duyệt, theo cùng **entity type, tenant, phiên bản và scope**, không chỉ dựa vào điểm mô hình. Các cặp `UNCERTAIN` không được biến thành false match hoặc true non-match.

```sql
WITH labeled AS (
    SELECT
        g.tenant_id,
        g.left_record_version_id,
        g.right_record_version_id,
        g.gold_label,
        (l.cluster_version_id = r.cluster_version_id)
            AS predicted_same_entity
    FROM er_pair_ground_truth AS g
    JOIN er_published_memberships AS l
      ON l.snapshot_id = g.snapshot_id
     AND l.tenant_id = g.tenant_id
     AND l.record_version_id = g.left_record_version_id
     AND l.run_id = 'er-run-20261210-01'
    JOIN er_published_memberships AS r
      ON r.snapshot_id = g.snapshot_id
     AND r.tenant_id = g.tenant_id
     AND r.record_version_id = g.right_record_version_id
     AND r.run_id = l.run_id
    WHERE g.review_set_id = 'review-set-v1'
      AND g.snapshot_id = 'crm-snap-v1'
      AND g.gold_label IN ('SAME', 'DIFFERENT')
),
metrics AS (
    SELECT
        COUNT(*) AS reviewed_pairs,
        COUNT(*) FILTER (
            WHERE gold_label = 'SAME'
              AND predicted_same_entity
        ) AS true_positive,
        COUNT(*) FILTER (
            WHERE gold_label = 'DIFFERENT'
              AND predicted_same_entity
        ) AS false_positive,
        COUNT(*) FILTER (
            WHERE gold_label = 'SAME'
              AND NOT predicted_same_entity
        ) AS false_negative,
        COUNT(*) FILTER (
            WHERE gold_label = 'DIFFERENT'
              AND NOT predicted_same_entity
        ) AS true_negative
    FROM labeled
)
SELECT *,
    ROUND(
        100.0 * true_positive
        / NULLIF(true_positive + false_positive, 0), 2
    ) AS pairwise_precision_pct_on_reviewed_pairs,
    ROUND(
        100.0 * true_positive
        / NULLIF(true_positive + false_negative, 0), 2
    ) AS pairwise_recall_pct_on_reviewed_pairs
FROM metrics;
```

**Cách hiểu đúng:** Hai tỷ lệ chỉ đánh giá **những cặp trong tập được review** và được nối membership ở hai đầu; không tự đại diện cho mọi cặp trong toàn snapshot. Nếu review tập trung vào các cạnh có score cao, kết quả có thể bị **selection bias**. Đồng thời, các cặp bị thiếu membership sẽ bị `INNER JOIN` loại khỏi `labeled`, nên cần đếm **label coverage** của `review_set` riêng để tránh báo kết quả đẹp nhờ loại bỏ cặp khó.

### 15.1. False merge có thể vượt xa số cạnh mô hình sai

Giả sử hai thực thể thật có nhóm 4 bản ghi và 6 bản ghi. Nếu đúng thì số cặp cùng nhóm là:

\[
\binom42+\binom62=6+15=21.
\]

Một cạnh bridge sai nhập hai nhóm thành cluster 10 bản ghi:

\[
\binom{10}{2}=45.
\]

Số cặp **xuyên hai thực thể khác nhau** bị hệ thống ngụ ý cùng nhau:

\[
45-21=24=4\times6.
\]

**Chỉ một cạnh gộp sai có thể tạo 24 cặp cùng thực thể giả** trong ví dụ. Với hai cụm 100 và 200 hồ sơ, một bridge sai tạo **20.000 cặp xuyên nhóm**. Đây là lý do cần đo và ưu tiên kiểm soát **false merge ở cấp cluster**, không chỉ accuracy của mô hình trên từng cạnh.

### 15.2. Metric điều tra xung đột cần có mẫu số rõ

Một dashboard cho mỗi run nên báo:

```text
run_id, snapshot_id, tenant_id, entity_type,
expected_record_versions, eligible_record_versions,
candidate_pair_count, scored_pair_count,
proposed_link_count, blocked_link_count,
cannot_link_count, cannot_link_violation_count,
verified_identity_conflict_cluster_count,
proposed_cluster_count, approved_cluster_count,
largest_cluster_size, bridge_review_count,
membership_changed_count, unresolved_review_cases,
pair_model_version, clustering_policy_version,
as_of, publication_status
```

Ví dụ các tỷ lệ:

\[
\text{Scored-pair coverage}=
\frac{\#\text{pairs scored}}{\#\text{candidate pairs}},
\]

\[
\text{Proposal review share}=
\frac{\#\text{proposed clusters requiring review}}
{\#\text{proposed clusters}},
\]

\[
\text{Cannot-link violation rate}=
\frac{\#\text{active cannot-link pairs within published clusters}}
{\#\text{active cannot-link pairs whose endpoints are in scope}}.
\]

Đây là **các chỉ số riêng**; `scored-pair coverage` không đo recall của blocking vì mẫu số chỉ gồm cặp ứng viên đã được sinh ra. Một source mới có ít cặp được sinh có thể làm candidate pair count giảm, nhưng **không có nghĩa dữ liệu sạch hơn**.

Với mẫu số bằng 0, để tỷ lệ là **`NULL`/không xác định** và hiển thị số đếm. Đối với cannot-link là **ràng buộc cứng**, ngay cả **một vi phạm** trong cluster sắp publish cũng có thể yêu cầu chặn, không chờ tỷ lệ vượt một ngưỡng tổng.

## 16. Vận hành và quản trị đối sánh thực thể

### 16.1. Tổ chức quy trình review

Một hồ sơ review nên được xếp theo **mức ảnh hưởng và bằng chứng**, không chỉ theo score:

| Ưu tiên | Tình huống | Lý do |
| --- | --- | --- |
| Khẩn | Cluster đã publish chứa cannot-link hoặc xung đột ID mạnh | Có thể làm lộ dữ liệu/nghĩa vụ bị gán nhầm |
| Cao | Cạnh bridge nối hai cluster lớn, cùng phone/hot key, không có ID mạnh | Một cạnh có thể ảnh hưởng hàng nghìn hồ sơ |
| Cao | Reviewer cũ và mới quyết định trái nhau | Cần chủ sở hữu giải quyết conflict |
| Trung bình | Cạnh giữa hai hồ sơ thiếu một số trường, có evidence bổ sung có thể xin được | Chưa đủ căn cứ merge |
| Quan sát | Cluster proposal ổn định, không có ràng buộc xung đột, dữ liệu rủi ro thấp | Có thể lấy mẫu kiểm định theo policy |

**Người duyệt cần xem cả cạnh dương lẫn cạnh âm** và lịch sử record versions; không chỉ xem một màn hình hiển thị hai tên gần giống. Mọi quyết định nên giữ **reviewer/role, nguồn bằng chứng, reason code, thời điểm, phạm vi và hiệu lực**.

### 16.2. Khi nào cần chặn downstream?

- **Hệ thống tài chính, y tế, định danh, quyền truy cập:** không dùng cluster chưa được phê duyệt để gộp số dư, lịch sử khám, quyền truy cập hay hồ sơ cá nhân.
- **Dashboard phân tích:** có thể công bố số khách hàng ước lượng nhưng phải gắn **policy/model version, độ không chắc chắn và cluster status**, không giả định kết quả là số pháp lý.
- **Tìm kiếm ứng viên:** có thể cho nhân viên xem cặp gợi ý với nhãn “có thể trùng” và bằng chứng hạn chế, không tự merge trong master data.
- **Quảng cáo/marketing:** kiểm soát quyền riêng tư và consent; không dùng kết quả ghép sai để mở rộng đối tượng liên lạc mà không có căn cứ.

Kết quả matcher là **suy luận thống kê hoặc rule-based**, còn việc **hợp nhất hồ sơ gốc** là quyết định nghiệp vụ/tuân thủ cần kiểm soát riêng.

### 16.3. Quy trình khắc phục một false merge

```mermaid
flowchart TD
    A["Phát hiện conflict / khiếu nại / kiểm định"] --> B["Đóng băng sử dụng cluster rủi ro"]
    B --> C["Truy xuất snapshot + pair evidence + constraint versions"]
    C --> D["Xác minh cùng entity type, tenant, valid/as-of"]
    D --> E{"Ràng buộc có được xác minh?"}
    E -->|"Chưa"| F["Owner review; không xóa dữ liệu"]
    E -->|"Có false merge"| G["Thu hồi quyết định/cạnh sai với reason"]
    G --> H["Recompute affected subgraph từ record versions"]
    H --> I["Quality gate + reviewer approval"]
    I --> J["Cấp cluster versions và mapping mới"]
    J --> K["Sửa downstream snapshots/cache/analytics cần thiết"]
    K --> L["Giữ lịch sử incident, run và remediation"]
    F --> D
```

**Cần lưu cả kết quả trước và sau.** Ví dụ run R1 tại cutoff 10/12 đã ghép sai thì không xóa vết R1 sau correction ngày 11/12. Ghi `run_id` mới, `snapshot_id`, `supersedes`, root cause, mức ảnh hưởng và khẳng định phiên bản downstream nào đã sửa.

### 16.4. Bảo mật và dữ liệu nhạy cảm

Đối sánh thực thể thường xử lý email, số điện thoại, tên, giấy tờ, địa chỉ. Một merge sai có thể khiến một người **nhìn thấy thông tin của người khác**. Cần:

- Giới hạn **mục đích dùng cluster** theo quyền và chính sách.
- Giữ raw/feature/evidence refs trong kho phân quyền, không log plaintext toàn bộ.
- Phân loại trường dữ liệu, xử lý retention/xóa hợp lệ ở cả edges, clusters, caches, review tickets và downstream.
- Không công khai `verified_id_key` hoặc hồ sơ cá nhân chỉ vì chúng xuất hiện trong phép thử đối sánh.
- Khi phát hiện false merge đã ảnh hưởng quyền xem dữ liệu, chuyển quy trình bảo mật/sự cố phù hợp, không chỉ coi là metric DQ thông thường.

## 17. Những lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Coi A≈B và B≈C là bằng chứng A=C | False merge qua liên kết gián tiếp | Kiểm tra cannot-link/định danh toàn cluster |
| Dùng connected components làm kết quả chính thức | Một edge sai nối hai nhóm lớn | Chỉ baseline; thêm constrained validation/review |
| Chỉ kiểm ràng buộc ở hai đầu cạnh vừa xét | A–C bị cấm vẫn lọt qua cạnh B–C | Kiểm tra xuyên mọi thành viên hai nhóm |
| Coi score 0,95 là xác suất đúng 95% | Hiểu sai confidence | Lưu score kind/calibration và kiểm định |
| Gọi mọi cạnh có score cao là must-link | Ràng buộc cứng dựa trên suy luận sai | Must-link phải có nguồn có thẩm quyền |
| Lấy điện thoại/email làm khóa duy nhất | Gộp hộ gia đình/đầu số dùng chung | Feature có ngữ cảnh, kiểm tra thời hiệu lực |
| Bỏ tenant/namespace khỏi record key | Nối hồ sơ giữa tenant không hợp lệ | Qualified record ID và scope checks |
| Gộp lịch sử nhiều version như nhiều người | False split hoặc false merge | Grain và valid/recorded time |
| Coi không có cạnh A–C là điểm 0 | Phạt sai cặp không được blocking chọn | Tách `UNSCORED` khỏi `NEGATIVE` |
| Dùng điểm trung bình để bỏ qua cannot-link | Che cặp xung đột cứng | Constraint gate trước score aggregate |
| Ưu tiên score rồi gọi kết quả greedy là chân lý | Phụ thuộc thứ tự cạnh | Review và tối ưu theo mục tiêu/constraint |
| Gỡ một cạnh và nghĩ DSU tự tách | Membership cũ vẫn chứa hai nhóm | Recompute, versioned split |
| Dùng cluster ID làm mã pháp lý bất biến | Split/merge gây nhầm downstream | Cluster version + transition lineage |
| Chỉ đo pair model precision trên edge có điểm | Không thấy FP do transitive closure | Đo cluster pairwise precision/recall |
| Mẫu review chỉ gồm trường hợp đã cảnh báo | Evaluation bias | Sampling theo segment/score/size/blocking |
| Cập nhật nguồn hồ sơ trực tiếp khi merge | Mất raw, khó rollback | Master mapping phiên bản, không xóa raw |
| Không quản lý nguồn bằng chứng âm | Cannot-link trở nên lỗi thời/không chứng minh | Rule, evidence, valid time và owner |
| Chỉ công bố số cluster giảm | Chất lượng có thể tệ đi do gộp sai | Kèm false merge, constraints, coverage |
| Không kiểm downstream sau split | Báo cáo/quyền vẫn dùng membership cũ | Impact mapping, correction/invalidations |
| Quên tính singleton | Coverage và cluster count sai | Bao gồm mọi record trong scope |

## 18. Bài tập thực hành

### 18.1. Bộ dữ liệu nhỏ

Trong tenant T1, bốn bản ghi A, B, C, E cần đối sánh theo **PERSON**. A có ID xác minh `P-001`, C có ID xác minh `P-002` cùng loại/namespace/hiệu lực; B/E chưa có ID xác minh. D thuộc tenant T2.

| Cặp | Điểm | Bằng chứng | Trạng thái |
| --- | ---: | --- | --- |
| A–B | 0,96 | Email giống nhau, đã xác minh từ nguồn | Ứng viên dương |
| B–C | 0,93 | Số điện thoại chung và địa chỉ gần giống | Ứng viên dương |
| A–C | 0,08 | Hai ID khác nhau, cùng loại đã xác minh | Cannot-link |
| A–E | Không được sinh | Không qua blocking | UNSCORED |
| C–E | Không được sinh | Không qua blocking | UNSCORED |

Giả sử điểm 0,90 là ngưỡng **đưa cạnh vào proposed graph**, không phải quyết định publish. Những trường hợp nghi ngờ phải có review.

### 18.2. Câu hỏi

1. Vẽ đồ thị cạnh dương và cạnh âm. Thành phần liên thông `A,B,C` của một thuật toán naive có nghĩa là ba hồ sơ **chắc chắn** cùng người không?
2. Từ bảng cạnh, chỉ rõ **cầu nối** có thể khiến ID `P-001` và `P-002` vào cùng cluster. Vì sao thuộc tính điện thoại không phải bằng chứng danh tính tuyệt đối?
3. Nếu chạy `connected components` chỉ với cạnh có điểm từ 0,90 trở lên, hãy liệt kê tất cả component của T1 và T2, **bao gồm singleton**.
4. Trên component `{A,B,C}`, có bao nhiêu **cặp được ngụ ý cùng thực thể**? Bao nhiêu **cạnh dương được chấm**? Vì sao hai con số khác?
5. Với chính sách cannot-link A–C, liệu hệ thống có thể merge `{A,B}` với `{C}` bằng cạnh B–C không? Tại sao kiểm tra chỉ B–C là không đủ?
6. Nếu xét cạnh giảm score, kết quả provisional của constrained union là gì? Có nên coi B cùng người A chắc chắn không? Nếu reviewer chứng minh B thực ra cùng người C thì phải xử lý sao?
7. Nếu A–B và B–C đều bị gắn **must-link** do hai reviewer nhưng A–C có cannot-link mạnh, hệ thống phải làm gì thay vì tự chọn cạnh nào có điểm cao hơn?
8. Viết một truy vấn SQL phát hiện cannot-link vi phạm sau khi tạo `er_naive_components`, trả ID hai đầu, component và evidence ref.
9. Hãy giải thích vì sao `MIN(seed)` trong SQL recursion chỉ là **component label**, không phù hợp làm ID thực thể bất biến trong production.
10. So sánh single-link và complete-link trong trường hợp A–B=0,96; B–C=0,93; A–C=0,08. Nếu dùng ngưỡng 0,90, complete-link có cho nhập ba hồ sơ không?
11. Một candidate pair A–E không được sinh bởi blocking. Có được coi similarity(A,E)=0 không? Làm thế nào đo recall của candidate generation?
12. Hai cluster thật có kích thước 4 và 6. Một bridge sai nhập chúng; tính số **cặp xuyên nhóm** bị ngụ ý cùng thực thể và giải thích vì sao một cạnh có thể gây hại nhiều hơn một pair-level false positive.
13. Một cluster mới có 200 bản ghi, nối từ hai nhóm 100+100 bởi một phone dùng chung. Nêu ít nhất bốn dấu hiệu/ràng buộc cần kiểm trước khi approve.
14. Sau phát hiện false merge ở run R1, bạn có xóa membership lịch sử R1 không? Thiết kế `cluster_version_id`, `SPLIT_INTO`, `supersedes` và danh mục downstream cần sửa.
15. Đề xuất bộ **chỉ số giám sát** cần hiển thị để đánh giá chất lượng đối sánh theo tenant, source, model version, policy version và snapshot.
16. Nếu 100 cặp được reviewer chọn chỉ vì score rất cao đều đúng, có thể kết luận toàn bộ cluster pairwise precision là 100% không? Vì sao?
17. Với dữ liệu y tế, cluster proposal chưa được phê duyệt có được dùng ngay để hiển thị lịch sử khám của một bệnh nhân khác không? Đề xuất chính sách xử lý an toàn.
18. Nếu nguồn được phép xóa dữ liệu theo retention, hệ thống lineage và khả năng replay cần báo gì khi không còn bản raw?

### 18.3. Đáp án định hướng

**Bài 1–5:**

- Cạnh dương là A–B, B–C. Cannot-link là A–C.
- Thành phần liên thông naive của T1 gồm `{A,B,C}` và singleton `{E}`; T2 có `{D}` riêng.
- `{A,B,C}` ngụ ý `\binom32=3` cặp cùng thực thể nhưng chỉ có **hai cạnh dương được đề xuất**. Cặp thứ ba A–C **đang mâu thuẫn**.
- B–C có thể nối C vào nhóm A–B, do đó phải kiểm tra ràng buộc **A–C xuyên cluster**, không chỉ B–C.

**Bài 6–11:**

- Greedy giảm score với cannot-link đã biết cho đề xuất `{A,B}`, `{C}`, `{E}` ở T1 và `{D}` ở T2; cạnh B–C bị chặn. Đây vẫn là **proposal**, không phải sự thật.
- Nếu bằng chứng mới cho thấy B–C đúng và A–B sai, cần thu hồi quyết định cũ, recompute để được phương án như `{A}`, `{B,C}`, `{E}`; lưu revision và owner approval.
- Must-link A–B, must-link B–C và cannot-link A–C không thể cùng đúng trong cùng scope: outcome `CONSTRAINT_CONFLICT`, không tự xóa constraint.
- Complete-link với ngưỡng 0,90 không cho nhập `{A,B}` với `{C}` vì cặp A–C=0,08. `UNSCORED` không đồng nghĩa điểm 0; cần đo coverage và recall của blocking trên ground truth.

**Bài 12–18:**

- Một bridge giữa nhóm 4 và 6 tạo **`4×6=24` cặp khác thực thể bị ngụ ý cùng**. Kích thước cluster có ảnh hưởng tổ hợp `O(n²)` về số cặp, nên false merge phải được đánh giá cấp cluster.
- Với cluster 200, kiểm tra tính duy nhất thực thể theo grain, ràng buộc cannot-link/verified IDs, phone hot key, các cạnh nối yếu, đường đi chứng cứ, phạm vi tenant/source/time, số cặp chưa được chấm và mức ảnh hưởng downstream.
- Không xóa run R1; tạo `cluster_version`/`run_id` mới, liên kết `SPLIT_INTO`/`supersedes`, sửa ảnh hưởng ở mapping, báo cáo, cache, quyền và index.
- 100 cặp điểm cao đều đúng là đánh giá trên **mẫu bị chọn lệch**, không chứng minh các cặp ngụ ý trong cluster đều đúng. Cần tập nhãn đại diện, đo FP/FN và coverage.
- Với dữ liệu nhạy cảm, **không dùng cluster proposal để mở quyền xem hồ sơ**; chờ xác minh/approval hoặc tách riêng người chưa xác định.
- Khi raw đã bị xóa hợp lệ, vẫn có thể lưu metadata lineage được phép nhưng phải hiển thị **evidence expired/replay limited**, không hứa khôi phục đầy đủ.

## Checklist trước khi công bố kết quả gom nhóm

- [ ] Xác định entity type, grain, namespace/tenant, record version và source snapshot.
- [ ] Phân biệt **pair score/proposed edge** với **must-link được xác minh**.
- [ ] Lưu `blocking_rule_version`, `normalization_version`, `pair_model/calibration_version` và clustering policy version.
- [ ] Giữ cạnh âm/cannot-link có bằng chứng, hiệu lực thời gian và quyền phê duyệt.
- [ ] Không dùng thành phần liên thông naive như dữ liệu danh tính đã được chứng thực.
- [ ] Kiểm tra cannot-link **trên mọi cặp thành viên sau merge**, không chỉ cạnh đang xét.
- [ ] Kiểm tra verified identity conflicts theo cùng loại ID, jurisdiction và thời điểm.
- [ ] Tách UNSCORED, NEGATIVE_SCORE, CANNOT_LINK và dữ liệu thiếu, không suy diễn điểm 0.
- [ ] Ưu tiên review các bridge edges, cluster lớn bất thường, hot key và vùng mâu thuẫn.
- [ ] Nếu must-link/cannot-link xung đột, trả `CONSTRAINT_CONFLICT`, không ép thuật toán chọn một.
- [ ] Kiểm tra cluster size, implied pair count, false merge, pairwise metrics, coverage của blocking và reviewer sample bias.
- [ ] Giữ edge/cluster evidence refs, quyền truy cập, retention và audit phù hợp dữ liệu cá nhân.
- [ ] Định nghĩa rõ tình trạng `PROPOSED/REVIEW_REQUIRED/APPROVED/REVOKED` trước khi downstream sử dụng.
- [ ] Không cập nhật/merge raw business ID hoặc cấp quyền từ cluster chưa được duyệt.
- [ ] Có quy trình **split/recompute**, versioned cluster membership, `supersedes` và downstream correction.
- [ ] Khi đánh giá lại, dùng đúng record/reference snapshots theo `as_of`, không thay bằng dữ liệu hiện hành.
- [ ] Báo cả số nhóm, số record, số cạnh bị chặn, ràng buộc vi phạm và số cặp bị ngụ ý cùng thực thể.
- [ ] Giữ kết quả lịch sử và lý do khắc phục; để STEP QA/owner chuyên môn xác minh trước khi đưa vào vận hành nhạy cảm.

## Ghi nhớ

**Gom nhóm thực thể là quyết định cấp toàn nhóm, không chỉ là tập hợp những cặp có điểm cao.** Quan hệ đồng nhất thực thể thật sự có tính bắc cầu, nhưng **kết quả đối sánh từng cặp có thể sai**, nên đường A–B–C không chứng minh A và C là cùng một đối tượng. Một bridge false merge có thể làm hai cluster lớn nhập thành một và tạo rất nhiều **cặp cùng thực thể giả**. Để bảo vệ **DATA_QUALITY**, hãy giữ bản ghi gốc, dùng **must-link/cannot-link có nguồn và hiệu lực**, kiểm tra toàn cluster trước khi nhập, quản lý nhóm **đề xuất–review–phê duyệt** và lưu lịch sử **merge/split** có version. PostgreSQL giúp phát hiện thành phần liên thông rủi ro và bằng chứng xung đột; Java giúp minh họa kiểm tra ràng buộc trước union; còn **nguồn có thẩm quyền, quy tắc đánh giá và khả năng sửa sai có truy vết** mới biến kết quả đối sánh thành dữ liệu đáng tin.



