# Chọn luật theo mục tiêu chất lượng và ngữ cảnh dự án

Một công cụ phân tích tĩnh Java có thể cung cấp hàng trăm hoặc hàng nghìn luật: phát hiện dereference `null`, đường dữ liệu nguy hiểm, rò rỉ tài nguyên, API dễ dùng sai, đoạn mã khó bảo trì, quy tắc đặt tên và rất nhiều mẫu khác. **Bật tất cả không đồng nghĩa với kiểm tra tốt nhất**. Một luật hữu ích cho dịch vụ thanh toán trực tuyến có thể ít giá trị đối với một thư viện thuần tính toán; một quy tắc hợp lý trên mã ứng dụng có thể tạo nhiễu khi áp nguyên lên test fixtures hoặc mã do công cụ sinh.

Ngược lại, chỉ bật những luật hiếm khi báo lỗi để đạt `0 findings` cũng không phải chính sách chất lượng tốt. Điều quan trọng là **mục tiêu cần bảo vệ, thuộc tính mà luật thực sự kiểm tra, khả năng phân tích đủ ngữ cảnh và quy trình xử lý kết quả**.

Bài học **“Chọn luật theo mục tiêu chất lượng và ngữ cảnh dự án”** thuộc chương **Chính sách và ngoại lệ** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Nội dung nối các nguyên lý về mã nguồn/bytecode Java, luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng, cảnh báo giả và chất lượng báo cáo với cách tổ chức bộ luật trong **IDE, build và CI**. Bài học không phụ thuộc sản phẩm cụ thể; mọi mã rule, cấu hình chính sách và số liệu ví dụ đều được ghi rõ là **minh họa**.

> **Tư tưởng cốt lõi:** Hãy chọn luật vì nó kiểm tra một rủi ro hay yêu cầu đã được xác định, chứ không chọn chỉ vì có sẵn trong analyzer. Một chính sách tốt phải đủ nghiêm với lỗi quan trọng, đủ rõ để giải thích, đủ thực tế để chạy thường xuyên và có cơ chế ngoại lệ được quản lý.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **mục tiêu chất lượng**, **thuộc tính kiểm tra**, **rule**, **rule profile**, **quality gate**, **finding**, **ngoại lệ** và **quyết định chấp nhận rủi ro**.
2. Chọn nhóm luật theo **đặc điểm nghiệp vụ, threat model, dữ liệu, công nghệ Java, phạm vi mã và khả năng vận hành của nhóm**.
3. Giải thích vì sao hai dự án chạy cùng analyzer có thể cần **hai bộ rule và ngưỡng khác nhau**, nhưng vẫn phải giữ các nguyên tắc an toàn thiết yếu.
4. Thiết kế chính sách riêng cho **production, test, generated code và thư viện** mà không cắt mất những luồng dữ liệu quan trọng.
5. Đọc cảnh báo để quyết định **sửa, xác minh, tăng độ ưu tiên, suppress hẹp hoặc xin miễn trừ có thời hạn**.
6. Xây kế hoạch rollout từ baseline tới kiểm soát lỗi mới trên CI và đo mức nhiễu, coverage, runtime.
7. Mô tả rõ bằng chứng của quality gate: **những gì đã kiểm tra** và **những điều chưa được chứng minh**.

## 2. Thuật ngữ cần phân biệt trước khi viết chính sách

| Khái niệm | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| **Mục tiêu chất lượng** | Hệ thống phải tránh điều gì hoặc đạt chuẩn gì? | Không cho người dùng đọc dữ liệu của tenant khác |
| **Thuộc tính kiểm tra** | Phát biểu cụ thể nào có thể xem xét? | Dữ liệu không tin cậy không đi vào cú pháp SQL qua phép nối chuỗi |
| **Rule** | Luật nào tìm dấu hiệu/vi phạm của thuộc tính? | Một rule taint phát hiện source → SQL sink |
| **Rule profile** | Những luật và ngưỡng nào đang có hiệu lực trên một tập mã? | Profile bảo mật cho production services |
| **Finding** | Cảnh báo cụ thể được tạo tại vị trí/đường dữ liệu nào? | `CustomerRepository.java:42` có đường source–sink |
| **Severity** | Tác động tiềm năng nếu finding là lỗi thật lớn tới đâu? | Nguy cơ ảnh hưởng dữ liệu khách hàng |
| **Confidence** | Bằng chứng finding là lỗi thật mạnh tới đâu theo công cụ/đánh giá? | Có đường taint rõ, nhưng thiếu model thư viện |
| **Priority** | Nhóm cần xử lý/điều tra việc này trước hay sau? | Chặn release, điều tra trong sprint, backlog |
| **Quality gate** | Điều kiện nào khiến một bản build hoặc thay đổi không được qua? | Không có lỗi blocker mới thuộc phạm vi bắt buộc |
| **Exception / waiver** | Vì sao một finding hay yêu cầu cụ thể được miễn tạm thời? | Chấp nhận rủi ro có owner, thời hạn và biện pháp giảm thiểu |

**Không đồng nhất các tầng.** Một rule được gán severity `HIGH` không tự có nghĩa mọi finding từ rule đều khai thác được. Ngược lại, một rule style `WARNING` không tự mang ý nghĩa về lỗ hổng bảo mật. Mức ưu tiên công việc là quyết định theo **bằng chứng và ngữ cảnh**, không phải phép sao chép máy móc nhãn của tool.

### 2.1. Chính sách không phải danh sách ID rời rạc

Một bộ luật không có giải thích giống như:

```text
enable A001, A002, B017, C005
disable B018, C006
```

Nó không nói vì sao các luật được chọn, mục tiêu nào được bảo vệ, tại sao một luật bị tắt, hoặc ai chịu trách nhiệm khi bỏ sót rủi ro. Một chính sách tốt nên có tuyến truy vết:

```text
Mục tiêu hệ thống
   -> Thuộc tính có thể kiểm tra
   -> Rule và mô hình phân tích
   -> Phạm vi mã, profile, ngưỡng
   -> Bằng chứng finding hoặc thiếu coverage
   -> Quyết định: sửa / xác minh / ngoại lệ / bổ sung kiểm tra
```

## 3. Vì sao không có một bộ luật phù hợp cho mọi dự án?

### 3.1. Mục tiêu nghiệp vụ khác nhau

Một thư viện chuyển đổi chuỗi có thể ưu tiên **API contract, nullability, kết quả xác định và tài nguyên**. Một hệ thống thu tiền phải quan tâm mạnh tới **tính toàn vẹn giao dịch, phân quyền, bí mật, logging và luồng dữ liệu vào database**. Một ứng dụng nhận file từ người dùng cần đặc biệt chú ý **đường dẫn, file handling, resource exhaustion và giới hạn kích thước**.

Chọn rule theo danh sách phổ biến mà không xem xét **tài sản và đường dữ liệu thật** có thể bỏ qua vấn đề quan trọng nhất của hệ thống.

### 3.2. Kiến trúc và đường thực thi khác nhau

| Ngữ cảnh | Đặc điểm | Hệ quả đối với lựa chọn luật |
| --- | --- | --- |
| Java backend nhận HTTP request | Có nguồn input không tin cậy và sink DB, log, HTTP, file | Ưu tiên taint/security, validation, resource và authorization review |
| Thư viện SDK công khai | Caller ngoài kiểm soát của tác giả; API/contract quan trọng | Ưu tiên pre/postconditions, nullability, exceptions, tương thích, API misuse |
| Batch xử lý tệp | Luồng I/O dài, nhiều trạng thái và tài nguyên | Ưu tiên cleanup, exception paths, path handling, dữ liệu sai định dạng |
| Hệ thống đa luồng | Shared mutable state, executor, lock | Ưu tiên concurrency rules, nhưng xem giới hạn Java Memory Model |
| Mã số học/thuật toán | Invariant và điều kiện biên | Ưu tiên overflow, phép chia, indexing, invariant, symbolic/path analysis |
| Ứng dụng nhiều generated classes | Mã runtime không phải tất cả đều viết tay | Giữ dataflow qua generated; có thể tắt style findings ở output sinh |
| Monorepo nhiều module | Nhiều owner, classpath, pipeline khác nhau | Tạo profile theo loại module, không chỉ theo folder hoặc tên package |

