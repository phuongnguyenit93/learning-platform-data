# Đánh giá hậu quả của tắt luật, loại tệp hoặc giảm phạm vi phân tích

> **Bối cảnh:** Bài thuộc chương **Cảnh báo sai và bỏ sót** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mô-đun cung cấp nền tảng về phân tích tĩnh mã nguồn và bytecode Java — CFG, data flow, abstract interpretation, các quy tắc phát hiện lỗi và rủi ro bảo mật, cách nhận diện false positive và tích hợp analyzer vào IDE, build, CI. Bài này tập trung vào một quyết định vận hành có tác động lớn: **khi một nhóm phát triển tắt rule, loại tệp hoặc thu nhỏ phạm vi scan để giảm nhiễu/chi phí, họ đang từ bỏ khả năng phát hiện những gì?**

**Luận điểm cốt lõi:** *Ít cảnh báo hơn* có thể là do mã tốt hơn, mô hình chính xác hơn, **hoặc do công cụ không còn quan sát một phần lỗi**. Không thể kết luận “chất lượng đã tăng” chỉ bằng số lượng issue trong dashboard.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **vô hiệu hóa rule**, **giảm mức severity**, **suppress một cảnh báo**, **exclude file/path/module** và **thu hẹp phân tích theo phạm vi, độ sâu hoặc chế độ chạy**.
2. Giải thích hậu quả của từng biện pháp đối với **true positive**, **false positive**, **false negative**, phạm vi chứng minh và chất lượng trace.
3. Tính và diễn giải **precision** và **recall** trên tập mẫu có nhãn, đồng thời nhận ra vì sao giảm issue có thể làm recall xấu đi.
4. Phân tích ví dụ Java cho null dereference, SQL injection qua nhiều module, tài nguyên và mã sinh để xác định điểm mù do exclusions.
5. Phân biệt scan **toàn chương trình**, **một module**, **changed files**, **new code**, **diff-only** và **incremental**, không giả định chúng tương đương.
6. Đánh giá ảnh hưởng khi thiếu bytecode, dependency, call graph, source/sink/sanitizer model và khi phân tích vượt giới hạn.
7. Thiết kế biện pháp giảm nhiễu **ít xâm lấn**, với owner, bằng chứng, thời hạn, điều kiện gỡ bỏ và kiểm soát thay thế.
8. Đọc kết quả trong IDE/build/CI và viết báo cáo rủi ro trung thực về **những gì đã/không được kiểm tra**.

## 2. Ba quyết định có vẻ giống nhau nhưng làm mất thông tin khác nhau

Hãy tưởng tượng một analyzer chạy các rule sau trên dự án Java:

- `NULL_DEREFERENCE`: phát hiện dereference của tham chiếu có thể `null`;
- `SQL_INJECTION`: tìm đường untrusted input đến SQL sink;
- `RESOURCE_LEAK`: phát hiện tài nguyên có thể không được đóng;
- `ARRAY_BOUNDS`: tìm truy cập mảng có thể ngoài phạm vi;
- `STYLE_JAVADOC`: kiểm tra một quy ước về tài liệu API.

Đây là **tên rule minh họa**, không phải mã rule chuẩn của SpotBugs, PMD, Sonar hay một sản phẩm cụ thể.

Ba kiểu thay đổi:

1. **Tắt `NULL_DEREFERENCE` toàn dự án:** scanner vẫn có thể đọc code nhưng **không phát hành kết quả của rule đó** tại những vị trí nó từng kiểm tra.
2. **Exclude `src/main/java/com/example/legacy/**:** một tập file/class có thể không được kiểm tra bởi **nhiều rule**; sự mất mát có thể vượt khỏi nhóm cảnh báo đang gây phiền.
3. **Chỉ quét changed files:** những file không đổi vẫn có thể quan trọng với call graph, taint flow, hợp đồng và rủi ro hiện hữu; kết quả tập trung vào vùng mới thay vì mọi đoạn code.

Tác động cụ thể phụ thuộc analyzer: một số sản phẩm vẫn dùng file bị exclude làm **bối cảnh liên phương thức** nhưng không xuất finding ở đó; một số khác không lập mô hình file/class đó. Vì vậy, phải đọc **ngữ nghĩa của tùy chọn exclude** trước khi dự báo chính xác hậu quả.

### 2.1. Ma trận ảnh hưởng

| Can thiệp | Thường thay đổi điều gì? | Lỗ hổng thông tin cần kiểm tra |
| --- | --- | --- |
| **Disable một rule** | Rule không còn tạo/được tính issue | Bug thật thuộc thuộc tính của rule bị bỏ qua |
| **Lower severity** | Mức ưu tiên hoặc gate của finding thay đổi | Người dùng/CI có còn nhìn thấy finding? Gate có bỏ qua không? |
| **Suppress ở một chỗ** | Một finding/mẫu cụ thể không hiển thị | Suppression có che những lần lỗi mới tại cùng vị trí không? |
| **Exclude file/path** | Không quét hoặc không báo ở một vùng | Các rule khác mất coverage; data flow qua vùng đó có bị ngắt không? |
| **Exclude module/dependency** | Thành phần ngoài graph phân tích | Call graph, library summary và dữ liệu chạy thực có thiếu không? |
| **Scan changed files** | Tập nơi báo issue giới hạn theo thay đổi | Bug cũ và thay đổi tương tác với code cũ có được phát hiện? |
| **Scan only new code** | Gate tập trung vào issue mới theo baseline | Issue cũ tiếp tục tồn tại; baseline matching có chính xác không? |
| **Giảm call depth/path budget** | Ít đường hoặc ngữ cảnh được xem xét | Đường lỗi dài, vòng lặp hoặc recursion có thành `unknown` không? |
| **Tắt engine khi timeout** | Một phần phân tích không hoàn tất | Report có nêu incomplete hay im lặng? |

**Lưu ý:** “Không phát hành cảnh báo” và “không phân tích mã” không luôn đồng nghĩa. Có công cụ vẫn phân tích file để tính dữ liệu nhưng ẩn issue, cũng có công cụ bỏ hẳn file khỏi call graph. Cần xác nhận bằng tài liệu và thử nghiệm của đúng phiên bản.

## 3. Bắt đầu từ định nghĩa TP, FP và FN

Để đánh giá thay đổi cấu hình, cần một tập bug thật được xác minh theo **tiêu chí rõ ràng**. Ký hiệu:

- **TP – true positive:** cảnh báo trỏ tới một trường hợp thực sự vi phạm thuộc tính đang xét;
- **FP – false positive:** cảnh báo nhưng trường hợp vi phạm không xảy ra, hoặc không thỏa tiêu chí của rule theo policy đã định;
- **FN – false negative:** một lỗi thật thuộc phạm vi đánh giá mà hệ thống báo cáo không phát hiện;
- **TN – true negative:** một trường hợp không lỗi không bị cảnh báo.

Các thuật ngữ phải được dùng trên **cùng đơn vị đếm**: bug duy nhất, vị trí source, issue, method hay trường hợp kiểm thử. Một bug có thể sinh nhiều cảnh báo; không được cộng gộp vô tư giữa các cách đếm.

### 3.1. Hai tỷ lệ quan trọng

\[
\mathrm{Precision}=\frac{TP}{TP+FP}
\]

\[
\mathrm{Recall}=\frac{TP}{TP+FN}
\]

- **Precision**: trong các cảnh báo đã xuất, bao nhiêu phần phản ánh lỗi thật?
- **Recall**: trong các lỗi thật của tập chuẩn, bao nhiêu phần được phát hiện?

Khi mẫu số bằng 0, tỷ lệ đó cần được ghi là **không xác định theo công thức**, không tự điền 100%.

### 3.2. Ví dụ: dashboard sạch hơn nhưng bỏ sót nhiều hơn

Giả sử một benchmark nội bộ có **12 bug thật** đã được xác minh. Với cấu hình ban đầu:

```text
TP = 9
FP = 6
FN = 3

Precision = 9 / (9+6) = 60%
Recall    = 9 / (9+3) = 75%
Total findings = 15
```

Rule `X` bị xem là “ồn”: nó tạo **1 TP** và **5 FP** trong cùng benchmark. Nếu tắt `X` mà các rule khác không thay đổi:

```text
TP = 8
FP = 1
FN = 4

