# Kiểm toán thay đổi đặc tả và truy vết quyết định có ảnh hưởng nghiệp vụ

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao một hệ thống lập trình khai báo vẫn cần kiểm toán thay đổi và truy vết quyết định.
- Phân biệt phiên bản đặc tả, bản phát hành, lần đánh giá và quyết định nghiệp vụ.
- Thiết kế dấu vết kiểm toán cho SQL, Java Stream, bộ luật/constraint, DSL và cấu hình desired state.
- Đánh giá ảnh hưởng của một thay đổi trước khi phát hành bằng kiểm thử, phát lại dữ liệu và so sánh kết quả.
- Bảo vệ tính toàn vẹn, khả năng tái lập và tính riêng tư của dữ liệu kiểm toán.

## 1. Vì sao lập trình khai báo cần kiểm toán?

Lập trình khai báo mô tả kết quả, quy tắc hoặc trạng thái mong muốn. Người viết đặc tả nêu điều kiện và ràng buộc; engine, runtime, bộ truy vấn hoặc controller quyết định cách thực thi. SQL mô tả tập hàng cần lấy, Java Stream mô tả pipeline biến đổi dữ liệu, bộ luật mô tả điều kiện ra quyết định, còn cấu hình desired state mô tả trạng thái hệ thống cần đạt.

Việc không mô tả từng bước xử lý không làm giảm trách nhiệm giải trình. Ngược lại, một thay đổi nhỏ trong đặc tả có thể làm thay đổi nhiều quyết định mà không có một hàm nghiệp vụ riêng nào được sửa. Ví dụ:

- Thêm một điều kiện vào `WHERE` làm một nhóm giao dịch không còn xuất hiện trong kết quả SQL.
- Đổi `filter` trong pipeline Java Stream làm thay đổi tập đối tượng được xử lý.
- Đổi độ ưu tiên hoặc điều kiện mặc định của bộ luật làm một hồ sơ được chấp thuận thay vì chuyển sang kiểm tra thủ công.
- Đổi trường trong manifest desired state khiến controller tạo thêm tài nguyên hoặc thay cấu hình đang chạy.

Những thay đổi này có thể ảnh hưởng doanh thu, quyền truy cập, nghĩa vụ hợp đồng, trải nghiệm khách hàng, chi phí hạ tầng hoặc tuân thủ. Khi có khiếu nại hay sự cố, nhóm vận hành cần trả lời được: quyết định nào đã xảy ra, dựa trên dữ liệu và đặc tả nào, ai đã thay đổi đặc tả, thay đổi được phê duyệt ra sao, engine nào đã đánh giá và kết quả đã tác động đến đâu.

Vì vậy, kiểm toán trong hệ thống khai báo cần bao phủ cả **vòng đời đặc tả** lẫn **từng quyết định được tạo ra từ đặc tả**. Chỉ lưu log ứng dụng hoặc chỉ lưu lịch sử sửa file thường không đủ để nối hai phần này với nhau.

## 2. Những đối tượng cần truy vết

Nên phân biệt bốn đối tượng. Chúng liên quan với nhau nhưng có vòng đời và định danh khác nhau.

| Đối tượng | Ý nghĩa | Thông tin cần lưu |
|---|---|---|
| Đặc tả (specification) | Nội dung khai báo của truy vấn, pipeline, bộ luật, DSL hoặc cấu hình | ID, phiên bản, nội dung bất biến, hash, định dạng, phụ thuộc và chủ sở hữu |
| Bản phát hành (release) | Một phiên bản đặc tả được đưa vào một môi trường cụ thể | Mã phát hành, phiên bản đặc tả, môi trường, thời điểm hiệu lực, người phê duyệt, engine/runtime và cấu hình liên quan |
| Lần đánh giá (evaluation) | Một lần engine áp dụng đặc tả lên đầu vào | ID tương quan, phiên bản được dùng, tham chiếu đầu vào, thời điểm, engine, trạng thái và thời lượng |
| Quyết định (decision) | Kết quả nghiệp vụ của lần đánh giá | ID quyết định, mã kết quả, lý do, luật đã khớp, đối tượng nghiệp vụ và liên kết đến lần đánh giá |