### 3.3. Độ trưởng thành của codebase và ngân sách vận hành

Dự án mới có thể thiết lập mức chặn nghiêm ngay từ đầu. Dự án cũ tồn đọng hàng nghìn findings có thể cần **baseline và chính sách lỗi mới** để triển khai từng bước, thay vì chặn mọi commit trong nhiều tháng.

Đó là cách **triển khai chính sách**, không phải cho phép bỏ qua tất cả lỗi cũ. Các lỗi có rủi ro lớn vẫn cần triage, chủ sở hữu và kế hoạch xử lý riêng.

### 3.4. Công cụ có những giới hạn thực

Một rule cần call graph, heap/alias, model thư viện hoặc path sensitivity có thể tốn thêm CPU/RAM và vẫn chưa đủ khả năng bao quát reflection, native calls, concurrency hay runtime configuration. Nếu analyzer không hiểu được code cần kiểm tra, **bật rule** chưa có nghĩa đã đạt được bằng chứng cho mục tiêu.

## 4. Bước đầu tiên: xác định mục tiêu và mối đe dọa

Hãy bắt đầu từ các câu hỏi:

1. Hệ thống bảo vệ **tài sản gì**: dữ liệu cá nhân, tiền, credential, dịch vụ, tính đúng nghiệp vụ, thời gian phản hồi?
2. **Ai có thể kiểm soát đầu vào**: người dùng public, service đối tác, nhân viên, file upload, message queue?
3. Đâu là **ranh giới tin cậy**: HTTP controller, auth session, database, filesystem, shell, log, queue, external API?
4. Các **hành vi gây hại** nào đáng ưu tiên: injection, BOLA/IDOR, mất dữ liệu, treo service, NPE, resource leak, race?
5. Có **tiêu chuẩn hoặc chính sách tổ chức** nào yêu cầu chứng cứ đặc biệt?
6. Kết quả quét phải có trong bao lâu để không phá vòng phản hồi IDE/PR/CI?

### 4.1. Ma trận mục tiêu → thuộc tính → bằng chứng

| Mục tiêu hệ thống | Thuộc tính mà static analysis có thể hỗ trợ | Bằng chứng khác vẫn cần |
| --- | --- | --- |
| Không có SQL injection | Luồng source không thành SQL syntax ở sink không an toàn | Review truy vấn động, test injection, quyền DB |
| Chỉ chủ tài nguyên được truy cập | Dòng dữ liệu danh tính và kiểm tra chính sách ở các entry point, nếu có rule phù hợp | Authorization tests, tenant isolation review, policy |
| Không NPE trong đường xử lý chính | Nullability/dataflow tại các dereference | Test đầu vào, hợp đồng API, runtime observability |
| Tài nguyên I/O được đóng | Resource state qua normal/exception paths | Kiểm thử lỗi I/O, quan sát connection/handle |
| Không rò rỉ secret qua log | Secret-to-log flows | Logging config, redaction pipeline, truy cập log |
| Không có deadlock nghiêm trọng | Một số lock-order/concurrency patterns | Concurrency tests, runtime thread dump, thiết kế đồng bộ |
| Mã dễ bảo trì | Complexity, duplication, API usage, naming | Review kiến trúc, test readability, ownership |
| Ứng dụng dùng dependency được quản lý | Inventory/version rules và công cụ SCA bổ trợ | Advisory triage, SBOM, runtime dependency verification |

**Lưu ý quan trọng:** Một rule SAST SQL injection **không** chứng minh authorization; một rule nullability **không** chứng minh đúng nghiệp vụ. Danh sách rule có thể hỗ trợ nhiều mục tiêu nhưng không tự tương đương đặc tả toàn hệ thống.

## 5. Một phương pháp chọn luật có thể giải thích

Thay vì quyết định theo tên rule, hãy lập hồ sơ cho **từng nhóm rủi ro và luật đại diện**:

```text
Rule candidate:
  Rule ID / rule version:      ...
  Intended property:          ...
  Business/security goal:     ...
  Applicable code:            ...
  Expected evidence:          AST pattern / CFG / taint / summary / ...
  Required models:            ...
  Severity / impact:          ...
  Confidence / FP history:    ...
  Runtime / resource cost:    ...
  Ownership / remediation:    ...
  Proposed enforcement:       blocker / warning / observation
  Exceptions allowed:         conditions and review process
```

### 5.1. Bước lọc trước khi xếp hạng

Một luật là ứng viên tốt khi:

- **Đúng mục tiêu**: thuộc tính nó kiểm tra liên quan đến rủi ro/chuẩn chất lượng đã chọn.
- **Áp dụng được**: công nghệ, phiên bản Java, loại mã và API có trong phạm vi.
- **Có dữ liệu đủ dùng**: classpath, bytecode, source/sink, library model, generated code hoặc contract cần thiết.
- **Có hướng xử lý**: người viết code có thể hiểu nguyên nhân và sửa hoặc đánh giá rủi ro.
- **Có khả năng vận hành**: chi phí chạy và nhiễu nằm trong mức quản lý được, hoặc có cách quét chuyên sâu chọn lọc.

Một rule không áp dụng (ví dụ API web sink trong module không có entry point web) có thể không cần bật trên module đó. Nhưng **“không có cảnh báo trong chạy thử” không chứng minh rule không áp dụng**; có thể đơn giản vì chưa có tình huống kích hoạt.

### 5.2. Đánh giá nhiều tiêu chí, không thay cho kiểm tra rủi ro bắt buộc

Một nhóm có thể dùng các tiêu chí sau để thảo luận:

| Tiêu chí | Câu hỏi |
| --- | --- |
| **Impact** | Hậu quả của lỗi thật thuộc mẫu này lớn đến đâu? |
| **Exposure** | Mã có nhận input ngoài, chạy production, chứa tài sản quan trọng không? |
| **Evidence quality** | Rule thường có trace, model và false-positive rate hợp lý không? |
| **Coverage** | Rule xử lý được những đường/callee/library quan trọng không? |
| **Actionability** | Có hướng sửa cụ thể và owner rõ không? |
| **Cost** | CPU, RAM, thời gian PR, số người cần triage thế nào? |
| **Existing controls** | Đã có kiểm chứng khác bù một phần rủi ro chưa? |

Có thể chấm thử các chiều 1–5 để sắp **thứ tự pilot**, nhưng đây là thang nội bộ minh họa, **không phải công thức bảo mật chuẩn**. Không được dùng điểm tổng thấp để vô hiệu một kiểm tra bắt buộc theo chính sách pháp lý hoặc threat model.

### 5.3. Ví dụ ma trận đánh giá giả định

| Nhóm luật | Phù hợp dịch vụ public API | Khả năng hành động | Chi phí tương đối | Đề xuất |
| --- | --- | --- | --- | --- |
| SQL injection dataflow | Rất cao | Cao khi có source–sink trace | Trung bình đến cao | **Chặn finding mới đã xác minh**, điều tra finding chưa rõ |
| Nullability tại dereference | Cao | Cao | Thấp đến trung bình | Chặn lỗi rõ ràng, cảnh báo trường hợp khả dĩ |
| Resource leak trên I/O | Cao | Cao | Trung bình | Chặn leak nghiêm trọng mới; review exceptional paths |
| Lock-order analysis | Phụ thuộc việc có shared concurrency | Trung bình | Có thể cao | Bật ở module có concurrency và đủ model |
| Naming convention của private local | Phụ thuộc style guide | Cao nhưng tác động thấp | Thấp | IDE/PR warning hoặc formatter |
| Test assertion policy | Không thuộc production behavior | Có giá trị ở test | Thấp | Bật trong test-specific profile |

Không có khuyến nghị “bật các mức này cho mọi dự án”. Đây là **mẫu tư duy**: luật cần đi cùng mục tiêu và nguồn bằng chứng.

## 6. Ví dụ xuyên suốt: chọn luật cho dịch vụ đơn hàng đa tenant