Precision = 8 / (8+1) ≈ 88,9%
Recall    = 8 / (8+4) ≈ 66,7%
Total findings = 9
```

| Chỉ số | Trước tắt X | Sau tắt X |
| --- | ---: | ---: |
| Cảnh báo | 15 | 9 |
| TP | 9 | 8 |
| FP | 6 | 1 |
| FN | 3 | 4 |
| Precision | 60% | ≈ 88,9% |
| Recall | 75% | ≈ 66,7% |

**Cách đọc:** precision tăng vì các cảnh báo còn lại ít nhiễu, nhưng **một lỗi thật trước đây được phát hiện nay không được báo**. Nếu team chỉ theo dõi tổng issue hoặc precision, họ có thể bỏ qua sự suy giảm recall.

Đây là **ví dụ tính toán giả định** với tập bug đã gắn nhãn và các rule không tương tác. Trong thực tế, thay đổi rule/scan scope còn có thể thay call graph, summary hoặc resource budget, nên TP/FP/FN có thể thay đổi phức tạp hơn.

### 3.3. Giảm FP không nhất thiết sinh FN, nhưng không được giả định là vô hại

Nếu một finding cụ thể đã được chứng minh **không khả thi**, suppression chính xác ở finding đó có thể chỉ loại FP. Tuy nhiên:

- Rule có thể phát hiện **bug thật ở vị trí khác**;
- Cùng vị trí có thể sinh một bug mới trong commit sau;
- Cấu hình suppress quá rộng có thể che nhiều sự kiện;
- Nếu quy tắc đổi phiên bản, nguyên nhân FP cũ có thể đã được sửa;
- Báo cáo CI có thể mất khả năng nhìn thấy rủi ro đã tồn tại.

Vì vậy, *“nên xử lý FP”* không đồng nghĩa *“nên tắt rule ở mọi nơi”*.

## 4. Khi nào tắt hẳn một rule làm tăng rủi ro?

Ví dụ:

```java
import java.util.Map;

final class RegistrationService {
    static int userNameLength(Map<String, String> form) {
        String name = form.get("userName");
        return name.length();
    }
}
```

Nếu `form` khác null nhưng không chứa `userName`, `Map.get` có thể trả `null` và `name.length()` ném `NullPointerException`.

Một checker nullability được bật có thể cảnh báo.

### 4.1. Điều gì xảy ra khi tắt null-dereference rule?

Các tình huống sau vẫn tồn tại trong code:

```text
input form = {}
  -> form.get("userName") = null
  -> name.length()
  -> NullPointerException
```

Tắt rule **không thay đổi Java runtime**. Nó chỉ giảm khả năng nhìn thấy tình huống qua kênh static analysis đó.

Nếu nhóm sửa một FP trong class khác bằng cách vô hiệu hóa rule toàn dự án, họ có thể bỏ lỡ:

- Dereference không được guard trong controller mới;
- Return nullable từ repository ở một service khác;
- Null phần tử mảng/collection;
- Trường instance chưa được khởi tạo;
- Dữ liệu nullable qua nhiều lời gọi.

Một số bug khác vẫn có thể được tìm thấy qua test, compiler hoặc rule khác; vì vậy không nên khẳng định *mọi* NPE sẽ bị bỏ sót. Đúng hơn: **một lớp kiểm soát phát hiện lỗi đã bị loại bỏ**.

### 4.2. Cách sửa code theo hợp đồng thay vì tắt rule

Nếu `userName` là bắt buộc:

```java
static int userNameLength(Map<String, String> form) {
    if (form == null) {
        throw new IllegalArgumentException("form is required");
    }

    String name = form.get("userName");
    if (name == null || name.isBlank()) {
        throw new IllegalArgumentException("userName is required");
    }
    return name.length();
}
```

Nếu hợp đồng cho phép thiếu tên và phải trả mặc định, cách xử lý lại khác. **Đừng viết guard tùy tiện chỉ để làm scanner im lặng**; phải tuân hợp đồng API và nghiệp vụ.

### 4.3. Khi nào việc tắt rule có thể hợp lý?

Tắt rule toàn cục có thể được xem xét khi chứng minh được:

- Rule **không phù hợp tiêu chuẩn** của dự án (ví dụ một convention mà tổ chức không áp dụng);
- Detector có số FP rất cao nhưng khả năng phát hiện TP trên codebase đã được đo;
- Rule trùng hoàn toàn hoặc gần như hoàn toàn với một lớp kiểm soát khác có bằng chứng bao phủ tương đương;
- Chi phí vận hành quá lớn so với giá trị và có kế hoạch kiểm soát thay thế;
- Quyết định được phê duyệt, ghi phiên bản và **được xem xét lại**.

“Rule phiền” hoặc “PR bị đỏ” tự chúng không phải căn cứ đủ để tắt một rule bảo mật quan trọng.

## 5. Tắt rule, hạ severity, bỏ khỏi gate và suppress: bốn tác động khác nhau

Giả sử một rule báo potential null dereference ở nhiều nơi.

### 5.1. Disable rule

```text
Rule NULL_DEREFERENCE: disabled
```

Tùy sản phẩm, rule không còn chạy hoặc kết quả của nó bị loại khỏi report. **Cơ hội phát hiện bằng rule ấy bị mất hoặc bị ẩn**.

### 5.2. Hạ severity

```text
Rule NULL_DEREFERENCE: severity = INFO
```

Nếu công cụ vẫn phát hành finding, nhóm còn thông tin nhưng có thể bị giảm mức chú ý hoặc không làm fail gate. Đây có thể là biện pháp giảm gián đoạn so với disable, **nếu có owner chịu trách nhiệm theo dõi backlog**.

### 5.3. Giữ rule nhưng không block PR

```text
Run rule on CI
Publish findings
Quality gate blocks only accepted high-confidence rules
```

Bằng cách này, cảnh báo vẫn có thể được triage định kỳ. Rủi ro là issue bị bỏ qua nếu không có backlog/nhắc việc/người phụ trách. **Có thông tin nhưng không hành động** cũng có thể gây tác hại thực tế.

### 5.4. Suppress finding cụ thể

Một suppression có thể gắn với class, method, dòng code, rule ID hoặc fingerprint tùy engine.

Ví dụ **minh họa ý đồ**, không phải cú pháp hợp lệ cho mọi công cụ:

```text
Suppress:
  rule: NULL_DEREFERENCE
  location: ReportAssembler.renderFixedBanner
  reason: Proven path guard; analyzer merges mutually exclusive conditions
  evidence: test + control-flow argument
  owner: team-reporting
  expires: 2027-03-31
