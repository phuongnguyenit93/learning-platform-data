# Phân biệt phân tích cục bộ, toàn phạm vi và theo thay đổi

## 1. Một lần quét Java nên xem bao nhiêu mã?

Khi lập trình viên sửa một dòng trong `UserController.java`, IDE thường cần trả cảnh báo gần như ngay lập tức; trong khi pipeline CI của cả hệ thống có thể cần phát hiện một đường **taint từ HTTP đến SQL sink** đi xuyên qua nhiều module. Nếu chạy lại toàn bộ phân tích liên phương thức, toàn classpath và mọi rule sau từng ký tự gõ, độ trễ có thể quá cao. Nhưng nếu chỉ kiểm tra chính dòng vừa sửa, bộ phân tích có thể bỏ sót lỗi sinh ra ở **một phương thức hoặc module không thay đổi**.

Từ đó xuất hiện ba cách tiếp cận thường được nhắc đến:

1. **Phân tích cục bộ (local analysis):** tập trung vào một đơn vị nhỏ như biểu thức, phương thức, class hoặc một vùng code có ngữ cảnh hạn chế.
2. **Phân tích toàn phạm vi (full-scope analysis):** xét toàn bộ các đơn vị thuộc **phạm vi đã khai báo** cùng các quan hệ cần thiết; ví dụ cả một module, project hoặc ứng dụng với dependency được mô hình hóa.
3. **Phân tích theo thay đổi (change-based/incremental analysis):** dùng thông tin thay đổi và quan hệ phụ thuộc để **chỉ tính toán lại những kết quả có thể bị ảnh hưởng**, hoặc chỉ **hiển thị/chặn những findings liên quan thay đổi**. Hai hành vi ấy rất khác nhau và phải được phân biệt.

Bài **Phân biệt phân tích cục bộ, toàn phạm vi và theo thay đổi** thuộc chương **Tối ưu phân tích** trong module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Trọng tâm là nguyên lý phân tích tĩnh Java **mã nguồn/bytecode** từ CFG, luồng dữ liệu, diễn giải trừu tượng, điểm cố định và phân tích liên phương thức đến cách tối ưu quét trong **IDE, build, CI**, đọc cảnh báo và tránh false positive/false negative.

**Sau bài học, bạn có thể:** mô tả chính xác phạm vi chứng cứ của mỗi chiến lược; phân biệt việc **phân tích ít mã hơn** với **tái sử dụng kết quả để vẫn bao phủ toàn bộ phạm vi**; nhận diện thay đổi lan truyền qua call graph, API, annotation và library models; chọn chiến lược phù hợp mức rủi ro/độ trễ; và thiết kế phép thử bảo vệ độ bao phủ sau tối ưu.

> **Thuật ngữ:** Các nhãn *local*, *full*, *incremental* là các **khái niệm kiến trúc**, không phải tùy chọn chuẩn có cùng tên và ngữ nghĩa ở mọi công cụ SAST. Khi triển khai phải kiểm tra tài liệu/phiên bản, rule được hỗ trợ và phạm vi thật của analyzer đang dùng.

## 2. Ba câu hỏi độc lập: phạm vi, lượng tính toán và lượng hiển thị

Trước khi so sánh chiến lược, hãy tách **ba trục quyết định**:

| Trục | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Phạm vi ngữ nghĩa** (*semantic scope*) | Những phương thức, lớp, module, entry points và library effects nào được xét khi suy luận? | Chỉ method `search`, cả module `service`, hay controller → service → repository? |
| **Phạm vi tính toán lại** (*recomputation scope*) | Những phân tích trung gian nào thực sự chạy lại sau một thay đổi? | Phân tích lại toàn bộ call graph hoặc chỉ cập nhật SCC/summaries bị ảnh hưởng. |
| **Phạm vi báo cáo/gate** (*reporting scope*) | Finding nào được hiển thị hoặc khiến build FAIL? | Chỉ warning ở dòng thay đổi, chỉ findings mới so baseline, hoặc mọi findings. |

Hai lượt quét có thể đưa ra **cùng báo cáo chỉ gồm finding mới**, nhưng một lượt đã phân tích toàn bộ project còn lượt kia chỉ phân tích file sửa. Không nên gán chúng cùng một mức bảo đảm.

### 2.1. Hình dung bằng một đồ thị phụ thuộc

```mermaid
flowchart LR
    A["Controller.java: nguồn HTTP"] --> B["Service.java: chuẩn hóa/kiểm tra"]
    B --> C["Repository.java: SQL sink"]
    B --> D["Validator.java: hợp đồng đầu vào"]
    C --> E["JDBC + library models"]
    F["Cache/summary đã xác minh"] -. "kết quả không đổi" .-> B
    F -. "kết quả không đổi" .-> C
```

Một thay đổi ở `Validator.java` có thể ảnh hưởng lời gọi từ `Service.java`; thông tin đó có thể tiếp tục ảnh hưởng cảnh báo tại `Repository.java` dù **file repository không đổi**. Vậy một policy chỉ xem các dòng Git diff **không phải** phép thay thế tự động cho phân tích phụ thuộc.

### 2.2. Hai ý nghĩa của "cục bộ"

Trong tài liệu và sản phẩm, *local* có thể chỉ:

- **Nội phương thức (*intraprocedural*):** xét CFG/data flow trong một method, dùng các giả định hoặc summary đối với lời gọi ra ngoài.
- **Phạm vi file/class/module:** chỉ chạy rule trên một tập file nhỏ, dù mỗi rule có thể gọi thư viện hoặc tham khảo summary của nhiều method.

Hai ý nghĩa này **khác nhau**. Một bộ phân tích chỉ báo findings trong `Controller.java` vẫn có thể dùng **summary liên phương thức** của `Service` và `Repository`. Ngược lại, quét mọi file nhưng chạy một rule hoàn toàn nội phương thức vẫn không tự có khả năng suy luận source→sink qua nhiều method.

### 2.3. Hai ý nghĩa của "theo thay đổi"

**Incremental recomputation**: giữ và cập nhật kết quả phân tích cho **toàn bộ phạm vi mong muốn** bằng cách xác định những phần phải tính lại sau khi code đổi. Nếu cache và dependency tracking đúng, nó có thể cho kết luận tương đương một lần quét lại toàn phần theo cùng mô hình.

**Diff-only scanning/reporting**: chỉ quét file/dòng được sửa hoặc chỉ lọc findings ở diff. Cách này ưu tiên phản hồi nhanh hoặc chính sách “không thêm nợ mới”, nhưng **không tự bảo đảm** phân tích đúng những ảnh hưởng nằm ngoài diff.

**Nguyên tắc của bài:** đừng dùng từ *incremental* để cam kết “không bỏ sót” nếu công cụ thực tế chỉ lọc output theo diff.

## 3. Mô hình hóa bằng tập phương thức và findings

Gọi (P) là chương trình theo cấu hình build/deployment, (U) là các đơn vị cần xét (methods, classes, call sites...), (S \subseteq U) là phạm vi **đã định nghĩa** và (A(P,S)) là kết quả của một bộ phân tích dưới những giả định cụ thể.

| Ký hiệu | Ý nghĩa |
| --- | --- |
| (S_{local}) | Một tập nhỏ như method/file đang chỉnh sửa, có thể có summary ngoài phạm vi. |
| (S_{full}) | Tập đơn vị được khai báo là phạm vi kiểm tra hoàn chỉnh của lượt phân tích. |
| (Δ) | Tập thay đổi từ revision/cấu hình trước sang hiện tại. |
| (Impact(Δ)) | Các đơn vị có kết quả **có thể bị ảnh hưởng** trực tiếp hoặc gián tiếp bởi thay đổi. |
| (F_{raw}) | Findings analyzer phát ra trước suppression/baseline/report filter. |
| (F_{visible}) | Findings được hiển thị/chặn sau chính sách báo cáo. |

Mục tiêu của một bộ phân tích incremental **đúng trong các giả định của nó** là duy trì kết quả tương ứng với (A(P_{new},S_{full})) bằng cách tái sử dụng phần không bị ảnh hưởng và tính lại (Impact(Δ)). Đây là **mục tiêu lý tưởng**, không phải bảo đảm mọi sản phẩm có chữ “incremental” đều đạt.

Một lần quét `S_local` thuần túy không tự bằng một lần quét `S_full`; còn `F_visible` bị lọc theo diff không chứng minh rằng `F_raw` chỉ được tính trên diff. **Phân biệt mô hình, tính toán và báo cáo** là nền tảng để đọc chính xác mọi tuyên bố tăng tốc.

## 4. Phân tích cục bộ: phản hồi nhanh, nhưng thông tin nằm ở biên phải rõ ràng

### 4.1. Ví dụ quy tắc nội phương thức

```java
static int lengthOrZero(String text) {
    if (text == null) return 0;
    return text.length();
}
```

Để chứng minh không có NPE tại `text.length()` trong đoạn trên, checker có thể dựng **CFG chỉ của method** và biết nhánh sau `if` có điều kiện `text != null`. Không cần mở mọi class trong project.

Một rule nội phương thức cũng có thể tìm unreachable code, biến được gán trước khi dùng, điều kiện luôn đúng/sai trong miền trừu tượng được chọn, hoặc một mẫu API nguy hiểm trực tiếp khi đủ thông tin. Nhưng **khả năng của rule không được suy từ tên “local”**: một checker local với library summaries vẫn có thể hiểu khá nhiều thuộc tính.

### 4.2. Mất thông tin ở ranh giới method

```java
static String getLabel() {
    return null;
}

static int displayLength() {
    return getLabel().length();
}
```

Nếu chỉ phân tích `displayLength` và coi mọi lời gọi `getLabel()` trả `Unknown`, checker có thể báo **có thể null** (bảo thủ), hoặc bỏ sót nếu **vô căn cứ coi return luôn NonNull**. Nếu summary biết `getLabel()` luôn trả `null`, lỗi ở `length()` được nhận diện rõ.

Phân tích cục bộ **không nhất thiết bỏ sót lỗi này**: nó có thể đọc một **method summary** hoặc hợp đồng annotation thay vì mở thân. Vì thế phải hỏi: **chất lượng của summary là gì**, nó đúng phiên bản thư viện/entry point không, và lời gọi không phân giải được được xử lý thế nào?