Giả sử một dịch vụ Java nhận HTTP request để truy vấn hóa đơn; dữ liệu nhạy cảm gồm số tiền và thông tin người mua. Các mục tiêu gồm:

- Không cho input người dùng thay đổi cú pháp SQL theo ý ngoài dự kiến.
- Không cho người dùng đọc hóa đơn của tenant khác.
- Xử lý null và tài nguyên JDBC an toàn.
- Không ghi thông tin nhạy cảm ra log.

### 6.1. Một truy vấn có hai loại rủi ro khác nhau

Ví dụ không an toàn, giả định được gọi từ endpoint nhận `invoiceId` do client cung cấp:

```java
static void loadById(
        java.sql.Connection connection, String invoiceId)
        throws java.sql.SQLException {
    String sql =
            "SELECT id, tenant_id, total FROM invoices WHERE id = "
            + invoiceId;

    try (java.sql.Statement statement = connection.createStatement();
         java.sql.ResultSet rows = statement.executeQuery(sql)) {
        while (rows.next()) {
            System.out.println(rows.getLong("id"));
        }
    }
}
```

Nếu `invoiceId` có nguồn từ request không tin cậy và được nối vào SQL, một luật **SQL injection** nên xem đây là đường đáng điều tra. Nhưng kể cả khi sửa injection, hệ thống vẫn cần kiểm soát **ai được xem hóa đơn nào**.

### 6.2. Bind parameter sửa một thuộc tính, không sửa toàn bộ bảo mật

```java
static void loadByIdBound(
        java.sql.Connection connection, long invoiceId)
        throws java.sql.SQLException {
    String sql =
            "SELECT id, tenant_id, total FROM invoices WHERE id = ?";

    try (java.sql.PreparedStatement ps =
            connection.prepareStatement(sql)) {
        ps.setLong(1, invoiceId);
        try (java.sql.ResultSet rows = ps.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getLong("id"));
            }
        }
    }
}
```

Ở đây `invoiceId` được bind vào một **vị trí giá trị** trong SQL literal. Đầu vào không được chèn thành cú pháp SQL tại vị trí đó, nhưng câu query vẫn **không kiểm tra `tenant_id`**. Nếu lớp gọi không có authorization, đây vẫn có thể là lỗi truy cập đối tượng (BOLA/IDOR).

**Bài học chọn rule:** Không thể “đạt mục tiêu phân quyền” chỉ bằng việc bật nhiều rule SQL injection.

### 6.3. Bổ sung điều kiện tenant với tiền đề đáng tin

Giả sử `authenticatedTenantId` được lấy từ **ngữ cảnh xác thực đã được kiểm chứng**, không lấy từ query parameter tùy ý của client:

```java
static void loadForTenant(
        java.sql.Connection connection,
        long invoiceId,
        long authenticatedTenantId) throws java.sql.SQLException {
    String sql = """
            SELECT id, tenant_id, total
            FROM invoices
            WHERE id = ? AND tenant_id = ?
            """;
    try (java.sql.PreparedStatement ps =
            connection.prepareStatement(sql)) {
        ps.setLong(1, invoiceId);
        ps.setLong(2, authenticatedTenantId);
        try (java.sql.ResultSet rows = ps.executeQuery()) {
            while (rows.next()) {
                // Xử lý dữ liệu theo hợp đồng của caller.
                consumeInvoice(rows.getLong("id"));
            }
        }
    }
}
```

Ví dụ dùng Java text blocks (Java 15+) và giả định có phương thức `consumeInvoice` phù hợp. Việc có điều kiện `tenant_id = ?` **hỗ trợ** ràng buộc truy cập; vẫn phải xác minh nguồn `authenticatedTenantId`, endpoint khác, cache, quyền DB và sự thống nhất của chính sách phân quyền.

### 6.4. Ma trận yêu cầu và rule ứng viên

| Mục tiêu | Rule hoặc phân tích hữu ích | Trách nhiệm không nên chuyển hết cho rule |
| --- | --- | --- |
| Chống SQL injection | Taint source → SQL syntax sink; API misuse | Thiết kế query, bind parameter, kiểm thử truy vấn động |
| Đúng quyền tenant | Custom authorization rule nếu có thể mô hình, access-control checks | Threat model, cross-tenant tests, policy review |
| Không NPE do thiếu record | Nullability, Optional/contract rules | Hợp đồng `not-found`, HTTP status, logic nghiệp vụ |
| Đóng JDBC resource | Resource protocol/close rules | Transaction ownership, behavior khi exception |
| Không lộ PII qua log | Secret/PII-to-log taint rules | Logging config, masking policy, quyền truy cập log |

### 6.5. Cách sửa không nên được quyết định chỉ bằng tên rule

Nếu finding nói “possible null dereference” ở `record.getName().length()`, cách sửa phụ thuộc hợp đồng: record có thể không tồn tại, getter có cho null hay không, và yêu cầu nghiệp vụ khi thiếu tên. Thay mọi trường hợp null bằng `""` có thể làm ẩn lỗi dữ liệu.

Nếu finding nói “SQL injection”, không nên chỉ gọi `strip()` hoặc `toLowerCase()` rồi nối chuỗi. Hai phép biến đổi không tạo ranh giới an toàn cho cú pháp SQL. Dùng bind parameter ở vị trí giá trị, hoặc cơ chế xử lý ngữ cảnh cú pháp được thiết kế đúng.

## 7. Chọn luật Java correctness: có khả năng kiểm chứng thật không?

### 7.1. Nullability và hợp đồng API

```java
static int displayLength(String raw) {
    String name = java.util.Objects.requireNonNullElse(raw, "guest");
    return name.length();
}
```

Hợp đồng `Objects.requireNonNullElse` bảo đảm kết quả khác null trên đường hoàn thành bình thường khi fallback literal `"guest"` khác null. Một rule nullability thiếu model thư viện có thể báo dư tại `length()`.

**Chính sách phù hợp:** Ưu tiên rule NPE quan trọng, **đồng thời** bảo đảm analyzer có classpath/mô hình JDK và quy trình xác minh FP. Đừng tắt toàn bộ nullability rule chỉ vì một kiểu FP xuất hiện lặp lại.

### 7.2. Không bỏ qua hiệu ứng của phương thức chưa biết

```java
final class Box {
    String label;
}

interface BoxUpdater {
    void update(Box box);
}

static int readAfterUpdate(Box box, BoxUpdater updater) {
    java.util.Objects.requireNonNull(box);
    java.util.Objects.requireNonNull(box.label);
    updater.update(box);
    return box.label.length();
}
```

Nếu `update` có implementation đặt `box.label = null`, dòng cuối gây NPE. Một analyzer thiếu implementation nhưng giả định callee không ghi heap có thể **bỏ sót**. Nếu analyzer bảo thủ coi mọi implementation có thể ghi, nó có thể báo dư trong dự án thực tế chỉ dùng updater không đổi `label`.

**Hàm ý cho chọn luật:** Cần đánh giá **mô hình call graph/alias/heap** và chi phí xác minh, không chỉ bật tên rule “possible NPE”. Một policy có thể yêu cầu điều tra các unknown calls ở vùng dữ liệu trọng yếu.

### 7.3. Safety rules khác style rules

```java
static int average(int total, int count) {
    return total / count;
}
```

Nếu `count == 0`, phép chia số nguyên ném `ArithmeticException`. Đây là thuộc tính kiểm tra runtime cụ thể; có thể liên quan kiểm tra đầu vào.

Trong khi đó một rule “tên biến nên có độ dài ít nhất ba ký tự” chủ yếu phục vụ quy ước bảo trì. Không nên đưa hai finding vào cùng tiêu chí “một warning là một lỗi production nghiêm trọng”.

## 8. Chọn luật theo vùng mã: application, test, generated, libraries

Phạm vi được quét quyết định tính hữu ích của bộ luật.