Ví dụ, `discount-policy` phiên bản `3` là một đặc tả. Bản phát hành `rel-2026-041` triển khai phiên bản đó vào môi trường production. Khi đơn hàng `ORD-7842` được đánh giá, hệ thống tạo evaluation `eval-90017` và decision `dec-90017`, trong đó ghi lại luật giảm giá đã khớp và kết quả được trả về. Nhờ vậy, nhóm hỗ trợ có thể truy từ quyết định về đúng bản đặc tả đã tạo ra nó.

Một bản ghi quyết định hữu ích thường có các trường sau:

- `decision_id`: định danh duy nhất, không tái sử dụng.
- `correlation_id` hoặc `trace_id`: liên kết các dịch vụ và sự kiện trong cùng một luồng nghiệp vụ.
- `subject_ref`: mã tham chiếu đến khách hàng, đơn hàng hoặc hồ sơ; ưu tiên mã giả danh thay cho dữ liệu nhận dạng trực tiếp.
- `spec_id`, `spec_version`, `release_id` và `spec_hash`: xác định chính xác nội dung đã được áp dụng.
- `matched_rule_ids` hoặc `reason_codes`: cho biết điều kiện nào dẫn đến kết quả.
- `input_snapshot_ref`: tham chiếu đến ảnh chụp đầu vào hoặc dữ liệu nguồn có thể tái lập, theo chính sách lưu trữ.
- `outcome`: kết quả nghiệp vụ đã chuẩn hóa, chẳng hạn `ELIGIBLE`, `REJECTED` hoặc `REVIEW_REQUIRED`.
- `evaluated_at`, `engine_name`, `engine_version` và `environment`: xác định thời điểm và môi trường đánh giá.

Không phải quyết định nào cũng cần lưu toàn bộ đầu vào. Với dữ liệu cá nhân hoặc bí mật thương mại, hãy lưu tham chiếu, mã băm hoặc tập thuộc tính tối thiểu cần thiết. Khả năng tái lập phải được cân bằng với nguyên tắc tối thiểu hóa dữ liệu và thời hạn lưu trữ.

## 3. Quy trình kiểm toán một thay đổi đặc tả

Một quy trình kiểm soát thay đổi có thể triển khai theo các bước sau.

1. **Thiết lập đường cơ sở.** Đóng gói đặc tả hiện tại thành phiên bản bất biến. Lưu hash nội dung, phụ thuộc, schema đầu vào/đầu ra và phiên bản engine.
2. **Ghi nhận yêu cầu.** Mỗi thay đổi có mã yêu cầu, người đề xuất, mục đích nghiệp vụ, phạm vi ảnh hưởng, thời điểm dự kiến có hiệu lực và người chịu trách nhiệm.
3. **Phân tích khác biệt.** Xem cả khác biệt văn bản lẫn ý nghĩa. Xác định điều kiện, giá trị mặc định, thứ tự ưu tiên, phép nối, kiểu dữ liệu, quyền và tác dụng phụ nào thay đổi.
4. **Đánh giá tác động.** Xác định dịch vụ, nhóm người dùng, dữ liệu, quyết định và chỉ số nghiệp vụ có thể bị ảnh hưởng. Ước lượng quy mô thay đổi trên dữ liệu đại diện.
5. **Kiểm thử và phê duyệt.** Chạy kiểm thử hồi quy, kiểm tra biên, kiểm thử bảo mật và phát lại quyết định mẫu. Ghi kết quả, người xem xét và người phê duyệt.
6. **Phát hành có kiểm soát.** Đưa đúng hash đã duyệt vào môi trường đích. Ghi phiên bản, cấu hình triển khai, thời điểm hiệu lực và người thực hiện.
7. **Theo dõi sau phát hành.** So sánh kết quả thực tế với ngưỡng kỳ vọng, kiểm tra lỗi và độ lệch. Nếu cần, quay về bản phát hành trước hoặc áp dụng thay đổi bù.

