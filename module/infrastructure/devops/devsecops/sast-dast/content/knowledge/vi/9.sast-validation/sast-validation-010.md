# Phản hồi kết quả kiểm chứng vào quy tắc và mô hình phân tích

## Mục tiêu bài học

**Kiểm chứng SAST** không dừng ở việc đọc một cảnh báo, gắn nhãn *true positive* hoặc *false positive* rồi đóng ticket. Giá trị lớn hơn nằm ở việc biến bằng chứng đã xác minh thành **cải tiến có thể kiểm thử**: chỉnh quy tắc phát hiện, cập nhật mô hình **source–sink–sanitizer–propagation**, thêm mẫu hồi quy, giải thích phạm vi chưa được hỗ trợ và triển khai thay đổi vào CI/CD có kiểm soát.

Trong module **DEVSECOPS_SAST_DAST**, SAST phân tích mã nguồn hoặc biểu diễn chương trình, còn DAST như **ZAP** quan sát ứng dụng đang chạy. **Semgrep** và **CodeQL** có thể hỗ trợ phát hiện các mẫu và luồng dữ liệu nguy hiểm, nhưng cả hai đều phụ thuộc vào luật, mô hình và phạm vi mã được phân tích. Kết quả kiểm chứng thủ công hoặc động có thể cung cấp dữ kiện để cải thiện SAST; ngược lại, một phép thử động không tái hiện được lỗ hổng **không tự chứng minh** cảnh báo tĩnh là sai.

Sau bài học, bạn có thể:

1. Thu thập và phân loại bằng chứng kiểm chứng thành **TP, FP, FN, chưa đủ kết luận, lỗi quét và khoảng trống bao phủ**.
2. Chuyển từng loại kết quả thành hành động cụ thể đối với **rule, truy vấn, thư viện mô hình, bộ test và chính sách cảnh báo**.
3. Thiết kế mẫu **positive/negative/edge** để chứng minh một bản chỉnh sửa giảm FP nhưng không làm mất TP hiện có.
4. Tổ chức vòng phản hồi cho **Semgrep** và **CodeQL**, có xét đến framework/wrapper và giới hạn phân tích.
5. Đưa thay đổi vào CI/CD với đo lường trước–sau, review, rollback và nhật ký quyết định có thể truy vết.

> Các đường dẫn, tệp, ứng dụng và kết quả trong ví dụ đều giả lập. Chỉ kiểm thử DAST trên tài sản và cửa sổ thời gian được ủy quyền; không dùng dữ liệu thật hoặc đưa token, cookie và bí mật vào fixture/báo cáo.

## 1. Vì sao phải đưa kết quả kiểm chứng quay lại mô hình?

Xem một chu trình thường gặp:

~~~mermaid
flowchart TD
    A["Chạy SAST trên commit và rule version đã ghi"] --> B["Nhận findings + coverage + lỗi phân tích"]
    B --> C["Triage: đọc code, source–sink, điều kiện chạy"]
    C --> D["Kiểm chứng bằng review, test phù hợp, DAST có ủy quyền"]
    D --> E{"Kết luận dựa trên bằng chứng"}
    E -->|TP| F["Sửa mã và thêm regression positive"]
    E -->|FP| G["Tinh chỉnh rule/model và thêm regression negative"]
    E -->|FN| H["Mở rộng source, sink, data-flow hoặc coverage"]
    E -->|Chưa rõ| I["Giữ needs-investigation, thu thêm bằng chứng"]
    E -->|Lỗi quét| J["Sửa parser/build/extraction, kiểm tra lại scope"]
    F --> K["Chạy bộ test rule + test ứng dụng"]
    G --> K
    H --> K
    J --> K
    K --> L{"Đạt tiêu chí và không có regression?"}
    L -->|Không| M["Phân tích diff, điều chỉnh có kiểm soát"]
    M --> K
    L -->|Có| N["Review, phát hành rule/model, theo dõi trong CI"]
    N --> A
~~~

Vòng này có **hai nhánh sửa khác nhau**:

- **Sửa ứng dụng:** một finding thật được giải quyết bằng code/config/kiểm soát vận hành và test hồi quy ứng dụng.
- **Sửa phép phân tích:** rule/query/model được mở rộng hoặc thu hẹp để phản ánh chính xác ngữ nghĩa mà nhóm muốn phát hiện, sau đó có test hồi quy riêng của công cụ.

Một ticket đã đóng vì code được sửa **không có nghĩa** rule đã học được cách phát hiện các biến thể tương tự. Ngược lại, tắt một rule để loại bỏ một FP **không khắc phục** lỗ hổng thật nếu rule từng bắt các TP khác. Cần quản lý hai loại thay đổi độc lập nhưng liên kết bằng ID và bằng chứng.

### 1.1. Ví dụ vấn đề lặp lại

Một rule tìm SQL injection chỉ khớp trực tiếp:

~~~java
String sql = "SELECT id FROM orders WHERE owner = '" + owner + "'";
jdbc.queryForList(sql);
~~~

Trong một đợt kiểm chứng, nhóm xác nhận thêm một đường dữ liệu qua `OrderQueryBuilder.build(owner)` và `JdbcTemplate.queryForList(...)` là nguy hiểm, nhưng rule không báo. Đây là **false negative so với mục tiêu “dữ liệu không tin cậy tới SQL không tham số hóa”**, nếu mục tiêu đã được chấp thuận.

Nếu nhóm chỉ sửa `OrderQueryBuilder` trong sản phẩm mà không tạo fixture và mở rộng mô hình truyền dữ liệu, các biến thể khác có thể tiếp tục bị bỏ sót. Đó là lý do kết quả kiểm chứng cần được phản hồi vào bộ quy tắc.

## 2. Chốt nhãn đúng trước khi thay đổi quy tắc

### 2.1. Phân biệt kết quả phát hiện với quyết định xử lý

| Nhãn | Điều kiện cần có | Hành động thường phù hợp |
| --- | --- | --- |
| **True positive (TP)** | Cảnh báo phản ánh hành vi vi phạm thuộc hợp đồng rule, có bằng chứng ở phiên bản mã được đánh giá | Khắc phục nguyên nhân; thêm hoặc giữ **positive regression test** |
| **False positive (FP)** | Cảnh báo không đúng theo hợp đồng rule và ngữ nghĩa thực tế đã được chứng minh | Thu hẹp pattern/mô hình, cải tiến ngữ cảnh; thêm **negative regression test** |
| **False negative (FN)** | Có lỗi thật thuộc phạm vi yêu cầu nhưng rule/query không tạo kết quả mong đợi | Thêm **positive test** cho ca bỏ sót; tìm khoảng trống của rule/mô hình |
| **Needs investigation** | Thiếu bằng chứng, đường gọi hoặc giả định quan trọng chưa được xác minh | Giữ mở, chỉ định owner và bước kiểm tra tiếp theo |
| **Coverage incomplete** | Mã, ngôn ngữ, module, đường truyền hoặc loại rủi ro chưa được scanner bao phủ | Ghi gap; sửa setup/mô hình, bổ sung kỹ thuật kiểm tra |
| **Scan failed / not executed** | Parser, build, extraction, query hoặc job bị lỗi/chưa chạy | Sửa hạ tầng hoặc lệnh; không đánh dấu kết quả âm |
| **Risk accepted** | Rủi ro có thật được người có thẩm quyền chấp thuận tạm hoặc có điều kiện | Quản trị exception có hạn, không đổi nhãn TP thành FP |
| **Fixed / verified fixed** | Đã thay đổi code và xác minh lỗi không còn theo tiêu chí đã đặt | Giữ regression để ngăn lỗi tái xuất hiện |