| Vùng mã | Hướng áp dụng | Cảnh báo/giới hạn cần lưu ý |
| --- | --- | --- |
| **Production application code** | Ưu tiên security, correctness, resource và các maintainability rules quan trọng | Cần đủ entry points và dependency models |
| **Test code** | Bật lỗi runtime, leaked secrets, resource issues; thêm test-specific rules | Fixture đầu vào xấu có thể được cố ý tạo để kiểm thử |
| **Generated code** | Giữ phân tích luồng qua code runtime; tùy chính sách có thể bỏ style/naming noise | Không nhầm “không báo style” với “không phân tích body/effects” |
| **Third-party/JDK code** | Dùng chữ ký, bytecode, API contracts, summaries và SCA bổ trợ | JAR có trên classpath không tự nghĩa toàn bộ thư viện là direct target |
| **Build scripts/config** | Cần công cụ/layer phù hợp để kiểm tra secrets, dependency và cấu hình | Java source-only analyzer không bao phủ mọi file cấu hình |

### 8.1. Một profile chung cho mọi source set có thể gây nhiễu

Test có thể cố ý:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertThrows;

final class ParserTest {
    @Test
    void rejectsInvalidCount() {
        assertThrows(IllegalArgumentException.class,
                () -> parsePositive("-1"));
    }
}
```

Một luật thô báo mọi lần truyền chuỗi `"-1"` vào parser là “đầu vào không hợp lệ” có thể không phù hợp cho **test kiểm tra đường lỗi**. Nhưng test cũng có thể chứa NPE vô ý hoặc leak resource, nên **không nên tắt toàn bộ correctness rules cho tests**.

### 8.2. Generated code nên được đối xử như phần runtime khi cần

Nếu generated mapper copy `record.name` sang `view.name`, một taint hoặc nullability analysis phải biết quan hệ đó khi kiểm tra service gọi mapper. Có thể không hiện hàng nghìn cảnh báo naming trong generated output, nhưng việc bỏ luôn **propagation qua mapper** có thể tạo false negative trong code ứng dụng.

### 8.3. Third-party libraries không chỉ có SAST

Đánh giá lỗ hổng đã biết của dependency và giấy phép thường cần **Software Composition Analysis (SCA)**. SAST kiểm tra các thuộc tính mã/luồng; SCA kiểm kê thành phần, version và đối chiếu dữ liệu advisory/chính sách.

**Hai loại kiểm tra bổ trợ nhau.** Không có SAST finding SQL injection không chứng minh các dependency không có advisory, và một SCA report sạch không chứng minh code nghiệp vụ đúng.

## 9. Các mức thực thi chính sách: không chỉ bật hoặc tắt

Một chính sách có thể phân loại luật theo **cách sử dụng kết quả**, không phải chỉ checkbox.

| Mức | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Blocker** | Vi phạm chính sách cần được xử lý/miễn trừ trước khi merge/release | Lỗi bảo mật mới được xác minh, hoặc lỗi runtime chắc chắn ở phần quan trọng |
| **Review required** | Cần người có trách nhiệm xác minh và quyết định | Possible security taint qua library chưa rõ model |
| **Warning / advisory** | Hiển thị để cải thiện chất lượng, chưa chặn | Complexity, style, một số maintainability warnings |
| **Observation / baseline** | Ghi nhận và đo xu hướng trước khi thực thi gate | Rules mới pilot trên codebase legacy |
| **Disabled by rationale** | Không bật trong phạm vi được định nghĩa, có lý do | Test-only rule không áp trên production classes |

Tên mức chỉ là **chính sách tổ chức minh họa**. Analyzer hoặc CI có thể dùng trường severity, fail threshold và workflow khác; phải cấu hình theo cơ chế thật của công cụ.

### 9.1. Severity, confidence và team priority là những trục độc lập

Một finding có **severity cao** nhưng thiếu model của library có thể cần **điều tra gấp**, không phải tự kết luận vi phạm chắc chắn. Một NPE **confidence cao** tại test fixture ít dùng có thể có **priority thấp hơn** lỗi thanh toán production.

Giữ riêng:

```text
source severity       : from analyzer/rule
source confidence     : if available
analysis evidence     : path/source/sink/unknown calls
team priority         : decision after triage
policy action         : block / review / observe / waive
```

**Không ánh xạ trực tiếp** SpotBugs rank, PMD priority, CodeQL precision hoặc SARIF level thành cùng một thang nếu không có định nghĩa theo phiên bản. Mọi quy đổi nên giữ metadata nguồn và ghi lại quy tắc mapping.

## 10. False positive, false negative và độ bao phủ ảnh hưởng cách chọn luật

Một rule hữu ích không nhất thiết có `0 false positives`. Phân tích bảo thủ có thể **báo dư** vì hợp trạng thái/alias, trong khi giảm số cảnh báo bằng cách bỏ đường chưa biết có thể tạo **false negatives**.

### 10.1. Ví dụ FP do mất quan hệ nhánh

```java
static int safeIfEnabled(boolean enabled) {
    String value = null;
    if (enabled) {
        value = "ready";
    }
    if (enabled) {
        return value.length();
    }
    return 0;
}
```

Không có NPE do `value` null tại `length()` trong ngữ nghĩa đoạn mã: nếu nhánh thứ hai được vào thì `enabled == true` và nhánh thứ nhất đã gán `"ready"`. Một analyzer flow-sensitive nhưng mất tương quan có thể báo dư.

**Chính sách đúng:** Điều tra/cải thiện rule hoặc chứng minh FP rồi suppress hẹp. Không vì vậy bỏ mọi cảnh báo nullability trên toàn dự án.

### 10.2. Ví dụ FN do model thiếu

```java
static String normalize(String input) {
    return input == null ? "" : input.strip();
}
```

Nếu một tool coi `strip` là sanitizer SQL tổng quát, nó có thể xóa nhãn taint của dữ liệu vẫn phụ thuộc đầu vào. Khi output được nối vào SQL text, rule có thể **bỏ sót injection**. Lỗi nằm ở mô hình biến đổi/sink, không phải vì “luật không báo” chứng minh chuỗi an toàn.

### 10.3. Coverage cần đọc độc lập với số findings

| Tình trạng | Điều có thể xảy ra | Hành động quản trị |
| --- | --- | --- |
| Quét đủ mục tiêu, mô hình tốt | Có cơ sở xem findings và kiểm tra quality gate | Duy trì regression test và đo chất lượng |
| Missing classpath / unresolved call | Đường liên phương thức không đầy đủ, FP/FN | Sửa build inputs/model trước khi tin gate |
| Excluded generated classes | Mất luồng qua implementation runtime | Xem phạm vi của exclusion và bổ sung summary |
| Timeout / path cutoff | Một phần đường chưa kiểm tra | Ghi `UNKNOWN`/partial, đặt policy riêng |
| Rule disabled do quá nhiều findings | Rủi ro tương ứng không còn được giám sát | Review lý do, cách giảm nhiễu, kế hoạch bật lại |

**Không có cảnh báo** sau khi cắt một phần code không tự chứng minh an toàn. Cần ghi lại targets, entry points, models, tool version và những phần chưa phân tích.

## 11. Chính sách ngoại lệ: khi nào, vì sao và ai chấp nhận?

Trong dự án thực tế, không phải finding nào cũng có thể sửa ngay. Tuy nhiên **ngoại lệ không phải một nút “ẩn vấn đề” vô thời hạn**. Mỗi ngoại lệ cần loại, phạm vi, bằng chứng, chủ sở hữu và cách rà soát.

### 11.1. Phân biệt bốn trường hợp

| Trường hợp | Bản chất | Quyết định đúng |
| --- | --- | --- |
| **False positive đã xác minh** | Không có đường lỗi thật thuộc thuộc tính được báo | Sửa model/rule nếu có thể; suppress hẹp kèm bằng chứng |
| **Rủi ro thật nhưng chấp nhận tạm** | Lỗi/rủi ro có thể tồn tại, chưa sửa vì lý do đã được phê duyệt | **Risk acceptance/waiver**, có owner và thời hạn |
| **Rule không áp dụng** | Loại mã/kiến trúc nằm ngoài mục tiêu của rule | Tắt trên scope xác định, có rationale và review |
| **Chưa xác minh** | Thiếu code, data, model hoặc timeout | Không dán nhãn FP hay chấp nhận rủi ro ngầm; cần điều tra |

Một cảnh báo chỉ vì không tái hiện được ngay **không đủ** để gọi là false positive. Một FP đã chứng minh cũng **không tự kéo theo** luật đó vô ích ở toàn dự án.

### 11.2. Exclusion khác suppression khác waiver

- **Exclusion:** Không đưa vùng mã hoặc loại file vào phạm vi trực tiếp của một phép kiểm tra.
- **Disable rule:** Không chạy/không áp một nhóm điều kiện phát hiện trong profile.
- **Suppression:** Ẩn một finding/loại cảnh báo trong phạm vi cụ thể (mức file, dòng, method hoặc fingerprint tùy tool).
- **Risk waiver:** Chấp nhận không xử lý một rủi ro cụ thể trong thời hạn/điều kiện đã phê duyệt.
- **Baseline:** Ghi nhận các findings tồn tại trước khi áp chính sách mới; **không tự là việc chấp nhận mọi rủi ro**.

Điều cần hỏi với mọi cơ chế: **“Các đường dữ liệu quan trọng còn được kiểm tra không?”** Một exclusion trên generated mapper có thể chỉ ẩn style warning hoặc cắt mất cả đường taint; hai tác động khác hẳn nhau.

### 11.3. Thông tin tối thiểu của một ngoại lệ

```text
exception ID
source tool + version + rule ID
finding fingerprint / path / module / line or symbol
exception kind: FP / risk acceptance / non-applicable
technical justification with evidence
business/security impact and compensating controls
owner and independent approver where required
created date, expiry/review date
linked ticket or documentation
conditions that invalidate the exception
```

Một ngoại lệ **không có thời hạn và người sở hữu** rất dễ trở thành lỗ hổng quản trị lâu dài. Với rủi ro bảo mật nghiêm trọng, chính sách có thể yêu cầu người phê duyệt khác người tạo ngoại lệ và các biện pháp bù trước khi merge.

### 11.4. Mẫu exception manifest minh họa

Đoạn YAML sau là **mô hình khái niệm**, không phải cú pháp cấu hình hợp lệ của SonarQube, SpotBugs, PMD hay bất kỳ analyzer nào:

```yaml
exceptions:
  - id: "EX-2026-014"
    rule: "EXAMPLE.NULL_DEREFERENCE"
    module: "billing-service"
    findingFingerprint: "<stable-fingerprint>"
    kind: "false-positive"
    justification: >
      Path to dereference requires enabled=true;
      preceding branch assigns a non-null literal.
    evidence: "review-ticket/ABC-123"
    owner: "billing-team"
    approvedBy: "code-quality-reviewer"
    reviewBy: "2027-01-31"
    invalidateOn:
      - "changes to the guarded method"
      - "change to analyzer/library model"