### 4.3. Điều cục bộ thường làm tốt

| Nhiệm vụ | Vì sao phù hợp phạm vi nhỏ? | Lưu ý |
| --- | --- | --- |
| Cảnh báo trong IDE khi gõ code | Đường CFG/phân tích syntax giới hạn. | Parser phải hỗ trợ source level và trạng thái code chưa hoàn chỉnh. |
| Rule biểu thức hoặc một method | Ít node, dữ liệu local dễ tính fixed point. | Lời gọi qua thư viện cần summary nếu có hiệu ứng. |
| Định dạng và quy tắc cú pháp | Thường không cần call graph toàn chương trình. | Không đồng nghĩa kiểm tra security taint. |
| Kiểm tra guard null trực tiếp | Có thể refine trạng thái theo nhánh `if`. | Alias, heap mutations và callbacks có thể làm phức tạp. |
| Kiểm tra changed file trước commit | Phản hồi nhanh, có ích cho chất lượng mới. | Phải ghi rõ phần ngoài file không được tái phân tích. |

### 4.4. Khi kết quả local là bằng chứng đủ?

Nếu thuộc tính đã được chứng minh **hoàn toàn trong method** dưới những giả định đã nêu, local analysis có thể đủ: ví dụ guard `if (x == null) return` ngay trước dereference cùng biến không bị gán lại. Nhưng với *authorization*, SQL taint, data-race, reflection, dynamic dispatch hoặc logic phụ thuộc caller, một chứng minh local có thể cần **precondition hoặc summary**; nếu thiếu, kết quả phải ghi nhận **độ không chắc chắn**.

## 5. Phân tích toàn phạm vi: mở rộng bằng chứng, không đồng nghĩa biết mọi thứ

Một lượt **full-scope analysis** cố gắng phân tích toàn bộ đơn vị thuộc **phạm vi mục tiêu đã cấu hình**. Với một dự án nhỏ, đó có thể là toàn bộ source trong project và các JAR liên quan; với hệ thống lớn, phạm vi là một module, một service, một monorepo hoặc tập entry points của ứng dụng.

### 5.1. Từ CFG của một method tới call graph nhiều method

```java
class Service {
    static String userName(String raw) {
        return raw.trim();
    }
}

class Controller {
    static int lengthOfName(String input) {
        String name = Service.userName(input);
        return name.length();
    }
}
```

Để nhận ra `Controller.lengthOfName(null)` có thể ném NPE, analyzer có thể cần kết nối **call site** đến thân `Service.userName`, nơi `raw.trim()` dereference `null`. Nếu muốn chứng minh hậu điều kiện `Service.userName` trả `NonNull` trên đường bình thường, nó có thể dùng một **summary** thay vì mở thân ở mỗi call.

Trong full-scope mode, những thông tin này có thể được xây từ toàn bộ code có liên quan: **call graph**, summaries, points-to/alias, heap abstractions, reachability, exceptional CFG và framework entry points. Nhưng full-scope **không có nghĩa mọi kiểu phân tích đều path-sensitive hoặc sound**: rule cụ thể có thể vẫn bỏ qua reflection, native code, concurrency, hoặc cắt đường khi hết thời gian.

### 5.2. Full-scope luôn tương đối với một boundary

| Khai báo scope | Đơn vị có thể được xem | Giới hạn phải công khai |
| --- | --- | --- |
| Một file | Các method/class trong file và summaries hiện có. | Callers và implementations ngoài file. |
| Một module Maven/Gradle | Các class thuộc module, resolved dependencies theo khả năng tool. | Callers từ module khác, plugin runtime. |
| Một service Java | Controller, service, repository và entry points đã khai báo. | Hệ thống ngoài, database, messaging, native code. |
| Một ứng dụng deployment cụ thể | Những artifact, profile, module và class loader đã biết. | Nạp lớp động chưa liệt kê, input runtime và môi trường khác. |
| Monorepo | Nhiều project và thư viện trong workspace. | Không đồng nghĩa mọi project đều có thể gọi nhau hoặc thuộc một runtime. |

**Chú ý:** *full-scope* có nghĩa “đầy đủ **đối với tập đã định nghĩa**”, không thể bỏ tiền tố này khi nói “đã quét toàn bộ”. Một report gọi là “full” nhưng thiếu JAR được nạp qua `ServiceLoader`, route framework hoặc module production vẫn có **analysis gap** ở các đường ấy.

### 5.3. Closed-world và open-world assumptions

Một số thuật toán call graph giả định **closed world**: mọi implementation có thể liên quan đều được biết từ tập class đang xét. Điều này hữu ích cho việc thu hẹp target, nhưng có thể sai với plugin, dependency injection được cấu hình động hoặc custom class loader.

Trong môi trường **open world**, class hoặc implementation có thể xuất hiện sau build. Analyzer cần mô hình **unknown targets**, dùng summary bảo thủ, bổ sung artifact hoặc công khai giới hạn. Không được đọc dòng “all reachable methods analyzed” mà bỏ qua điều kiện **reachable theo call graph nào, từ entry points nào, dưới deployment nào**.

### 5.4. Chi phí thường tăng theo phần nào?

Thời gian/memory có thể tăng cùng số class, CFG nodes, call edges, heap objects, contexts, path partitions, SMT queries và độ phức tạp của fixed point. Không có công thức phổ quát “full-scope chậm gấp N lần local”: chi phí phụ thuộc **loại rule, analyzer, abstraction, cache, module structure và machine resources**.

Một toàn phạm vi nhưng chỉ chạy **rule regex/cú pháp** có thể nhẹ hơn một phân tích **symbolic path-sensitive rất sâu trên một method**. Vì vậy chọn chiến lược không chỉ theo số file; còn phải xét **độ nhạy phân tích và ngân sách**.

## 6. Phân tích theo thay đổi: ba mô hình thường bị gọi chung là incremental

### 6.1. Mô hình A — Diff-only: chỉ phân tích file/dòng thay đổi

Giả sử Git diff chứa `Service.java`. Một job chỉ đưa file ấy vào analyzer và bỏ những file không đổi; ưu điểm là tốc độ, nhưng nó chỉ kiểm tra các thuộc tính **trong vùng đã chọn và những summary mà công cụ có sẵn**.

Nếu `Service.java` thay contract đầu ra, caller `Controller.java` không đổi vẫn có thể phát sinh NPE. **Diff-only thiếu callers có thể bỏ sót lỗi mới nằm ngoài diff.** Đó là giới hạn **semantic scope**, không nhất thiết là bug của detector.

### 6.2. Mô hình B — Full analysis + diff-based reporting

Job phân tích **toàn bộ phạm vi**, sinh raw findings, sau đó chỉ **hiển thị/chặn findings mới ở những dòng thay đổi** hoặc mới so với baseline. Kết quả phân tích có thể đầy đủ trong phạm vi đã cấu hình, nhưng **giao diện và quality gate không phản ánh mọi lỗi phát hiện**.

Ví dụ một finding mới xuất hiện tại `Controller.java` do `Service.java` đổi, nhưng policy chỉ hiển thị **dòng thuộc diff**, có thể không thấy finding ở controller dù analyzer đã tìm ra. Lúc này vấn đề ở **report filter**, không phải thuật toán data flow.

### 6.3. Mô hình C — Incremental computation với dependency invalidation

Job lưu **kết quả đã tính** từ phiên bản trước, phân tích những thay đổi và các đơn vị **có thể bị ảnh hưởng**, giữ nguyên summaries của phần được chứng minh không đổi. Nếu việc theo dõi phụ thuộc, versioning cache và transfer functions chính xác, kết quả mới có thể tương đương full recomputation về cùng thuộc tính.

Đây là hướng tối ưu có giá trị cho IDE/build lớn: giảm phép tính lặp, **không nhất thiết giảm phạm vi bằng chứng cuối cùng**. Tuy nhiên các thuật toán phân tích incremental có giới hạn; một số framework/rule chỉ hỗ trợ cập nhật theo file, hoặc không invalidates đủ ảnh hưởng xuyên module.

### 6.4. Bảng so sánh ba cách gọi "scan changed code"

| Cách triển khai | Phạm vi ngữ nghĩa | Tính lại | Hiển thị | Nguy cơ chính |
| --- | --- | --- | --- | --- |
| Quét file thay đổi | Hạn chế nếu không có summaries đầy đủ | File hoặc method đổi | Thường findings của file đổi | **Bỏ sót** ảnh hưởng ở callers/sinks ngoài diff. |
| Quét toàn project, lọc report | Có thể full theo scope | Thường toàn phạm vi | Chỉ finding/dòng mới | Ẩn finding ngoài diff dù đã tìm thấy. |
| Incremental có phụ thuộc | Hướng tới full theo scope, dùng cache | Đơn vị bị ảnh hưởng + context liên quan | Có thể toàn bộ hoặc diff | Cache stale hoặc dependency graph không đủ. |

Một hệ thống thực tế có thể **kết hợp** cả ba: IDE incremental cho phản hồi nhanh, CI full hoặc incremental đúng nghĩa, và báo cáo PR chỉ hiện vấn đề mới. **Không nên chọn theo tên chế độ mà không biết cơ chế.**

## 7. Ví dụ trung tâm: thay đổi một method tạo lỗi ở file không đổi

### 7.1. Revision trước: hợp đồng trả về không null

```java
class LookupService {
    static String findLabel(String key) {
        if (key == null) return "unknown";
        return key.trim();
    }
}

class Dashboard {
    static int labelLength(String key) {
        return LookupService.findLabel(key).length();
    }
}
```

Với code này, `LookupService.findLabel` trả `String` khác `null` trên mọi **đường trả bình thường**: nếu `key == null` thì hằng `"unknown"`; nếu khác `null` thì `trim()` trả chuỗi khác `null`. Trong bối cảnh không có biến đổi class/runtime trái mô hình, `labelLength` không có NPE **tại dereference của return**.

### 7.2. Revision sau: chỉ `LookupService.java` đổi

```java
class LookupService {
    static String findLabel(String key) {
        if (key == null) return null;  // Một thay đổi hợp đồng.
        return key.trim();
    }
}
```