Một cảnh báo **không tái hiện được** trong DAST có thể vẫn là TP, có thể là FP, hoặc chưa đủ dữ kiện: khác phiên bản build, route không được gọi, thiếu quyền, điều kiện feature flag khác nhau hay thử nghiệm chưa tới đúng đường mã. Bằng chứng âm tính ở runtime chỉ có giá trị trong **phạm vi và điều kiện** đã kiểm tra.

### 2.2. Nguồn sự thật (ground truth) phải độc lập với scanner

Không lấy dòng `severity: HIGH` hoặc số lượng finding làm bằng chứng rằng một lỗ hổng tồn tại. Khi xác minh một ca:

1. Xác định **mục tiêu bảo mật** (ví dụ dữ liệu không tin cậy không được đưa vào cú pháp SQL).
2. Xác định **nguồn** dữ liệu, các phép biến đổi, chỗ dùng nguy hiểm và các điều kiện phải đúng.
3. Đối chiếu **ngữ nghĩa API/framework**: SQL binder, logger wrapper, serializer, encoder, check quyền.
4. Kiểm tra commit/build và có thực sự có đường chạy tới chức năng đó không.
5. Khi cần, thực hiện unit/integration test hoặc DAST theo phạm vi đã cho phép; giữ bằng chứng tối thiểu.
6. Có người review kết luận và ghi mức tin cậy/giả định còn lại.

**Ground truth** ở đây là kết luận được hỗ trợ bằng lập luận và bằng chứng; không nhất thiết phải có một exploit chạy được. Với những thuộc tính như quản lý khóa, random, logic phân quyền hoặc nhánh hiếm, việc chạy thử một endpoint không đủ chứng minh an toàn.

### 2.3. Trạng thái “chưa rõ” phải tồn tại

Không ép mọi finding thành TP hoặc FP chỉ để tăng tỷ lệ triage. Ví dụ, hàm `sanitize()` nằm trong một package nội bộ chưa được đọc hoặc một route chỉ bật ở tenant khác. Khi chưa xác minh được ngữ nghĩa, ghi:

- Phần đã biết: source, sink, luồng dataflow sơ bộ, cấu hình nhìn thấy.
- Phần chưa biết: hành vi helper, quyền truy cập hoặc version cụ thể.
- Bước tiếp theo: code review của helper, test tích hợp, tài liệu API.
- Owner và thời hạn xem lại.

Đặc biệt, **khoảng trống mô hình** không tự biến một finding thành FP. Có thể một đường đi là không khả thi; cũng có thể scanner chưa mô hình hóa đúng sanitizer hoặc dữ liệu.

## 3. Hồ sơ bằng chứng cần đủ để cải tiến và tái hiện

Một mục feedback tốt phải liên kết **finding → bằng chứng kiểm chứng → nguyên nhân sai/đúng → thay đổi rule/model → regression test → phiên bản phát hành**.

### 3.1. Trường thông tin tối thiểu

| Nhóm | Trường cần lưu | Ý nghĩa |
| --- | --- | --- |
| **Định danh** | Finding ID, rule/query ID, severity, CWE nếu phù hợp, owner | Không nhầm finding/loại lỗi |
| **Nguồn mã** | Repository, commit, nhánh/build, module, file/dòng | Tái hiện chính xác |
| **Công cụ** | Semgrep/CodeQL version, rule/pack version, config, ngôn ngữ | So sánh kết quả theo phiên bản |
| **Đường dữ liệu** | Source, sink, wrapper, sanitizer, các nhánh điều kiện | Chỉ ra căn cứ kết luận |
| **Bằng chứng** | Đoạn mã tối thiểu, unit test, review, DAST run ID nếu có | Kiểm tra được nhưng không làm lộ secret |
| **Kết luận** | TP/FP/FN/unknown/coverage gap, người review, ngày | Không gộp trạng thái với mức rủi ro |
| **Nguyên nhân phân tích** | Pattern quá rộng, thiếu source/sink/model, lỗi parser, trùng kết quả... | Quyết định loại thay đổi cần làm |
| **Thay đổi dự kiến** | Rule diff, model diff, fixture ID, kiểm tra tác động | Biến kiến thức thành tác vụ kiểm thử |
| **Quản trị** | Issue/PR, chấp nhận ngoại lệ, hạn review, rollback owner | Truy vết trong CI/CD |

Không lưu **Authorization header, mật khẩu, khóa, token reset hoặc dữ liệu khách hàng** trong fixture công khai. Nếu bằng chứng thực tế có thông tin nhạy cảm, giới hạn truy cập, khử bí mật và tuân thủ retention.

### 3.2. Mẫu feedback record

~~~yaml
# Ví dụ hồ sơ phản hồi; không phải định dạng cấu hình chính thức của scanner.
validation_feedback:
  id: "VAL-SAST-042"
  finding_id: "FINDING-EXAMPLE-18"
  repository: "order-api"
  commit: "abc1234"
  scanner: "CodeQL"
  scanner_version: "<ghi phiên bản thật>"
  rule_id: "example/java/sql-injection"
  rule_pack_version: "R-17"
  verification:
    verdict: "FALSE_NEGATIVE"
    method: "manual-code-review-and-authorized-integration-test"
    evidence_ref: "EVIDENCE-042-REDACTED"
    validated_by_role: "AppSec reviewer"
    uncertainty: "none for this fixture"
  analysis:
    source: "Spring @RequestParam owner"
    sink: "custom SQL runner"
    suspected_gap: "missing summary model for wrapper"
  change_request:
    model_owner: "AppSec rule maintainers"
    positive_fixture: "FN-WRAPPER-042"
    negative_fixture: "N-BIND-PARAM-042"
    expected_action: "add model and prove no new FP"
  lifecycle:
    status: "OPEN"
    proposed_rule_version: "R-18"
~~~

Trong ví dụ trên, `FALSE_NEGATIVE` là **ca lỗi thật không bị rule phát hiện**, không phải một finding do CodeQL đã phát ra; `finding_id` có thể là ID của một issue kiểm chứng độc lập. Khi triển khai, nên tách rõ ID của **đợt quét**, **case kiểm chứng** và **finding** để tránh suy luận sai.

## 4. Phân tích nguyên nhân trước khi sửa rule/model

Kết quả kiểm chứng được phản hồi không phải bằng câu “tool sai”, mà bằng **giả thuyết kỹ thuật có thể kiểm tra**.

### 4.1. Bảng ánh xạ từ kết luận đến nguyên nhân