```

Các giá trị trong manifest là **dữ liệu giả định** để minh họa yêu cầu truy vết, không phải một ngoại lệ đã được tạo hoặc phê duyệt thực tế.

### 11.5. Suppression trực tiếp trong Java: phải kiểm tra khả năng hỗ trợ

`@SuppressWarnings` là cơ chế annotation Java có thể được compiler và **một số** công cụ hiểu, nhưng khóa, mức áp dụng và việc công cụ có tôn trọng nó hay không **khác nhau**.

Ví dụ minh họa về ý tưởng:

```java
@SuppressWarnings("example-rule-key")
static void legacyMethod() {
    // Chỉ ví dụ về vị trí annotation; rule key cần theo tool thực.
}
```

**Không sao chép** `"example-rule-key"` như khóa suppression thật. Khi chọn suppression thực tế, hãy dùng ID và cơ chế mà analyzer đang chạy hỗ trợ, ghi lý do trong review/ticket và đặt phạm vi hẹp nhất có thể. Một suppression ở cấp package cho toàn bộ cảnh báo bảo mật là quyết định có rủi ro lớn.

## 12. Thiết kế quality gate: vừa nghiêm vừa thực thi được

Một quality gate chỉ có ý nghĩa khi nói rõ **điều kiện và phạm vi**. Nó không phải phép chứng minh rằng hệ thống “không còn lỗi”.

### 12.1. New-code gate và legacy backlog

Trong codebase có nợ kỹ thuật lớn, một phương án thực tế:

1. **Snapshot baseline** cho những findings hiện có trên revision cố định.
2. **Chặn lỗi mới** thuộc nhóm rủi ro bắt buộc trên vùng mã được thay đổi và những đường liên quan.
3. **Giữ backlog lỗi cũ** riêng, phân loại rủi ro và lập kế hoạch giảm dần.
4. **Quét sâu định kỳ** trên toàn module để tìm ảnh hưởng liên phương thức mà diff-only scan có thể bỏ qua.
5. **Rà lại baseline** khi nâng analyzer/rule pack, đổi classpath hoặc thay policy.

Không nên coi mọi finding trong baseline là “accepted risk”; baseline chỉ là **mốc phân biệt trước/sau**. Lỗi cũ có tác động cao vẫn có thể phải chặn release theo chính sách.

### 12.2. Ví dụ điều kiện gate minh họa

```text
Gate PASS if:
  required scan tasks completed
  AND required application/generated paths are covered
  AND unresolved-class/timeout budget is within approved policy
  AND no new confirmed critical security issue exists
  AND every new high-impact uncertain issue has required review
  AND all active waivers are valid and in scope