`Dashboard.java` giữ nguyên, nhưng bây giờ `Dashboard.labelLength(null)` sẽ ném NPE tại `findLabel(key).length()`. File lỗi **không có dòng sửa trong diff**.

### 7.3. So sánh kết quả theo chiến lược

| Cách chạy | Những gì có thể diễn ra | Kết luận có thể rút ra |
| --- | --- | --- |
| Local chỉ phân tích `LookupService.findLabel` | Có thể ghi nhận return `MaybeNull`, hoặc không báo nếu rule chỉ tìm dereference tại chỗ. | Không được suy toàn project không có NPE. |
| Full-scope có call edge `Dashboard → LookupService` | Nhận ra return có thể `null` và dereference trong `Dashboard`. | Có cơ sở báo NPE ở file không đổi. |
| Incremental có summary dependency đúng | Invalidate summary `findLabel`; reanalyze caller `labelLength`. | Có thể báo cùng finding với full-scope nhưng ít recomputation hơn. |
| Full-scope nhưng PR report chỉ show changed lines | Raw finding tại `Dashboard` có thể tồn tại nhưng bị ẩn khỏi màn hình PR. | Kết luận "không thấy finding" phụ thuộc reporting policy. |

### 7.4. Đây là **non-local change impact**, không phải khái niệm trừu tượng

Thay đổi ở một callee có thể khiến **caller không sửa** xuất hiện lỗi. Điều tương tự xảy ra với các thay đổi: phương thức bắt đầu ném checked/unchecked exception khác, sửa object được chia sẻ, loại bỏ sanitizer, thay điều kiện authorization, thay callback side effects, hoặc đổi overload resolution qua API type changes.

Để phân tích theo thay đổi đúng nghĩa, cần mô hình **quan hệ phụ thuộc cần invalidation** chứ không chỉ nhìn những dòng được Git đánh dấu.

## 8. Java security: một thay đổi sanitizer làm nguy cơ xuất hiện ở sink cũ

Xét luồng dữ liệu từ controller đến repository:

```java
class Service {
    // Phiên bản cũ: chọn tên cột từ allowlist hữu hạn.
    static String allowedSort(String userValue) {
        if ("id".equals(userValue)) return "id";
        if ("name".equals(userValue)) return "name";
        throw new IllegalArgumentException("Invalid column");
    }
}

class Repository {
    static void list(java.sql.Connection connection, String userSort)
            throws java.sql.SQLException {
        String column = Service.allowedSort(userSort);
        String sql = "SELECT id, name FROM users ORDER BY " + column;
        try (java.sql.PreparedStatement query = connection.prepareStatement(sql);
             java.sql.ResultSet rows = query.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getLong("id"));
            }
        }
    }
}
```

Trên mọi đường trả bình thường của `allowedSort`, `column` chỉ là **hằng thuộc allowlist**, nên cấu trúc `ORDER BY` không do chuỗi tùy ý của client quyết định (theo code hiển thị). Bây giờ một người viết thay method ấy thành:

```java
static String allowedSort(String userValue) {
    return userValue == null ? "id" : userValue.trim();
}
```

`Repository.java` **không đổi**, nhưng `userSort` không đáng tin từ HTTP có thể được nối vào **cấu trúc SQL** ở `ORDER BY`. `PreparedStatement` **không tự khử nguy cơ** khi cấu trúc query đã được ghép trước đó; placeholder `?` thường để truyền **giá trị**, không thay trực tiếp tên cột hoặc keyword.

Một phân tích taint theo thay đổi phải biết **summary của `allowedSort` đổi từ tập hằng cho phép sang phụ thuộc input**, truyền thay đổi ấy tới **SQL sink trong repository không đổi**. Một job chỉ quét file service vừa sửa có thể bỏ sót vì sink nằm ngoài diff.

### 8.1. Source–propagator–sink thuộc những phương thức khác nhau

```text
Controller nhận HTTP userSort [Untrusted]
   -> Service.allowedSort(userSort) [allowlist cũ / propagator mới]
   -> Repository.list(...) [SQL text nối column]
   -> Connection.prepareStatement(sql) [SQL structure đã xây]
   -> query.executeQuery() [thực thi câu SQL đó]
```

Taint analysis cần mô hình **source, khả năng truyền dữ liệu, path condition, SQL context và thư viện JDBC**. Tối ưu incremental cần giữ được **các quan hệ phụ thuộc** ấy. Không thể dùng một ngưỡng line-count hoặc timestamp file để chứng minh SQL injection không xuất hiện ở file cũ.

### 8.2. Thay đổi ở source hoặc sink model cũng cần invalidation

Ngay cả khi code không đổi, **rule/model** có thể đổi: một phương thức framework mới được coi là HTTP source; một JDBC wrapper được bổ sung vào danh sách sink; hoặc summary của sanitizer được sửa cho đúng ngữ cảnh. Nếu cache incremental chỉ theo dõi file `.java` thay đổi mà **không theo dõi model version/configuration**, kết quả có thể bỏ sót cảnh báo mới cần có.

### 8.3. Không nhầm performance optimization với security exception

Một cảnh báo không xuất hiện trong lượt local/diff-only vì thiếu sink **không phải false positive được loại có chứng minh**. Đó là **giới hạn coverage** hoặc false negative có thể có. Khi ra quyết định bảo mật, chính sách nên phân biệt **"không thấy bug trong vùng đã xét"** với **"đã chứng minh đường bug không khả thi"**.

## 9. Đồ thị phụ thuộc: nền tảng của incremental analysis an toàn

Giả sử analyzer đã xây summary cho nhiều method. Để chỉ tính lại phần liên quan khi một method đổi, nó phải lưu **ai phụ thuộc vào kết quả của ai**, và phụ thuộc ấy liên quan tới thuộc tính nào.

### 9.1. Phân biệt call graph với dependency graph

Một **call graph** có cạnh `Caller → Callee`: `Dashboard.labelLength` gọi `LookupService.findLabel`. Đối với invalidation, ta thường cần đi theo **chiều ngược**: nếu summary của `findLabel` thay đổi, hãy xét lại các caller sử dụng nó.

```mermaid
flowchart LR
    A["Dashboard.labelLength"] -->|"calls"| B["LookupService.findLabel"]
    C["AuditJob.refresh"] -->|"calls"| B
    B -->|"summary dependency"| D["Nullness result"]
    B -. "invalidate reverse callers" .-> A
    B -. "invalidate reverse callers" .-> C
```

Tuy vậy, **dependency graph không chỉ là call graph đảo chiều**. Nó có thể gồm quan hệ: trường/kiểu được truy cập, inheritance/overrides, annotation contract, global constant, method summaries, library model, taint source/sink, generated source, build configuration, generic instantiation hoặc entry points.

### 9.2. Bảng các loại phụ thuộc và hậu quả của thay đổi

| Thay đổi | Đơn vị có thể bị ảnh hưởng | Vì sao phải xét lại? |
| --- | --- | --- |
| Return nullness của method | Callers và đường dereference của kết quả | Các giả định `NonNull` cũ có thể sai. |
| Taint propagation của sanitizer | Callers, taint flows tới sinks | Một source mới có thể tới SQL/command sink. |
| Chữ ký method hoặc overload mới | Call sites và type resolution | Compiler có thể chọn overload khác. |
| Kiểu cha/interface và method override | Call graph ở lời gọi đa hình | Tập dispatch target thay đổi. |
| Annotation/lifecycle framework | Callback entry points, DI, guard/summaries | Đường gọi hoặc bảo đảm khác nhau. |
| Constant/static field | Những method đọc field | Path condition và data-flow thay đổi. |
| Thêm class do code generator | Các lời gọi qua interface/DI | Có implementation mới chưa thấy trước đó. |
| Library version/classpath/module path | Type binding, API summaries, reflection targets | Code có thể không đổi nhưng ngữ nghĩa model đổi. |
| Rule/solver/config version | Mọi summary/finding chịu ảnh hưởng | Không an toàn tái sử dụng kết quả theo giả định cũ. |

### 9.3. Thay đổi một class có thể ảnh hưởng call graph dù chẳng ai sửa caller

```java
interface Formatter {
    String format(String value);
}

class CleanFormatter implements Formatter {
    public String format(String value) { return value == null ? "" : value; }
}

// Lớp mới được thêm vào trong một revision:
class NullableFormatter implements Formatter {
    public String format(String value) { return null; }
}
```

Nếu một caller dùng `Formatter.format()` trên receiver do framework/container quyết định, **thêm implementation** có thể mở rộng tập target và làm thay đổi nullness tại caller dù **không đổi interface hoặc caller**. Một incremental analyzer chỉ invalidate theo quan hệ “file nào import class nào” có thể bỏ lỡ ảnh hưởng đa hình.

Ngược lại, nếu deployment có bằng chứng **không bao giờ nạp `NullableFormatter`**, một full-scope call graph quá rộng có thể gây false positive. Tăng số class được đọc không tự đồng nghĩa tăng precision; cần **points-to, class-loader và deployment assumptions** phù hợp.

### 9.4. Không được quên phụ thuộc "âm"

Analyzer có thể đã kết luận “**không có** implementation nào khác của `Formatter`”. Khi class mới được thêm, kết luận ấy không còn đúng, dù không có cạnh trực tiếp từ class cũ tới class mới. Đây là dạng phụ thuộc vào **sự vắng mặt của một phần tử** trong tập type/class/route.

Tương tự, kết luận “không có HTTP handler nào gọi method này” cần invalidation khi thêm route annotation hoặc thay cấu hình framework. Một dependency tracker chỉ lưu các cạnh **đã tồn tại** mà không mô hình hóa **điều kiện làm xuất hiện cạnh mới** có thể tạo cache stale.

## 10. Method summaries và fixed point trong phân tích gia tăng

Với phân tích liên phương thức, một summary có thể mô tả **quan hệ giữa input và output**, tác dụng phụ hoặc cảnh báo phát sinh trong method. Ví dụ:

```text
normalize(name):
  nếu trả bình thường: return != null (với precondition phù hợp)
  return taint phụ thuộc taint(name)
  không sửa heap ở những vùng được mô hình hóa

getLabel(key):
  return có thể null sau revision mới
```