| Biểu hiện | Nguyên nhân phân tích có thể | Thay đổi phù hợp | Bằng chứng bắt buộc |
| --- | --- | --- | --- |
| FP trên lời gọi API an toàn | Pattern khớp tên hàm nhưng không phân biệt overload/kiểu đối tượng | Thu hẹp sink theo signature hoặc ngữ nghĩa | Negative fixture rất giống positive |
| FP khi đã dùng parameter binding | Scanner không hiểu wrapper giữ tách dữ liệu khỏi câu SQL | Model chính xác semantics của wrapper; không suppress đại trà | Test an toàn với bind và test nguy hiểm với concat |
| FP khi dữ liệu đã qua sanitizer thật | Thiếu hoặc sai mô hình sanitizer | Thêm sanitizer **đúng sink/ngữ cảnh** | Test sanitizer đúng và test lọc không đủ |
| FN với input qua REST annotation | Source model bỏ sót `@RequestParam`/`@RequestBody` hoặc thư viện tương đương | Mở rộng source theo framework/mode | Positive theo từng nguồn và phiên bản API |
| FN khi gọi wrapper gây side effect | Sink model thiếu method nội bộ | Thêm sink và test điều kiện | Positive qua wrapper, negative với method không nguy hiểm |
| FN khi biến đi qua helper | Thiếu propagation/summary hoặc giới hạn liên thủ tục | Bổ sung summary, điều chỉnh mức phân tích khi công cụ hỗ trợ | Positive qua helper, negative không truyền taint |
| FN vì module không được scan | Build/extraction/parser hoặc exclude sai | Sửa setup hoặc planned scope | Log extraction, file/module coverage sau sửa |
| Nhiều findings cho một lỗi | Query trả nhiều path/trace, rule overlap, duplicate logic | Gộp kết quả hoặc thay cách định danh | So sánh root cause trước/sau |
| FP trong mã không deploy | Rule không có ngữ cảnh môi trường hoặc test fixture | Phân loại phạm vi, suppression hẹp có lý do | Bằng chứng đường build/deploy |
| Mã đã sửa vẫn tiếp tục bị báo | Scanner chạy sai commit, cache/stale database hoặc rule sai | Sửa provenance, tái quét, tinh chỉnh nếu cần | Commit, build hash và kết quả query đầy đủ |

**Chẩn đoán trước khi suppress:** một cảnh báo có thể đúng về mặt cú pháp nhưng thiếu tác động thực tế; cần hiểu hợp đồng rule để chọn đúng nhãn. Không nên xóa rule chỉ vì nhiều kết quả cần triage.

### 4.2. Sửa lỗi setup khác với sửa mô hình phân tích

Với **Semgrep**, một rule chỉ khai báo `languages: [python]` không thể phát hiện Java. Với **CodeQL**, nếu database không có module Spring vì bước build/extraction lỗi, thêm source/sink cho module đó **không giải quyết** phần mã không tồn tại trong database.

Thứ tự kiểm tra nên là:

1. Đúng repository, commit, source root, ngôn ngữ và toolchain chưa?
2. Parser/extraction có đủ tệp, module và framework cần quét chưa?
3. Rule/query đã được load và áp dụng chưa?
4. Source, sink và luồng truyền có nằm trong khả năng engine/mode đang dùng không?
5. Nếu bốn điều trên đạt, mới kết luận cần sửa rule hoặc semantic model.

Một **lần scan không chạy** không phải FN trong ma trận benchmark, vì scanner chưa đánh giá được case đó. Nó là **lỗi thực thi/coverage gap** cần giải quyết rồi kiểm tra lại.

## 5. Trường hợp xuyên suốt: kiểm chứng SQL injection trong Java/Spring

Đây là ứng dụng giả lập dùng **Spring MVC** và **JdbcTemplate**, chỉ nhằm minh họa cách phản hồi kỹ thuật từ kết quả kiểm chứng vào SAST.

### 5.1. Mã có lỗi: dữ liệu trở thành cú pháp SQL