```

Đây là **mô hình policy**, không phải file cấu hình của một CI product. Một số điều kiện cần dữ liệu từ issue tracker hoặc workflow review, không chỉ exit code của scanner.

### 12.3. Phân biệt trạng thái quét với trạng thái rủi ro

| Trạng thái | Ý nghĩa | Có được coi là “an toàn” không? |
| --- | --- | --- |
| Scan completed, `0 findings` | Không có finding theo rules và scope đã chạy | **Không**; các lỗi ngoài phạm vi vẫn có thể tồn tại |
| Scan completed, gate PASS | Đã thỏa điều kiện policy | **Không**; đây là phép chấp nhận theo quy trình |
| Scan partial, timeout | Một phần chưa phân tích | Không; cần báo partial/unknown |
| Rule suppressed | Một finding không được hiển thị/chặn theo cơ chế | Không chứng minh điều kiện lỗi bất khả thi |
| Finding confirmed FP | Có bằng chứng đường lỗi được báo không tồn tại theo mô hình | Kết luận **hẹp** cho finding đó |
| Finding waived | Rủi ro vẫn được chấp nhận tạm | Không; cần owner và thời hạn |

### 12.4. Cách kết hợp nhiều công cụ

Một dự án có thể dùng Checkstyle cho quy ước, PMD cho cấu trúc/rule code, SpotBugs cho bug patterns trên bytecode, SAST/taint engine cho đường dữ liệu bảo mật, và SCA cho dependency.

Tuy nhiên, **không nên khẳng định những sản phẩm này có cùng ngữ nghĩa severity, priority hoặc rank**. Gate tổng hợp phải lưu **mã rule, tool/version, profile, evidence** và ánh xạ chính sách minh bạch; không chặn theo một phép so số không có căn cứ giữa các công cụ.

## 13. Profile theo tầng vận hành: IDE, build, CI, quét chuyên sâu

| Nơi chạy | Mục tiêu | Gợi ý phân chia rule |
| --- | --- | --- |
| **IDE** | Phản hồi nhanh, dễ sửa ngay | Rule cục bộ/nhẹ, nullability, API misuse, style phù hợp |
| **Local build** | Kiểm tra nhất quán trước push | Correctness, resource, maintainability quan trọng với classpath đầy đủ |
| **Pull-request CI** | Không đưa lỗi nghiêm trọng mới vào nhánh chính | New-code security/correctness, triage findings mới, policy waivers |
| **Mainline/nightly** | Bao phủ sâu nhiều module và đường liên phương thức | Taint, path/context-sensitive analysis có ngân sách cao hơn |
| **Release audit** | Đối chiếu version, phạm vi và rủi ro trước phát hành | Full scan, dependency inventory, waiver review, evidence archive |

Đây là phân chia **theo mục tiêu phản hồi**, không nhất thiết phải tạo năm công cụ hay năm pipeline. Một analyzer có thể có nhiều profile; những analyzer khác chỉ cung cấp một số chế độ. Quyết định dựa trên khả năng thực tế và chi phí vận hành.

### 13.1. Không mất mô hình quan trọng chỉ vì muốn nhanh

Trong PR mode, có thể chỉ hiển thị finding mới trên application code, nhưng nếu một file được sửa gọi vào generated mapper hoặc library, **phân tích vẫn cần model của callee**. Cắt bỏ mọi dependency để chạy nhanh có thể khiến số findings giảm mà coverage kém hơn.

### 13.2. Lệnh build không tự bảo đảm scanner đã chạy

`mvn verify` và `gradlew check` chỉ chạy những plugin và task đã cấu hình. Khi thiết kế policy:

- Xác minh plugin/task thật sự chạy trong CI.
- Kiểm tra Java/JDK target, source sets, test/production classpaths và generated classes.
- Lưu logs khi resolution lỗi, scan bị skip hoặc timeout.
- So sánh thứ tự generation/compilation với thời điểm analyzer đọc source/bytecode.

**Build xanh không đồng nghĩa security audit đã hoàn tất.**

## 14. Policy-as-code: có thể tự động hóa điều gì?

Một biểu diễn chính sách nên lưu **mục tiêu, phạm vi, rule groups, mức thực thi và ngoại lệ**. Ví dụ YAML sau mang tính **minh họa thiết kế**, không phải cú pháp dành cho một công cụ cụ thể:

```yaml
policy:
  id: "java-service-quality"
  version: "1.0"
  goals:
    - "prevent injection at SQL syntax sinks"
    - "reduce actionable null dereference findings"
    - "protect resource lifecycle"
  profiles:
    production:
      targets: ["main application", "runtime-generated classes"]
      contexts: ["runtime dependencies", "library summaries"]
      enforcement:
        - group: "security-taint"
          mode: "block confirmed new critical, review uncertain"
        - group: "nullability"
          mode: "block definite, review possible"
        - group: "resource-protocol"
          mode: "review and fix leaks"
    tests:
      targets: ["test source/classes"]
      enforcement:
        - group: "test-quality"
          mode: "warning"
        - group: "secret-disclosure"
          mode: "review"
    generated:
      styleReporting: "excluded with rationale"
      dataflowContext: "required"
  exceptions:
    requireOwner: true
    requireJustification: true
    requireReviewDate: true
  requiredEvidence:
    - "tool and rule versions"
    - "scope, classpath, and skipped paths"
    - "rule findings with trace where available"
```

**Giới hạn của policy-as-code:** Máy có thể thi hành các điều kiện có dữ liệu rõ; máy **không tự chứng minh** một finding là FP chỉ vì người dùng nhập nhãn `false-positive`, và không thay vai trò người có thẩm quyền trong chấp nhận rủi ro. Các trường `mode` ở trên cần được chuyển thành cấu hình thật của từng analyzer và quy trình CI.

### 14.1. Versioning và review chính sách

Khi thay đổi profile:

1. Tạo thay đổi có kiểm soát và mô tả **lý do theo mục tiêu**.
2. Ghi rule ID/version, scope, threshold và mapping cũ–mới.
3. Chạy thử cùng application revision bằng cấu hình trước/sau.
4. So sánh findings **từng vị trí/trace**, không chỉ tổng số.
5. Kiểm tra false positives được loại và true positives vẫn phát hiện.
6. Review tác động với team bảo trì/security tùy loại rule.
7. Ghi lại ngày hiệu lực và cơ chế rollback khi model mới gây nhiễu lớn.

Đây là **quản trị thay đổi của phép kiểm tra**, không chỉ cập nhật một danh sách checkbox.

## 15. Đo chất lượng chính sách: số cảnh báo ít hơn có phải tốt hơn?

Một chính sách có thể trông đẹp vì ít finding nhưng bỏ sót nhiều loại lỗi. Cần đo ít nhất bốn nhóm:

### 15.1. Hiệu quả phát hiện

Nếu có tập lỗi được xác minh:

\[
\operatorname{Precision}=\frac{TP}{TP+FP},
\qquad
\operatorname{Recall}=\frac{TP}{TP+FN}.
\]

`TP` là cảnh báo đúng, `FP` là cảnh báo dư, `FN` là lỗi thật không được báo. **Không thể tính recall chỉ từ danh sách findings**, vì cần biết những lỗi bị bỏ sót trong tập đánh giá. Precision từ một mẫu chọn không đại diện cũng không được suy rộng vô điều kiện cho toàn dự án.

### 15.2. Khả năng hành động

- Bao nhiêu finding có owner rõ?
- Bao nhiêu finding được xác minh trong thời gian policy cho phép?
- Bao nhiêu findings được sửa tận gốc so với chỉ suppress?
- Bao nhiêu ngoại lệ quá hạn hoặc thiếu justification?
- Những nhóm rule nào tạo nhiều cảnh báo lặp lại nhưng ít giá trị?

Một rule có nhiều FP nhưng phát hiện được rủi ro rất nghiêm trọng vẫn có thể đáng giữ ở chế độ **review required**, thay vì tắt.

### 15.3. Chi phí và trải nghiệm developer

Đo thời gian scan ở PR/mainline, RAM đỉnh, cache hit, số method được phân tích, solver timeout, số lần scan lỗi, và thời gian reviewer cần để xác minh cảnh báo.

Nếu một rule path-sensitive làm CI quá chậm, có thể:

- Chuyển quét sâu sang nightly/release.
- Dùng demand-driven analysis hoặc selective refinement.
- Tăng độ chính xác của model để loại đích gọi/đường giả.
- Chỉ chạy trên module liên quan tới threat model.

**Giảm độ sâu phân tích có thể tăng false negatives** nếu cơ chế fallback không bảo thủ hoặc phạm vi bị bỏ. Phải ghi rõ đánh đổi.

### 15.4. Coverage và tính tái hiện

| Chỉ số | Điều cần quan sát |
| --- | --- |
| Targets | Đúng source sets/modules/classes được yêu cầu chưa? |
| Dependencies | JARs và library summaries có khớp runtime version? |
| Exceptions | Có xét đường ngoại lệ và cleanup cần thiết? |
| Dynamic dispatch | Có khả năng bỏ implementation qua framework/proxy? |
| Timeouts | Bao nhiêu phần/đường chưa được kết luận? |
| Suppressions | Bao nhiêu ngoại lệ có owner, lý do và ngày review? |
| Tool version | Có thể chạy lại với cùng JDK, analyzer và profile không? |

Một lần scan báo `0 critical findings` nhưng bỏ qua module thanh toán do classpath sai **không đạt** mục tiêu về độ bao phủ của dịch vụ thanh toán.

## 16. Ba tình huống quyết định chính sách thường gặp

### 16.1. Dự án mới, codebase nhỏ

**Bối cảnh:** API Java mới, dữ liệu cá nhân, nhóm có thể sửa code nhanh.

**Hướng chính sách:** Thiết lập security/correctness rules trọng yếu và gate lỗi mới ngay từ đầu; yêu cầu bằng chứng khi suppress; test các đường null, SQL và resource. Có thể bật style/maintainability với mức phù hợp vì nợ kỹ thuật chưa nhiều.

**Sai lầm cần tránh:** Coi `0 alerts` là bảo đảm phân quyền, secret handling hoặc cấu hình runtime đều đúng.

### 16.2. Dự án legacy có nhiều cảnh báo tồn đọng

**Bối cảnh:** 2.000 findings sau lần bật analyzer đầu; CI không thể chặn mọi commit.

**Hướng chính sách:** Phân loại các finding cũ có impact cao; tạo baseline có phiên bản cho những nhóm còn lại; áp gate lỗi mới; chọn vài rule có tỉ lệ true positive tốt để rollout trước; xử lý nợ theo owner/mốc thời gian.

**Sai lầm cần tránh:** “Accept all” toàn bộ 2.000 findings mà không rà các rủi ro nghiêm trọng; hoặc tắt rule để biểu đồ trở về 0.

### 16.3. Hệ thống nhiều generated code và thư viện

**Bối cảnh:** Client Java sinh từ OpenAPI, mapping do annotation processor tạo, nhiều dependency runtime.

**Hướng chính sách:** Phân biệt **reporting target** với **analysis context**; có thể giảm style noise trên generated source, nhưng cần model đúng các đường truyền null/taint qua generated implementation và thư viện. Quản trị dependency bằng SCA bổ trợ.

**Sai lầm cần tránh:** Exclude toàn bộ generated/runtime library behavior khỏi phân tích để tăng tốc, rồi dùng kết quả xanh để chứng minh an toàn.

## 17. Quy trình vận hành chính sách và ngoại lệ

```mermaid
flowchart TD
    A["Mục tiêu chất lượng + threat model"] --> B["Chọn luật, scope, profile và rule versions"]
    B --> C["Pilot trên tập code có lỗi đúng/sai đã biết"]
    C --> D{"Bằng chứng đủ và nhiễu chấp nhận được?"}
    D -->|"Không"| E["Tinh chỉnh model, phạm vi, mức thực thi"]
    E --> C
    D -->|"Có"| F["Chạy IDE / Build / CI theo policy"]
    F --> G{"Finding / unknown / scan incomplete?"}
    G -->|"Không"| H["Ghi kết quả theo phạm vi đã quét"]
    G -->|"Có"| I["Triage: impact + evidence + reachability"]
    I --> J{"Kết luận?"}
    J -->|"Lỗi thật"| K["Fix + regression test"]
    J -->|"FP được chứng minh"| L["Sửa rule/model hoặc suppress hẹp"]
    J -->|"Rủi ro chấp nhận tạm"| M["Waiver có owner + expiry + approval"]
    J -->|"Chưa biết"| N["Điều tra / bổ sung mô hình / scan lại"]
    K --> O["Rà số liệu, baseline và policy"]
    L --> O
    M --> O
    N --> O
    H --> O
    O --> B