Một analyzer có thể dùng summary của `getLabel` khi phân tích `Dashboard` thay vì mở thân mọi lần. **Summary chỉ đúng theo source, model, context và assumptions đã dùng khi tính nó**; không thể tái sử dụng sau khi những đầu vào ấy thay đổi mà không kiểm tra.

### 10.1. Tại sao chỉ đổi body chưa chắc buộc phân tích lại mọi caller?

Giả sử method được sửa chỉ đổi một thông điệp log không ảnh hưởng thuộc tính *nullness* mà checker đang xét. Summary `NonNull` có thể vẫn như cũ. Một incremental analyzer đủ chính xác có thể:

1. Tính lại summary của method đổi.
2. So sánh summary mới với summary cũ **trong miền trừu tượng đang xét**.
3. Nếu bằng nhau và không có dependency cấu trúc mới, **không cần** đẩy invalidation đến mọi caller cho rule đó.

Đây là tối ưu **summary-level change detection**. Nhưng nếu phân tích security quan tâm tới log injection hoặc dữ liệu nhạy cảm bị ghi log, thay đổi log lại có thể **rất quan trọng**. Vì thế so sánh summary phải **theo thuộc tính/rule**, không chỉ theo chữ “code nhìn giống” hoặc một checksum chung.

### 10.2. Ví dụ worklist gia tăng

```text
Input:
  OldSummaries, OldDependencies, SourceChanges, ConfigChanges

if ConfigChanges làm mất hiệu lực cache:
    invalidate toàn bộ phần bị ảnh hưởng theo chính sách versioning

Worklist <- các đơn vị đổi trực tiếp

while Worklist not empty:
    u <- pop(Worklist)
    newSummary <- analyze(u, summaries của dependencies)
    if summary(u) thay đổi hoặc tập dependency(u) đổi:
        update summary/dependency cho u
        add các dependent(u) cần xét lại vào Worklist

return các findings mới trên toàn phạm vi được xây lại từ kết quả hợp lệ
```

Đây là **giả mã khái niệm**, không phải một thuật toán đầy đủ/sound cho mọi analyzer. Trong thực tế cần xử lý **đệ quy, chu trình SCC, xóa cạnh, thêm cạnh, cache version, heap aliasing, context-sensitive summaries, exception flow và solver timeout**. Nếu một bước không thể chứng minh an toàn để tái sử dụng, chiến lược đúng có thể là **recompute rộng hơn hoặc full fallback**.

### 10.3. Đệ quy và SCC yêu cầu đạt điểm cố định mới

```java
static boolean isEven(int n) {
    return n == 0 || isOdd(n - 1);
}

static boolean isOdd(int n) {
    return n != 0 && isEven(n - 1);
}
```

Hai method gọi nhau tạo **strongly connected component (SCC)** trong call graph. Đoạn trên là ví dụ cấu trúc; với `n < 0` nó có thể không kết thúc/StackOverflow, nên **không** được coi là implementation parity an toàn cho mọi số nguyên. Khi summary của một method trong SCC thay đổi, analyzer có thể cần **lặp cả nhóm** đến khi đạt fixed point dưới miền trừu tượng thích hợp, thay vì tính một method đúng một lần.

Trong những miền không hữu hạn hoặc có chuỗi tăng dài, phân tích dữ liệu thường dùng **widening, worklist scheduling, giới hạn iteration** hoặc các kỹ thuật khác để đạt trạng thái ổn định theo chính sách công cụ. Bản cập nhật incremental phải tuân theo logic **cùng độ chính xác và soundness assumptions** như full analysis nếu muốn giữ kết luận tương đương.

### 10.4. Thay đổi làm **thêm hoặc xóa** trạng thái cần tính lại thế nào?

Nếu phương thức từng trả `MaybeNull` và sau sửa luôn trả `NonNull`, analyzer cần **loại bỏ** luồng `null` cũ khỏi callers. Một chiến lược chỉ **join thêm thông tin mới vào cache cũ** có thể giữ `MaybeNull` mãi mãi, làm tăng false positive. Ngược lại, nếu method mới bắt đầu trả `null`, dùng summary `NonNull` cũ tạo false negative.

Do vậy incremental analysis cần xử lý cả **thêm** lẫn **loại** kết quả/data-flow facts. Các thuật toán chỉ đơn điệu theo một hướng không tự giải quyết mọi thay đổi source, nhất là khi xóa cạnh hoặc thu hẹp tập trạng thái.

## 11. Caching: tái sử dụng có điều kiện và chiến lược invalidation

### 11.1. Một cache key tốt phải đủ thông tin ngữ nghĩa

Một ví dụ khái niệm:

```text
CacheKey = hash(
  source_or_classfile_content,
  compiler_and_language_level,
  dependency_classpath_or_module_graph,
  analyzer_version_and_rule_config,
  library_models,
  analysis_context_and_entry_points,
  relevant_assumptions
)
```

Đây **không phải** công thức bắt buộc để đưa mọi byte của toàn project vào key của mọi method. Một implementation tốt có thể dùng **fine-grained fingerprints và dependency tracking** để biết yếu tố nào thật sự ảnh hưởng từng summary. Điều bắt buộc về mặt logic là **không tái sử dụng kết quả sau khi bất cứ giả định phụ thuộc quan trọng nào bị đổi**.

### 11.2. Cùng source nhưng classpath khác vẫn có thể đổi kết luận

Một method gọi `Sanitizer.clean(input)` và analyzer đã cache rằng return là `CleanFor(SQL_VALUE)`. Sau khi nâng thư viện, method `clean` có thể đổi behavior hoặc model được sửa vì trước đó giả định sai. Nếu cache chỉ kiểm tra timestamp của source caller, kết quả cũ có thể **che lỗ hổng**.

Ngoài library version, những thay đổi về **JDK API, generic type inference, overload resolution, generated code, annotation processing, framework callback, preview syntax và classfile parser** cũng có thể tác động đến phân tích. Các thay đổi đó cần nằm trong mô hình invalidation hoặc dẫn đến **full rescan**.

### 11.3. Cache hit không phải bằng chứng chắc chắn đúng

Một báo cáo `cacheHitRate = 95%` chỉ nói có nhiều kết quả được tái sử dụng. Nó không tự chứng minh **95% code an toàn** hay kết quả tương đương full scan. Cần kiểm thử **cache correctness** bằng so sánh incremental vs fresh full scan dưới cùng cấu hình, trên một tập thay đổi đủ đa dạng.

### 11.4. Kết quả `UNKNOWN` cần có trạng thái riêng

Nếu analyzer hết thời gian khi tính summary một callee, kết quả **không hoàn tất** không được lưu như `NonNull`/`Clean` rồi dùng mãi. Cache entry nên phản ánh **quality/completeness status** theo khả năng công cụ. Khi ngân sách/thư viện/target thay đổi, mục cần phân tích lại có thể khác; điều này đặc biệt quan trọng đối với findings bảo mật mức nghiêm trọng cao.

## 12. Những thay đổi đòi hỏi mở rộng scope hoặc làm mới toàn bộ

Không phải mọi thay đổi đều có thể được xử lý bằng cách đọc một vài file vừa chỉnh sửa. Một số ảnh hưởng **có thể lan ra nhiều đơn vị** hoặc phá giả định used by cache.

### 12.1. Thêm một overload làm đổi lựa chọn lời gọi

```java
class Formatter {
    String format(Object x) { return "object:" + x; }

    // Ở revision mới, thêm overload:
    String format(String x) { return x; }
}

static int formatLength(Formatter formatter, String text) {
    return formatter.format(text).length();
}
```

Trong revision trước khi thêm `format(String)`, lời gọi với đối số có **kiểu tĩnh `String`** chọn `format(Object)`. Sau khi thêm overload, compiler chọn `format(String)` vì cụ thể hơn. Trong ví dụ này cả hai trả chuỗi khác `null`, nhưng **giá trị trả về khác**; nếu implementation mới có thể trả `null`, nullness cũng đổi. `formatLength` không sửa một token nào, nhưng **binding/call edge của nó thay đổi**.

Một incremental analyzer chỉ theo dõi “method nào gọi signature cũ” mà không invalidate **overload resolution** theo thông tin kiểu có thể bỏ sót sự thay đổi. Tương tự, sửa **generic bounds, visibility, inheritance** hoặc method references có thể làm target thay đổi.

### 12.2. Thay đổi phiên bản JDK và compiler options

Đổi `--release`, source level, bytecode target hoặc JDK compiler có thể thay đổi **cú pháp được phép**, **Java SE API khả dụng**, **classfile version** và biểu diễn bytecode. Analyzer quét source cần parser đúng; analyzer quét classfile cần parser hiểu format. Một cache dựa vào classfile của build trước không được dùng lại như thể artifact mới giống hệt khi compiler/options thay đổi.

Thay đổi annotation processor hoặc tool sinh mã có thể tạo class mới, field mới hoặc khác logic runtime. Ngay cả khi source viết tay giữ nguyên, **phạm vi semantic có thể đã đổi**. Bởi vậy đôi khi chọn **full rebuild + full scan** là giải pháp đáng tin hơn cố tái sử dụng cache không có metadata phụ thuộc đủ chi tiết.

### 12.3. Reflection, `ServiceLoader` và module path

```java
Class<?> target = Class.forName(configuredHandler);
Object handler = target.getDeclaredConstructor().newInstance();
```

Một revision thêm plugin JAR vào **runtime classpath** có thể tạo đường gọi mới dù code `Class.forName` và method caller không đổi. Một rule taint từ message/HTTP đến SQL sink trong plugin mới có thể bị bỏ sót nếu scan chỉ nhìn Git diff của ứng dụng và không cập nhật **tập target có thể nạp**.

Với `ServiceLoader`, thêm provider descriptor hoặc implementation cũng có thể đổi call graph. Khi một công cụ **không hỗ trợ mô hình reflection/provider đủ chính xác**, phải nêu **phạm vi chưa biết** thay vì tuyên bố full-scope/incremental đều không bỏ sót.

### 12.4. Thay rule set hoặc library model là thay **bài toán phân tích**

Nếu một bản cập nhật rule thêm sanitizer hoặc source/sink mới, **bản thân tiêu chí finding thay đổi**. So sánh số cảnh báo cũ và mới mà không lưu version model rất dễ sai. Trong trường hợp không có bộ invalidation tin cậy theo rule, chọn một lượt **fresh full scan** để lập baseline mới có thể là quyết định đúng.