Không nên chỉ dựa vào diff của file. Hai đoạn SQL có thể khác cách viết nhưng cùng ngữ nghĩa; ngược lại, chỉ đổi một toán tử `>` thành `>=` đã có thể thay đổi quyết định ở đúng ngưỡng. Diff có ý nghĩa cần chỉ ra điều kiện nào đổi, tập dữ liệu nào bị tác động và kết quả nghiệp vụ nào có thể thay đổi.

### 3.1. Những thay đổi ngữ nghĩa dễ bị bỏ sót

| Thành phần | Thay đổi có vẻ nhỏ | Câu hỏi kiểm toán |
|---|---|---|
| SQL | `INNER JOIN` thành `LEFT JOIN`; thêm `COALESCE`; đổi điều kiện `WHERE` | Số hàng, hàng trùng, giá trị `NULL` và nhóm bị loại có thay đổi không? |
| Java Stream | Đổi thứ tự `filter`/`map`; thêm `distinct`; chuyển sang `parallelStream()` | Kết quả có phụ thuộc thứ tự hoặc trạng thái chia sẻ không? Hàm có tác dụng phụ không? |
| Bộ luật | Đổi độ ưu tiên, luật mặc định hoặc cách xử lý luật cùng khớp | Luật nào thắng? Có trường hợp không luật nào hoặc nhiều luật cùng khớp không? |
| DSL | Đổi toán tử, kiểu dữ liệu, parser hoặc compiler | Cách phân tích và chuyển đổi kiểu có giữ nguyên ngữ nghĩa không? |
| Desired state | Đổi số bản sao, quyền, image hoặc giới hạn tài nguyên | Controller sẽ tạo, sửa, xóa tài nguyên nào? Có gián đoạn dịch vụ không? |

Đặc tả chỉ có thể tái lập quyết định khi các yếu tố liên quan cũng được xác định. Chẳng hạn, cùng một truy vấn SQL có thể cho kết quả khác nếu dữ liệu nguồn thay đổi; cùng một bộ luật có thể cho kết quả khác nếu múi giờ, tỷ giá, bảng tham chiếu hoặc phiên bản engine thay đổi. Vì thế, hash đặc tả là cần thiết nhưng chưa đủ. Cần ghi cả phiên bản dữ liệu/tham chiếu và ngữ cảnh đánh giá có ảnh hưởng đến kết quả.

## 4. Áp dụng kiểm toán theo từng mô hình khai báo

### 4.1. SQL và đặc tả truy vấn

SQL khai báo tập kết quả cần lấy. Optimizer có thể thay đổi kế hoạch thực thi mà vẫn giữ ngữ nghĩa truy vấn; do đó, kiểm toán cần tập trung vào nội dung truy vấn, schema, dữ liệu nguồn và kết quả nghiệp vụ. Kế hoạch thực thi (`EXPLAIN`) hữu ích để phân tích hiệu năng, nhưng không thay thế phiên bản truy vấn hay bằng chứng về dữ liệu đã được đọc.

Ví dụ, chính sách giảm giá áp dụng cho khách hàng thân thiết có đơn hàng từ một triệu đồng:

```sql
SELECT o.order_id
FROM orders AS o
JOIN customers AS c ON c.customer_id = o.customer_id
WHERE c.segment = 'LOYAL'
  AND o.net_amount >= 1000000;
```

Nếu ngưỡng được đổi thành `1200000`, một số đơn hàng trước đây đủ điều kiện sẽ không còn đủ điều kiện. Bản ghi kiểm toán nên nối kết quả truy vấn với `spec_version`, hash truy vấn, phiên bản schema, mốc dữ liệu hoặc snapshot, thời điểm chạy và số hàng trả về. Nếu kết quả được dùng để cấp quyền lợi hay ghi sổ, cần liên kết tiếp đến mã quyết định và giao dịch phát sinh.

Một bảng lưu phiên bản đặc tả có thể được thiết kế như sau (ví dụ dùng kiểu dữ liệu SQL phổ biến; cú pháp chi tiết tùy hệ quản trị):