```

Đây là bản ghi khái niệm, **không đặt trực tiếp vào cấu hình sản phẩm**. Cú pháp và cách match issue phải kiểm tra theo công cụ.

### 5.5. Thứ tự giảm nhiễu nên ưu tiên

1. **Xác minh cảnh báo**: bug thật, FP kỹ thuật, policy mismatch hay incomplete?
2. **Sửa bug thật** đúng hợp đồng.
3. **Cải thiện precision** bằng cách sửa model, annotations đúng sự thật hoặc làm rõ guard/invariant.
4. **Suppress hẹp** một trường hợp FP đã chứng minh, kèm lý do.
5. **Điều chỉnh gate/severity** có policy để không chặn mọi PR, nhưng vẫn có người review.
6. **Disable toàn rule** chỉ khi tác động bao phủ đã được đo và quyết định chấp nhận rủi ro được ghi nhận.

Đây là một gợi ý quản trị, không phải thứ tự tuyệt đối cho mọi loại rule. Ví dụ rule style không áp dụng chính sách có thể được tắt ngay sau khi xác nhận policy.

## 6. Exclude file: có thể làm mất nhiều rule cùng lúc

Giả sử một repo có:

```text
src/main/java/com/acme/web/OrderController.java
src/main/java/com/acme/domain/OrderService.java
src/main/java/com/acme/data/OrderRepository.java
src/main/java/com/acme/legacy/LegacySqlBuilder.java
src/test/java/com/acme/OrderServiceTest.java
```

Một nhóm exclude:

```text
src/main/java/com/acme/legacy/**
```

vì trong thư mục `legacy` có nhiều warning style và nullability.

**Câu hỏi trọng tâm:** Exclusion chỉ ẩn issue tại thư mục này, hay còn bỏ toàn bộ những phương thức của thư mục khỏi **data-flow/call graph** dùng bởi các rule bảo mật khác?

Nếu `LegacySqlBuilder` nằm trong chuỗi dữ liệu từ HTTP tới SQL execution, tác động có thể lớn hơn số cảnh báo style được giảm.

### 6.1. Ví dụ Java: helper bị loại khỏi vùng quét

```java
// Web layer
final class OrderController {
    static String orderByQuery(String sortByFromRequest) {
        return LegacySqlBuilder.buildOrderQuery(sortByFromRequest);
    }
}

final class LegacySqlBuilder {
    static String buildOrderQuery(String sortBy) {
        return "SELECT id FROM orders ORDER BY " + sortBy;
    }
}
```

Giả sử caller thực sự đưa return vào API SQL execution. Nguồn `sortByFromRequest` không đáng tin và helper ghép trực tiếp chuỗi vào vị trí **SQL identifier/expression**.

Nếu helper bị loại khỏi phân tích hoàn toàn, analyzer có thể không thấy chỗ **input trở thành cú pháp SQL** hoặc không có summary cho return, dẫn tới mất đường source-to-sink.

### 6.2. Không suy rằng mọi analyzer đều đứt luồng

Có công cụ vẫn:

- Phân tích helper để dựng call graph nhưng không hiển thị issue trong file bị exclude;
- Dùng bytecode của helper làm context;
- Sử dụng summary có sẵn cho return và sink;
- Hoặc coi lời gọi không được resolve là `Unknown` và báo bảo thủ.

Do vậy, thay vì khẳng định “exclude file X sẽ luôn gây FN”, hãy **kiểm tra ngữ nghĩa exclude của engine** và chạy thử một đường nguồn–đích cụ thể.

### 6.3. Chất lượng sửa đúng nghiệp vụ

Với lựa chọn cột sắp xếp, không nên chỉ giới hạn độ dài hoặc xóa dấu nháy. Nên ánh xạ đầu vào thành **tập tên cột hằng được phép**:

```java
static String allowedSortColumn(String requested) {
    if ("created".equals(requested)) {
        return "created_at";
    }
    if ("total".equals(requested)) {
        return "total_amount";
    }
    throw new IllegalArgumentException("unsupported sort column");
}

static String buildOrderQuery(String requested) {
    return "SELECT id FROM orders ORDER BY "
            + allowedSortColumn(requested);
}
```

`PreparedStatement` với placeholder dùng cho **giá trị** không thay trực tiếp tên cột. Hợp đồng API cần quy định sort keys được phép và kết quả với key không hợp lệ.

### 6.4. Không chọn exclusion theo mức “ồn” mà bỏ quên độ quan trọng

Một thư mục `legacy` có nhiều cảnh báo thường là nơi nợ kỹ thuật tích tụ. Nó cũng có thể chứa code xử lý dữ liệu quan trọng. Tập trung cải thiện rule/triage theo từng loại sẽ an toàn hơn việc ẩn toàn bộ thư mục chỉ vì số lượng issue lớn.

## 7. Exclude generated code: đúng hay sai tùy chức năng

Mã sinh có thể bao gồm:

- DTO, record-like methods, mapper;
- Client/server code từ OpenAPI/protobuf;
- ORM metadata hoặc bytecode enhancement;
- Code do annotation processor hoặc template generator tạo;
- Adapter bảo mật, serializer/deserializer;
- Mã build tự sinh được đóng gói vào sản phẩm.

Một quyết định phổ biến là exclude `generated/**` khỏi *style warnings*. Điều này **có thể hợp lý** nếu quy tắc style không dành cho mã sinh và mã đó có thể được tái tạo ổn định.

Nhưng tắt **mọi kiểm tra bảo mật** trên generated code có thể tạo điểm mù nếu generated code:

- Nhận dữ liệu client ở boundary;
- Map dữ liệu sai quyền truy cập;
- Thực thi câu lệnh SQL hoặc gọi filesystem;
- Dùng thư viện với cấu hình không an toàn;
- Được đóng gói vào artifact chạy thực.

### 7.1. Phân biệt mục tiêu loại trừ

| Mục đích exclusion | Có thể hợp lý? | Điều phải kiểm tra |
| --- | --- | --- |
| Bỏ style rule trên file sinh không sửa tay | Thường có lý | Rule chỉ kiểm tra style, generator xác định được |
| Bỏ report tại generated file nhưng vẫn dùng nó để tính call graph | Có thể | Analyzer hỗ trợ ngữ nghĩa này và không làm mất source-sink flow |
| Bỏ generated code khỏi SAST security flow | Rủi ro cao | Code có thực hiện xử lý nhạy cảm hoặc tạo sink/source không? |
| Bỏ file không tham gia artifact release | Có thể | Chứng minh file không được compile/package/runtime load |
| Bỏ test fixtures khỏi production bug gate | Có thể | Test code không có dữ liệu thật/credentials và không chạy trong production |

### 7.2. Câu hỏi “code sinh” không thay thế câu hỏi “code có chạy không?”

Một file do máy tạo vẫn có hành vi runtime. Được tạo tự động **không phải một thuộc tính bảo mật**.

Nếu code sinh được sửa bằng tay hoặc generator thay đổi phiên bản, suppression theo directory có thể che các đường lỗi mới mà nhóm không hay biết.

## 8. Exclude tests: tách mã chạy thật với rủi ro trong pipeline

Một tổ chức có thể chọn:

```text
Scan production Java classes for runtime bug rules
Run separate policy for test sources
```

Cách này có thể giảm nhiễu ở rule chỉ liên quan sản phẩm triển khai. Nhưng `src/test` không luôn “vô hại”:

- Test có thể chứa khóa API/secret thật được commit nhầm;
- Integration tests có thể gọi dịch vụ hoặc database thật;
- Fixture có thể chứa dữ liệu nhạy cảm;
- Test helpers có thể được copy vào production code;
- Build plugin và code generation trong test có thể có tác dụng phụ trên CI.

Vì vậy, một exclusion cho rule `RESOURCE_LEAK` trên test code không đồng nghĩa **nên tắt secret scanning hoặc dependency policy trong tests**.

**Tách rule theo loại tài sản** tốt hơn một luật đơn giản “bỏ hết tests” khi mục tiêu an toàn khác nhau.

## 9. Quét một module thay vì toàn dự án: nguy cơ đứt liên phương thức

Hãy xét hệ thống nhiều module Java:

```text
web-api
  -> user-service
      -> data-access
          -> JDBC
```

Luồng dữ liệu:

```text
HTTP request (web-api)
  -> UserService.findByName(input) (user-service)
  -> UserRepository.query(input) (data-access)
  -> Statement.executeQuery(sql)
```

Nếu chỉ quét `user-service`:

- Source HTTP có thể nằm ngoài phạm vi;
- Sink JDBC có thể nằm ngoài phạm vi;
- Một đoạn propagation giữa hai module có thể vẫn được đọc qua dependency bytecode hoặc summary, **nếu engine hỗ trợ**;
- Nhưng không thể mặc định analyzer đã quan sát toàn bộ source-to-sink route.

### 9.1. Ví dụ ba mảnh code

```java
// web-api
static void handle(String nameFromHttp, UserService service) {
    service.search(nameFromHttp);
}

// user-service
static final class UserService {
    void search(String input) {
        UserRepository.find(input);
    }
}

// data-access
static final class UserRepository {
    static void find(String value) {
        String sql = "SELECT id FROM users WHERE name = '" + value + "'";
        // Giả sử sql được truyền cho Statement.executeQuery ở đây.
    }
}
```

Nếu analyzer chỉ có code `user-service` và coi `UserRepository.find` là lời gọi opaque, đường taint có thể bị thiếu. Nếu nó giữ taint bảo thủ qua lời gọi unknown, kết quả có thể là nhiều cảnh báo không đặc hiệu hơn. **Cách engine xử lý unresolved external calls quyết định tác động chính xác**.

### 9.2. Phân biệt “không báo ở module” với “không thấy module”

Một số hệ thống có thể:

- Phân tích cả graph nhưng chỉ **report** ở các file thuộc module;
- Chỉ parse/code-index trong module;
- Resolve dependencies nhưng không đi sâu vào implementation;
- Dùng summary của phụ thuộc;
- Dựa trên cached whole-program facts có phiên bản.

Do đó, khi xem tùy chọn “project scope” cần hỏi: nó giới hạn **điểm báo cáo**, **đối tượng xây graph** hay **cả hai**?

## 10. Changed files, changed lines và new code: không đồng nhất

Ba phạm vi thường thấy trong CI:

1. **Changed files:** phân tích hoặc báo tại các file có thay đổi trong commit/PR.
2. **Changed lines:** chỉ quy chiếu issue vào dòng mới/sửa.
3. **New code period/baseline:** chỉ làm gate đối với issue được xem là mới theo tiêu chí ngày, nhánh, fingerprint hoặc lịch sử.

Chúng khác với:

4. **Whole-project analysis:** xét một tập module/classes được khai báo rộng hơn.
5. **Incremental analysis:** cập nhật kết quả từ lần trước; có thể vẫn duy trì thông tin toàn chương trình nếu invalidation và cache được thiết kế đúng.

### 10.1. Lỗi trên file không đổi vẫn có thể phát sinh từ thay đổi mới

Ví dụ:

```java
// Không đổi: ReportPrinter.java
static int printLength(String title) {
    return title.length();
}
```

Caller mới trong một file thay đổi:

```java
// Có đổi: ReportController.java
static int handle(boolean missing) {
    String title = missing ? null : "ready";
    return ReportPrinter.printLength(title);
}
```

Nếu chỉ tìm issue trên **dòng mới của ReportController**, công cụ có thể không xuất cảnh báo tại `title.length()` trong `ReportPrinter` — dù **đường gọi nguy hiểm vừa được tạo** trong code mới.

Một engine interprocedural có thể báo tại call site mới hoặc áp dụng summary của `printLength` để vẫn bắt lỗi; không nên mặc định diff-only luôn bỏ sót. Nhưng vấn đề cần kiểm tra là **vị trí phát hành finding và ngữ nghĩa cross-file propagation**.

### 10.2. “Không có new issues” chưa phải “không có bug mới”

Một bug có thể:

- Mới phát sinh do caller mới nhưng sink nằm trong file cũ;
- Đổi khả năng reachable của code cũ;
- Nảy sinh do dependency config thay đổi mà source không đổi;
- Chỉ lộ ra trên JDK/bytecode target mới;
- Bị issue matcher coi là “existing” dù đường nguy hiểm vừa xuất hiện.

Chính sách “chỉ fail khi có issue mới” hữu ích cho xử lý nợ kỹ thuật từng bước, nhưng cần các **kiểm soát bổ sung** cho rủi ro hệ thống và thay đổi tương tác.

## 11. Tại sao giảm độ sâu phân tích có thể tạo điểm mù?

Không chỉ file/rule; hệ thống có thể giới hạn:

- Độ sâu call chain;
- Số đường symbolic execution;
- Số lần unroll loop;
- Số phương thức hoặc class được mở rộng;
- Số bước fixpoint;
- Bộ nhớ và thời gian;
- Độ chính xác của context sensitivity;
- Kích thước points-to set hoặc summary.

Ví dụ một chuỗi dài:

```text
HTTP source
  -> controller.validate
  -> service.normalize
  -> helper.forward
  -> repository.buildSql
  -> JDBC sink
```

Nếu call depth chỉ đủ tới `helper.forward` và engine không có summary bảo thủ, nó có thể **không chứng minh được** luồng tới sink. Kết quả hợp lý phải được diễn giải là **chưa đủ thông tin cho đường dài**.

### 11.1. Độ sâu và độ nhạy không hoàn toàn giống nhau

- **Depth limit:** giới hạn số tầng gọi, vòng lặp hoặc đường được mở rộng.
- **Context sensitivity:** phân biệt caller/call site/receiver khi phân tích callee.
- **Path sensitivity:** phân biệt điều kiện các nhánh.
- **Field/array sensitivity:** phân biệt vị trí heap.

Giảm bất kỳ chiều nào có thể ảnh hưởng TP/FP theo cách khác nhau. Một mô hình bảo thủ khi bị giảm precision thường **tăng FP** thay vì trực tiếp bỏ sót bug, trong khi một engine dừng duyệt và coi đường chưa xét là an toàn có nguy cơ FN. Cần đọc **bảo đảm và cách xử lý unknown**.

### 11.2. Kết quả đúng cần có trạng thái incomplete/unknown

Một hệ thống lý tưởng phân biệt:

```text
SAFE (trong phạm vi và giả định đã công bố)
POSSIBLE_ERROR
UNKNOWN/INCOMPLETE (hết ngân sách hoặc thiếu model)
```

Đây là **nhãn khái niệm**; UI của từng sản phẩm có thể khác.

Nếu scanner timeout ở một phần nhưng dashboard chỉ hiển thị “0 issues”, không được diễn giải là toàn bộ vùng đã được chứng minh an toàn.

## 12. Giảm scope còn có thể làm kết quả của vùng *được quét* sai khác

Một suy nghĩ phổ biến là: “Chúng ta chỉ bỏ module `billing`, các kết luận trong module `web` vẫn như cũ.”

Điều này chưa chắc đúng nếu phân tích cần thông tin liên phương thức:

```text
web -> billing -> payment gateway
```

Nếu `billing` chứa:

- Validation bảo đảm input luôn non-null;
- Sanitizer cho nguồn untrusted;
- Tác dụng phụ ghi field;
- Method có thể ném ngoại lệ;
- Hợp đồng return và ownership;

thì bỏ `billing` khỏi call graph có thể khiến analyzer:

- **Báo dư** ở `web` vì không biết validation/sanitizer;
- **Bỏ sót lỗi** vì không còn thấy data flow hoặc side effects;
- Trả `Unknown`;
- Hoặc giữ nguyên kết quả nếu có summary đủ và đúng.

**Không thể dự đoán chỉ từ số tệp bị loại.** Phải hiểu **dependency giữa thuộc tính và vùng code**.

### 12.1. Ví dụ guard trong helper

```java
static String requireNonNullName(String value) {
    if (value == null) {
        throw new IllegalArgumentException("name required");
    }
    return value;
}

static int displayLength(String raw) {
    String name = requireNonNullName(raw);
    return name.length();
}
```

Nếu có summary chính xác “normal return of `requireNonNullName` is non-null”, analyzer có thể chứng minh sink an toàn. Nếu helper bị coi unknown, một model bảo thủ có thể đánh dấu return `MaybeNull` và báo dư.

Ngược lại, coi unknown return luôn non-null có thể loại FP ở ví dụ này nhưng **bỏ sót** bug thật ở helper khác trả null. Đây là lý do chiến lược với unresolved calls quan trọng.

## 13. Một thay đổi cấu hình có thể tác động tới nhiều quy tắc

Dùng ma trận phụ thuộc:

| Vùng/phần tử bị thay đổi | Rule có thể bị ảnh hưởng | Tại sao |
| --- | --- | --- |
| Bộ controller | Taint sources, authorization, input validation | Dữ liệu đầu vào và trust boundary |
| Repository/SQL adapters | SQL injection, resource leak, exception flow | Sink và vòng đời query |
| DTO/mapper | Nullability, deserialization, taint propagation | Field, return, validation |
| Service domain | Business invariant, null, arithmetic, concurrency | Logic và trạng thái chính |
| Library JAR | Interprocedural, runtime API modeling | Call graph, exception, side effects |
| Generated client | SSRF, credential handling, serialization | HTTP outgoing sink, token propagation |
| Test/config code | Secret scanning, integration side effects | Dữ liệu nhạy cảm và hành vi CI |
| Build configuration | Toàn bộ scanner scope và bytecode version | Artifact/classpath được quét |

Nên xem **tác động dây chuyền** thay vì chỉ đếm bao nhiêu dòng trong thư mục bị exclude.

## 14. Thiết kế thí nghiệm đo hậu quả trước khi áp dụng

Một quy trình đánh giá thay đổi:

### Bước 1 — Xác định lý do

Ví dụ: “Rule `NULL_DEREFERENCE` chiếm 40% tổng findings, làm reviewer bỏ qua cảnh báo mới.”

Lý do phải cụ thể hơn “quá nhiều issue”.

### Bước 2 — Ghi trạng thái gốc

Lưu:

```text
commit, tool version, rule pack, config hash
classpath/JDK and scanned artifact
scan scope: modules, paths, languages
findings by rule, module, severity, issue state
timeouts, unknowns and skipped inputs
quality gate thresholds, baseline
```

### Bước 3 — Phân loại một mẫu có nhãn

Chọn một tập issue đại diện, xác minh TP/FP/inconclusive bằng code trace, contract, test và reviewer. Không dùng mẫu chỉ gồm những case dễ suppress. Không ép “chưa xác minh” thành FP.

### Bước 4 — Đề xuất can thiệp nhỏ nhất

Ví dụ:

- Chỉnh summary library bị thiếu;
- Sửa annotation không phản ánh runtime;
- Thêm guard đúng hợp đồng;
- Suppress một case proven FP;
- Chuyển một rule style không áp dụng ra khỏi production gate;
- Giữ security rule với lịch scan riêng thay vì tắt vĩnh viễn.

### Bước 5 — Chạy A/B trên cùng artifact và tập rule khác không đổi

So sánh:

```text
Config A: current
Config B: proposed
Same source revision, classpath, JDK, build artifact
Same scanner version and comparable resource budget
```

Nếu scope khác thì phải ghi rõ **khác biệt scope là biến độc lập được thử nghiệm**, không được so số finding trần mà bỏ qua số file/call path được kiểm tra.

### Bước 6 — Kiểm tra các lỗi mẫu đã biết

Tạo tập ví dụ Java có:

- Bug thật null dereference;
- Bug thật SQL source-to-sink qua nhiều module;
- Resource leak trên đường ngoại lệ;
- Ví dụ false positive có điều kiện nhánh bất khả thi;
- Safe API/validation case.

So cấu hình mới có còn báo các bug thật quan trọng và giảm FP đã xác minh không.

### Bước 7 — Đánh giá thay đổi coverage và rủi ro

Đo **các rule còn hoạt động**, **tập file/module/bytecode được quét**, **unknown/timeout** và **sự thay đổi TP/FP trên mẫu**.

### Bước 8 — Phê duyệt có điều kiện

Với rule bảo mật/rủi ro cao hoặc exclusion diện rộng, cần người chịu trách nhiệm, mục tiêu, lý do, kiểm soát thay thế, ngày rà soát và cách rollback.

### Bước 9 — Theo dõi sau triển khai

Khi rule version, dependency, code hoặc threat model đổi, đánh giá lại. Một quyết định đúng hôm nay có thể trở nên không phù hợp trong release sau.

## 15. Coverage: cần rõ mẫu số và ý nghĩa

Dashboard có thể ghi “Coverage 98%”. Con số này là gì?

- 98% **số dòng mã** được scanner ghé qua?
- 98% **file được include**?
- 98% **module trong repository**?
- 98% **rule đã bật**?
- 98% **classpath classes được resolve**?
- 98% **đường đi** được explorer khảo sát?
- 98% **bug đã biết** được phát hiện trong benchmark?

Những khái niệm này **khác nhau**. Không có cách đo tổng quát “98% mọi hành vi Java khả thi đã được kiểm tra” từ một tỷ lệ file.

### 15.1. Ví dụ phép đếm files gây ảo tưởng

Giả sử 1.000 file Java được tracked. Scanner include 990 file và exclude 10 file liên quan tới authorization, SQL sinks và payment policy.

Tỷ lệ include theo file:

\[
990/1000 = 99\%
\]

Nhưng 10 file nhỏ ấy có thể nằm trên những **đường xử lý nhạy cảm nhất**. Không được kết luận “99% file coverage đồng nghĩa 99% bảo vệ an ninh”.

### 15.2. Tỷ lệ rule bật cũng có bẫy

Nếu bật 100 rule style và tắt một rule SQL injection:

```text
Enabled rules = 100/101 ≈ 99%
```

Thống kê này vẫn bỏ sót một thuộc tính bảo mật quan trọng. Nên đo coverage theo **nhóm tài sản, rule category, source/sink và những đường nghiệp vụ quan trọng**, không chỉ tổng số.

## 16. Không đánh đồng scan time với giá trị kiểm soát

Một team có thể giảm thời gian CI từ 20 phút xuống 5 phút bằng cách bỏ phân tích liên phương thức. Đây là lợi ích thực về năng suất, nhưng phải lượng hóa chi phí:

| Hướng giảm chi phí | Lợi ích | Rủi ro cần đo |
| --- | --- | --- |
| Cache/incremental đúng dependency | Ít chạy lại công việc không đổi | Cache invalidation, artifact provenance |
| Chạy quick scan trong PR, deep scan theo lịch | PR nhanh | Độ trễ phát hiện đến khi deep scan; release có được chặn khi cần? |
| Giảm path budget | Giảm CPU/solver | Bỏ đường lỗi dài; incomplete result |
| Loại rule style khỏi blocking gate | Giảm phiền khi review | Backlog không có owner dễ bị bỏ quên |
| Exclude generated styling | Giảm nhiễu ở mã không sửa tay | Đừng xóa security analysis trên code sinh có hành vi runtime |
| Giảm số module quét | Tiết kiệm nhiều thời gian | Thiếu cross-module edges, sink/source |
| Bỏ hẳn scanner | Nhanh nhất | Mất một lớp kiểm soát phát hiện tĩnh |

### 16.1. Chiến lược hai tầng

Có thể dùng:

- **Fast PR checks:** rule độ tin cậy cao, static lint nhẹ, một số kiểm tra null/security hữu ích, kết quả kịp thời.
- **Deep full scans:** phân tích liên phương thức, heap/taint, rule chi phí cao trên artifact release, lịch định kỳ hoặc trước mốc phát hành.
- **Release policy:** quy định khi nào deep scan bắt buộc hoàn tất, điều kiện ngoại lệ, ai duyệt.
- **Monitoring:** theo dõi những issue mới phát hiện sau khi code đã merge; không coi lịch quét như một lời bảo đảm tức thời.

Một lịch deep scan định kỳ **không tương đương** kiểm tra mọi commit trước merge. Nếu bug có thể lên production trước lượt deep scan, rủi ro phát hiện muộn phải được ghi nhận.

## 17. Risk register cho một exception cấu hình

Một quyết định có thể ghi bằng mẫu:

```text
Change ID: EXC-2026-014
Type: Narrow suppression / Rule disable / Path exclusion / Scope reduction
Exact scope: [rule ID, file/class/method, modules, CI stage]
Reason: [proven FP, tool issue, cost, policy mismatch]
Evidence: [path condition, tests, benchmark, tool documentation]
Expected benefit: [fewer FPs / lower runtime]
Potential lost detection: [specific defect classes]
Affected assets: [critical data/paths/modules]
Compensating controls: [unit/integration/security tests, review, deep scan]
Owner: [team]
Approver: [responsible authority]
Date and expiration: [date]
Re-enable condition: [tool upgrade or risk threshold]
Rollback instruction: [restore rule/exclusion and rescan]
```

Đây là mẫu quản trị, **không phải cấu hình thực thi**. Tránh ghi bí mật, dữ liệu cá nhân hoặc đường dẫn production nhạy cảm vào log công khai.

### 17.1. Các tiêu chí để phê duyệt có căn cứ

Một ngoại lệ đáng tin thường trả lời được:

1. **Cụ thể loại bỏ điều gì?** Rule/đường dẫn/module/độ sâu/chuỗi phiên bản nào?
2. **Lỗi thật nào không còn được tìm bằng kiểm soát này?**
3. **Tại sao chấp nhận rủi ro ấy?** Số liệu FP, chi phí, mục tiêu nghiệp vụ.
4. **Có kiểm soát bù trừ nào?** Test, review, scanner khác, full scan.
5. **Ai chịu trách nhiệm và khi nào hết hạn?**
6. **Khi nào tự động hoặc thủ công đánh giá lại?**

Nếu không thể nói rõ mất gì, thay đổi chưa được đánh giá đầy đủ.

## 18. CI gate, baseline và sự khác biệt giữa “không chặn” với “không phát hiện”

Một báo cáo có thể ghi:

```text
Static analysis: PASSED
New High issues: 0
Existing issues: 48
Excluded paths: 3
Skipped classes: 7
Unknown external calls: 12
Quality gate: PASS
```

Kết luận đúng:

> Với rule, scope, baseline và gate hiện tại, không có **issue mới mức High được phát hành** khiến gate thất bại.

Không được kết luận:

> Dự án không có lỗ hổng hoặc mọi class đều đã được kiểm tra đủ.

### 18.1. Một quy tắc thay đổi có thể làm dashboard đẹp lên mà không sửa mã

Nếu cấu hình loại `legacy/**`, 20 issue có thể biến mất khỏi dashboard. Nhưng nếu code ở `legacy` vẫn được đóng gói và chạy, **hành vi của ứng dụng không thay đổi**.

Vì vậy, khi số issue giảm mạnh sau thay đổi scanner config, nên yêu cầu:

- Diff cấu hình;
- Danh sách findings bị ẩn/không còn scan;
- Tác động tới các rule và module;
- Kết quả từ config cũ và mới trên cùng artifact;
- Phê duyệt và kiểm soát bù trừ.

### 18.2. Baseline có thể hữu ích nhưng không xóa nợ

Baseline cho phép policy “không tạo thêm nợ mới”, trong khi vẫn lưu vấn đề cũ. Điều kiện quan trọng:

- Baseline issue còn hiển thị và có owner;
- Issue được đánh giá lại khi code/impact đổi;
- Matching không nhầm issue mới thành cũ;
- Một finding không bị suppress chỉ vì thay đổi số dòng/source mapping.

### 18.3. Chuyển rule sang “information only” phải có kênh xử lý

Nếu rule không làm fail gate nhưng alert vẫn được ghi nhận, cần cơ chế backlog/triage. Bằng không, **sự tồn tại hình thức của một report** không bảo đảm người phụ trách có nhìn thấy hay xử lý rủi ro.

## 19. Một ví dụ cụ thể: exclude để che FP có thể che TP gần đó

Xét:

```java
final class ReportService {
    static int safeLength(boolean allowed) {
        String value = null;
        if (allowed) {
            value = "ready";
        }
        if (allowed) {
            return value.length();
        }
        return 0;
    }

    static int unsafeLength(boolean allowed) {
        String value = null;
        if (allowed) {
            value = "ready";
        }
        return value.length();
    }
}
```

### 19.1. Cảnh báo có thể là FP ở `safeLength`

Một phân tích path-insensitive có thể join `value ∈ {null,non-null}` sau nhánh thứ nhất, rồi cảnh báo tại `safeLength`. Nhưng đường tới `value.length()` luôn có `allowed==true` và `value=="ready"`. Không có input gây NPE ở đó trong mã này.

### 19.2. Cảnh báo là TP ở `unsafeLength`

Với `allowed=false`, `value==null` tại dereference. Đây là lỗi thật có witness.

### 19.3. Ba lựa chọn xử lý

| Quyết định | `safeLength` | `unsafeLength` |
| --- | --- | --- |
| Giữ rule, sửa phân tích/guard hoặc suppress hẹp một FP | Không còn nhiễu tại FP đã xác minh | TP vẫn được phát hiện |
| Exclude cả class `ReportService` | Có thể hết FP | TP trong cùng class cũng có thể bị ẩn |
| Disable nullability toàn dự án | Hết loại cảnh báo này | Mất lớp kiểm soát trên nhiều class |

**Bài học:** Một rule hoặc file thường chứa **cả cảnh báo dư lẫn cảnh báo thật**. Không nên dùng công cụ quá rộng để giải quyết một trường hợp cục bộ.

## 20. Tại sao suppress một dòng cũng cần theo dõi về sau?

Giả sử tại một thời điểm:

```java
static int safe(boolean flag) {
    String text = null;
    if (flag) {
        text = "ok";
    }
    if (flag) {
        return text.length();
    }
    return 0;
}
```

Một suppression cụ thể cho cảnh báo FP ở `text.length()` có thể hợp lý.

Sau refactor, code thành:

```java
static int nowUnsafe(boolean flag) {
    String text = null;
    if (flag) {
        text = "ok";
    }
    return text.length();
}
```

Nếu suppression tự động bám vị trí/rule và tiếp tục ẩn finding sau refactor, **bug mới có thể bị bỏ qua**.

Do đó:

- Suppression cần giải thích **bất biến nào** khiến đường lỗi không khả thi;
- Reviewer phải xem lại khi hàm, call chain, guard hoặc API contract đổi;
- Nên có test cho lập luận ban đầu;
- Nên có expiration hoặc trigger đánh giá lại, không coi suppress là vĩnh viễn.

### 20.1. Độ ổn định của fingerprint quan trọng

Các engine định danh finding khác nhau (theo symbol, AST, line, rule, fingerprint). Một suppression có thể bám “đúng chỗ” hoặc vô tình bám cả lỗi mới tùy cách match. Không nên giả định nó chỉ loại đúng một trường hợp mãi mãi.

## 21. Đo rủi ro theo đường nghiệp vụ, không chỉ tỷ lệ file

Với một ứng dụng Java nhiều module, hãy xác định **đường nghiệp vụ trọng yếu**:

```text
Đăng nhập / xác thực
Tạo đơn hàng / tính tiền
Truy cập dữ liệu nhiều tenant
Thực hiện thanh toán
Nhập file do khách hàng upload
Xử lý webhook và queue
Xuất báo cáo chứa dữ liệu nhạy cảm
```

Sau đó gắn **source, sink, invariant và rule category**:

| Luồng | Thuộc tính cần được kiểm tra | Hậu quả nếu giảm scope |
| --- | --- | --- |
| HTTP → repository → SQL | SQL injection, parameterization | Đứt trace hoặc không thấy sink |
| User ID → tenant data | Authorization/IDOR | Rule khác vẫn có thể pass dù dữ liệu bị lộ |
| Order → price → database | Overflow, tiền tệ, transaction invariants | Không phát hiện lỗi tính tiền hoặc thiếu atomicity |
| File upload → filesystem | Path traversal, file constraints | Bỏ nguồn hoặc thao tác file nhạy cảm |
| Secret → logging | Sensitive data exposure | Không thấy source bí mật hoặc logging sink |
| Stream → close | Resource ownership/lifecycle | Bỏ đường ngoại lệ, báo sai hoặc bỏ sót leak |

**Lưu ý:** Không phải mọi rule static analysis tự hiểu business authorization hoặc atomicity phân tán. Ma trận này dùng để xác định **những kiểm soát cần có**, không tuyên bố một analyzer bảo đảm mọi thuộc tính trong bảng.

## 22. Checklist kiểm tra trước khi thay đổi cấu hình

- [ ] Đã đọc định nghĩa rule và xác minh ít nhất một số cảnh báo đại diện chưa?
- [ ] Đã phân biệt TP, FP, policy mismatch và unknown/incomplete chưa?
- [ ] Can thiệp này ẩn **report**, bỏ **analysis** hay đổi **quality gate**?
- [ ] Chính xác rule/file/path/module/class nào bị ảnh hưởng?
- [ ] Có source/sink/validator/callee nằm trong vùng loại bỏ không?
- [ ] Những đường nghiệp vụ quan trọng có đi qua vùng bị loại không?
- [ ] File bị exclude có thực sự không tham gia artifact runtime không?
- [ ] Generated code có mang behavior bảo mật hoặc dữ liệu nhạy cảm không?
- [ ] Nếu dùng diff/new-code-only, những issue cũ và tương tác cross-file được xử lý ra sao?
- [ ] Classpath/JDK/dependency của scan A và B có cùng phiên bản không?
- [ ] Scanner có hiển thị timeout/skipped classes/unknown không?
- [ ] Có đo ít nhất một tập TP/FP/FN hoặc trường hợp kiểm thử đã biết chưa?
- [ ] Rule bị tắt có được thay bằng kiểm soát tương đương và có bằng chứng không?
- [ ] Có lựa chọn giảm nhiễu **hẹp hơn** trước khi disable/exclude toàn phần không?
- [ ] Quyết định có owner, approver, expiry và rollback plan không?
- [ ] CI dashboard có thể phân biệt issue đã sửa với issue chỉ bị ẩn không?
- [ ] Đã chạy lại full/deep scan khi cần trước release chưa?
- [ ] Bằng chứng và giới hạn còn lại đã được ghi vào issue/PR/release note chưa?


## 23. Bài tập tình huống

Các bài tập yêu cầu xác định **phần thông tin sẽ mất**, không chỉ chọn cách khiến dashboard có ít cảnh báo nhất.

### Bài 1 — Giảm 18 issue không sửa mã

Sau khi disable rule, dashboard giảm từ 30 xuống 12 findings; không có tệp Java nào được sửa. Nhóm có thể báo “đã sửa 18 bug” không? Những thông tin gì cần thu thập trước khi chấp nhận thay đổi?

### Bài 2 — Tính precision và recall

Tập kiểm chứng có 12 bug thật. Config A có 9 TP, 6 FP, 3 FN. Một rule X tạo 1 TP và 5 FP. Tắt rule X, kết quả các rule khác giữ nguyên. Hãy tính precision/recall trước và sau; giải thích vì sao “precision tốt hơn” chưa đủ để quyết định tắt X.

### Bài 3 — Caller mới, sink ở file cũ

```java
// ReportPrinter.java, không được sửa
static int printLength(String text) {
    return text.length();
}
```

```java
// ReportController.java, thêm trong PR
static int handle(boolean missing) {
    return ReportPrinter.printLength(
        missing ? null : "ok");
}
```

CI chỉ fail với issue có vị trí ở **dòng mới**. Nếu tool báo NPE ở `ReportPrinter`, CI có thể pass không? Có đường bug thật không? Đề xuất điều chỉnh cách report/gate.

### Bài 4 — SQL helper bị exclude

Luồng Java:

```text
HTTP query parameter
  -> WebController
  -> LegacySqlBuilder (excluded)
  -> Repository
  -> Statement.executeQuery
```

Nêu hai cách tool có thể xử lý helper bị exclude và hệ quả. Để giảm style warnings ở helper, biện pháp thay thế nào ít rủi ro hơn?

### Bài 5 — Một FP và một TP trong cùng class

```java
static int safe(boolean enabled) {
    String value = null;
    if (enabled) value = "ok";
    if (enabled) return value.length();
    return 0;
}

static int unsafe(boolean enabled) {
    String value = null;
    if (enabled) value = "ok";
    return value.length();
}
```

Analyzer báo possible NPE ở cả hai phương thức. Giải thích đường thực và hệ quả nếu exclude toàn class.

### Bài 6 — Mã sinh từ OpenAPI

Một nhóm exclude `generated/**` khỏi mọi rule vì “chỉ có máy viết”. Generated adapter nhận HTTP request và được đóng gói trong JAR. Tại sao kết luận “không cần security scan” thiếu căn cứ? Nên phân biệt loại rule nào?

### Bài 7 — Test code cũng có policy bảo mật

Nhóm muốn bỏ `src/test/**` vì resource leak warnings. Một file test chứa token thật do người dùng commit nhầm. Có nên loại secret scanning của test code cùng lúc không? Vì sao?

### Bài 8 — Giảm phân tích xuống một module

Ứng dụng có ba module: `web-api` nhận dữ liệu HTTP; `domain-service` biến đổi; `data-access` xây SQL. Chỉ scan `domain-service` có thể ảnh hưởng những phần nào của source-to-sink flow? Nếu scanner giữ thông tin từ dependency bytecode/summary, kết quả có thể khác thế nào?

### Bài 9 — Giới hạn call-depth

Rule taint chỉ mở 3 tầng gọi, còn đường thật cần 5 tầng. Scanner báo 0 finding. Có thể nói đường đã được chứng minh an toàn không? Vì sao trạng thái `Unknown` tốt hơn im lặng?

### Bài 10 — Hạ severity so với disable

A tắt hẳn `RESOURCE_LEAK`. B vẫn xuất findings nhưng đổi severity xuống `INFO` để không block PR. Cấu hình nào giữ nhiều dữ liệu triage hơn? Cần cơ chế quản trị gì để B không thành “có report nhưng không ai đọc”?

### Bài 11 — External call bị bỏ khỏi scope

Một API bên ngoài có thể trả `null`. Khi thiếu bytecode, ba mô hình: (a) return `Unknown`, (b) return luôn `NonNull`, (c) summary xác minh chính xác. So sánh rủi ro FP/FN khi caller gọi `result.length()`.

### Bài 12 — “99% số file được quét”

Một repo có 1.000 file Java; 990 được include. Mười file còn lại chứa authorization và SQL execution. Có thể suy rằng 99% rủi ro bảo mật đã được kiểm tra không? Nêu hai loại số liệu bổ sung.

### Bài 13 — So hai cấu hình khác artifact

Config A scan JAR build bằng JDK 17, config B scan JAR build bằng JDK 21, dependencies không giống nhau. So số issue trần có công bằng không? Để thí nghiệm ảnh hưởng rule config, cần cố định gì?

### Bài 14 — Suppression hết đúng sau refactor

Cảnh báo NPE từng được xác minh là FP vì guard đảm bảo `value!=null`. Sau refactor, guard bị xóa và `value` có thể null, nhưng suppression vẫn ẩn cảnh báo. Nêu biện pháp phát hiện tình huống này và điều kiện rà soát suppression.

### Bài 15 — Deep scan chạy mỗi tuần

CI PR chỉ chạy quick scan, full taint scan cuối tuần; ứng dụng deploy giữa tuần. Rủi ro nào xuất hiện? Trường hợp nào cần deep scan trước release hoặc có review bổ sung?

### Bài 16 — Thư mục không nằm trong artifact

Thư mục chứa mã ví dụ, không compile, không chạy test và không được đóng gói. Nó có nhiều style warnings. Có thể exclude khỏi production style scan không? Chứng cứ nào phải giữ? Điều đó có đồng nghĩa không cần kiểm tra secrets không?

### Bài 17 — Không có SQL injection warning nhưng thiếu quyền

Một service dùng `PreparedStatement` đúng nên không báo SQL injection, nhưng query theo `orderId` không ràng buộc tenant. Vì sao không thể tắt toàn bộ security scan? Rule/kiểm soát bổ sung nào cần xem?

### Bài 18 — Baseline che thay đổi reachable

Một issue ở method cũ vẫn mang fingerprint trong baseline; PR mới tạo caller khiến method đó có thể nhận `null`. Gate “không có issue mới” vẫn pass. Vì sao trạng thái issue không đủ đại diện rủi ro mới?

### Bài 19 — Thay đổi annotation để hết cảnh báo

Một nhóm gắn `@NonNull` lên return của thư viện dù implementation có thể trả `null`. Analyzer tin annotation nên findings biến mất. Đây có phải cải thiện bảo mật thật không?

### Bài 20 — Đề xuất ngoại lệ hợp lý

Một rule có 70% cảnh báo được xác nhận là FP trong mẫu 50 issue, nhưng có một số TP bảo mật nghiêm trọng. Nhóm muốn tắt rule vì CI quá chậm. Đề xuất kế hoạch bao gồm kỹ thuật giảm FP, phân tầng CI, phép đo, approval, expiry và điều kiện rollback.

## 24. Gợi ý đáp án

- **Bài 1:** Không. 18 findings bị ẩn không đồng nghĩa 18 bug được sửa. Phải xem config diff, danh sách issue biến mất, TP/FP, scope, classpath, trạng thái unknown và artifact đã quét.
- **Bài 2:** Ban đầu precision `9/15=60%`, recall `9/12=75%`. Sau tắt X: TP=8, FP=1, FN=4, precision `8/9≈88,9%` và recall `8/12≈66,7%`. Phải xét mức độ nghiêm trọng của TP bị mất và kiểm soát thay thế.
- **Bài 3:** Với `missing=true`, caller truyền `null` tới `printLength` và gây NPE thật. Gate dựa vị trí dòng mới có thể pass dù sink ở file cũ. Nên giữ cross-file call trace, kiểm tra issue đổi reachable và có cơ chế gate theo tác động của PR.
- **Bài 4:** Engine có thể bỏ helper khỏi graph làm đứt propagation, hoặc vẫn tính summary/bytecode nhưng không báo findings ở helper. Cần xác minh bằng thử nghiệm. Có thể loại riêng style rule ở vùng này thay vì toàn bộ SAST.
- **Bài 5:** `safe` chỉ dereference khi `enabled=true` và `value="ok"` → không NPE; cảnh báo có thể FP kỹ thuật. `unsafe(false)` ném NPE → TP. Exclude class có thể ẩn cả hai.
- **Bài 6:** Code sinh vẫn có thể chạy và xử lý input/sink bảo mật. Có thể bỏ rule style không áp dụng, nhưng phải xét security rules và bytecode thực được đóng gói.
- **Bài 7:** Không tự loại secret scanning; nó kiểm tra một tài sản/policy khác resource ownership. Tách phạm vi theo rule category, vẫn rà soát credential và dữ liệu nhạy cảm trong tests.
- **Bài 8:** Source HTTP và SQL sink có thể nằm ngoài module được scan; flow liên phương thức bị mất nếu không có graph/summary. Nếu engine đọc đầy đủ dependency implementations hoặc summary, một số phân tích vẫn giữ đường. Phải đọc nghĩa của `scope`.
- **Bài 9:** Không. Vượt call-depth là chưa bao phủ đủ; `Unknown` cho biết chưa kết luận, tránh coi “không cảnh báo” là an toàn. Cần phân tích sâu hơn hoặc review/test đường đó.
- **Bài 10:** B giữ nhiều dữ liệu hơn nếu vẫn phát hành findings. Nhưng cần owner, backlog, lịch review và chính sách escalation; không có triage thì việc giữ report ít giá trị.
- **Bài 11:** (a) Mô hình bảo thủ có thể tăng FP nhưng tránh giả định không căn cứ; (b) có thể gây FN khi return thật null; (c) summary đúng và hợp lệ với version/runtime có thể giúp chính xác hơn.
- **Bài 12:** 99% chỉ theo số file, không đại diện 99% luồng nhạy cảm. Nên đo critical-flow coverage, source/sink/call graph completeness và rule coverage theo tài sản.
- **Bài 13:** Không. JDK, dependencies và artifact khác làm kết quả có nhiều biến gây nhiễu. Cần cố định commit, toolchain, classpath, binary hash, scanner/rule version, cấu hình và budget rồi chỉ đổi biến đang thử.
- **Bài 14:** Suppression cần owner, giải thích invariant/path proof, test các nhánh, expiry/review trigger khi guard/refactor đổi; khi không còn invariant thì gỡ suppression và scan lại.
- **Bài 15:** Bug có thể deploy trước khi deep scan phát hiện. Với critical flow hoặc release rủi ro cao, yêu cầu deep scan trước phát hành hoặc review bổ sung; khi phát hiện trễ cần đánh giá rollback/hotfix theo chính sách.
- **Bài 16:** Có thể exclude style production nếu chứng minh file không tham gia build/runtime; giữ build config và source-set evidence. Nhưng secrets và repository policy có thể vẫn áp dụng cho thư mục đó.
- **Bài 17:** SQL injection chỉ một loại lỗi; authorization, tenant isolation, data exposure vẫn còn. Cần kiểm tra quyền theo authenticated principal và test cross-tenant, không tự tin scanner phát hiện mọi business access-control bug.
- **Bài 18:** Fingerprint cũ có thể che đường lỗi mới phát sinh từ caller mới. Baseline quản lý nợ hiện hữu, không tự phản ánh thay đổi reachability; phải xem cross-file analysis và semantics của issue matching.
- **Bài 19:** Không. Annotation có thể đổi giả định analyzer mà không đổi Java runtime. Nếu implementation trả null, việc không báo có thể là FN. Phải xác minh postcondition và sửa implementation/annotation cho nhất quán.
- **Bài 20:** Trước tiên kiểm tra mẫu FP có đại diện; sửa library models/annotations và làm rõ invariants; suppress hẹp FP proven; cân nhắc PR scan nhẹ và deep scan trước release; đo TP/FP/FN, runtime, unknown, critical flows; có owner, approver, expiry, trigger mở lại và rollback. Không disable mọi nơi chỉ vì số FP cao.

## 25. Thực hành lập báo cáo so sánh cấu hình

Ví dụ nhóm đang cân nhắc exclusion:

```text
Config A:
  Modules: web, service, data, legacy
  Rules: NULL, RESOURCE, SQL_INJECTION, STYLE
  Findings: 74
  Status: completed within scope A

Config B:
  Modules: web, service, data
  Rules: NULL, RESOURCE, SQL_INJECTION, STYLE
  Excluded: legacy
  Findings: 39
  Status: completed within scope B
```

Một bản đánh giá cần bổ sung:

| Câu hỏi | Bằng chứng cần thu thập |
| --- | --- |
| 35 issue không còn là loại gì? | Diff finding ID theo rule, module, severity và state |
| Bao nhiêu FP đã chứng minh? | Review path condition, API contract, test |
| Có TP bị mất không? | Bộ ví dụ bug thật, benchmark và triage |
| Legacy có nằm trong artifact chạy không? | JAR/classpath/build provenance |
| Luồng nguồn–đích có đi qua legacy? | Call graph/taint summary |
| Trạng thái `completed` nói về phạm vi nào? | Analysis scope, unknown, skipped classes |
| Có thay thế ít xâm lấn không? | Rule-specific exclusion, local suppression |
| Ngoại lệ được quản lý ra sao? | Owner, approver, expiry, compensating controls |

Kết luận được phép:

> Config B xuất ít hơn 35 finding **vì phạm vi kiểm tra/báo cáo đã thay đổi**. Chưa có chứng cứ những lỗi tương ứng đã được sửa. Cần xác định code legacy có chạy, và ảnh hưởng tới luồng bảo mật trước khi dùng B làm gate release.

Kết luận không có căn cứ:

> Chất lượng code tăng tương ứng với tỷ lệ giảm số issue.

## 26. Tổng kết

- **Disable rule, suppress, exclude và reduce scope là các can thiệp khác nhau**. Phải biết thay đổi có ẩn report, bỏ analysis hay đổi quality gate.
- **Ít finding không đồng nghĩa ít bug**. Precision có thể tăng trong khi recall giảm và lỗi thật không còn được phát hiện.
- **Một FP đã chứng minh nên được xử lý với phạm vi tối thiểu**, tránh làm biến mất TP trong cùng rule/class/module.
- **Generated code, legacy và các file nhỏ vẫn có thể là code nhạy cảm** nếu chứa source, sink, validation hoặc logic được triển khai.
- **Changed-code gate không bao phủ tự động mọi tương tác cross-file**. Caller mới có thể làm reachable một bug ở file cũ.
- **Giới hạn path/call depth hoặc thiếu thư viện phải được coi là unknown/incomplete** khi chưa có bảo đảm bao phủ; không tự xem là safe.
- **A/B phải chạy trên cùng artifact và đầu vào tương đương**. Chỉ số cần có TP, FP, FN, coverage theo luồng trọng yếu, skipped classes và chi phí thực thi.
- **CI xanh chỉ chứng minh gate hiện tại đã thỏa**. Issue bị ẩn vẫn có thể tồn tại trong runtime.
- **Ngoại lệ có tác động bảo mật cần owner, bằng chứng, giới hạn, biện pháp bù trừ, hạn đánh giá lại và cách khôi phục**.

**Thuật ngữ:** true positive, false positive, false negative, precision, recall, rule disable, exclusion, suppression, severity, scan scope, changed-files, new-code baseline, interprocedural analysis, call graph, taint propagation, soundness, unknown/incomplete, compensating control, risk acceptance, quality gate, regression test.

**Định hướng tham khảo:** Lý thuyết data-flow analysis, abstract interpretation và soundness; tài liệu chính thức về exclusions, suppressions, baselines của **đúng phiên bản** scanner đang sử dụng; quy trình secure coding và risk acceptance của tổ chức. Những tên rule, kết quả đo và cấu hình trong bài là **ví dụ giả định phục vụ giảng dạy**, không phải tuyên bố hiệu năng hay bảo đảm của một sản phẩm cụ thể.