### 12.5. Những tín hiệu nên dẫn tới full fallback

| Tình huống | Lý do chọn fallback hoặc mở rộng phạm vi |
| --- | --- |
| Cache không có provenance/version hợp lệ | Không biết kết quả cũ dựa trên giả định nào. |
| Dependency graph bị mất/hỏng | Không thể xác định đầy đủ đơn vị ảnh hưởng. |
| Classpath/module graph lớn đổi | Có thể đổi type binding và dynamic dispatch trên nhiều nơi. |
| Source generator/compiler plugin đổi | Artifact và method set có thể khác toàn hệ. |
| Rule/model version đổi nhưng không có invalidation tương ứng | Summaries cũ có thể sai cho rule mới. |
| Target/JDK/language level đổi | Parser/API/bytecode semantics có thể thay đổi. |
| Analyzer báo `INCOMPLETE` cho vùng cần gate | Không được coi kết quả cũ là proof of safety. |

**Không có ngưỡng bắt buộc phổ quát** cho việc đổi bao nhiêu file thì phải quét full. Quyết định phụ thuộc mức tin cậy của dependency tracking, chi phí của full scan và mức độ rủi ro trong release.

## 13. Hiệu năng: giảm thời gian nào và đánh đổi với thuộc tính gì?

Một hệ thống tối ưu tốt cần chỉ rõ **loại thời gian/chi phí** cần cải thiện. Ví dụ thời gian từ khi gõ ký tự đến khi IDE hiển thị diagnostic khác hoàn toàn với thời gian CI phân tích toàn bộ repository.

### 13.1. Các mục tiêu hiệu năng khác nhau

| Mục tiêu | Chiến lược có thể phù hợp | Điều không được bỏ qua |
| --- | --- | --- |
| Phản hồi dưới một khoảng ngắn trong IDE | Local/incremental, dùng cached summaries. | Phạm vi warning tạm thời; code chưa compile xong. |
| Giảm thời gian kiểm tra pull request | Changed-code analysis với impact tracking, cache. | Lỗi mới ở caller/sink ngoài diff. |
| Kiểm soát rủi ro trước release | Full-scope trên artifact/profiles mục tiêu. | Native/reflection/incomplete và ngân sách. |
| Chạy bảo mật chuyên sâu theo lịch | Full-scope/interprocedural sâu, nhiều budget hơn. | Findings cũ vẫn cần owner/triage và profile thực. |
| Đo chất lượng mã mới | Full hoặc incremental compute + new finding reporting. | Baseline không được che findings quan trọng theo policy. |

### 13.2. Không nên dùng một số thời gian để đánh giá mọi chiến lược

Một so sánh có thể gồm:

```text
T_full       = thời gian fresh full-scope scan
T_incremental= thời gian cập nhật sau một thay đổi
T_local      = thời gian quét một method/file
T_reporting  = thời gian lọc/gom và xuất findings
T_setup      = thời gian parse/build/cấp classpath/cache
```

`T_local < T_full` trong một case không chứng minh local **cùng độ bao phủ** với full; còn `T_incremental < T_full` có ý nghĩa chỉ khi **kết quả tương ứng** và cache hợp lệ. Một lần incremental có thể **chậm gần full** khi thay đổi lan qua nhiều dependency; thậm chí chậm hơn do overhead invalidation, nhưng vẫn đúng về mặt kỹ thuật.

### 13.3. Speedup phải kèm điều kiện chất lượng

Với cùng corpus và cấu hình, có thể ghi tỉ số:

\[
\text{Speedup} = \frac{T_{\text{fresh full}}}{T_{\text{incremental}}}.
\]

Nếu fresh full mất 120 giây còn incremental mất 20 giây, tỉ số là **6×** trong thử nghiệm ấy. Nhưng **chỉ nên giới thiệu như một tối ưu giữ độ bao phủ** sau khi kiểm tra kết quả incremental và full **tương đương theo oracle/rule/assumptions đã định**; bằng nhau về tổng số findings không đủ nếu findings khác nhau về vị trí hoặc loại.

### 13.4. Các số đo nên ghi cùng nhau

- **Thời gian:** cold/warm start, parse, build, analysis, solver, reporting.
- **Tài nguyên:** peak memory, cache size, CPU, I/O và số worker nếu có.
- **Phạm vi:** số file/class/method, call edges, unresolved targets, entries được phân tích.
- **Độ chính xác:** raw findings theo identity, false positives và false negatives trên fixtures đã có oracle.
- **Độ hoàn tất:** timeout, parser failures, skipped files, unknown summaries và rule depth budgets.
- **Khả năng tái lập:** source revision, JDK, dependency versions, rule/model version, profiles và hardware.

Một dashboard chỉ báo **"scan nhanh hơn 80%"** mà không kèm scope và completeness có thể thưởng cho việc **bỏ qua những đường khó**. Phải đo **chất lượng kết quả** song song với tốc độ.

### 13.5. Tại sao tăng giới hạn tài nguyên không sửa được thiếu scope?

Nếu incremental analyzer không có JAR chứa `UnsafePlugin.handle`, tăng solver timeout từ 30 giây lên 10 phút **không tự tạo class/method còn thiếu**. Nếu nó đã có đủ artifact nhưng bỏ dở một SMT query do timeout, tăng budget có thể giúp. Tối ưu đúng phải bắt đầu bằng **chẩn đoán nguyên nhân**: thiếu phạm vi, thiếu model, xấp xỉ thô, hay giới hạn hiệu năng.

## 14. Độ nhạy, tính đúng và số cảnh báo ở ba chiến lược

### 14.1. Local có thể báo thừa vì không biết precondition

```java
static int consume(String text) {
    return text.length();
}

static int caller(String text) {
    if (text == null) return 0;
    return consume(text);
}
```

Một checker chỉ đọc `consume` như một method entry với tham số có thể là `null` có thể báo NPE ở `text.length()`. Nếu **chỉ** `caller` có thể gọi `consume` trong deployment đã xác minh và guard luôn chạy, đường NPE ấy không khả thi. Khi đó một cảnh báo path/context-insensitive có thể là **false positive theo phạm vi ấy**.

Nhưng nếu `consume` được public/gọi bởi unit test, reflection hoặc một caller khác không bảo vệ, cảnh báo có thể là **đúng**. Full-scope với call graph đầy đủ có khả năng dùng thêm context, nhưng cũng không tự bảo đảm loại hết false positives.

### 14.2. Diff-only có thể bỏ sót vì không đọc caller hoặc sink

Ví dụ `LookupService.findLabel` bắt đầu trả `null` ở phần 7. Một job chỉ quét file service có thể không biết return được dereference tại `Dashboard`. Nếu bộ phân tích có rule phù hợp và chúng ta mong nó bảo vệ toàn project, thiếu finding ấy là **khoảng trống độ bao phủ có thể dẫn tới false negative**.

Một job **full recomputation nhưng chỉ báo changed lines** có thể có raw finding đúng; khi ấy không nên gọi checker bỏ sót mà phải ghi rõ **report filter/gate không phơi bày vấn đề mới ở file không đổi**.

### 14.3. Incremental cache stale gây false positive lẫn false negative

| Summary thực mới | Cache cũ | Hậu quả có thể |
| --- | --- | --- |
| `MaybeNull` | `NonNull` | **FN** NPE ở callers do không xét khả năng `null` mới. |
| `NonNull` | `MaybeNull` | **FP** NPE ở callers vì giữ đường `null` cũ. |
| `Tainted` | `CleanFor(SQL)` | **FN** SQL injection nếu source tới sink thực. |
| `CleanFor(SQL)` theo đường đúng | `Tainted` | **FP** SQL injection nếu analyzer không biết guard/sanitizer thật. |
| Có target mới | Call graph cũ | Có thể **FN** ở lời gọi đa hình hoặc reflection. |
| Target đã bị loại | Call graph cũ | Có thể **FP** do giữ method không thể chạy. |

Các ví dụ nói về **khả năng** phát sinh sai lệch; để gắn nhãn FP/FN cụ thể phải chứng minh **path feasibility, deployment assumptions và rule được kỳ vọng bao phủ**. Không nên chỉ đếm cache misses rồi tự kết luận analyzer mất soundness.

### 14.4. Soundness và precision không đồng nghĩa

Một phân tích *may-analysis* bảo thủ có thể **giữ mọi hành vi thực** trong mô hình và vì thế báo thêm **đường giả** — đó là vấn đề *precision* nhưng không nhất thiết là thiếu *soundness*. Ngược lại, việc bỏ dependency hoặc dùng summary “clean” sai có thể **loại trạng thái thực**, tạo false negative trong thuộc tính đang xét.

**Không thể khẳng định** một analyzer thương mại/open-source bất kỳ là sound cho mọi Java/JVM feature chỉ từ việc nó quét full: reflection, native effects, dynamic proxies, concurrency và giới hạn solver đều cần mô hình/điều kiện cụ thể.

## 15. Baseline, changed-lines gate và incremental analysis là ba chuyện riêng

### 15.1. Baseline: chặn nợ mới chứ không xóa nợ cũ

Một số CI pipeline lưu danh sách findings đã tồn tại tại revision gốc, sau đó chỉ fail khi có **finding mới**. Cách này có thể giúp áp dụng policy dần dần cho hệ thống nhiều nợ, nhưng baseline **không phải chứng minh** findings cũ là sai hoặc đã được sửa.

Ví dụ: một SQL injection ở `LegacyRepository` có thể vẫn tồn tại mà được gắn `BASELINED`. Nếu thay đổi khác làm xuất hiện một SQL injection mới ở `Dashboard` (file không sửa), cơ chế xác định **finding mới** phải nhận ra; nếu policy chỉ nhìn **changed lines**, có nguy cơ ẩn vấn đề dù analyzer đã phát hiện.

### 15.2. Cùng một finding có thể ở những tầng khác nhau

```text
Java project artifact
  -> Analyzer raw findings
  -> Suppression + baseline classification
  -> Effective findings
  -> Changed-line / PR presentation policy
  -> Quality gate / merge status
```