```sql
CREATE TABLE spec_release (
    spec_id          VARCHAR(120) NOT NULL,
    spec_version     VARCHAR(40)  NOT NULL,
    content_sha256   CHAR(64)     NOT NULL,
    source_ref       VARCHAR(500) NOT NULL,
    engine_name      VARCHAR(80)  NOT NULL,
    engine_version   VARCHAR(80)  NOT NULL,
    approved_by      VARCHAR(120) NOT NULL,
    approved_at      TIMESTAMP    NOT NULL,
    released_at      TIMESTAMP,
    PRIMARY KEY (spec_id, spec_version)
);
```

Khóa chính bảo đảm mỗi cặp `spec_id` và `spec_version` chỉ có một bản ghi. Để ngăn sửa đè nội dung đã phát hành, cần thêm quyền ghi giới hạn, quy tắc lưu trữ bất biến hoặc cơ chế phát hiện sửa đổi. Khi nội dung thay đổi, tạo phiên bản mới; không cập nhật hash của phiên bản cũ.

### 4.2. Java Stream

Java Stream mô tả chuỗi thao tác trên dữ liệu. Các thao tác trung gian thường được đánh giá lười; pipeline chỉ chạy khi có thao tác kết thúc. Vì vậy, ghi log khi pipeline được khai báo không chứng minh rằng pipeline đã thực sự chạy hay đã tạo ra quyết định.

Ví dụ dưới đây giữ phần đánh giá thuần (pure) tách khỏi phần ghi dấu vết:

```java
import java.util.stream.Collectors;

PolicySnapshot policy = policyRegistry.load("discount-policy", "3");

List<Decision> decisions = orders.stream()
    .map(order -> discountPolicy.evaluate(order, policy))
    .collect(Collectors.toList());

// Ghi dấu vết tại ranh giới có tác dụng phụ.
auditWriter.appendBatch(decisions);
```

`evaluate` nên trả về kết quả có chứa phiên bản chính sách và mã lý do, thay vì tự ghi log hoặc gọi dịch vụ bên ngoài. `appendBatch` làm rõ thời điểm dữ liệu được ghi. Trong hệ thống thực tế, cần xử lý trường hợp nghiệp vụ đã commit nhưng ghi audit thất bại, hoặc audit đã ghi nhưng giao dịch nghiệp vụ rollback. Transactional outbox, sự kiện bền vững hoặc cơ chế đối soát có thể giúp giữ hai luồng nhất quán.

Tránh dùng `peek` để thực hiện tác dụng phụ kiểm toán. `peek` chủ yếu phục vụ quan sát pipeline; do đánh giá lười và tối ưu pipeline, không nên dựa vào nó để bảo đảm một bản ghi audit được tạo. Nếu chuyển sang `parallelStream()`, cần kiểm tra thứ tự, tính an toàn luồng và trạng thái chia sẻ. Không ghi các kết quả phụ thuộc vào thứ tự xử lý nếu thứ tự đó không được đặc tả rõ ràng.

### 4.3. Logic, luật và constraint

Một bộ luật có thể có nhiều điều kiện cùng khớp, luật ưu tiên, luật loại trừ và trường hợp mặc định. Chỉ lưu kết quả cuối như `APPROVED` sẽ khó giải thích vì sao hồ sơ được duyệt. Hãy lưu tập luật đã đánh giá, luật thắng, mã lý do và phiên bản bộ luật. Nếu engine hỗ trợ explanation hoặc proof trace, có thể lưu tham chiếu đến phần giải thích đó.

Với bài toán constraint, kết quả có thể là một nghiệm, nhiều nghiệm, không có nghiệm hoặc không thể kết luận trong giới hạn tài nguyên. Dấu vết cần ghi mô hình ràng buộc, tập giả định, hàm mục tiêu, phiên bản solver, giới hạn thời gian và trạng thái kết thúc. Nếu solver trả về một nghiệm tối ưu, hãy ghi rõ tiêu chí tối ưu và trạng thái chứng minh tối ưu; không diễn giải một nghiệm khả thi thành nghiệm tối ưu khi solver chưa chứng minh điều đó.