~~~java
import java.util.List;
import java.util.Map;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OrderController {
    private final JdbcTemplate jdbc;

    OrderController(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @GetMapping("/example/orders")
    List<Map<String, Object>> list(@RequestParam String owner) {
        String sql = "SELECT id FROM orders WHERE owner = '" + owner + "'";
        return jdbc.queryForList(sql);
    }
}
~~~

**Source:** giá trị `owner` từ HTTP query parameter, được xem là không tin cậy. **Sink:** `jdbc.queryForList(sql)` thực thi câu lệnh SQL. Ở đây dữ liệu được ghép trực tiếp vào cú pháp truy vấn; nếu endpoint thuộc phạm vi triển khai và input đến được đường gọi, đây là dấu hiệu SQL injection rõ ràng cần khắc phục.

Không cần gửi payload tấn công tới môi trường thật để chứng minh chuỗi SQL được ghép từ input. Code review và unit test trên dữ liệu giả đã có thể cung cấp bằng chứng cho lỗi dùng API.

### 5.2. Mã an toàn tương phản: bind parameter

~~~java
import java.util.List;
import java.util.Map;
import org.springframework.jdbc.core.JdbcTemplate;

final class SafeOrderRepository {
    private final JdbcTemplate jdbc;

    SafeOrderRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    List<Map<String, Object>> byOwner(String owner) {
        return jdbc.queryForList(
                "SELECT id FROM orders WHERE owner = ?",
                owner);
    }
}
~~~

Với overload `JdbcTemplate.queryForList(String sql, Object... args)` đúng ngữ nghĩa Spring JDBC, giá trị `owner` được bind riêng, không phải nối vào cú pháp SQL. Đây là **negative fixture đối với loại lỗi “SQL query xây từ input bằng nối chuỗi”**; nó không chứng minh toàn repository không có vấn đề về phân quyền, dữ liệu hoặc cấu hình.

### 5.3. Kịch bản TP, FP và FN trên cùng tính năng

| Quan sát | Kết luận có thể kiểm chứng | Phản hồi nên làm |
| --- | --- | --- |
| Rule bắt đoạn nối `owner` vào `sql` | **TP** nếu đường gọi và API đúng như đã phân tích | Giữ positive fixture; sửa bằng parameter binding |
| Rule cũng báo `SafeOrderRepository.byOwner` | **FP** nếu rule nhắm SQL injection do nối input | Thêm negative fixture; phân biệt overload và cú pháp binding |
| Rule bỏ sót phiên bản gọi qua `SqlBuilder.buildUnsafe(owner)` | **FN** so với hợp đồng bao phủ luồng qua helper | Thêm positive fixture; mô hình hóa summary/propagation |
| Controller nằm ở module không được CodeQL extract | **Coverage gap** | Sửa build/extraction, không tính là TN |
| ZAP trên staging không tái hiện khi dùng account không có quyền | **Chưa đủ bằng chứng kết luận FP** | Kiểm tra quyền, build, endpoint, scope DAST và code path |
| Lỗi đã sửa nhưng report vẫn chỉ tới commit cũ | **Provenance/caching issue** có thể xảy ra | Kiểm tra commit và database/scan artifact rồi chạy lại |

### 5.4. Ba thay đổi khác nhau sau kiểm chứng

Giả sử SAST rule hiện tại chỉ tìm biểu thức nối chuỗi trực tiếp ngay tại lời gọi `queryForList`, còn mã thật xây chuỗi ở một biến trước đó. Đợt kiểm chứng độc lập xác định FN.

Đội không nên chỉ “bật thêm mọi rule SQL” mà cần:

1. **Sửa ứng dụng** bằng parameter binding hoặc API phù hợp.
2. **Thêm positive regression** cho trường hợp dữ liệu đi qua biến/`SqlBuilder`.
3. **Mở rộng rule/model** để theo được đường liên quan, song song **negative regression** cho `queryForList(sql, owner)` khi `sql` là truy vấn tham số hóa.

Nếu việc mở rộng làm phát sinh nhiều FP ở các repository khác, phải đo và điều chỉnh phạm vi trước khi bật chặn CI.

## 6. Phản hồi vào quy tắc Semgrep

Semgrep có thể chạy **pattern rules** và, ở các ngôn ngữ/chế độ được hỗ trợ, **taint rules** mô tả nguồn dữ liệu, sink, sanitizer và cơ chế truyền phù hợp. Khi một kết luận đã được xác minh, hãy chọn **cơ chế rule thực sự cần chỉnh**, không cố ép mọi vấn đề vào một pattern.

### 6.1. Ví dụ rule taint minh họa trong Python

Để có một fixture ngắn và không cần build ứng dụng Java/Spring, xét trường hợp Python dùng dữ liệu request để gọi `eval`. Đây là một ví dụ **riêng cho Semgrep**, không dùng để suy luận tất cả rule Java/Spring hoạt động y hệt.

~~~yaml
# rules/python-flask-request-eval.yml — ví dụ nhỏ để học vòng feedback.
rules:
  - id: python-flask-request-eval
    languages: [python]
    severity: ERROR
    message: "Dữ liệu query từ HTTP request không được tới eval."
    mode: taint
    pattern-sources:
      - pattern: request.args.get(...)
    pattern-sinks:
      - pattern: eval($VALUE)
~~~

Đặc tả của rule: với mẫu `request.args.get(...)`, đánh dấu dữ liệu trả về là không tin cậy; khi nó đi tới **built-in** `eval` theo khả năng phân tích của engine, cảnh báo. Đây là một **rule minh họa có phạm vi hẹp**, không phát hiện mọi nguồn request hoặc mọi biến thể thực thi mã.

### 6.2. Tạo fixture có nhãn

~~~python
# rules/python-flask-request-eval.py
from flask import request
import json

def direct():
    # ruleid: python-flask-request-eval
    return eval(request.args.get("expression"))

def via_assignment():
    candidate = request.args.get("expression")
    # ruleid: python-flask-request-eval
    return eval(candidate)

def parse_data():
    candidate = request.args.get("expression")
    # ok: python-flask-request-eval
    return json.loads(candidate)

def constant_only():
    # ok: python-flask-request-eval
    return eval("2 + 2")  # Âm tính CHỈ với rule taint này; không khuyến nghị eval.
~~~

Lưu ý **`json.loads` không phải sanitizer tổng quát cho mọi sink**: nó là parser dữ liệu, không thực thi chuỗi như mã Python. Nếu sau đó đưa một chuỗi lấy từ JSON trở lại `eval`, đường nguy hiểm vẫn có thể tồn tại. Đừng khai báo `json.loads` là sanitizer để “xóa” FP trên mọi tình huống.

### 6.3. Kiểm chứng độc lập phát hiện false negative

Giả sử người kiểm chứng tìm được nhánh tương tự:

~~~python
def from_form():
    expression = request.form.get("expression")
    return eval(expression)  # Ca positive nếu threat model gồm dữ liệu form.
~~~

Rule hiện chỉ mô hình hóa `request.args.get(...)` nên có thể bỏ qua nguồn `request.form.get(...)`. Nếu hợp đồng phát hiện của tổ chức bao gồm **request form data**, đây là FN cần phản hồi. Một bản mở rộng có thể thêm source với test riêng:

~~~yaml
# Đoạn minh họa chỉ thay cho thuộc tính pattern-sources của rule.
pattern-sources:
  - pattern: request.args.get(...)
  - pattern: request.form.get(...)
~~~

Sau thay đổi, giữ positive `from_form` và tất cả fixture cũ. Cũng cần negative cho trường hợp form data **không đi tới eval**, tránh đánh dấu toàn bộ thao tác đọc form là lỗi.

Chú ý tên biến `request`, import alias hoặc framework wrapper khác có thể khiến pattern không khớp. Khi có FN mới qua một alias, phải xác minh **semantic source**, phạm vi engine và đánh đổi với FP trước khi mở rộng quá rộng.

### 6.4. Nếu phát hiện FP thì sửa chỗ nào?

Giả sử rule ban đầu có sink quá chung, ví dụ **mọi lời gọi hàm nhận một chuỗi** đều bị xem như thực thi mã. Khi mã an toàn dùng `json.loads(candidate)` bị báo, nguyên nhân không phải source request sai; nguyên nhân là **mô hình sink quá rộng**.

Sửa đúng thường là giới hạn sink vào **API thực sự nguy hiểm**, phân biệt overload/namespace khi ngôn ngữ cho phép. Không nên thêm sanitizer cho mọi chuỗi hoặc tắt source `request.args.get` vì điều đó có thể che nhiều TP.

Nếu câu trả lời phụ thuộc việc một helper có thực sự loại bỏ nguy hiểm không, cần:

- Đọc implementation và đầu vào/đầu ra thực tế của helper.
- Xác định **đúng ngữ cảnh sink**: escaping HTML không đồng nghĩa an toàn cho SQL hay `eval`.
- Viết **positive** cho đường không được bảo vệ và **negative** cho đường được bảo vệ đã chứng minh.
- Chỉ thêm `pattern-sanitizers` (nếu rule/engine hỗ trợ) khi semantics đúng và regression bảo vệ khỏi FN.

**Suppression cục bộ** có thể là biện pháp tạm thời cho FP đã xác minh, nhưng phải có lý do, owner và hạn xem lại. Nó không thay thế việc sửa mô hình khi cùng FP lặp lại trên nhiều vị trí.

### 6.5. Chạy regression tests, không chỉ scan mã ứng dụng

Trên một bộ rule và fixture có tổ chức tương ứng, có thể dùng CLI Semgrep để đối chiếu chú thích `ruleid`/`ok`:

~~~sh
# Minh họa chạy rule tests trên thư mục có YAML/fixture tương ứng.
# Xác nhận cú pháp với phiên bản Semgrep đang được ghim cho dự án.
semgrep --test --config ./rules

# Quét thông thường để xem finding; không thay cho rule test.
semgrep scan --config ./rules/python-flask-request-eval.yml \
  ./rules/python-flask-request-eval.py
~~~

Một **test chạy thành công** phải thực sự parse được tệp và chạy đúng rule; 0 cảnh báo vì file bị ignore hoặc parser lỗi **không phải true negative**. Test rule cần **một ca phát hiện đúng đã biết** làm kiểm soát dương, đặc biệt khi thay engine hoặc rule path.

## 7. Phản hồi vào mô hình CodeQL

CodeQL xây cơ sở dữ liệu phân tích chương trình và dùng truy vấn để tìm các mẫu, dòng dữ liệu và đường điều khiển. Với các ứng dụng Java/Spring, phần khó thường nằm ở **API/framework model**: nguồn request ở annotation, wrapper gọi SQL/HTTP, helper chuyển đổi dữ liệu và sanitizer thực sự.

### 7.1. Những phần mô hình thường phải cải tiến

| Loại mô hình | Cần bổ sung khi | Kiểm thử tương ứng |
| --- | --- | --- |
| **Source model** | Custom controller annotation hoặc wrapper trả dữ liệu không tin cậy chưa được coi là source | Positive từ endpoint/wrapper mới |
| **Sink model** | API nội bộ thực thi SQL/command/template chưa được nhận diện | Positive tới sink mới; negative cho API tên giống nhưng an toàn |
| **Summary/propagation model** | Một helper trả, lưu hoặc chuyển tiếp dữ liệu nhưng analysis không nối được luồng | Positive qua helper; negative cho helper không truyền đầu vào nguy hiểm |
| **Sanitizer/guard model** | Bộ xử lý được chứng minh loại bỏ nguy hiểm trong ngữ cảnh sink cụ thể | Negative khi áp dụng đúng; positive khi xử lý sai/ngữ cảnh khác |
| **Framework/version model** | Một bản framework thay API, annotation hoặc overload | Fixtures theo phiên bản và method signature |
| **Query result filtering** | Một query tạo nhiều result paths trùng nguyên nhân gốc | Test đếm theo root cause, giữ đủ evidence |

**Đừng tùy tiện thêm “sanitizer”** để dập cảnh báo. Ví dụ một phương thức escape HTML chỉ có ý nghĩa với một số ngữ cảnh HTML; nó không biến input thành an toàn để ghép SQL. Một model sai có thể làm **nhiều false negatives** trên toàn repository, khó nhận thấy hơn vài FP trước đó.

### 7.2. Quy trình cập nhật CodeQL có kiểm soát

1. Xác minh **version CodeQL, ngôn ngữ, query pack, library/model pack** và commit đang dùng. Tính năng API/extension có thể thay đổi theo phiên bản.
2. Tạo một **program fixture** tối thiểu thể hiện TP, FP hoặc FN đã xác minh; đưa vào test với nhãn và lý do.
3. Chọn cơ chế đúng: sửa query QL, custom data-flow configuration, library model/model-as-data hoặc cấu hình phù hợp với bản CodeQL; không tự giả định một cơ chế dùng được cho mọi ngôn ngữ.
4. Bổ sung model **có ranh giới rõ** về type, package, signature, vị trí nguồn/sink hoặc luồng qua helper.
5. Chạy query test trên fixture và các regression test liên quan, đối chiếu expected/golden với output.
6. Chạy trên repository đại diện hoặc đánh giá shadow mode để đo findings mới/bị mất, phân loại theo TP/FP/FN và hiệu năng.
7. Được review và phát hành thành phiên bản pack mới; ghi changelog và kế hoạch rollback.

Sơ đồ minh họa:

~~~text
verified finding
    |
    +-- regression program (vulnerable + safe)
    |
    +-- proposed model change (source/sink/summary/sanitizer)
    |
    +-- query test: expected versus actual
    |
    +-- shadow scan: representative repositories
    |
    +-- reviewed pack version + monitoring
~~~

Với các bộ test CodeQL, có thể dùng `codeql test run` trong một query test directory/pack được cấu hình hợp lệ:

~~~sh
# Thực hiện ở query test directory đã chuẩn bị và được phép.
# Đối chiếu CodeQL CLI/QL pack version, ngôn ngữ và cách đặt .expected.
codeql test run ./test/java-sql-wrapper
~~~

`.expected` là kết quả kỳ vọng theo test harness; khi thay query/model mà output thay đổi, **không tự động ghi đè expected bằng actual**. Cần xem kết quả mới là TP, FP, FN, trùng path, lỗi vị trí hay thay đổi extraction.

### 7.3. Ví dụ: wrapper lưu giữ query parameterization

Xét một helper có contract rõ:

~~~java
import java.util.List;
import java.util.Map;
import org.springframework.jdbc.core.JdbcTemplate;

final class ParameterizedSqlRunner {
    private final JdbcTemplate jdbc;

    ParameterizedSqlRunner(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    List<Map<String, Object>> runByOwner(String owner) {
        return jdbc.queryForList(
                "SELECT id FROM orders WHERE owner = ?",
                owner);
    }
}
~~~

Nếu CodeQL query tùy biến đánh dấu **mọi** dữ liệu không tin cậy truyền vào đối tượng `ParameterizedSqlRunner` là sink injection, một cảnh báo tại `runByOwner(owner)` có thể là **FP đối với SQL injection**, sau khi xác nhận helper luôn bind đúng. Cách sửa phù hợp có thể là **mô hình chính xác overload và phương thức dùng parameter binding**, chứ không coi toàn bộ class `ParameterizedSqlRunner` là sanitizer đối với mọi kiểu nguy cơ.

Ngược lại, một helper khác xây chuỗi SQL bằng phép nối rồi gọi một overload chỉ nhận SQL text là **positive**. Cả hai fixture phải đi cùng nhau để bảo đảm model không xóa mất cảnh báo hợp lệ.

### 7.4. Phân biệt model thiếu với database thiếu

Nếu CodeQL không phát hiện luồng qua module `order-controller`, hãy kiểm tra database có thực sự chứa phần mã đó chưa. Khi **build/extraction bỏ sót module**, việc bổ sung data-flow model cho module sẽ không giúp phát hiện lỗi **trong mã chưa được trích xuất**.

Chỉ khi source đã có trong database, query/pack đã chạy và đường dữ liệu vẫn không được mô hình hóa, mới đủ căn cứ tập trung vào sửa source/sink/summary. Đây là ranh giới quan trọng giữa **chất lượng mô hình** và **độ bao phủ của một lần chạy scanner**.

## 8. Cấu trúc bộ regression chống tái diễn FP và FN

Thay đổi rule/model nên có một **thỏa thuận kiểm chứng** cụ thể, không chỉ mô tả “đã sửa FP”.

### 8.1. Ma trận positive, negative, edge

| ID | Tình huống | Ground truth theo hợp đồng SQL injection | Mục tiêu regression |
| --- | --- | --- | --- |
| P-01 | `@RequestParam` ghép vào SQL text | Positive | Giữ TP trực tiếp |
| P-02 | Input qua biến `sql` rồi mới tới `queryForList(sql)` | Positive | Kiểm tra propagation qua biến |
| P-03 | Input qua `SqlBuilder.buildUnsafe` | Positive | Bắt FN đã kiểm chứng qua wrapper |
| P-04 | Input từ custom annotation thuộc scope | Positive | Kiểm tra source model mở rộng |
| N-01 | `queryForList("... = ?", owner)` | Negative | Không báo nhầm parameter binding |
| N-02 | Wrapper luôn bind parameter đúng | Negative | Chặn FP từ sink quá rộng |
| N-03 | SQL text là hằng, request data không tới sink | Negative | Không báo chỉ vì API tên nhạy cảm |
| E-01 | Helper vừa có nhánh safe, vừa có nhánh unsafe | Tùy đường chạy | Kiểm tra path sensitivity, ghi giới hạn |
| E-02 | Module quan trọng không được extract | Không đánh nhãn âm | Fail coverage, sửa build |
| E-03 | Input đã qua filter tùy biến chưa chứng minh an toàn | Needs investigation | Không gắn sanitizer bằng suy đoán |

Những trường hợp ở bảng là **đặc tả kiểm thử**, chưa chứng minh bất kỳ công cụ nào đều bắt được P-03/P-04. Nếu engine/mode không hỗ trợ, phải ghi gap và có biện pháp kiểm tra khác hoặc đổi hợp đồng phát hiện có review.

### 8.2. Học từ kết quả nhưng không “học thuộc” fixture

Để tránh overfitting, nên có:

- Ca đổi tên biến/format nhưng giữ nguyên ngữ nghĩa bảo mật.
- Ca qua 1–2 helper và ca có API overload an toàn/nguy hiểm gần giống.
- Ca positive và negative cùng dùng một thư viện/framework.
- Ca xuất hiện ở nhiều version framework được sản phẩm sử dụng.
- Một tập test **giữ lại để đánh giá** hoặc repository đại diện không chỉ gồm những mã đã dùng khi thiết kế rule.
- Kiểm tra source–sink khi có alias, object field hoặc callback nếu đó là phạm vi cam kết.

Một bản sửa chỉ pass đúng một fixture mới nhưng làm mất một TP cũ hoặc gây hàng chục FP mới **chưa đạt điều kiện triển khai**.

### 8.3. Phân loại lỗi test harness

| Triệu chứng | Không nên tính là | Cần làm |
| --- | --- | --- |
| Parser không xử lý fixture | TN | Ghi test failure; sửa syntax hoặc kiểm tra hỗ trợ ngôn ngữ |
| Tệp test bị exclude hoặc sai extension | Không finding đúng | Xác minh file/rule đã được thực thi |
| CodeQL test database tạo thiếu module | FN của query ngay lập tức | Sửa extraction, rồi đánh giá query |
| Golden result khác vì thay dòng | TP/FP mới ngay lập tức | So vị trí semantic, tìm nguyên nhân thay đổi |
| Rule không được load | Recall 0% | Sửa cấu hình và chạy lại positive control |
| DAST test bị từ chối xác thực | FP của finding SAST | Xác minh quyền, build và điều kiện test |

## 9. Đo trước–sau và chọn thay đổi có lợi

Một thay đổi tốt cần cải thiện **tỷ lệ tín hiệu hữu ích** mà không tạo điểm mù nguy hiểm. Chỉ đếm “số cảnh báo giảm” không đủ.

### 9.1. Ví dụ benchmark có ground truth

Giả sử bộ fixture đánh giá độc lập có 25 trường hợp lỗi thật và một tập ca âm đã được gắn nhãn đầy đủ. Kết quả minh họa:

| Chỉ số | Rule/model R-17 | Rule/model R-18 |
| --- | ---: | ---: |
| TP | 20 | 24 |
| FN | 5 | 1 |
| FP | 10 | 4 |
| Precision = TP/(TP+FP) | 66,7% | 85,7% |
| Recall = TP/(TP+FN) | 80,0% | 96,0% |
| Cùng tập và quy ước đếm | Có | Có |

Nếu nhãn và tập ca không đổi, R-18 phát hiện thêm 4 TP, giảm 6 FP và còn 1 FN. Đó là dấu hiệu cải thiện **trên bộ benchmark này**. Không được tuyên bố “R-18 phát hiện 96% tất cả lỗi SQL injection ngoài đời” nếu tập ca không đại diện cho codebase và framework khác.

**Lưu ý:** khi bổ sung fixture mới sau khi tìm FN, quy mô bộ test tăng. So sánh chất lượng một cách công bằng cần:

1. Chạy **cả phiên bản cũ và mới trên cùng tập đánh giá**.
2. Ghi đầy đủ rule/config, engine version, commit, parser/extraction và đơn vị đếm.
3. Báo riêng số case test không chạy được hoặc chưa có nhãn; không ép thành TN.
4. Kiểm tra thay đổi theo từng nhóm source/sink/framework và mức ưu tiên, không chỉ một số trung bình.
5. Theo dõi **thời gian scan, RAM, triage effort và duplicate findings**.

### 9.2. Không để metric dẫn tới suppression sai

Ví dụ, rule R-19 loại bỏ toàn bộ lời gọi qua class `SqlBuilder` có thể khiến số FP giảm rất mạnh, nhưng cũng loại bỏ nhiều FN vốn cần phát hiện. Precision trong tập cảnh báo còn lại có thể đẹp hơn trong khi **recall và coverage giảm**. Quyết định cấu hình phải nhìn cả TP, FP, FN, bản đồ coverage và chi phí xử lý.

Khi chưa biết số FN ở repository thật, báo số lượng **đã được xác minh** và giới hạn thống kê; không tự tạo tỷ lệ recall từ số finding scanner phát ra.

### 9.3. Đo vận hành sau khi phát hành

- **FP confirmed theo rule và nhóm code**: nơi nào rule gây nhiều nhiễu?
- **FN discovered** qua review/test/incident: có pattern thiếu source/sink mới không?
- **Time-to-triage** và **time-to-fix**: thay đổi rule có giúp người phát triển phản hồi nhanh hơn?
- **Coverage gaps**: parser/extractor, module, framework hoặc phương thức còn chưa hỗ trợ.
- **Regression test status**: có ca positive/negative/edge bị mất khi upgrade engine/query pack không?
- **Performance**: thời gian chạy và tài nguyên ở PR so với full scan.
- **Suppression debt**: số ngoại lệ có lý do, owner và ngày hết hạn.

Đây là chỉ số **quản trị chất lượng phát hiện**, không thay thế việc đánh giá rủi ro ứng dụng.

## 10. DAST và kiểm thử thủ công đóng vai trò gì trong vòng phản hồi?

Khi SAST báo một luồng nguy hiểm qua route HTTP, nhóm có thể dùng **DAST với ZAP** hoặc integration test để bổ sung bằng chứng trên ứng dụng đang chạy. Tuy nhiên, điều đó phải dựa trên **ủy quyền**, phạm vi và kế hoạch dọn dẹp môi trường.

### 10.1. Ghép đúng bản mã với ứng dụng

Một phép kiểm hợp lệ cần:

- Cùng commit/build hoặc có ánh xạ đáng tin giữa source và bản deploy.
- Endpoint, method, tài khoản test và vai trò được phép.
- Dữ liệu tổng hợp, giới hạn lưu lượng và kế hoạch hoàn nguyên.
- Bằng chứng request/response vừa đủ, đã che token/cookie/PII.
- Điều kiện feature flag, cache, tenant, quyền và trạng thái phụ thuộc đã được ghi.

Nếu ZAP **không tái hiện** một finding, có nhiều giả thuyết: endpoint không thuộc scope, route bị chặn, input khác, bug chỉ xảy ra ở một role, môi trường thiếu dependency, hoặc chính kết luận SAST sai. Phải **xác minh các giả thuyết**, không tự sửa rule để ẩn cảnh báo.

### 10.2. Một số lỗi không nên chờ DAST “xác nhận khai thác”

Lỗi như khóa hard-coded, AES-GCM nonce cố định, băm mật khẩu quá nhanh hoặc dữ liệu nhạy cảm đi vào logging backend **có thể được chứng minh bằng mã và cấu hình** mà không tạo request tấn công. Quét DAST 0 finding không chứng minh các tính chất bên trong đã an toàn.

Ngược lại, một test phân quyền ở runtime có thể phát hiện lỗi nghiệp vụ không có rule SAST tương ứng. Nếu có thể mô hình hóa một phần nguyên nhân để SAST nhận diện, hãy tạo **yêu cầu rule mới** với phạm vi, positive/negative rõ ràng; đừng hứa tự động bắt mọi vi phạm phân quyền.

### 10.3. Khi test động phát hiện vấn đề SAST bỏ sót

1. Chốt bằng chứng động trên dữ liệu giả và build xác định.
2. Truy ngược mã liên quan để chỉ ra điều kiện gây lỗi: source, sink, trạng thái, quyền, helper.
3. Đánh giá liệu có **dấu hiệu tĩnh ổn định** đủ để phát hiện hay không.
4. Nếu có, xây positive và negative fixtures rồi mở rộng Semgrep/CodeQL.
5. Nếu không, ghi **khả năng kiểm thử tự động khác** (integration/security test, DAST, review thủ công) thay vì tạo rule gây FP lan rộng.

## 11. CI/CD: phát hành thay đổi rule/model có kiểm soát

Rule và model bảo mật cũng là **mã cần kiểm thử và review**. Một thay đổi `pattern-sanitizers` sai có thể làm mất khả năng phát hiện mà pipeline vẫn xanh; vì vậy chỉ chạy scanner trên mã ứng dụng chưa đủ.

### 11.1. Hai lớp quality gate

| Lớp | Kiểm tra | Điều kiện từ chối hoặc cần điều tra |
| --- | --- | --- |
| **Rule/model test gate** | Parser/YAML/QL hợp lệ; positive/negative/edge fixtures; expected vs actual; phạm vi thực thi test | Mất TP bắt buộc, thêm FP trái đặc tả, test không được chạy |
| **Application scan gate** | Quét đúng commit, module/ngôn ngữ, rule pack đã duyệt; findings mới và coverage/errors | Scan fail, mất module quan trọng, finding cần xử lý theo policy |
| **Model performance gate** | Thời gian/RAM, số cảnh báo trùng, FP triage trên tập đại diện | Tăng chi phí quá mức, thay đổi output lớn chưa được review |
| **Governance gate** | PR review, owner, changelog, suppression và exceptions | Không có bằng chứng hoặc chấp thuận có thẩm quyền |

Một ca **positive fixture** phải tạo cảnh báo để test rule được xem là pass; còn quét ứng dụng production code có thể pass theo policy khi không còn finding nghiêm trọng. Hai loại kết quả **không thể dùng chung logic “0 finding nghĩa là thành công”**.

### 11.2. Pipeline minh họa

~~~mermaid
flowchart TD
    A["PR thay đổi rule, query hoặc model"] --> B["Validate syntax, pack, ngôn ngữ"]
    B --> C["Run unit tests: positive, negative, edge"]
    C --> D{"Pass toàn bộ ca bắt buộc?"}
    D -->|Không| E["Dừng merge, xem expected/actual và coverage"]
    D -->|Có| F["Shadow scan trên mã đại diện"]
    F --> G["So với rule/model cũ: TP/FP/FN, runtime, gaps"]
    G --> H{"Review, policy và hiệu năng đạt?"}
    H -->|Không| I["Điều chỉnh rule/model hoặc định nghĩa scope rõ"]
    I --> C
    H -->|Có| J["Version pack + changelog + phê duyệt"]
    J --> K["Phát hành có thể rollback; theo dõi CI"]
    K --> L["Thu thập FP/FN mới và hồi tiếp"]
    L --> A
~~~

### 11.3. Pseudocode kiểm soát thay đổi

~~~text
baseline = approved_rule_pack_version()
candidate = proposed_rule_pack_version()
fixtures = independently_reviewed_test_cases()

assert validate_syntax(candidate)

old_result = run_rule_tests(baseline, fixtures)
new_result = run_rule_tests(candidate, fixtures)

if new_result.parser_failed or new_result.required_cases_not_executed:
    fail("RULE_TEST_INFRA_OR_COVERAGE_FAILED")
elif new_result.missing_required_positives:
    fail("REGRESSION_FALSE_NEGATIVE")
elif new_result.unexpected_alerts_on_verified_negatives:
    fail("REGRESSION_FALSE_POSITIVE")
else:
    run_shadow_scan_and_compare(baseline, candidate)
    request_review_of_finding_diff_and_runtime()

if approved_by_rule_owner_and_security_policy:
    publish_versioned_pack_with_changelog_and_rollback_reference()
~~~

Đây là **pseudocode**, không phải job CI chạy trực tiếp. Trong hệ thống thật cần kiểm tra error code, xác thực artifact, giới hạn thời gian, kiểm soát secret và phép so sánh theo cùng tập mã. Không cho phép một script “update expected” tự động rồi tuyên bố mọi regression đã được xử lý.

### 11.4. Thử nghiệm trước khi bật chặn

Một cách triển khai an toàn với rule mới:

1. **Test offline** trên fixture đã có nhãn.
2. **Shadow/observe mode** trên repository đại diện; ghi findings mà chưa thay policy chặn.
3. **Review những finding tăng/giảm**, phân loại TP/FP/FN và xem cost.
4. **Mở phạm vi có kiểm soát**, bắt đầu từ service/nhóm có người chịu trách nhiệm.
5. **Bật gate** cho lớp cảnh báo có mức tin cậy và rủi ro phù hợp khi đã có bằng chứng.
6. **Theo dõi và rollback** pack nếu xuất hiện mất detection nghiêm trọng hoặc FP ồ ạt.

Nâng phiên bản Semgrep/CodeQL có thể thay đổi parser, engine, query library hoặc model mặc định **ngay cả khi rule YAML/QL không đổi**; phải chạy lại các regression fixtures trước khi rollout.

## 12. Quản trị suppression, ngoại lệ và nợ kỹ thuật

### 12.1. Ba quyết định khác nhau

| Quyết định | Khi nào đúng? | Điều không nên làm |
| --- | --- | --- |
| **Sửa rule/model** | FP/FN lặp lại do mô hình không phản ánh API/framework | Tắt toàn bộ rule mà không đo coverage |
| **Suppress một finding đã xác minh FP** | Ca cụ thể không vi phạm hợp đồng rule, có bằng chứng và cần giảm nhiễu tạm thời | Suppress theo đường dẫn/thư mục quá rộng, không expiry |
| **Chấp nhận rủi ro có thật** | Vấn đề đã xác minh nhưng được chủ sở hữu rủi ro phê duyệt tạm/điều kiện | Đổi nhãn TP thành FP để xóa khỏi số liệu |

Một ngoại lệ nên có **phạm vi tối thiểu**, lý do, bằng chứng, người phê duyệt, ngày hết hạn và trigger xem lại (đổi code, framework, rule version, mức độ rủi ro). Cần ưu tiên sửa mô hình khi nhiều false positive có cùng nguyên nhân.

### 12.2. Tránh triệt tiêu tín hiệu bằng “sanitizer” giả

Ví dụ một hàm `cleanText` chỉ cắt khoảng trắng và giới hạn độ dài. Nó **không bảo đảm** dữ liệu an toàn khi đưa vào SQL text hoặc `eval`. Thêm `cleanText` vào model sanitizer vì tên nghe đáng tin sẽ biến nhiều đường nguy hiểm thành “không có finding”.

Để chấp nhận một sanitizer model, phải ghi:

- API cụ thể, kiểu input/output, điều kiện và mục tiêu sink.
- Cơ chế bảo vệ thực sự theo hợp đồng thư viện.
- Positive vẫn bị báo khi chỉ xử lý không đủ.
- Negative không bị báo khi cách xử lý đủ an toàn.
- Những ngữ cảnh mà sanitizer **không áp dụng**.

Nếu không thể chứng minh, giữ verdict **needs investigation** thay vì cập nhật model để làm giảm số cảnh báo.

### 12.3. Hồ sơ thay đổi rule/model

Mỗi PR nên có một bản tóm tắt:

~~~text
Rule/model change: R-17 -> R-18
Reason: confirmed FN through SqlBuilder wrapper
Evidence: VAL-SAST-042 (redacted)
Added positive: FN-WRAPPER-042
Added negative: N-BIND-PARAM-042
Test results: old/new compared on same labeled fixture set
Coverage: planned vs observed modules/languages checked
Operational impact: runtime, memory, finding diff reviewed
Reviewer: AppSec rule owner + application API owner
Rollback: R-17, with documented detection gap
Follow-up: reevaluate framework model when dependency version changes
~~~

Không sao chép nguyên request có token hoặc dữ liệu thật vào PR. Giữ bằng chứng có kiểm soát và trỏ tới vị trí an toàn.

## 13. Tình huống thực hành

### Tình huống A — FP từ parameterized SQL

Rule Java gắn cảnh báo SQL injection vào **mọi** lời gọi `queryForList(...)` nhận tham số request. Một developer đưa ra:

~~~java
jdbc.queryForList("SELECT id FROM orders WHERE owner = ?", owner);
~~~

**Câu hỏi:** đây có phải FP? Phản hồi vào rule/model như thế nào?

**Gợi ý:** nếu API đúng là Spring `JdbcTemplate` và overload này bind parameter, đây là **FP đối với lỗi ghép input vào SQL**, sau khi xác minh. Thêm **negative fixture** cho binding. Thu hẹp sink/overload hoặc model wrapper, đồng thời giữ **positive** cho query ghép chuỗi. Không suppress mọi lời gọi `queryForList`.

### Tình huống B — FN từ custom controller annotation

Đội xác nhận một endpoint Java nhận input không tin cậy qua annotation nội bộ `@TenantQueryParam` rồi truyền tới phương thức xây SQL bằng nối chuỗi. CodeQL query hiện không coi parameter có annotation này là source.

**Câu hỏi:** nên sửa ở đâu?

**Gợi ý:** thêm **positive regression** cho đường mới; nếu extraction có đầy đủ mã, cập nhật **source model** cho annotation nội bộ trong phạm vi đã xác minh. Kiểm thử thêm negative với parameter không nhận input ngoài hoặc sink an toàn. Nếu mã chưa được extract, phải sửa coverage trước.

### Tình huống C — ZAP không tìm thấy lỗi mà SAST báo

SAST cho thấy dữ liệu `owner` được nối vào SQL. ZAP test endpoint trên staging bằng user không có quyền gọi route; kết quả chỉ có HTTP 403.

**Câu hỏi:** có thể gắn nhãn FP và tắt rule không?

**Gợi ý:** không. HTTP 403 chỉ cho biết request thử bị từ chối trong điều kiện đó. Cần kiểm tra role, build, endpoint, code path và phạm vi DAST được phép. Có thể tiếp tục xác minh bằng code review/test an toàn; không thay rule để che finding chưa được bác bỏ.

### Tình huống D — Giảm 40 FP nhưng mất 3 TP

Một bản thay đổi thêm sanitizer model làm 40 cảnh báo cũ biến mất. Bộ regression cho thấy 3 positive fixture liên quan hàm chỉ `trim()` cũng không còn được báo.

**Câu hỏi:** có nên merge?

**Gợi ý:** chưa. `trim()` không phải sanitizer cho SQL injection. Đây là dấu hiệu model quá rộng tạo **FN**. Khôi phục positive, thu hẹp hoặc bỏ sanitizer không hợp lệ; đo lại TP/FP/FN trước khi quyết định.

### Tình huống E — Đếm cảnh báo giảm nhưng phạm vi quét cũng giảm

Sau nâng cấp pipeline, số finding còn một nửa. Tuy nhiên log cho thấy module `billing` không được CodeQL extract do build timeout.

**Câu hỏi:** có thể báo cải thiện precision không?

**Gợi ý:** không. Kết quả thiếu phạm vi, cần đánh dấu **COVERAGE_INCOMPLETE** hoặc **SCAN_FAILED** và sửa extraction. Precision đòi hỏi xác minh TP/FP trên tập có nhãn; số finding giảm có thể chỉ do phần mã không được phân tích.

### Tình huống F — Golden expected tự đổi sau nâng cấp

Sau đổi CodeQL version, 5 ca query test có kết quả khác. Một script tự ghi lại `.expected` để pipeline xanh mà không review.

**Câu hỏi:** việc này có hợp lệ?

**Gợi ý:** không. Phải xem actual/expected, kiểm tra parser và model thay đổi, phân loại mất TP, thêm FP, đổi vị trí hoặc trùng path. Cập nhật golden chỉ khi ngữ nghĩa đã được xác minh và có quyết định review.

### Tình huống G — Test dynamic tìm lỗ hổng nghiệp vụ

Một ca test phân quyền trên staging phát hiện user A có thể xem đơn hàng của user B. Trong source, không có câu SQL ghép chuỗi nguy hiểm và các rule SAST đều không báo.

**Câu hỏi:** có nhất thiết phải viết thêm rule injection?

**Gợi ý:** không. Đó là vấn đề **kiểm soát truy cập theo đối tượng**, không phải SQL injection. Tìm nguyên nhân trong controller/service/authorization, tạo integration/security regression, đánh giá có static rule hiệu quả cho pattern cụ thể hay không. Nếu không có tín hiệu tĩnh đủ mạnh, duy trì kiểm thử động/thủ công thay vì tạo rule nhiều FP.

## 14. Checklist phản hồi vào rule và model

### Trước khi thay đổi

- [ ] Đúng finding/validation ID, source commit, build, scanner và rule/query version.
- [ ] Đã xác minh bằng chứng về source, sink, điều kiện chạy, sanitizer và API/framework.
- [ ] Đã phân biệt TP, FP, FN, needs investigation, coverage incomplete và scan failed.
- [ ] Không dùng scanner finding hoặc DAST 0 finding làm ground truth duy nhất.
- [ ] Có owner của rule/model và của ứng dụng/thành phần liên quan.

### Khi sửa rule/mô hình

- [ ] Phân tích nguyên nhân là pattern, source, sink, propagation, sanitizer, parser hay extraction.
- [ ] Với TP/FN có positive regression fixture; với FP có negative fixture.
- [ ] Sanitizer hoặc wrapper model có bằng chứng ngữ nghĩa và ngữ cảnh sink cụ thể.
- [ ] Mô hình mở rộng không làm sai các rule/đường gọi khác, có ca edge và thư viện thật.
- [ ] Ground truth không bị sửa chỉ vì scanner không match hoặc vì muốn test xanh.
- [ ] Các khoảng trống không thể tự động hóa được ghi và có kỹ thuật kiểm thử bù.

### Trước khi phát hành CI/CD

- [ ] Rule syntax, fixtures và CodeQL query/model tests chạy thực sự, không có parse/extraction gap.
- [ ] So sánh bản cũ–mới trên **cùng tập đã gắn nhãn** và thống nhất đơn vị đếm.
- [ ] Đã review FP/FN mới, findings trùng, runtime/RAM và phạm vi quét quan sát.
- [ ] Mỗi suppression/risk acceptance có phạm vi, bằng chứng, owner và thời hạn.
- [ ] Có changelog, version pinning, người phê duyệt và rollback plan.
- [ ] Findings trên mã sản phẩm được triage riêng với kết quả unit test rule.
- [ ] Bằng chứng không chứa khóa/token hoặc dữ liệu nhạy cảm không cần thiết.
- [ ] Có lịch rà soát khi công cụ, framework, thư viện hoặc query pack thay đổi.

## Ghi nhớ

**Mỗi kết quả kiểm chứng đáng tin phải cải thiện được lần phân tích sau.** Với **TP**, sửa mã và giữ một mẫu positive; với **FP**, hiểu vì sao mô hình quá rộng rồi thêm negative; với **FN**, mở rộng khả năng nhận diện source, sink hoặc đường truyền dữ liệu bằng positive regression; với **lỗi quét hoặc thiếu bao phủ**, sửa setup và ghi phần chưa được kiểm tra. Semgrep, CodeQL và DAST/ZAP cung cấp các lớp bằng chứng khác nhau, không thay thế lẫn nhau. Vòng phản hồi tốt có **ground truth độc lập, test hồi quy, so sánh trước–sau, review và quản trị phiên bản** trong CI/CD — thay vì chỉ giảm số cảnh báo cho pipeline đẹp hơn.