Một finding có thể xuất hiện trong **raw findings**, bị baseline gắn là “cũ”, vẫn nằm trong báo cáo đầy đủ nhưng **không chặn PR**. Nếu không phân biệt tầng, người review có thể hiểu sai câu “analyzer không tìm thấy vấn đề” trong khi thực tế **finding chỉ bị lọc khỏi giao diện**.

### 15.3. Hai phép kiểm thử cần có

1. **Detection control:** một bug thật được thêm vào fixture, bao gồm cả lỗi lan đến caller/sink **ngoài diff**, vẫn được tìm thấy trong raw findings của lượt quét nhằm bảo vệ phạm vi ấy.
2. **Gate control:** một bug mới thuộc rule bắt buộc vẫn **được đánh dấu mới và chặn CI**, không bị baseline hoặc policy lọc nhầm; một finding cũ được quản lý theo đúng quy định.

Nếu chỉ kiểm tra `exit code == 0` hoặc số findings hiển thị, pipeline có thể vượt test dù analyzer không chạy hoặc policy che kết quả. **Raw detection và effective gate** cần có oracle riêng khi công cụ có khả năng xuất các tầng ấy.

### 15.4. Chính sách có thể chấp nhận giới hạn, nhưng phải tuyên bố rõ

Một đội có thể chọn **changed-lines-only gate** vì muốn bắt đầu từ nợ mới, với quét full-scope theo lịch hoặc trước release. Đây là **quyết định quản trị rủi ro**, không phải phép suy luận rằng changed-line gate có độ bao phủ toàn hệ. Tài liệu kiểm soát cần ghi rõ những lỗi ngoài diff có thể **không chặn PR** và cách phát hiện/triage chúng ở bước khác.

## 16. Chọn chiến lược cho IDE, build và CI của một dự án Java

### 16.1. Đề xuất phân tầng theo mục tiêu công việc

| Thời điểm | Lượt kiểm tra hữu ích | Cách báo kết quả | Điều kiện không được lẫn |
| --- | --- | --- | --- |
| **Khi gõ trong IDE** | Local syntax/CFG, incremental summaries nếu có. | Gợi ý nhanh, có thể tạm thời. | Chưa full scan không đồng nghĩa codebase an toàn. |
| **Trước commit** | Changed files + những rule phù hợp hoặc impact analysis. | Cảnh báo liên quan thay đổi. | Không tuyên bố đã kiểm tra toàn bộ runtime. |
| **Pull request** | Full/incremental liên phương thức đúng scope; báo findings mới hoặc theo policy. | Review đường source–sink và lỗi mới. | Changed-line filter có thể che bug ở caller cũ. |
| **Build chính thức** | Quét artifact đã biên dịch, generated code, đúng classpath/module path. | Report gắn với build revision. | Quét sớm trước code generation có thể thiếu class. |
| **Release hoặc lịch định kỳ** | Fresh full-scope, rule bảo mật sâu hơn, kiểm tra model/coverage. | Đánh giá toàn bộ phạm vi release. | Không mặc định “full” giải quyết native/reflection hết. |

Một pipeline có thể chạy **local nhanh** để cải thiện trải nghiệm, đồng thời **full-scope theo lịch** để kiểm tra nợ và những đường liên module. Đây không phải mệnh lệnh rằng mọi đội cần đúng các stage ấy; lựa chọn tùy vào rủi ro, tài nguyên và mức bảo đảm cần đạt.

### 16.2. Mẫu cấu hình khái niệm để trình bày policy

```yaml
# PSEUDO-CONFIG: không phải schema của PMD, SpotBugs, Error Prone hay tool cụ thể.
analysis_policy:
  ide:
    scope: active_method_or_file
    use_cached_summaries: true
    report_completeness: explicit
  pull_request:
    semantic_scope: application_modules_and_known_dependencies
    recomputation: incremental_with_dependency_invalidation
    raw_findings: preserve_for_review
    gate: new_high_priority_findings
  release:
    semantic_scope: deployment_artifacts_and_entry_points
    recomputation: fresh_full_scan
    fail_if_incomplete_for_required_rules: true
  cache:
    invalidate_on:
      - source_or_bytecode_change
      - dependency_or_toolchain_change
      - rule_or_library_model_change
      - entry_point_or_framework_config_change
```

Các khóa YAML chỉ để diễn đạt **mục tiêu quản trị**. Không nên copy sang một sản phẩm phân tích tĩnh mà không kiểm tra **cấu hình và khả năng hiện có của phiên bản đó**. Không phải analyzer nào cũng cung cấp `raw_findings`, `incremental_with_dependency_invalidation` hay `fail_if_incomplete_for_required_rules` như một tùy chọn trực tiếp.

### 16.3. Build và incremental analysis có cùng dependency graph không?

Build tool như Maven/Gradle có thể dùng dependency graph để quyết định **compile task nào phải chạy lại**; analyzer lại cần dependency graph **ngữ nghĩa theo thuộc tính** để biết summary/nullness/taint nào thay đổi. “Build incremental thành công” **không chứng minh** “SAST incremental đầy đủ”.

Ví dụ compilation có thể chỉ thay một JAR, nhưng SAST cần phân tích lại các lời gọi qua JAR ấy vì return nullness hoặc sanitizer summary đã đổi. Ngược lại, compiler có thể rebuild toàn module vì một lý do kỹ thuật mà nullness summaries thực chất không đổi; analyzer có thể tái sử dụng kết quả nếu có bằng chứng phù hợp.

### 16.4. Kiểm tra JDK, bytecode và generated code

Với Java source analyzer, **source level**, parser, classpath và generated sources quyết định những gì có thể đọc. Với bytecode analyzer, **classfile major version, compiler artifacts, library models và entry points** quan trọng. Nếu chuyển từ quét source sang bytecode hoặc đổi JDK/toolchain, nên xác minh lại **tương đương môi trường phân tích** trước khi so số finding.

Một bộ quét full-scope trên code **chưa sinh DTO/mapper** vẫn có thể kém bao phủ hơn một bộ quét incremental có đủ artifact và summary — nhưng điều này không khiến incremental trở thành **tự động đúng**. Phạm vi thực luôn được quyết định bởi **đầu vào và giả định**.

### 16.5. Trạng thái báo cáo cần đủ rõ để xử lý rủi ro

| Trạng thái mong muốn | Ý nghĩa | Cách xử lý |
| --- | --- | --- |
| `COMPLETE_WITH_FINDINGS` | Đã xét phần phạm vi theo cam kết, có cảnh báo. | Triage, sửa/suppress có bằng chứng. |
| `COMPLETE_NO_FINDINGS` | Không tìm thấy finding trong **phạm vi và rule set** đã áp dụng. | Không coi là chứng minh mọi bug đều không tồn tại. |
| `INCOMPLETE_UNRESOLVED_CALLS` | Một số target/library effects không phân giải. | Bổ sung artifact/model hoặc ghi giới hạn. |
| `INCOMPLETE_BUDGET` | Timeout/depth/memory budget làm cắt phân tích. | Điều chỉnh budget/ưu tiên hoặc chạy bổ sung. |
| `STALE_CACHE_OR_CONFIG` | Cache không tương ứng source/model/config mới. | Invalidate đúng hoặc fresh full scan. |
| `REPORT_FILTERED` | Findings bị baseline/suppression/diff policy lọc. | Phân biệt raw finding và gate outcome. |

Các trạng thái là **nhãn học thuật** để thiết kế báo cáo, không phải định dạng chính thức của một công cụ. Chúng ngăn sai lầm phổ biến: gộp **không hoàn tất**, **không finding**, và **không lỗi** thành một chữ “PASS”.

## 17. Thực hành Java độc lập: thay đổi ở callee, lỗi ở caller không đổi

Chương trình này dùng **JDK thuần** để quan sát logic của phần 7. Nó **không chạy một static analyzer**; kết quả runtime chỉ hỗ trợ việc viết oracle cho một fixture phân tích tĩnh.

Lưu thành `ChangeImpactDemo.java`:

```java
public class ChangeImpactDemo {
    static final class LookupService {
        static String oldFindLabel(String key) {
            if (key == null) return "unknown";
            return key.trim();
        }

        // Mô phỏng revision mới thay đổi contract trên đường key == null.
        static String newFindLabel(String key) {
            if (key == null) return null;
            return key.trim();
        }
    }

    static final class Dashboard {
        // Caller logic giống nhau ở cả hai tình huống.
        static int oldLength(String key) {
            return LookupService.oldFindLabel(key).length();
        }

        static int newLength(String key) {
            return LookupService.newFindLabel(key).length();
        }
    }

    public static void main(String[] args) {
        System.out.println("Old on null: " + Dashboard.oldLength(null));
        System.out.println("Old on text: " + Dashboard.oldLength(" Hi "));
        System.out.println("New on text: " + Dashboard.newLength(" Hi "));

        try {
            System.out.println("New on null: " + Dashboard.newLength(null));
        } catch (NullPointerException ex) {
            System.out.println("New on null: NPE at caller dereference");
        }
    }
}
```

### 17.1. Biên dịch và chạy

```bash
javac ChangeImpactDemo.java
java ChangeImpactDemo
```

Kết quả dự kiến:

```text
Old on null: 7
Old on text: 2
New on text: 2
New on null: NPE at caller dereference
```

Hai phiên bản tồn tại cùng lúc trong một file **để minh họa**, không phải hình thức lịch sử thực của Git. Trong dự án thật, ta hình dung **chỉ** body `findLabel` thay đổi ở revision mới, còn caller giữ nguyên. Bằng chứng từ runtime cho thấy **cùng một phép dereference của caller** trở nên nguy hiểm khi hợp đồng callee đổi.

### 17.2. Sơ đồ cập nhật summary cần có

```text
Revision cũ:
  LookupService.findLabel: return NonNull trên mọi đường bình thường
  Dashboard.length:      dereference kết quả -> không có NPE ở site ấy

Thay đổi:
  LookupService.findLabel: key==null -> return null

Revision mới:
  LookupService.findLabel: return MaybeNull
  Dashboard.length:      invalidate và xét lại -> có NPE nếu key==null
```

Ở đây checker local chỉ xem body `findLabel` có thể ghi nhận return `MaybeNull`, nhưng rule kiểm tra NPE **tại caller** cần xét `Dashboard.length`. Một incremental analyzer đúng theo mục tiêu ấy phải nối **summary dependency ngược tới caller**.