Khi hai luật cùng khớp, cần quy định rõ cơ chế giải quyết xung đột: độ ưu tiên, thứ tự, kết hợp kết quả hay báo lỗi. Cơ chế đó là một phần của ngữ nghĩa đặc tả và phải được version hóa, kiểm thử, kiểm toán như điều kiện nghiệp vụ.

### 4.4. DSL và cấu hình khai báo

DSL thường có ít nhất hai lớp: nội dung do người dùng viết và cách parser/compiler chuyển nội dung đó thành dạng engine thực thi. Muốn tái lập kết quả, cần ghi hash của nguồn DSL, phiên bản ngôn ngữ, parser/compiler, thư viện mở rộng và cấu hình runtime. Một thay đổi compiler có thể làm thay đổi cách diễn giải dù file DSL không đổi; vì vậy phiên bản công cụ cũng thuộc dấu vết phát hành.

Với cấu hình desired state, người vận hành mô tả trạng thái mong muốn; controller liên tục đối chiếu trạng thái thực tế và thực hiện thao tác để hội tụ. Một lần cập nhật manifest có thể dẫn đến nhiều hành động ở các thời điểm khác nhau. Hãy lưu phiên bản manifest, người thay đổi, diff, trạng thái trước/sau, sự kiện reconcile và tài nguyên bị tạo/sửa/xóa. Cũng cần phân biệt **desired state** với **observed state**: việc manifest đã được chấp nhận không đồng nghĩa hệ thống đã hội tụ thành công.

Ví dụ cấu hình sau mô tả trạng thái mong muốn của một dịch vụ:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: invoice-worker
spec:
  replicas: 3
  template:
    spec:
      containers:
        - name: worker
          image: registry.example/invoice-worker:2.4.1
```

Nếu `replicas` đổi từ `3` thành `6`, dấu vết cần cho biết ai đề xuất thay đổi, phiên bản manifest nào được duyệt, controller nào đã reconcile và số bản sao thực tế sau đó. Nếu cấu hình có quyền truy cập hoặc secret, không đưa giá trị bí mật vào log; chỉ ghi định danh tham chiếu và phiên bản của secret theo cơ chế an toàn.

## 5. Ví dụ xuyên suốt: truy vết quyết định giảm giá

Giả sử doanh nghiệp có chính sách giảm giá cho đơn hàng. Ví dụ DSL dưới đây quy định luật được xét theo thứ tự và dừng ở luật đầu tiên khớp; `STANDARD-0` là luật mặc định. Đặc tả phiên bản `3` chứa hai luật:

```yaml
policyId: discount-policy
version: "3"
rules:
  - id: LOYAL-10
    when: customer.segment == "LOYAL" and order.netAmount >= 1000000
    outcome:
      discountRate: 0.10
  - id: STANDARD-0
    when: true
    outcome:
      discountRate: 0.00