```

### 17.1. Ai chịu trách nhiệm?

| Vai trò | Trách nhiệm gợi ý |
| --- | --- |
| **Development team** | Sửa code, viết regression test, xác minh đường lỗi, duy trì owner |
| **Tech lead/maintainer** | Chọn rule profile áp dụng, review FP và kiến trúc module |
| **Security reviewer** | Đánh giá threat model, finding bảo mật, biện pháp bù, waiver quan trọng |
| **Build/CI owner** | Bảo đảm scanner chạy đủ phạm vi, version và dữ liệu báo cáo |
| **Risk owner** | Phê duyệt rủi ro tạm nếu policy cho phép; xem lại trước khi hết hạn |

Một tổ chức nhỏ có thể một người giữ nhiều vai trò, nhưng với waiver nhạy cảm nên tránh để người tạo rủi ro tự phê duyệt vô hạn nếu chính sách yêu cầu kiểm soát độc lập.

## 18. Bài tập tình huống và lời giải

### Bài 1. Chọn rule từ mục tiêu

Một dịch vụ Java public cho phép người dùng gửi truy vấn tìm sản phẩm, có database, file export và logging.

**Câu hỏi:** Chọn ba nhóm kiểm tra ưu tiên và giải thích bằng đường dữ liệu.

**Đáp án:** Ưu tiên (1) source → SQL sink/SQL injection và dùng bind parameter; (2) nguồn input → file path/export/resource handling, gồm validation, traversal và close; (3) secret/PII → log và response. Nullability và I/O cleanup cũng quan trọng. Cần xác định cụ thể API, threat model và scope; không suy rằng ba nhóm này đã bao phủ mọi rủi ro.

### Bài 2. SQL injection và authorization

Một repository đã chuyển từ `Statement` ghép chuỗi sang `PreparedStatement` với placeholder, nhưng chỉ truy vấn `WHERE id = ?` cho dữ liệu nhiều tenant.

**Câu hỏi:** Rule SQL injection pass đã đủ để tuyên bố API an toàn chưa?

**Đáp án:** Chưa. Bind giá trị tách dữ liệu khỏi SQL syntax, nhưng không bảo đảm chỉ người có quyền đọc đúng tenant. Cần review/test authorization và nguồn danh tính đáng tin. Phân quyền là mục tiêu khác với SQL injection.

### Bài 3. Chọn luật trên mã test

Test `assertThrows` cố ý gọi parser với `"-1"` để chứng minh input bị từ chối. Một rule báo “không bao giờ truyền số âm”.

**Câu hỏi:** Có nên tắt mọi rule trên `src/test/java` không?

**Đáp án:** Không. Chỉ rule/policy không phù hợp với kiểm thử đầu vào xấu mới cần profile hay suppression hợp lý; test vẫn có thể chứa resource leak, secret leak hoặc NPE thật. Nên xác định test-specific rule profile và giữ đúng mục tiêu.

### Bài 4. Một false positive do mất tương quan

```java
static int length(boolean ok) {
    String value = null;
    if (ok) value = "x";
    if (ok) return value.length();
    return 0;
}
```

**Câu hỏi:** NPE warning ở `value.length()` có phải bằng chứng chắc chắn có lỗi không? Nên xử lý thế nào?

**Đáp án:** Không. Khi tới `length()` thì `ok == true`, nhánh trước đã gán chuỗi khác null; cảnh báo có thể là FP do mất tương quan. Xác minh đường đi, cập nhật analyzer/model hoặc suppress **đúng finding** với chứng cứ; không tắt tất cả nullability rules.

### Bài 5. Rủi ro thật nhưng chưa sửa được

Một đường xử lý lỗi gửi PII vào log trong production. Việc sửa sẽ thay thư viện logging và cần thử nghiệm. Nhóm muốn cho release qua trong một tuần.

**Câu hỏi:** Đây là false positive hay waiver? Cần gì?

**Đáp án:** Đây là **rủi ro thật**, không phải FP. Nếu tổ chức cho phép chấp nhận tạm, cần waiver có owner, người phê duyệt thích hợp, hạn xử lý/review, tác động, biện pháp giảm thiểu như giảm quyền truy cập log và theo dõi ticket. Không gắn nhãn FP chỉ để quality gate xanh.

### Bài 6. Baseline của 1.500 findings

Một codebase cũ bật bộ luật mới và có 1.500 findings. Lập trình viên đề nghị tắt toàn bộ scanner để PR không bị chặn.

**Câu hỏi:** Phương án rollout tốt hơn là gì?

**Đáp án:** Tạo baseline có phiên bản, triage lỗi cũ có impact cao, áp gate cho lỗi mới và các lỗi trọng yếu, theo dõi backlog theo owner, chọn rule đáng tin để rollout. Không tự biến baseline thành accepted risk và không lấy số findings bằng 0 làm mục tiêu thay cho giảm rủi ro.

### Bài 7. Generated mapper

Generated mapper copy một field nullable từ request DTO sang domain object. Scanner exclude tất cả generated classes và báo không có taint.

**Câu hỏi:** Chính sách nào cần sửa?

**Đáp án:** Phải phân biệt **không báo style warning trong generated code** với **giữ implementation/summary generated làm dataflow context**. Cần bảo đảm luồng qua mapper vẫn được mô hình hóa; nếu không có thể có FN ở code production.

### Bài 8. Priority và severity

Finding A: một lỗi dead store trong test, tool đánh mức cao theo profile. Finding B: đường NPE có input tái hiện và đang ảnh hưởng checkout, tool đánh mức trung bình.

**Câu hỏi:** Có cần xử lý A trước chỉ vì severity cao hơn?

**Đáp án:** Không. Team priority xét tác động thực, reachability, bằng chứng và vận hành. Có thể sửa B trước; cần lưu severity nguồn riêng với priority ticket, không tự sửa metadata gốc của tool để phản ánh quyết định này.

### Bài 9. Quét thiếu classpath

CI chạy xong và báo `0 security findings`, nhưng log ghi có nhiều external calls unresolved và một module payment bị skip.

**Câu hỏi:** Có thể cho release qua nếu policy yêu cầu quét đầy đủ module payment không?

**Đáp án:** Không theo policy đó. Scanner không đạt điều kiện coverage/độ hoàn tất, dù số issue bằng 0. Cần khôi phục classpath/module, chạy lại hoặc ghi trạng thái incomplete và xử lý theo cơ chế phê duyệt chính thức.

### Bài 10. Ngoại lệ quá rộng

Một developer thêm suppression ở cấp package để ẩn một cảnh báo nullability được xác nhận FP trong đúng một phương thức.

**Câu hỏi:** Vì sao cách này nguy hiểm?

**Đáp án:** Nó có thể ẩn nhiều finding NPE thật trong package sau này. Nên suppress hẹp theo rule/finding/method với lý do, owner và ngày review; tốt nhất sửa model/thuật toán khi có thể.

### Bài 11. Đánh giá rule bằng số liệu

Một nhóm xác minh 50 findings của một rule: 35 đúng, 15 sai. Không có tập lỗi bị bỏ sót.

**Câu hỏi:** Tính precision trên mẫu và cho biết còn thiếu gì.

**Đáp án:** Precision trên 50 findings là `35/(35+15)=70%`. Chưa tính recall vì không biết `FN`; nếu mẫu không đại diện thì cũng chưa suy rộng cho toàn dự án. Còn cần coverage, runtime, mức impact và chi phí triage.

### Bài 12. Rule nặng làm CI chậm

Path-sensitive taint analysis mất nhiều thời gian hơn ngân sách pull request nhưng phát hiện được một số đường lỗi bảo mật quan trọng.

**Câu hỏi:** Chỉ có hai lựa chọn “tắt hẳn” hoặc “chặn PR rất lâu” không?

**Đáp án:** Không. Có thể chạy rule nhẹ trên PR, quét sâu theo nhu cầu ở module nguy cơ cao, trên mainline/nightly hoặc trước release; dùng summary/cache/refinement nếu analyzer hỗ trợ; vẫn phải ghi rõ giới hạn và có cơ chế xử lý rủi ro trước phát hành.

### Bài 13. Quality gate xanh nhưng có waiver

Gate PASS vì một lỗi bảo mật đã được waiver, còn 20 ngày trước hạn review.

**Câu hỏi:** Có thể ghi “ứng dụng không còn lỗ hổng” không?

**Đáp án:** Không. Gate PASS nghĩa là policy đã cho phép release **với waiver hợp lệ** trong phạm vi xác định. Rủi ro vẫn tồn tại, cần được theo dõi, có owner, biện pháp bù và xem lại đúng hạn.

### Bài 14. Rule quá chung

Một công cụ báo SQL injection cho mọi lời gọi `PreparedStatement.setString` nhận input từ request, kể cả khi SQL cố định chứa placeholder.

**Câu hỏi:** Nên tắt toàn bộ luật SQL injection hay sửa mô hình?

**Đáp án:** Điều tra sink/model trước. Với giá trị được bind đúng, lời tuyên bố “input được chèn vào SQL text” thiếu bằng chứng. Nên sửa rule/model hoặc giới hạn suppression cho FP được chứng minh, đồng thời giữ khả năng phát hiện trường hợp nối chuỗi SQL thật.

### Bài 15. Quyết định bật rule mới

Một rule phát hiện race condition tiềm năng nhưng dự án chủ yếu là thư viện xử lý dữ liệu bất biến, không có mutable shared state trong các đường đã biết.

**Câu hỏi:** Có cần áp blocker cho mọi finding ngay không?

**Đáp án:** Chưa đủ cơ sở. Xác minh architecture, nơi có mutable shared state, mô hình concurrency của rule và kết quả pilot. Có thể bật ở chế độ quan sát hoặc áp scope vào module có concurrency, giữ những kiểm tra concurrency thiết yếu khi phù hợp, thay vì áp blocker không phân biệt.

## 19. Checklist xây chính sách có thể kiểm toán

1. **Goals:** Mục tiêu chất lượng/bảo mật nào được bảo vệ, tác động nào cần tránh?
2. **Threat model:** Những nguồn input, tài sản, trust boundaries, entry points và sinks nào quan trọng?
3. **Rule mapping:** Rule nào thực sự kiểm tra thuộc tính nào? Có khoảng trống không có rule không?
4. **Applicability:** Luật áp trên phiên bản Java, framework, module và loại mã nào?
5. **Model quality:** Có classpath, summaries, heap/alias, call graph và đường ngoại lệ đủ không?
6. **Profile:** Production, test, generated và dependency có được xử lý đúng vai trò không?
7. **Severity/confidence:** Có phân biệt mức tác động và bằng chứng, thay vì chỉ nhìn màu?
8. **Policy action:** Blocker, review, warning, observation hay disabled có lý do?
9. **Baseline:** Lỗi cũ được quản lý thế nào, có owner và kế hoạch giảm rủi ro không?
10. **Exceptions:** Waiver/suppression có phạm vi hẹp, bằng chứng, approver, hạn review không?
11. **CI completion:** Task scanner thật sự chạy và hoàn tất? Có timeout, skips, unresolved classes?
12. **Metrics:** Precision được đo trên mẫu nào? Coverage, chi phí scan và triage ra sao?
13. **Versioning:** Tool, rule pack, JDK, dependency và profile có được khóa/ghi rõ?
14. **Review:** Khi đổi code/model/rule version, các ngoại lệ và mapping có được rà lại không?
15. **Assurance:** Báo cáo có nói rõ giới hạn, tránh biến `PASS` thành lời hứa an toàn tuyệt đối không?

## 20. Tổng kết

1. Chọn luật phải bắt đầu từ **mục tiêu chất lượng và ngữ cảnh dự án**, không từ số lượng rule có sẵn trong tool.
2. Cần truy vết **goal → property → rule → evidence → decision**; không có rule nào tự thay thế đặc tả nghiệp vụ hoặc threat model.
3. Đặc điểm **nghiệp vụ, dữ liệu, kiến trúc Java, concurrency, generated code, dependencies và ngân sách CI** quyết định profile phù hợp.
4. Những nhóm **security, correctness, resource, maintainability và style** có mục đích và mức thực thi khác nhau; không nên gộp mọi warning thành một loại rủi ro.
5. Một rule có giá trị nhưng nhiều FP có thể cần **tinh chỉnh model hoặc chế độ review**, không nhất thiết bị tắt; giảm noise bằng cách bỏ coverage có thể tạo FN.
6. **Baseline** giúp triển khai chính sách trong codebase cũ nhưng **không tự chấp nhận mọi lỗi cũ**.
7. **Suppression cho FP**, **waiver cho rủi ro thật**, **exclusion vì không áp dụng** và **unknown khi chưa đủ bằng chứng** là những trạng thái khác nhau.
8. Ngoại lệ có trách nhiệm phải **hẹp, có bằng chứng, owner, người phê duyệt và thời hạn**; thay đổi code/model có thể làm ngoại lệ cũ mất hiệu lực.
9. Quality gate cần xét **kết quả, độ hoàn tất scan và phạm vi**. `PASS` chỉ có nghĩa chính sách đã được thỏa trong điều kiện được ghi.
10. Tích hợp IDE/build/CI hiệu quả thường dùng **phân tầng phân tích nhanh và sâu**, quản trị profile như code có version, kiểm thử cả TP/FP và đo chi phí vận hành.

**Kết luận:** Chính sách phân tích tĩnh Java đáng tin không cố gắng bật nhiều luật nhất hay đạt màn hình “không cảnh báo” bằng mọi giá. Nó chọn đúng **luật cho mục tiêu**, áp dụng đúng **phạm vi và ngữ cảnh**, diễn giải đúng **bằng chứng và giới hạn**, rồi quản lý **ngoại lệ có trách nhiệm**. Làm như vậy giúp nhóm giảm lỗi thực, không đánh đổi false negative để lấy vẻ ngoài sạch sẽ, và duy trì được chất lượng kiểm tra trong IDE, build và CI.