### 17.3. Khác biệt giữa runtime test và phân tích tĩnh

Chạy `newLength(null)` chứng minh **một đường lỗi cụ thể**, nhưng chạy `newLength("Hi")` thành công không chứng minh mọi input đều an toàn. Static analysis có thể **xấp xỉ tất cả những đường liên quan** theo model, hoặc chứng minh điều kiện tồn tại lỗi bằng suy luận CFG/data-flow. Runtime test chỉ là công cụ xây oracle và kiểm tra witness, **không thay thế** quét full/incremental.

### 17.4. Thí nghiệm suy nghĩ cho analyzer

Nếu có một công cụ nullness hỗ trợ call summaries, hãy tạo hai revision **trong project thử nghiệm riêng**, chỉ sửa body callee rồi so sánh: (a) fresh full-scope raw findings, (b) incremental raw findings, (c) changed-file-only raw findings, và (d) output sau diff filter. Đường warning ở caller không đổi là **positive control** để xác minh change impact propagation.

Nếu công cụ quét nội phương thức không có hợp đồng liên phương thức, test có thể không phát hiện; hãy ghi rõ đó là **ngoài phạm vi rule** thay vì tự nhận một bảo đảm nó không hứa.

## 18. Kiểm thử tối ưu: so sánh incremental với fresh full scan

### 18.1. Oracle phải so sánh nội dung, không chỉ số lượng

Hai report đều có “12 findings” có thể chứa **những finding khác nhau**. Cần so sánh theo **rule ID, vị trí/sink, đường dữ liệu, độ nghiêm trọng và trạng thái completeness** tùy khả năng tool. Các định danh line-number có thể đổi sau refactor; khi đó cần match theo method, issue fingerprint hay tiêu chí nhận dạng có kiểm chứng.

Một mục tiêu thử nghiệm hữu ích:

```text
For the SAME source revision, tool version, rules, models and scope:
    normalized(raw_findings_from_incremental)
        == normalized(raw_findings_from_fresh_full)

And:
    both report equivalent completeness/unsupported-target status
```

Đây là **kỳ vọng để kiểm thử một implementation incremental có tuyên bố tương đương full**, không phải thuộc tính áp lên mọi sản phẩm tự nhận hỗ trợ incremental. Một công cụ có rule heuristic hoặc xử lý không xác định có thể yêu cầu oracle khác; phải viết rõ cam kết công cụ thực sự cung cấp.

### 18.2. Bộ thử thay đổi nên đủ đa dạng

| Fixture thay đổi | Bug/finding nằm ở đâu? | Điều incremental cần làm |
| --- | --- | --- |
| Sửa logic thuần trong method | Trong method đổi. | Phân tích lại method ấy. |
| Return từ `NonNull` thành `MaybeNull` | Caller **không đổi**. | Invalidate summary rồi caller. |
| Đổi sanitizer thành propagator | SQL sink ở repository **không đổi**. | Truy taint qua dependency graph. |
| Thêm override/interface implementation | Lời gọi đa hình không đổi. | Cập nhật target set/call graph. |
| Thêm route/framework callback | Handler/entry point mới. | Cập nhật tập entry points, source models. |
| Đổi annotation processor/generated DTO | Field/method mapping trong class sinh. | Phân tích artifact/summary mới. |
| Nâng JDK/library model | Nhiều nơi không đổi source. | Invalidate những phân tích phụ thuộc giả định cũ. |
| Xóa một nhánh nguy hiểm | Finding cũ cần biến mất. | Loại state/edge cũ, không chỉ join thêm. |
| Chỉ đổi comment hoặc format | Không có tác động ngữ nghĩa tương ứng với rule. | Có thể tái sử dụng nếu parser/model và provenance cho phép. |
| Tăng/sửa budget solver | Một số đường `UNKNOWN` có thể được xét lại. | Không giữ kết luận incomplete như proven safe. |

### 18.3. Test một đường không đổi nhưng báo cáo mới xuất hiện

Một test tốt để phát hiện **lỗ hổng diff-only** phải có ít nhất:

1. File **A** thay đổi hợp đồng/behavior của callee.
2. File **B** không đổi và chứa dereference/sink nhận dữ liệu qua A.
3. Revision trước không có lỗi tại B trong assumptions test.
4. Revision sau có một đường input cụ thể gây lỗi tại B.
5. Fresh full scan tìm thấy finding ở B; incremental có tuyên bố equivalent phải tìm được; changed-file-only có thể không.

Chỉ đặt bug trong file A vừa sửa **không thử được** tính đúng của change impact propagation qua callers.

### 18.4. Test cả đường trở nên an toàn

Đổi `getLabel` từ có thể trả `null` thành luôn trả chuỗi khác `null`: full scan có thể loại NPE tại caller. Nếu incremental vẫn giữ summary `MaybeNull` cũ và tiếp tục báo, đây là **false positive do cache stale** theo phạm vi fixture. Tối ưu đúng không chỉ cần phát hiện **lỗi mới** mà còn cần **loại findings cũ không còn căn cứ**.

### 18.5. Đừng đánh đồng lỗi pipeline với độ chính xác analyzer

Nếu `javac` build fixture thất bại vì classpath thiếu, scanner không chạy, hoặc report parser bị lỗi, test phải **FAIL/INCOMPLETE**; không được ghi là “0 findings = chương trình an toàn”. Nếu raw finding có nhưng diff filter che nó, hãy quy vấn đề về **reporting/gate**, không kết luận ngay analyzer không tìm ra lỗi.

## 19. Bài tập tự kiểm tra và tình huống thực hành

Hãy làm từng bài trước khi mở đáp án. Khi gắn nhãn false positive/false negative, luôn nêu rõ **thuộc tính, rule, phạm vi/entry points, giả định và mức độ hoàn tất**. Khi nói full-scope, phải chỉ rõ **scope nào**; khi nói incremental, phải phân biệt **recomputation** với **reporting**.

### Bài 1 — Ba cách tiếp cận khác nhau ở điểm nào?

Một IDE chỉ kiểm tra CFG của method đang sửa; một CI job quét toàn project mỗi pull request; một job khác giữ summaries đã tính và chỉ cập nhật các methods phụ thuộc thay đổi. Hãy phân loại ba cách và nêu một giới hạn chính của mỗi cách.

### Bài 2 — Phân tích ít hơn và hiển thị ít hơn

Job A quét chỉ hai file trong diff. Job B quét toàn project nhưng lọc báo cáo chỉ giữ findings ở hai file đó. Hai job có cùng độ bao phủ ngữ nghĩa không? Nếu bug xuất hiện ở caller không đổi, nó có thể hiện ra ở tầng nào?

### Bài 3 — Có guard local nhưng có thể thay đổi state

```java
static int f(String x, boolean clear) {
    if (x == null) return 0;
    if (clear) x = null;
    return x.length();
}
```

Một checker nội phương thức có đủ thông tin để thấy NPE tiềm ẩn không? Cho input làm lỗi xảy ra. Tại sao đây không phải ví dụ đòi full project?

### Bài 4 — Summary thay đổi, caller không đổi

```java
static String label(String key) { return key == null ? null : key; }
static int length(String key) { return label(key).length(); }
```

Nếu revision cũ `label(null)` trả `"unknown"`, bản mới trả `null`, method nào phải được reanalyze để tìm NPE tại caller? Vì sao chỉ xem diff chưa đủ?

### Bài 5 — Full-scope đã quét toàn bộ chưa?

Một tool ghi “full application analysis”, nhưng chỉ quét JAR trong build output; production nạp một plugin bổ sung qua `ServiceLoader`. Có thể kết luận tool đã xét mọi đường plugin runtime không? Cần bổ sung thông tin nào?

### Bài 6 — Cấu trúc SQL trong file không đổi

`Repository.java` nối `allowedSort(userInput)` vào `ORDER BY`, nhưng `Service.allowedSort` vừa bị sửa từ allowlist hai hằng thành `return userInput;`. Phải có dependency/invalidation nào để rule SQL injection nhận diện bug ở file không đổi? `PreparedStatement` có tự khử nguy cơ đó không?

### Bài 7 — Cache cũ `NonNull`, code mới `MaybeNull`

Analyzer tái sử dụng summary `NonNull` cho method đã bắt đầu trả `null`. Đây có thể gây FP hay FN tại caller dereference? Giải thích bằng một input cụ thể.

### Bài 8 — Cache cũ `MaybeNull`, code mới `NonNull`

Sau khi bug được sửa, fresh full scan không còn cảnh báo ở caller, nhưng incremental vẫn báo vì giữ summary cũ. Đây là loại sai lệch gì? Vì sao incremental không thể chỉ cộng thêm facts mới mà bỏ qua việc loại facts cũ?

### Bài 9 — Nhận diện thay đổi không phải cạnh đã có

Một revision thêm một class `AlternativeHandler` implement interface `Handler`. Không file caller nào sửa; trước đây call graph chỉ có `DefaultHandler`. Tại sao một dependency tracker chỉ theo dõi những call edges đã tồn tại có thể sai?

### Bài 10 — SCC và điểm cố định

Hai method A và B gọi lẫn nhau; summary của A thay đổi. Vì sao một incremental analyzer không nên mặc định chỉ tính lại A đúng một lần rồi dừng? Cấu trúc call graph nào hữu ích để nhóm công việc?

### Bài 11 — Cập nhật thư viện nhưng source giữ nguyên

Build nâng một JAR, nơi `Validator.clean` không còn là sanitizer phù hợp SQL. Source của ứng dụng không đổi. Một cache key chỉ dựa vào checksum của source `.java` có hợp lệ không? Lớp phụ thuộc nào phải được xét?

### Bài 12 — Source và bytecode analyzer có khác phạm vi?

Một code generator sinh `UserMapperImpl.class` sau bước compile; IDE quét source trước code generation, CI quét artifact đã build. Vì sao báo cáo có thể khác nhau? Việc CI quét bytecode có tự giải quyết mọi callback/reflection không?

### Bài 13 — Incomplete khác no findings

Job incremental báo `0 findings` nhưng có `3 unresolved calls`, `8 paths truncated`, và một số cache entries chưa xác thực version. Có được coi là bằng chứng hệ thống không có SQL injection/NPE không? Nên ghi trạng thái nào?