```

Yêu cầu thay đổi `CHG-2026-041` đề xuất nâng ngưỡng của luật `LOYAL-10` từ `1000000` lên `1200000`. Đây là thay đổi có ảnh hưởng trực tiếp đến quyền lợi khách hàng. Hồ sơ thay đổi cần nêu rõ lý do, chủ sở hữu nghiệp vụ, người rà soát, người phê duyệt, ngày hiệu lực và các chỉ số cần theo dõi.

Trước khi phát hành, nhóm kiểm thử chạy phiên bản mới trên tập đơn hàng đã ẩn danh của một khoảng thời gian đại diện. Kết quả được so sánh theo từng quyết định: đơn nào giữ nguyên, đơn nào đổi từ giảm 10% sang 0%, tổng giá trị giảm giá thay đổi bao nhiêu và có nhóm khách hàng nào bị ảnh hưởng bất thường. Những trường hợp sát ngưỡng như `999999`, `1000000`, `1199999` và `1200000` phải có kiểm thử biên.

Một bản ghi quyết định minh họa:

```json
{
  "decisionId": "dec-90017",
  "correlationId": "checkout-7842",
  "subjectRef": "order-ref-7842",
  "specId": "discount-policy",
  "specVersion": "3",
  "releaseId": "rel-2026-041",
  "specHash": "sha256:...",
  "matchedRuleIds": ["LOYAL-10"],
  "inputSnapshotRef": "snapshot://orders/2026-12-09/7842",
  "outcome": { "discountRate": 0.10 },
  "reasonCode": "LOYAL_ORDER_THRESHOLD_MET",
  "engine": "discount-rule-engine",
  "engineVersion": "5.2.0",
  "evaluatedAt": "2026-12-09T10:15:30Z"
}
```

Ví dụ trên cho phép điều tra quyết định `dec-90017` bằng cách lần theo `releaseId`, `specVersion`, `specHash` và `matchedRuleIds`. `inputSnapshotRef` là tham chiếu đến dữ liệu cần thiết để tái lập đánh giá; trong môi trường thật, quyền truy cập và thời hạn lưu snapshot phải tuân theo chính sách dữ liệu. Hash trong ví dụ được rút gọn, còn bản ghi thực tế phải lưu giá trị đầy đủ và cách xác định nội dung được băm.

Khi khách hàng hỏi vì sao đơn hàng không còn được giảm giá sau ngày phát hành, nhóm hỗ trợ có thể tra `decisionId` hoặc `correlationId`, xác định phiên bản chính sách đã áp dụng, tìm luật và mã lý do, rồi đối chiếu yêu cầu thay đổi đã được duyệt. Nhóm nghiệp vụ cũng có thể tổng hợp số quyết định bị ảnh hưởng theo phiên bản mà không phải suy luận từ log văn bản rời rạc.

## 6. Kiểm thử và đánh giá tác động

Kiểm toán có giá trị khi bằng chứng được thu thập trước và sau thay đổi. Một bộ kiểm thử phù hợp thường kết hợp nhiều kỹ thuật:

- **Golden test:** lưu bộ đầu vào và kết quả mong đợi cho các trường hợp nghiệp vụ quan trọng. Khi đặc tả đổi, so sánh kết quả mới với kết quả đã được duyệt.
- **Boundary test:** kiểm tra sát ngưỡng, giá trị rỗng, dữ liệu thiếu, ngày chuyển kỳ, múi giờ và các trường hợp ngoại lệ.
- **Property test:** kiểm tra bất biến nghiệp vụ, chẳng hạn tỷ lệ giảm giá luôn nằm trong khoảng cho phép hoặc một giao dịch không được cấp cùng lúc hai trạng thái loại trừ nhau.
- **Replay test:** phát lại đầu vào đã được lưu hoặc tham chiếu để xác nhận có thể tái lập quyết định với đúng phiên bản đặc tả và engine.
- **Differential/shadow test:** chạy bản mới song song với bản đang hoạt động trên cùng đầu vào, so sánh kết quả nhưng chưa dùng kết quả mới để tạo tác động thật.
- **Load và performance test:** đo thời gian, tài nguyên và khả năng mở rộng, nhất là khi thay đổi làm tăng số phép nối, số luật hoặc số vòng reconcile.

Không nên chỉ so sánh tổng số kết quả. Hai phiên bản có thể tạo cùng số quyết định nhưng ảnh hưởng đến hai nhóm khách hàng hoàn toàn khác nhau. Hãy so sánh theo định danh nghiệp vụ đã giả danh, phân khúc, mã lý do, mức tiền và nhóm quyền lợi; đồng thời giới hạn quyền xem dữ liệu chi tiết.

Trước khi phát hành, xác định chỉ số và ngưỡng dừng, ví dụ tỷ lệ từ chối tăng bất thường, số quyết định chuyển sang kiểm tra thủ công, độ trễ đánh giá hoặc số lần controller reconcile thất bại. Có thể triển khai theo canary hoặc theo nhóm nhỏ, quan sát rồi mở rộng. Nếu phát hiện sai lệch, cần biết cách quay lại phiên bản đặc tả trước và cách xử lý những tác động đã xảy ra. Rollback cấu hình không tự động đảo ngược email đã gửi, khoản tiền đã ghi sổ hay tài nguyên đã bị xóa; những tác động đó có thể cần giao dịch bù hoặc quy trình khắc phục riêng.

## 7. Bảo vệ tính toàn vẹn và tính riêng tư của dấu vết

Nhật ký kiểm toán là bằng chứng. Nếu người có quyền sửa đặc tả cũng có thể âm thầm sửa hoặc xóa dấu vết, hệ thống không thể bảo đảm khả năng giải trình. Nên áp dụng các biện pháp sau:

1. **Phân tách nhiệm vụ.** Người đề xuất, người phê duyệt và tài khoản phát hành có quyền riêng. Thay đổi rủi ro cao cần người phê duyệt độc lập.
2. **Lưu phiên bản bất biến.** Bản đặc tả đã phát hành không bị sửa đè. Mọi thay đổi tạo phiên bản mới và có liên kết đến phiên bản trước.
3. **Bảo vệ log.** Hạn chế quyền ghi/xóa, dùng lưu trữ append-only hoặc cơ chế chống sửa đổi phù hợp. Có thể ký hoặc băm chuỗi sự kiện để phát hiện thay đổi trái phép; hash chỉ hữu ích khi giá trị tham chiếu được bảo vệ độc lập.
4. **Giới hạn dữ liệu.** Không ghi mật khẩu, token, secret, dữ liệu thanh toán hoặc toàn bộ hồ sơ cá nhân vào log. Dùng mã tham chiếu, che dữ liệu và kiểm soát quyền truy cập snapshot.
5. **Đồng bộ thời gian.** Dùng nguồn thời gian đáng tin cậy và lưu timestamp theo UTC hoặc kèm múi giờ rõ ràng để sắp xếp sự kiện giữa các dịch vụ.
6. **Quản lý lưu trữ.** Đặt thời hạn lưu, quy trình xóa/anonymize và chính sách legal hold phù hợp nghĩa vụ pháp lý, hợp đồng và nhu cầu điều tra.
7. **Theo dõi truy cập.** Ghi nhận ai đã đọc, xuất hoặc thay đổi quyền đối với dữ liệu audit, đặc biệt khi dữ liệu có thể tiết lộ quyết định nhạy cảm.

Hash giúp phát hiện nội dung không khớp với giá trị đã ghi nhận, nhưng không chứng minh người tạo nội dung có thẩm quyền hay quyết định đó hợp lệ về nghiệp vụ. Chữ ký, danh tính, quy trình phê duyệt, phân quyền và bằng chứng kiểm thử vẫn cần được kiểm soát riêng.

## 8. Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ lưu nội dung đặc tả mới nhất | Không biết quyết định cũ dùng phiên bản nào | Lưu phiên bản bất biến và liên kết release với decision |
| Chỉ lưu hash, không lưu nội dung hoặc nguồn có thể truy cập | Không thể xem lại đặc tả đã chạy | Lưu artifact bất biến hoặc URI kho lưu trữ có kiểm soát cùng hash |
| Chỉ ghi kết quả cuối | Không giải thích được lý do hoặc luật đã khớp | Ghi reason code, rule ID và tham chiếu evaluation |
| Không ghi phiên bản engine và dữ liệu tham chiếu | Phát lại cho kết quả khác mà không rõ nguyên nhân | Ghi runtime, schema, solver/compiler và mốc dữ liệu liên quan |
| Ghi log bằng tác dụng phụ ẩn trong pipeline | Có thể mất log hoặc ghi lặp do đánh giá lười/song song | Tách đánh giá thuần khỏi ranh giới ghi bền vững |
| Coi manifest được chấp nhận là trạng thái đã đạt | Báo thành công dù controller chưa hội tụ | Theo dõi desired state và observed state riêng |
| Cho phép cùng một người sửa và tự duyệt thay đổi quan trọng | Tăng nguy cơ thay đổi trái phép | Phân tách vai trò và lưu bằng chứng phê duyệt |
| Ghi toàn bộ đầu vào vào audit | Tăng rủi ro rò rỉ và vi phạm riêng tư | Lưu dữ liệu tối thiểu, tham chiếu và kiểm soát truy cập |

Một hệ thống kiểm toán tốt không nhất thiết ghi mọi chi tiết kỹ thuật vào một bảng. Nó cần các định danh ổn định và liên kết đáng tin cậy giữa yêu cầu thay đổi, artifact, lần phát hành, lần đánh giá, quyết định và tác động phát sinh.

## 9. Checklist trước và sau khi phát hành

**Trước phát hành**

- [ ] Đặc tả có ID, phiên bản, hash và chủ sở hữu.
- [ ] Diff ngữ nghĩa đã xác định điều kiện, mặc định, ưu tiên, kiểu dữ liệu và tác dụng phụ thay đổi.
- [ ] Phạm vi dữ liệu, dịch vụ, người dùng và quyết định chịu ảnh hưởng đã được đánh giá.
- [ ] Golden test, kiểm thử biên, bất biến và replay test đã chạy.
- [ ] Người rà soát và phê duyệt độc lập đã được ghi nhận.
- [ ] Kế hoạch triển khai, ngưỡng dừng và cách rollback/compensate đã rõ.

**Sau phát hành**

- [ ] Môi trường chạy đúng hash và phiên bản đã được phê duyệt.
- [ ] Decision record liên kết được đến release, spec, engine và input snapshot cần thiết.
- [ ] Chỉ số nghiệp vụ và vận hành nằm trong ngưỡng kỳ vọng.
- [ ] Drift, lỗi reconcile, lỗi ghi audit và sự kiện bất thường được theo dõi.
- [ ] Quyền truy cập, tính toàn vẹn và thời hạn lưu trữ của audit được kiểm tra.

## 10. Tự kiểm tra

**Câu hỏi 1.** Một truy vấn SQL không đổi nhưng kết quả quyết định thay đổi sau khi bảng tham chiếu được cập nhật. Dấu vết nào giúp điều tra?

**Gợi ý:** Kiểm tra phiên bản đặc tả và hash, phiên bản schema, mốc dữ liệu hoặc snapshot của bảng tham chiếu, thời điểm đánh giá và engine/runtime. Hash truy vấn riêng lẻ không đủ để tái lập kết quả.

**Câu hỏi 2.** Vì sao không nên dùng `peek` để ghi audit trong Java Stream?

**Gợi ý:** Pipeline có thể được đánh giá lười, tối ưu hoặc chạy song song. `peek` không phải ranh giới ghi bền vững. Hãy tách hàm đánh giá thuần và ghi kết quả ở bước có kiểm soát, với xử lý lỗi và tính nhất quán giao dịch rõ ràng.

**Câu hỏi 3.** Một controller đã nhận manifest desired state mới nhưng tài nguyên chưa hội tụ. Trạng thái nào cần được báo cáo?

**Gợi ý:** Báo riêng phiên bản desired state đã được chấp nhận và observed state hiện tại; kèm sự kiện reconcile, lỗi và tài nguyên chưa đạt trạng thái mong muốn.

**Câu hỏi 4.** Hash của đặc tả có chứng minh quyết định đã được phê duyệt đúng quy trình không?

**Gợi ý:** Không. Hash hỗ trợ xác minh tính toàn vẹn nội dung. Cần thêm danh tính, quyền hạn, chữ ký hoặc bằng chứng phê duyệt, lịch sử phát hành và kiểm soát phân tách nhiệm vụ.

## Kết luận

Trong hệ thống lập trình khai báo, đặc tả là một phần của logic nghiệp vụ có thể thay đổi kết quả ở quy mô lớn. Kiểm toán hiệu quả phải nối được thay đổi đặc tả với bản phát hành, engine, dữ liệu đầu vào, luật đã khớp, quyết định và tác động thực tế. Phiên bản bất biến, diff ngữ nghĩa, kiểm thử phát lại, dấu vết có kiểm soát và phân quyền rõ ràng giúp tổ chức giải thích quyết định, phát hiện thay đổi ngoài dự kiến và khắc phục sự cố có căn cứ.