### Bài 14 — Thay đổi rule set

Một bản cập nhật analyzer bổ sung mô hình `HttpRequest.getBody()` là source taint mới. Dự án không sửa code. Có cần invalidate những phân tích dựa trên source set cũ không? Vì sao?

### Bài 15 — Một chỉ số speedup ấn tượng

Fresh full scan mất 180 giây, incremental mất 30 giây trên cùng revision. Tỉ số speedup là bao nhiêu? Ba bằng chứng nào cần có trước khi kết luận đây là tối ưu **giữ độ bao phủ**?

### Bài 16 — Báo cáo sau policy

Fresh full analysis tạo finding SQL injection ở `Repository.java` (file không đổi) vì `Service.java` vừa sửa. PR UI chỉ hiển thị findings trên changed lines nên không thấy vấn đề. Lỗi trong quá trình **phân tích** hay trong **chính sách hiển thị/gate**? Cần sửa bước nào nếu policy yêu cầu chặn mọi bug mới nghiêm trọng?

### Bài 17 — Local vs full với contract từ caller

```java
static int consume(String s) { return s.length(); }
static int guardedCaller(String s) {
    if (s == null) return 0;
    return consume(s);
}
```

Nếu analyzer báo NPE trong `consume`, có thể lập tức gắn nhãn FP không? Một caller khác hoặc reflection thay đổi kết luận thế nào?

### Bài 18 — Chính sách kiểm thử incremental

Hãy đề xuất một **positive control** để chứng minh analyzer tìm được lỗi mới ở **file không sửa**, và một **negative control** để chứng minh finding cũ đã được sửa sẽ biến mất. Cần so sánh báo cáo incremental với nguồn nào?

### Bài 19 — Khi nào nên full fallback?

Một CI runner làm mất cache metadata và chỉ còn những summaries cũ không biết dùng library model phiên bản nào. Có nên sử dụng chúng để giảm thời gian phân tích trước release không? Tại sao?

### Bài 20 — Chọn lịch quét theo mục tiêu

Một team có monorepo lớn, IDE cần phản hồi nhanh, CI PR có ngân sách thời gian thấp nhưng release đòi đánh giá bảo mật toàn service. Hãy thiết kế ba tầng kiểm tra và mô tả điều từng tầng **không được cam kết quá mức**.

<details>
<summary>Đáp án và diễn giải chi tiết</summary>

1. IDE là **local/intraprocedural** để phản hồi nhanh, nhưng không tự thấy mọi callers/sinks. CI quét toàn project là **full-scope theo project** nhưng vẫn giới hạn bởi tool models/budget. Job tái sử dụng summaries và update dependents là **incremental recomputation**; nó cần tracking/invalidation đúng để giữ kết quả tương ứng full.
2. **Không.** A chỉ có semantic scope của hai file và summaries ngoài file nếu có. B có thể có raw findings ở caller không đổi nhưng **UI/report filter** ẩn chúng. Cần xem raw report của B và chính sách gate; không được coi hai job tương đương vì cùng output hiển thị.
3. Có thể. Một CFG nội phương thức đủ để thấy `x` có thể thành `null` sau guard khi `clear == true`. Input `x = "ready", clear = true` gây NPE ở `x.length()`. Không cần biết toàn bộ project để chứng minh đường cụ thể này khả thi trong method.
4. Cần tính lại **summary của `label`**, rồi kiểm tra **mọi caller phụ thuộc**, cụ thể `length`. Lỗi có thể xuất hiện ở caller không đổi vì `label(null)` trả `null`; chỉ phân tích changed lines không bao phủ được dereference ở file cũ.
5. Không. `ServiceLoader` có thể tìm provider chỉ có ở deployment; tool thiếu artifact/provider descriptor có thể thiếu call edges. Cần biết **runtime plugin set, classpath/module path, service metadata, entry points và library/framework models**; nếu không đủ phải ghi incomplete/unknown.
6. Cần nhận ra **summary của `allowedSort` đổi từ allowlist hằng sang propagator của input**, invalidate `Repository`/SQL sink và truyền taint/source qua call chain. `PreparedStatement` không tự sửa **SQL structure đã bị nối**; dùng allowlist hằng cho tên cột, placeholder cho giá trị khi áp dụng được.
7. **Có thể FN.** Với input làm callee trả `null`, caller dereference kết quả và ném NPE, nhưng cache `NonNull` làm analyzer loại trạng thái `null` thật nên không báo.
8. **Có thể FP do cache stale.** Summary `MaybeNull` cũ giữ đường NPE không còn khả thi. Incremental update phải **thu hồi/invalidate facts cũ** và tính lại điểm cố định, chứ không chỉ join trạng thái mới vào trạng thái cũ.
9. Thêm subtype có thể **mở rộng dispatch target set** tại những callsite cũ, dù chưa có cạnh gọi tới class mới trong graph trước. Cần theo dõi **phụ thuộc vào tập implementation/type hierarchy**, kể cả giả định “không có implementation khác”.
10. A–B tạo **SCC**; summary có thể phụ thuộc vòng quanh. Cần cập nhật/lặp cả SCC đến fixed point theo miền trừu tượng và scheduling của analyzer, không mặc định một lần phân tích A là đủ.
11. Không. Cache key/source-only invalidation không theo dõi **dependency/library model version**; có thể giữ `CleanFor(SQL)` sai. Cần invalidate summaries và callers/taint paths phụ thuộc API `Validator.clean`, hoặc full scan nếu không xác định chính xác ảnh hưởng.
12. IDE có thể thiếu generated implementation, source mapping hoặc binding; CI bytecode sau build thấy class được sinh nên data-flow/call graph khác. Nhưng **bytecode artifact không tự chứa mọi runtime proxy, reflection target, native effect**; vẫn cần models và đúng deployment scope.
13. Không. `0 findings` trong vùng quét thiếu là **không có finding được báo**, không phải chứng minh an toàn. Ghi `INCOMPLETE`/`UNKNOWN`, liệt kê unresolved calls, truncated paths và cache provenance; bổ sung model/budget/full fallback khi cần.
14. Có. **Source model là một phần bài toán phân tích**. Lời gọi từng bị coi vô hại có thể là điểm bắt đầu taint; phải invalidates những đường phụ thuộc model thay đổi, hoặc chạy full để thiết lập kết quả mới.
15. Speedup **6×**. Trước khi tuyên bố giữ độ bao phủ: (a) cùng revision/classpath/rules/models/scope; (b) raw finding identities và độ hoàn tất incremental tương ứng fresh full; (c) test các thay đổi lan sang caller/sink ngoài diff và không giữ stale cache. Nên đo thêm memory/CPU để đánh giá chi phí thực.
16. Analyzer **đã phát hiện** ở raw findings, nên đây là vấn đề **report/gate policy**, không phải lỗi thiếu data-flow. Nếu chính sách yêu cầu chặn mọi bug mới nghiêm trọng, cần để effective gate xét finding mới **dù sink ở dòng không đổi**, hoặc định nghĩa change impact thay vì changed-line-only.
17. Không. Nếu `consume` có caller khác truyền `null`, hoặc public API/reflective entry point có thể gọi trực tiếp, cảnh báo là đúng. Nếu **đã chứng minh mọi đường gọi** đều đi qua guard và không có caller khác, có thể là FP theo deployment; cần xem entry points/call graph và preconditions.
18. Positive control: sửa callee ở file A thành có thể trả `null`, giữ caller ở file B không sửa với `result.length()`, yêu cầu raw NPE tại B. Negative control: sửa lại callee thành luôn `NonNull`, yêu cầu finding tại B biến mất. So sánh **incremental với fresh full scan trên cùng revision và cấu hình**, cùng trạng thái incomplete.
19. **Không nên dùng** để đưa ra kết luận có độ tin cậy trước release. Không biết version/source assumptions làm cache có thể stale; cần full invalidation/recompute hoặc bổ sung lại metadata có chứng cứ, tốt nhất dùng fresh full-scope trước quyết định quan trọng.
20. Ví dụ: **IDE local/incremental** phản hồi nhanh và ghi rõ tính tạm thời; **PR CI incremental có dependency invalidation** hoặc full với cache, report findings mới nhưng xét bug ở ngoài diff theo policy; **release fresh full-scope** trên artifact/profiles thực với rules bảo mật sâu và completeness checks. Từng tầng không được hứa bao phủ phần code, framework, native/reflection hoặc rule mà nó không thật sự phân tích.

</details>

## 20. Tổng kết: tối ưu đúng là giảm phép tính thừa mà giữ bằng chứng cần thiết

**Phân tích cục bộ** hữu ích khi cần phản hồi nhanh hoặc kiểm tra một thuộc tính có thể chứng minh trong method/file với những assumptions rõ ràng. **Phân tích toàn phạm vi** mở rộng context qua call graph, data flow, entry points và library models, nhưng chỉ hoàn chỉnh **đối với scope và ngân sách đã định nghĩa**. **Phân tích theo thay đổi** có thể là quét diff hạn chế, chỉ lọc báo cáo theo diff, hoặc incremental computation thực sự duy trì kết quả cho toàn phạm vi nhờ dependency invalidation — ba cách ấy không được đánh đồng.

Trong Java, **một thay đổi ở callee, sanitizer, type hierarchy, annotation processor, library model hoặc JDK** có thể tạo cảnh báo ở caller hay SQL sink **không đổi**. Một incremental analyzer đúng cần xem những ảnh hưởng ấy và xử lý **cả sự xuất hiện lẫn biến mất của dữ liệu trừu tượng và findings**. Cache stale hoặc changed-line filtering quá hẹp có thể che false negatives; việc giữ các trạng thái cũ sau sửa lỗi có thể tạo false positives.

Để đưa tối ưu phân tích vào **IDE, build và CI**, hãy đo cùng lúc **thời gian, phạm vi, tính hoàn tất và kết quả theo identity**, dùng **fresh full scan** làm đối chứng khi công cụ tuyên bố tương đương, kiểm tra positive/negative controls cho tác động xuyên file và **fallback khi cache/model thiếu bằng chứng**. **Quét nhanh hơn là thành công khi không đánh đổi mù quáng khả năng phát hiện những lỗi mà chính sách yêu cầu phải tìm ra.**
