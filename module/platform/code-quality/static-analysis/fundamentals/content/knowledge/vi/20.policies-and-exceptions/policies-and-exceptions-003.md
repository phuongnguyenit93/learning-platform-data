# Điều chỉnh property, ngưỡng và mức cảnh báo

## Mục tiêu học tập

Khi đưa phân tích tĩnh Java vào IDE, build và CI, nhóm thường phải chọn **rule nào được bật**, **tham số nào được dùng**, **ngưỡng nào tạo cảnh báo** và **mức cảnh báo nào khiến pull request bị chặn**. Nếu cấu hình quá nghiêm ngặt, nhóm có thể bị ngập trong cảnh báo ít giá trị; nếu nới lỏng thiếu căn cứ, công cụ có thể âm thầm bỏ sót lỗi nghiêm trọng. Còn một ngoại lệ được thêm để “cho CI xanh” có thể tồn tại nhiều năm mà không ai nhớ lý do ban đầu.

Bài thuộc chương **Chính sách và ngoại lệ** trong học phần **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mục tiêu là hiểu cách thiết kế và điều chỉnh chính sách phân tích tĩnh từ mã nguồn và bytecode, bao gồm các cảnh báo liên quan CFG, luồng dữ liệu, nullness, tài nguyên, bảo mật và quy tắc chất lượng. Các ví dụ sử dụng Java, Maven và một số mẫu cấu hình, đồng thời chỉ rõ khi nào cú pháp chỉ mang tính minh họa.

Sau bài học, bạn có thể:

- Phân biệt **property của rule**, **ngưỡng phát hiện**, **mức độ nghiêm trọng (severity)**, **chính sách chặn build (quality gate)** và **ngoại lệ (exception/suppression)**.
- Giải thích thay đổi nào có thể **giảm khả năng phát hiện lỗi**, thay đổi nào chỉ đổi cách **hiển thị/phân loại**.
- Chọn ngưỡng dựa trên đặc tả, dữ liệu phân tích và chi phí review thay vì sửa để hết cảnh báo.
- Thiết kế chính sách cho **mã mới**, **nợ kỹ thuật cũ**, **lỗi bảo mật nghiêm trọng** và **kết quả phân tích chưa hoàn tất**.
- Ghi nhận ngoại lệ có chủ sở hữu, lý do, phạm vi, bằng chứng và điều kiện hết hiệu lực.
- Kiểm tra cấu hình thực tế trong IDE, Maven/Gradle và CI để tránh tình trạng “công cụ đã cài nhưng rule không chạy”.
- Phân loại false positive, accepted risk, fixed và inconclusive một cách chính xác.

## 1. Năm nút điều chỉnh khác nhau, không nên trộn lẫn

Hãy hình dung một bộ phân tích phát hiện method Java quá phức tạp, có thể dereference `null` hoặc dùng dữ liệu không tin cậy để tạo SQL. Người quản trị có ít nhất năm loại quyết định:

| Loại điều chỉnh | Câu hỏi | Ví dụ | Rủi ro nếu dùng sai |
| --- | --- | --- | --- |
| **Bật/tắt rule** | Có kiểm tra loại vấn đề này không? | Bật kiểm tra null dereference | Tắt rule làm mất hoàn toàn khả năng phát hiện loại lỗi trong phạm vi đó |
| **Property của rule** | Rule phân tích hoặc nhận diện thế nào? | Giới hạn độ dài dòng, danh sách source/sink, độ sâu phân tích | Property sai có thể làm phát hiện lệch hoặc bỏ sót |
| **Ngưỡng phát hiện** | Giá trị nào bắt đầu bị coi là vi phạm? | Complexity lớn hơn ngưỡng cho phép | Ngưỡng quá cao làm lọt các trường hợp cần review |
| **Severity của finding** | Vấn đề được gắn mức ưu tiên nào? | Info, warning, error hoặc high/medium/low | Severity bị hiểu nhầm thành bằng chứng lỗi có thật |
| **Quality gate và ngoại lệ** | Khi nào chặn merge và khi nào được phép bỏ qua có kiểm soát? | Không cho thêm lỗi security mức cao mới | Chính sách mơ hồ dễ che lỗi thật hoặc làm CI xanh giả |

**Điểm quan trọng:** thay `severity` của một finding từ `error` xuống `warning` **không nhất thiết làm rule ngừng phát hiện**. Nhưng tăng ngưỡng của rule hoặc tắt source/sink model có thể **thay đổi tập finding được sinh ra**. Còn đổi quality gate có thể cho phép merge dù report giữ nguyên.

### 1.1. Luồng từ mã tới quyết định

```mermaid
flowchart TD
    S["Mã Java + dependency + config"] --> A["Analyzer + rule được bật"]
    A --> P["Rule properties + mô hình dữ liệu"]
    P --> R["Tập finding và trạng thái phân tích"]
    R --> V["Severity, confidence, phân loại"]
    V --> G{"Quality gate / chính sách CI"}
    G -->|"Đạt"| OK["Cho phép tiếp tục"]
    G -->|"Không đạt"| NO["Chặn hoặc yêu cầu phê duyệt"]
    R --> E["Triage + exception có chứng cứ"]
    E --> G
```

Sơ đồ thể hiện các lớp chính sách, không có nghĩa mọi công cụ thực hiện đúng cùng thứ tự nội bộ. Có công cụ lọc finding trước khi xuất báo cáo; có công cụ để quality gate ở hệ thống CI bên ngoài. Khi đổi cấu hình, cần biết **lớp nào đang bị thay đổi**.

### 1.2. Rule và property là hai khái niệm khác nhau

- **Rule**: điều kiện hoặc chiến lược phát hiện, ví dụ “possible null dereference”, “method quá dài”, “unchecked cast”.
- **Property**: tham số của rule hoặc analyzer, ví dụ số ký tự tối đa, các package cần quét, mức effort, danh sách API được coi là source hoặc sanitizer.

Từ `property` còn có thể chỉ **thuộc tính chương trình cần chứng minh** (*program property*), chẳng hạn “không có dereference null”. Cần nhìn ngữ cảnh để tránh nhầm: **program property** là điều đúng/sai về chương trình; **configuration property** là giá trị điều khiển cách công cụ hoạt động.

## 2. Thay đổi cấu hình có thể tác động ở ba tầng

Một thay đổi cần được phân loại trước khi review:

### Tầng A — Thay đổi phép phát hiện

Ví dụ:

- Bỏ rule phát hiện SQL injection.
- Không coi `request.getParameter` là taint source.
- Giảm độ sâu call graph.
- Tăng ngưỡng complexity từ 10 lên 20.
- Bỏ qua một package hoặc generated source.

Các thay đổi này có thể làm **tập lỗi được phát hiện thay đổi**, không chỉ khiến báo cáo trông sạch hơn.

### Tầng B — Thay đổi cách thể hiện hoặc mức ưu tiên

Ví dụ:

- Gắn rule code style là `info` thay vì `warning`.
- Gộp các finding trùng đường đi trong dashboard.
- Chỉ hiển thị “new issues” mặc định nhưng giữ báo cáo raw.
- Thêm nhãn “needs review” cho finding thiếu bằng chứng.

Tầng này chủ yếu điều khiển cách người dùng tiếp nhận kết quả, **nếu và chỉ nếu** analyzer vẫn chạy với cùng luật/mô hình và không lọc bỏ finding ngay từ đầu.

### Tầng C — Thay đổi chính sách thực thi

Ví dụ:

- Chặn merge khi có finding security mới ở mức ưu tiên cao.
- Cho cảnh báo style ở mức `warning` nhưng không làm build fail.
- Yêu cầu phê duyệt có thời hạn cho accepted risk.
- Cho chạy ở chế độ quan sát trước khi kích hoạt quality gate.

Tầng này quyết định **khi nào pipeline thành công hoặc bị chặn**, khác với việc thuộc tính đã được chứng minh hay chưa.

### 2.1. Ví dụ so sánh kết quả cùng một lần quét

Giả sử analyzer tìm thấy:

```text
F-101  Possible null dereference    [HIGH]
F-102  Long method                  [MEDIUM]
F-103  Line length                  [LOW]
```

Nếu chuyển F-103 từ `warning` sang `info` thì có thể **cả ba finding vẫn tồn tại**. Nếu gate chỉ chặn `error`, hành vi merge có thể đổi dù không sửa Java.

Nếu đổi rule F-102 để chỉ báo method dài gấp đôi, F-102 **có thể biến mất ngay ở bước phân tích**. Vì vậy, so sánh “tổng finding giảm từ 3 xuống 2” mà không kèm config diff **không chứng minh chất lượng mã được cải thiện**.

## 3. Chọn rule theo thuộc tính cần bảo vệ

Không phải mọi rule nên được đối xử như nhau. Một checklist style, một rule phát hiện lỗi tài nguyên và một rule taint bảo mật kiểm tra những điều khác nhau.

| Nhóm | Ví dụ | Điều muốn ngăn | Hình thức ưu tiên phù hợp |
| --- | --- | --- | --- |
| **Correctness** | NPE, chia cho 0, equals/hashCode sai | Sai hành vi khi chạy | Ưu tiên bằng khả năng xảy ra và tác động |
| **Security** | SQL injection, path traversal, SSRF | Dữ liệu/đặc quyền bị sử dụng sai | Đánh giá source/sink, khả thi, quyền và tác động |
| **Resource** | Stream/connection không được đóng | Rò rỉ và cạn tài nguyên | Tính đến đường ngoại lệ, ownership, môi trường |
| **Maintainability** | Complexity, method length, duplication | Khó review, sửa và kiểm thử | Chọn ngưỡng thực dụng, theo dõi xu hướng |
| **Style/consistency** | Import, đặt tên, chiều dài dòng | Tính nhất quán và khả năng đọc | Tự động sửa nếu khả thi, tránh gây nhiễu quá nhiều |
| **Performance heuristic** | Cấu trúc vòng lặp/chuỗi nối tốn chi phí | Độ trễ, tài nguyên | Cần số đo thực tế và ngữ cảnh workload |

Một rule style không nên tự động được gắn ưu tiên tương đương một đường SQL injection đã xác nhận. Ngược lại, một rule style có thể được yêu cầu nghiêm ngặt khi dự án cần chuẩn định dạng tự động để giảm xung đột review.

### 3.1. Tên rule không phải là đặc tả nghiệp vụ

Rule “complexity cao” thường đánh giá một **chỉ số về cấu trúc mã**, không chứng minh phương thức sai. Rule “possible null dereference” nói một **trạng thái nguy hiểm có thể đạt tới theo mô hình**, không tự khẳng định người dùng chắc chắn thấy NPE.

Với mỗi nhóm, hãy viết:

```text
Rule/Property:
  Kiểm tra điều gì?

Scope:
  Những module, method, entrypoint nào?

False-positive causes:
  Những giới hạn mô hình nào thường gặp?

Decision:
  Khi nào cảnh báo phải sửa, khi nào chỉ cần review?

Evidence:
  Kết luận cần dựa trên gì?
```

Nếu nhóm không trả lời được những câu hỏi này, việc thay severity có nguy cơ thành quyết định cảm tính.

## 4. Ngưỡng phát hiện: không phải mọi con số đều giống nhau

Một **ngưỡng** là ranh giới mà tại đó rule hoặc gate đổi hành vi. Cần tách hai loại:

1. **Ngưỡng phát hiện (*detection threshold*):** quyết định rule có sinh finding không.
2. **Ngưỡng chặn (*gate threshold*):** quyết định cần bao nhiêu finding hoặc điểm đo để làm pipeline không đạt.

Ví dụ:

```text
Detection:
  Method complexity > 12  => tạo finding

Gate:
  Có bất kỳ finding mới severity HIGH nào => chặn merge
```

Ngưỡng 12 ở đây là **giá trị minh họa**. Công cụ khác nhau có cách tính complexity, vị trí so sánh `>` hay `>=` và lựa chọn loại metric khác nhau. Phải đọc định nghĩa rule và cấu hình thực tế trước khi đối chiếu.

### 4.1. Cẩn thận với dấu lớn hơn và lớn hơn hoặc bằng

```text
Rule A: metric > 12  => 12 đạt, 13 vi phạm
Rule B: metric >= 12 => 12 vi phạm
```

Chỉ lệch một dấu có thể khiến kết quả biên khác nhau. Test cấu hình nên có **một trường hợp dưới ngưỡng, đúng ngưỡng và trên ngưỡng** nếu tool/rule cho phép tạo fixture ổn định.

### 4.2. Chọn ngưỡng complexity theo dữ liệu

Nếu nhóm muốn giới hạn độ phức tạp của method Java, có thể:

- Xác định metric cụ thể: cyclomatic hay cognitive complexity, phiên bản rule và cách đếm.
- Lấy phân bố metric của **code hiện tại** như dữ liệu ban đầu, không coi đó là ngưỡng đúng.
- Chọn một ranh giới phù hợp mức độ review và khả năng test.
- Dùng các method quan trọng làm ca đối chiếu: method điều phối nhiều nhánh nhưng rõ ràng, method logic phức tạp dù ngắn.
- Quan sát mức nhiễu và thời gian xử lý trong một giai đoạn thử nghiệm.
- Đánh giá lại khi thay đổi rule version hoặc kiến trúc dự án.

**Không nên nâng ngưỡng chỉ vì một phương thức gây cảnh báo**, nếu chưa xem phương thức đó có đáng tách nhỏ hoặc tăng kiểm thử không.

### 4.3. Ngưỡng số lượng finding không phải ngưỡng rủi ro

```text
"Cho phép tối đa 5 cảnh báo"
```

Một chính sách như vậy quá thô: 5 cảnh báo style và 1 cảnh báo injection không tương đương. Nếu dùng **warning budget**, nên chia theo nhóm, mức ưu tiên, mã mới và trạng thái triage, đồng thời giữ quy tắc nghiêm ngặt hơn cho rủi ro cao.

## 5. Severity: mức ưu tiên không phải mức chắc chắn

Các hệ thống dùng những thang khác nhau:

- `error / warning / info`: thường mô tả mức hiển thị hoặc mức độ chẩn đoán.
- `critical / high / medium / low`: thường mô tả mức độ ưu tiên hoặc tác động.
- `confidence`: độ tin rằng finding là đúng, nếu công cụ cung cấp.
- `priority`: thứ tự xử lý theo chính sách tổ chức.

Không có ánh xạ phổ quát từ `warning` của công cụ A sang `high` của công cụ B. Cần lập **bảng mapping nội bộ có phiên bản**, ghi cơ sở và giới hạn.

### 5.1. Tránh ba phép đồng nhất sai

- **Severity cao ≠ chắc chắn có lỗi.** Một phân tích bảo thủ có thể báo possible SQL injection trên đường không khả thi.
- **Severity thấp ≠ không ảnh hưởng.** Một cảnh báo cấu hình tưởng nhỏ có thể gây tác động khi kết hợp với đường dữ liệu khác.
- **Không chặn merge ≠ đã chấp nhận rủi ro.** Chính sách gate và quyết định của owner là hai việc khác nhau.

### 5.2. Đánh giá mức độ dựa trên ngữ cảnh

| Tiêu chí | Câu hỏi |
| --- | --- |
| Thuộc tính | Lỗi correctness, security, availability hay style? |
| Khả thi | Đường trong CFG/call graph có thực sự chạy được? |
| Đầu vào | Người dùng/attacker kiểm soát dữ liệu đến mức nào? |
| Tác động | Mất dữ liệu, lộ thông tin, downtime hay khó bảo trì? |
| Phạm vi | Endpoint public, nội bộ, batch, test hoặc dead code? |
| Kiểm soát bù đắp | Authorization, network egress, quyền DB, retry, rate limit? |
| Độ tin | Đã tái hiện, chỉ có trace trừu tượng, hay phân tích incomplete? |

Nếu một finding có tác động có thể cao nhưng đường chạy chưa được xác nhận, có thể gắn **ưu tiên điều tra cao** mà vẫn giữ trạng thái **POTENTIAL** thay vì khẳng định **CONFIRMED**.

## 6. Một rule có thể có nhiều property

Một số property chỉ đổi **định dạng**; một số đổi **thuộc tính được kiểm tra**; một số đổi **độ chính xác hoặc độ bao phủ**.

| Loại property | Ví dụ khái niệm | Rủi ro khi thay |
| --- | --- | --- |
| Ngưỡng style | Độ dài dòng tối đa | Có thể tăng/giảm finding code style |
| Ngưỡng metric | Độ phức tạp method cho phép | Có thể bỏ qua method khó duy trì |
| Tập API source/sink | API nào là đầu vào tainted/sink SQL | Thiếu source/sink có thể gây false negative bảo mật |
| Sanitizer model | Hàm nào loại taint cho ngữ cảnh nào | Gán nhầm sanitizer có thể che lỗ hổng |
| Call depth, time budget | Độ sâu phân tích liên hàm, timeout | Giảm độ bao phủ, tạo kết quả incomplete |
| Nullness defaults | Package/method mặc định nullable hay non-null | Thay đổi giả định hợp đồng, có thể gây false positive/negative |
| Exclusions | Module hoặc path bị bỏ qua | Các vấn đề trong phạm vi loại trừ không được báo |
| Severity | Nhãn error/warning/info | Có thể đổi quyết định gate, dù finding giữ nguyên |
| Output/fingerprint | Cách xuất SARIF, đối chiếu issue | Có thể làm số finding mới/cũ biến động |

### 6.1. Lưu ý đặc biệt về sanitizer

Giả sử Java có helper:

```java
static String normalize(String input) {
    return input == null ? "" : input.trim();
}
```

`trim()` loại một số khoảng trắng đầu/cuối; **không phải sanitizer SQL**. Nếu ai đó cấu hình analyzer xem `normalize` là “SQL-safe sanitizer” để giảm cảnh báo, đường taint có thể bị cắt sai, tạo false negative.

Bảo vệ SQL đúng thường là **tách dữ liệu và cấu trúc truy vấn** bằng `PreparedStatement` với placeholder; các identifier động phải dùng allowlist phù hợp. Property về sanitizer phải được review như một phần **mô hình bảo mật**, không phải cách giảm noise.

### 6.2. Giảm giới hạn phân tích phải hiện rõ là giới hạn

Nếu giảm độ sâu symbolic execution hoặc call graph để CI chạy nhanh, báo cáo phải nêu:

```text
Coverage changed:
  Call-depth bound: old -> new
  Loop-unroll bound: old -> new
  Time/resource budget: old -> new

Effect:
  Những đường dài hơn giới hạn mới chưa được bảo đảm phân tích.

Result policy:
  INCOMPLETE/BOUND-LIMITED không được gộp vào PROVED SAFE.
```

Các tên property trong mẫu là **khái niệm**, không phải tên khóa cấu hình chung cho mọi analyzer. Cần dùng đúng tài liệu phiên bản công cụ khi triển khai.

## 7. Ví dụ cấu hình có thật: property và severity trong Checkstyle

Checkstyle là công cụ phân tích **quy tắc mã nguồn Java**, thường dùng để kiểm tra quy ước code style và một số cấu trúc mã. Nó không phải một bộ chứng minh tổng quát về NPE, SQL injection hay mọi đường thực thi.

Ví dụ đoạn cấu hình Checkstyle XML:

```xml
<?xml version="1.0"?>
<!DOCTYPE module PUBLIC
    "-//Checkstyle//DTD Checkstyle Configuration 1.3//EN"
    "https://checkstyle.org/dtds/configuration_1_3.dtd">
<module name="Checker">
    <module name="LineLength">
        <property name="max" value="120"/>
        <property name="severity" value="warning"/>
    </module>
</module>
```

Trong ví dụ:

- `LineLength` là rule kiểm tra độ dài dòng.
- `max = 120` là property ngưỡng phát hiện cho rule này.
- `severity = warning` là mức chẩn đoán của vi phạm được báo theo Checkstyle.
- Nó không phải một rule phát hiện SQL injection hay null dereference.

Đây là **ví dụ cấu hình của Checkstyle**, không tự bật rule trong Maven hoặc CI. Dự án còn cần cài plugin/task, khai báo file cấu hình, chọn phiên bản tool và bảo đảm mục tiêu phân tích được chạy.

### 7.1. Hai kiểu chỉnh dẫn tới kết quả khác nhau

| Thao tác | Hiệu ứng dự kiến | Điều cần kiểm tra |
| --- | --- | --- |
| Tăng `max` từ 120 lên 140 | Những dòng dài 121–140 có thể không còn vi phạm rule này | Quy ước code style đã thay đổi có chủ ý? |
| Giữ `max = 120`, đổi `severity` | Vi phạm độ dài vẫn có thể được báo ở mức mới | Plugin CI có chặn theo severity mới không? |
| Bỏ hẳn `LineLength` | Không còn quét độ dài dòng bằng rule đó | Có rule/formatter khác thay thế không? |
| Loại trừ một path | Không quét rule trong path bị loại theo cơ chế tool | Path có phải generated code hay sản phẩm cần kiểm soát? |

**Không nên mặc định `warning` sẽ khiến Maven build pass.** Hành vi fail build còn phụ thuộc phiên bản và cấu hình plugin/quality gate, không chỉ mức severity trong file Checkstyle.

### 7.2. Cách thử thay đổi property

Với một fixture mã nguồn, tạo ba dòng có độ dài sát ngưỡng, chạy **đúng version/tool config** và lưu:

```text
Tool version: <version observed>
Rule: LineLength
Property: max = 120
Severity: warning
Fixture cases: length 119, 120, 121
Expected detection boundary: confirm against actual rule behavior
Actual output: <paste observed diagnostics>
```

Đừng tự ghi `PASS` nếu chưa chạy thử. Các property phụ khác (chẳng hạn trường hợp được bỏ qua) và cách tính độ dài có thể ảnh hưởng số liệu. Fixture giúp kiểm chứng cấu hình thực tế thay vì suy từ tên property.

## 8. Compiler warning và lỗi build: ví dụ khác về chính sách

Java compiler hỗ trợ các tùy chọn cảnh báo như `-Xlint` và tùy chọn `-Werror` để coi các cảnh báo compiler được phát ra là lỗi biên dịch.

```bash
javac -Xlint:unchecked -Werror Example.java
```

Đây là ví dụ cho **compiler warning policy**, không phải lệnh bật toàn bộ static analyzer của hệ sinh thái Java. Tùy mã, JDK và những cảnh báo thực sự được sinh ra, lệnh có thể thành công hoặc thất bại.

```java
import java.util.ArrayList;
import java.util.List;

final class Example {
    static List<String> strings() {
        List raw = new ArrayList();
        raw.add("hello");
        return raw; // Chuyển raw List thành List<String> có thể cảnh báo unchecked.
    }
}
```

Với `-Xlint:unchecked`, compiler có thể hiển thị cảnh báo về thao tác unchecked, và `-Werror` khiến biên dịch thất bại nếu có warning được phát ra. Để kiểm chứng, xem **kết quả của chính JDK đang dùng**, không tự suy lệnh đã chạy trong pipeline.

### 8.1. Sửa nguyên nhân thay vì suppress rộng

Có thể viết kiểu an toàn hơn:

```java
static List<String> strings() {
    List<String> values = new ArrayList<>();
    values.add("hello");
    return values;
}
```

`@SuppressWarnings("unchecked")` chỉ suppress loại cảnh báo compiler được nhận diện ở phạm vi liên quan. Nó **không chứng minh** mọi phép cast đều an toàn và không phải chìa khóa chung để suppress SpotBugs, PMD hoặc SonarJava.

## 9. Ngưỡng đối với mã mới và nợ kỹ thuật cũ

Một ứng dụng lâu năm có thể có nhiều finding lịch sử. Nếu CI chặn ngay toàn bộ, nhóm khó cải tiến mà vẫn phát triển tính năng; nếu bỏ qua tất cả, nợ kỹ thuật tiếp tục tăng.

Một chiến lược thường hữu ích là:

- **Bảo vệ mã mới:** không cho phép thêm vấn đề thuộc nhóm/độ nghiêm trọng đã cam kết.
- **Giữ baseline nợ cũ:** lưu danh sách finding đã biết để không nhầm với finding mới.
- **Có kế hoạch xử lý dần:** owner, mục tiêu, ưu tiên và mốc review.
- **Vẫn xử lý ngay lỗi nghiêm trọng có rủi ro thực:** không coi “lỗi cũ” là lý do đủ để trì hoãn vô thời hạn.

### 9.1. Baseline là mốc so sánh, không phải chứng nhận an toàn

```text
Baseline snapshot:
  Revision: <commit SHA>
  Analyzer: <tool/version>
  Rule profile: <identifier/version>
  Existing findings: <artifact or fingerprint set>
  Approved by: <owner/reviewer>
```

Một finding nằm trong baseline nghĩa là **nó đã biết ở mốc đó**. Điều này không chứng minh nó là false positive, đã được chấp nhận về rủi ro hoặc không còn tác động.

### 9.2. Ví dụ báo cáo theo nguồn gốc

| Finding | Phân loại thời gian | Rủi ro | Cách xử lý |
| --- | --- | --- | --- |
| NPE mới tại API public | New | Có thể cao | Chặn/ưu tiên sửa theo policy |
| Long method đã tồn tại | Existing | Maintainability | Theo dõi và cải tiến dần |
| SQL injection cũ đã xác nhận | Existing | Rất cao tùy ngữ cảnh | Escalate, không chỉ giữ nguyên baseline |
| Cảnh báo giả đã có bằng chứng | Reviewed false positive | Không có lỗi theo scope | Suppress hẹp, theo dõi khi code đổi |
| Scanner timeout ở module mới | Incomplete | Không xác định | Báo lỗi pipeline hoặc yêu cầu chạy lại |

### 9.3. So sánh finding trước/sau không đơn giản là đếm dòng

Một rule bị đổi ngưỡng, đổi version, đổi path hoặc đổi fingerprint có thể làm finding biến mất rồi xuất hiện lại. Khi báo số **new** và **resolved**, cần kiểm tra:

- Cùng analyzer/version và rule profile không?
- Cùng module và exclusions không?
- Có đổi cách tính fingerprint không?
- Refactor đổi symbol/line nhưng lỗi vẫn tồn tại không?
- Finding biến mất do sửa code hay do scanner không còn chạy?

Không được quy mọi thay đổi số lượng finding thành thay đổi chất lượng mã.

## 10. Thiết kế quality gate nhiều chiều

Quality gate là **chính sách ra quyết định**, có thể áp dụng lên kết quả từ một hoặc nhiều công cụ. Một gate hợp lý thường phân biệt mức nghiêm trọng, nguồn gốc finding, trạng thái phân tích và ngoại lệ đã phê duyệt.

Ví dụ **giả cấu hình chính sách** dưới đây **không phải cú pháp hợp lệ của Maven, Gradle, SonarQube hay một analyzer cụ thể**:

```yaml
policy_example_only:
  analyzed_scope:
    - src/main/java
  new_code:
    block_on:
      - confirmed_security_issue
      - unreviewed_high_priority_finding
    maximum_new_medium_findings: 2
  existing_code:
    require_baseline_reference: true
    require_remediation_owner_for_confirmed_high_risk: true
  analysis_run:
    on_timeout: fail_or_explicitly_inconclusive
    on_missing_required_module: fail
  exception:
    require_owner: true
    require_evidence: true
    require_expiry_or_review_date: true
```

Đây là **mô hình chính sách để thảo luận**, phải được dịch sang cơ chế của tool, script kiểm tra và quy trình review thực tế. Một số điều kiện như “confirmed issue” cần kết quả triage của con người, không thể suy trực tiếp từ mỗi dòng SARIF.

### 10.1. Một gate chỉ tốt khi dữ liệu đầu vào đáng tin

Nếu bộ phân tích chỉ quét `src/test` nhưng gate báo “0 critical issues”, ta chưa biết `src/main` có vấn đề hay không. Do đó, trước khi áp dụng ngưỡng cần xác minh:

- Analyzer thực sự chạy và hoàn tất.
- Rule/profile cần thiết đã bật.
- Module/source set cần bảo vệ không bị exclude.
- Dependency/classpath và source generated được mô hình đủ.
- Không bị baseline/suppression che mất issue mới.
- Timeout và lỗi công cụ không bị gộp thành `PASS`.

### 10.2. Gate nên tách ba kết quả

```text
ANALYSIS_STATUS:
  COMPLETE / INCOMPLETE / ERROR

FINDING_STATUS:
  NEW / EXISTING / TRIAGED_FALSE_POSITIVE /
  CONFIRMED / ACCEPTED_RISK / FIXED_VERIFIED

GATE_DECISION:
  PASS / FAIL / NEEDS_APPROVAL
```

Một job **COMPLETE** vẫn có thể **FAIL** vì finding mới. Một job **INCOMPLETE** không được coi là **PASS với 0 finding** chỉ vì scanner không xuất kết quả. Một issue `ACCEPTED_RISK` có thể được cho phép theo quy trình, nhưng không trở thành `FIXED`.

## 11. Khi nào được phép ngoại lệ?

**Ngoại lệ chính sách** là quyết định có kiểm soát cho phép một finding hoặc một quy tắc không áp dụng bình thường trong một phạm vi cụ thể. Nó khác với việc:

- **Sửa lỗi:** loại nguyên nhân.
- **False positive:** chứng minh cảnh báo không phản ánh vi phạm trong scope.
- **Accepted risk:** xác nhận rủi ro còn tồn tại, nhưng người có thẩm quyền tạm chấp nhận.
- **Rule disable:** ngừng chạy rule cho một phạm vi, có thể ảnh hưởng nhiều finding không liên quan.

Một ngoại lệ phải có **lý do cụ thể**; nếu không, nó chỉ là cách giảm noise mà không biết hậu quả.

### 11.1. Các trường nên có

```text
EXCEPTION_ID:
RULE_ID_AND_VERSION:
FINDING_OR_SCOPE:
CLASSIFICATION:
JUSTIFICATION:
EVIDENCE_LINK:
OWNER:
REVIEWER_OR_APPROVER:
CREATED_AT:
EXPIRES_OR_REVIEW_AT:
REOPEN_TRIGGER:
REMEDIATION_OR_COMPENSATING_CONTROL:
```

Không phải mọi trường đều cần xuất hiện ngay trong code comment; có thể lưu ở ticket hoặc hệ thống quản trị ngoại lệ. Nhưng phải **truy xuất** được lý do và người chịu trách nhiệm.

### 11.2. Một ví dụ ngoại lệ có phạm vi

```text
ID: STATIC-EXC-014                       [minh họa]
Rule: <actual analyzer/rule/version>
Finding: <fingerprint at specific method>
Scope: LegacyReportParser.parseHeader
Classification: FALSE_POSITIVE
Reason:
  Tại vị trí đọc, input đã được kiểm tra trong cùng method;
  mọi đường tới sink đều thỏa length >= 4.
Evidence:
  <commit, path, test or path-condition proof>
Owner: Team A
Reviewer: Reviewer B
Recheck:
  Khi đổi parser/validator hoặc sau ngày review đã ghi.
```

Một mô tả kiểu “legacy code, không muốn sửa” **không phải chứng cứ false positive**. Nó có thể là lý do khởi đầu cho **accepted risk**, nhưng vẫn cần đánh giá tác động và quyết định theo thẩm quyền.

## 12. Phạm vi ngoại lệ: càng hẹp càng tốt

Ngoại lệ có thể được áp dụng ở những mức khác nhau:

| Phạm vi | Ví dụ | Rủi ro |
| --- | --- | --- |
| Một dòng/biểu thức | Suppress một unchecked cast được review | Rủi ro tương đối dễ khoanh vùng |
| Một method | Bỏ qua rule tại một helper | Có thể che finding mới khi thân method đổi |
| Một class | Bỏ qua rule trong class được sinh | Mã tự viết sau này có thể bị che |
| Một package | Bỏ qua tất cả class trong package | Vùng không được kiểm tra ngày càng rộng |
| Một module | Tắt rule ở module legacy | Dễ làm mất phát hiện lỗi mới |
| Toàn bộ repo | Tắt rule hoặc hạ mức gate toàn cục | Có thể vô hiệu hóa chính sách cho nhiều nhóm |

**Nguyên tắc:** chọn phạm vi nhỏ nhất mà công cụ hỗ trợ và có thể kiểm tra lại. Nếu phải loại trừ toàn bộ generated code, hãy xác nhận **nguồn sinh, nơi sinh, loại code nào bị loại và ranh giới với source tự viết**.

### 12.1. Suppression trực tiếp trong Java

```java
@SuppressWarnings("unchecked")
static <T> T castUnchecked(Object value) {
    return (T) value;
}
```

Đây là ví dụ về compiler warning. Không nên suy rằng `@SuppressWarnings` có thể suppress mọi rule của mọi công cụ; một số analyzer có annotation hoặc filter riêng. Việc suppress chỉ làm thay đổi **chẩn đoán**, không làm cast an toàn. Cũng cần lưu ý type erasure: lỗi `ClassCastException` có thể xuất hiện ở điểm sử dụng giá trị sau đó, tùy ngữ cảnh biên dịch.

### 12.2. Loại trừ file không phải luôn là ngoại lệ hợp lý

Một file tạo bằng code generator có thể được loại khỏi style checks nếu generator là nguồn duy nhất. Nhưng nếu code generated có thể mang SQL injection hoặc lỗi bảo mật được chèn từ template, “generated” không tự là lý do loại khỏi mọi phân tích an toàn.

Phải tách **rule style áp dụng cho source do người viết** và **rule bảo mật áp dụng cho runtime artifact**. Quyết định exclusion nên theo thuộc tính cần kiểm tra, không chỉ theo tên thư mục.

## 13. Tình huống 1: hạ mức cảnh báo NPE có thể tạo an toàn giả

Mã Java:

```java
final class UserProfile {
    static int nameLength(String name) {
        return name.length();
    }
}
```

Nếu `name` có thể `null` theo hợp đồng caller, tồn tại đường gây `NullPointerException`. Một analyzer nullness có thể báo `possible null dereference`.

### 13.1. Hạ severity không sửa lỗi

Giả sử người phát triển chuyển rule từ `error` thành `info` để CI không chặn merge. Mã vẫn có cùng hành vi. Đúng ra cần làm rõ hợp đồng:

**Nếu cho phép null:**

```java
static int nameLength(String name) {
    if (name == null) {
        return 0;
    }
    return name.length();
}
```

**Nếu không cho phép null:**

```java
static int nameLength(String name) {
    Objects.requireNonNull(name, "name");
    return name.length();
}
```

Hai lựa chọn có semantics khác nhau: trả giá trị mặc định hoặc ném lỗi có chủ đích. Chọn theo yêu cầu nghiệp vụ, không chỉ theo cách làm cảnh báo biến mất.

### 13.2. Khi nào cảnh báo có thể là false positive?

Nếu mọi caller được phân tích thực sự bảo đảm `name != null` và điều kiện đó có bằng chứng, cảnh báo có thể do tool thiếu context sensitivity. Hồ sơ nên ghi:

- Các caller trong phạm vi xét.
- Guard hoặc precondition cụ thể.
- Không có đường vào khác có thể truyền null.
- Tool/rule/version, path model và bằng chứng review.
- Điều kiện cần kiểm tra lại khi thêm caller mới.

Không nên suppress toàn bộ nullness checks của module chỉ vì một call site được chứng minh an toàn.

## 14. Tình huống 2: tăng ngưỡng complexity có thể che khoản nợ mới

Xét ví dụ rút gọn:

```java
static int shippingFee(Order order) {
    int fee = 0;
    if (order.isExpress()) {
        fee += 20;
    }
    if (order.isInternational()) {
        fee += 50;
    }
    if (order.isFragile()) {
        fee += 10;
    }
    if (order.hasCoupon()) {
        fee -= 5;
    }
    return Math.max(0, fee);
}
```

Phương thức có nhiều nhánh nhưng vẫn dễ đọc. Một rule complexity có thể báo tùy metric và ngưỡng. Không thể kết luận **độ phức tạp thực là số N** nếu chưa biết công thức đếm của rule.

### 14.1. Trước khi điều chỉnh ngưỡng, hãy hỏi

- Code có nhiều trường hợp nghiệp vụ khiến test khó bao phủ không?
- Các nhánh có kết hợp để tạo tổ hợp điều kiện phức tạp không?
- Phương thức có thực sự cần tách thành các chính sách nhỏ không?
- Ngưỡng hiện tại có được áp dụng nhất quán trong team không?
- Các ví dụ tương tự có tạo nhiều false positive không?
- Tăng ngưỡng có làm bỏ qua những method rất khó đọc khác không?

Có thể quyết định giữ nguyên code và ghi ngoại lệ có lý do nếu complexity cao nhưng thiết kế rõ. Nếu muốn điều chỉnh ngưỡng toàn dự án, phải có **dữ liệu và chính sách nhất quán**, không chỉ một method.

### 14.2. Tính hợp lệ của ngưỡng là quyết định quản trị

Không có một ngưỡng complexity duy nhất luôn đúng cho mọi Java project. Method làm giao thức, parser, thuật toán hoặc điều phối nghiệp vụ có cấu trúc khác nhau. Một rule maintainability giúp **ưu tiên review**, không tự xác định cách thiết kế duy nhất.

## 15. Tình huống 3: không “tune away” cảnh báo bảo mật

Ví dụ:

```java
static List<String> findUsers(Connection connection, String username)
        throws SQLException {
    String sql = "SELECT name FROM users WHERE username='" + username + "'";
    try (Statement statement = connection.createStatement();
         ResultSet rows = statement.executeQuery(sql)) {
        List<String> result = new ArrayList<>();
        while (rows.next()) {
            result.add(rows.getString(1));
        }
        return result;
    }
}
```

Nếu `username` đến từ nguồn không tin cậy, việc ghép vào cấu trúc SQL là đường đáng ngờ. Một quyết định như “cấu hình username là trusted” chỉ để hết cảnh báo có thể tạo false negative.

### 15.1. Sửa ranh giới dữ liệu và cú pháp

```java
static List<String> findUsers(Connection connection, String username)
        throws SQLException {
    String sql = "SELECT name FROM users WHERE username = ?";

    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, username);

        try (ResultSet rows = statement.executeQuery()) {
            List<String> result = new ArrayList<>();
            while (rows.next()) {
                result.add(rows.getString(1));
            }
            return result;
        }
    }
}
```

Đây là thay đổi **logic bảo vệ thực tế**. Property hay severity của analyzer không làm chuỗi SQL tự trở nên an toàn. Nếu dùng bảng/cột được chọn động, cần allowlist cho những thành phần cú pháp đó; bind parameter dành cho **giá trị** chứ không tự thay thế identifier.

### 15.2. Khi nào giảm severity security là có căn cứ?

Một finding có thể giảm mức ưu tiên xử lý khi có bằng chứng về **đường không khả thi**, **defense đúng ngữ cảnh**, **quyền giới hạn** hoặc **tác động nhỏ hơn giả định mặc định**. Nhưng phải phân biệt:

- **False positive:** không có vi phạm theo phạm vi đã chứng minh.
- **Risk reduced:** vi phạm có thể tồn tại nhưng có kiểm soát bù đắp.
- **Accepted risk:** người có thẩm quyền chấp nhận rủi ro còn lại.
- **Fixed:** mã đã thay đổi và có bằng chứng sau sửa.

Không dùng nhãn “false positive” để che một lỗ hổng thật chỉ vì hệ thống có firewall hoặc nội bộ.

## 16. Chính sách dành cho kết quả chưa hoàn tất

Một analyzer có thể không chạy đủ vì timeout, giới hạn bộ nhớ, thiếu classpath, lỗi phân tích bytecode, không phân giải được lời gọi động hoặc mất truy cập dependency.

### 16.1. Tình trạng incomplete không phải zero findings

```text
Scanner output:
  Analyzed modules: 3 of 5
  Warnings found: 0
  Scan status: INCOMPLETE
```

Không thể kết luận “0 warnings trong 5 module”; hai module chưa được quét. Nếu báo cáo hiển thị 0, phải đi kèm phạm vi và trạng thái hoàn tất.

### 16.2. Fail-open hay fail-closed?

Hai chính sách phổ biến:

- **Fail-closed cho kiểm tra bắt buộc:** nếu analyzer bảo mật quan trọng không hoàn tất, pipeline không tự PASS.
- **Fail-open có kiểm soát cho kiểm tra phụ trợ:** có thể cho tiếp tục sau khi báo gián đoạn, nhưng phải có owner, ticket và cơ chế theo dõi.

Không phải mọi tool outage đều phải chặn mọi dự án. Quyết định phụ thuộc mức độ rủi ro, khả năng vận hành và chính sách tổ chức. Điều không được làm là **im lặng gộp incomplete vào “đã kiểm tra sạch lỗi”**.

### 16.3. Bản ghi incident của analyzer

```text
Analysis run:
  Tool: <name/version>
  Commit: <revision>
  Required scope: <modules>
  Completed scope: <modules>
  Error: timeout while analyzing <symbol>
  Status: INCOMPLETE

Gate decision:
  NEEDS_APPROVAL or FAIL according to policy

Recovery:
  Rerun with correct classpath/budget
  Confirm all required modules analyzed
  Link follow-up CI job
```

Như vậy, người review biết vấn đề nằm ở **mã ứng dụng** hay ở **quá trình phân tích**.

## 17. Quy trình điều chỉnh chính sách có thể audit

Trước khi thay property, ngưỡng, severity hoặc exclusion:

1. **Viết yêu cầu thay đổi:** hiện tại gây vấn đề gì, nhóm muốn giải quyết điều gì?
2. **Xác định loại thay đổi:** ảnh hưởng phát hiện, hiển thị hay gate?
3. **Lấy baseline:** lưu phiên bản tool, rule set, scope, số finding và trạng thái hoàn tất.
4. **Phân tích mẫu finding:** chọn ca lỗi thật, false positive, ca biên và một ca vi phạm chắc chắn.
5. **Đề xuất giá trị mới:** nêu lý do, tác động mong đợi và rủi ro.
6. **Chạy A/B trên cùng revision:** cùng môi trường/source, chỉ thay cấu hình cần xem.
7. **Xem cả finding mất và finding mới:** không chỉ nhìn tổng số.
8. **Đánh giá ảnh hưởng gate:** issue nào sẽ không còn chặn PR?
9. **Review độc lập:** người quản trị rule và người hiểu domain/bảo mật cùng xem nếu cần.
10. **Lưu quyết định:** commit thay cấu hình, ticket, người phê duyệt, ngày review.
11. **Theo dõi sau rollout:** xác nhận rule thực sự chạy và tỷ lệ noise không tăng bất thường.
12. **Có phương án rollback:** biết cách khôi phục ngưỡng/mô hình khi phát hiện bỏ sót.

### 17.1. Ma trận kiểm tra trước–sau

| Trường | Trước | Sau | Điều cần chứng minh |
| --- | --- | --- | --- |
| Revision Java | Cùng commit | Cùng commit | Chỉ config thay đổi |
| Tool/JDK | Cố định | Cố định | Tránh biến động do version |
| Rule property | Giá trị A | Giá trị B | Khác biệt có chủ ý |
| Finding confirmed | Danh sách X | Danh sách Y | Không làm mất case lỗi thật cần bắt |
| False positives | Mẫu đã review | Mẫu đã review | Noise giảm bao nhiêu |
| Coverage | Complete | Complete | Không đánh đổi bằng scan incomplete |
| Gate outcome | PASS/FAIL | PASS/FAIL | Quyết định mới có đúng policy |
| Review | Owner A | Owner A/B | Có lý do và phê duyệt |

### 17.2. “Noise giảm” phải có mẫu được kiểm chứng

Nếu tổng finding giảm 80% sau khi đổi config, có ít nhất ba cách giải thích:

- Rule ít báo false positive hơn nhờ mô hình chính xác hơn.
- Rule bị tắt/lọc rộng, bỏ luôn lỗi thật.
- Scanner quét ít module hoặc không hoàn tất.

Không có thông tin về **finding nào mất** và **vì sao**, tỷ lệ giảm không tự là thành công.

## 18. Theo dõi hiệu quả chính sách bằng số đo phù hợp

Những chỉ số hữu ích có thể gồm:

| Chỉ số | Ý nghĩa | Điều cần lưu ý |
| --- | --- | --- |
| Finding mới theo loại/mức | Tín hiệu về nợ mới và rủi ro | Phụ thuộc scope, rule/version |
| Tỷ lệ finding được triage | Mức độ hoàn tất review | Không nói trực tiếp số lỗi thật |
| Tỷ lệ false positive trong mẫu đã review | Độ chính xác quan sát được trên mẫu | Không thay cho tỷ lệ thật nếu chọn mẫu thiên lệch |
| Thời gian triage | Chi phí xử lý cảnh báo | Có thể giảm do bỏ qua issue, không chỉ do tool tốt |
| Thời gian sửa lỗi đã xác nhận | Khả năng khắc phục | Cần phân biệt severity và owner |
| Finding có ngoại lệ quá hạn | Nợ quản trị và rủi ro bị quên | Cần quản lý ngày review/expiry |
| Coverage của scanner | Module/source set được kiểm tra | Phải theo dõi trước khi tin finding count |
| Scan incomplete/error | Chất lượng vận hành công cụ | Không được trộn với zero findings |

### 18.1. Định nghĩa tỷ lệ false positive đúng mẫu

Nếu review 100 finding và 30 được xác nhận là false positive, có thể nói:

```text
False-positive share among reviewed findings = 30 / 100 = 30%
```

Không thể tự suy tỷ lệ 30% cho **tất cả finding chưa review** nếu cách chọn mẫu thiên lệch (chẳng hạn chỉ review những finding bị nghi là sai). Ghi rõ mẫu, rule, khoảng thời gian và tiêu chí chọn.

### 18.2. Đừng tối ưu bằng một chỉ số duy nhất

Một team có thể làm số finding mới về 0 bằng cách tắt rule. Một team khác có thể tăng số finding vì vừa bật thêm kiểm tra bảo mật quan trọng. Vì vậy, theo dõi đồng thời:

- Cấu hình và phạm vi quét.
- Độ tin của các mẫu đã xác nhận.
- Nợ cũ và mức độ giải quyết.
- Tác động tới workflow CI.
- Thời gian xử lý và sự cải thiện của code.

Chỉ số nên giúp **ra quyết định tốt hơn**, không thưởng cho việc làm dashboard sạch bằng mọi giá.

## 19. Áp dụng trong IDE, Maven/Gradle và CI

### 19.1. IDE: nhanh, nhưng cần đồng bộ với policy

IDE thường hiển thị inspection theo profile của người dùng hoặc dự án. Nếu máy A bật một rule còn CI không bật, hai nơi có thể cho kết quả khác nhau.

Thực hành nên có:

- Profile được chia sẻ hoặc ghi lại cấu hình analyzer.
- Quy tắc severity/inspection thống nhất theo mục đích.
- Thử một ca vi phạm chắc chắn để xác nhận warning xuất hiện.
- Không đánh dấu false positive chỉ vì IDE không hiển thị sau khi thay profile.
- Ưu tiên sửa mã đúng hơn là đổi mức cảnh báo cục bộ để dễ nhìn.

### 19.2. Maven: cần phân biệt lifecycle và plugin

```bash
mvn -B clean verify
```

Lệnh này chạy các mục tiêu đã được ràng buộc trong Maven lifecycle và cấu hình project; nó **không tự bật tất cả công cụ phân tích tĩnh**.

Để báo “build kiểm tra policy”, cần biết:

- Plugin analyzer nào đã cấu hình trong `pom.xml`.
- Phiên bản plugin và phiên bản lõi tool/ruleset.
- Goal được ràng buộc vào phase nào hoặc được gọi riêng.
- Quy tắc fail build theo mức nào.
- Source/bytecode có sẵn đúng giai đoạn phân tích không.
- Những property/exclusion/baseline nào được áp dụng.

Đối với Gradle cũng tương tự: khai báo plugin nhưng không gọi đúng task thì không có bằng chứng rule đã chạy trong job đó.

### 19.3. Một quyết định gate cần ít nhất hai kiểm tra

```text
1. Did the required analysis actually complete?
2. Did the completed analysis satisfy the configured policy?
```

Nếu (1) không đạt, không nên tự trả lời (2) là “Có”. Nếu (1) đạt và có finding mới vượt ngưỡng, gate có thể FAIL. Cả hai cần log hoặc artifact kiểm chứng.

### 19.4. Chú ý drift giữa local và CI

Khác nhau về JDK, dependency, rule version, generated code, exclusion, branch baseline hoặc plugin profile có thể gây khác biệt. Khi người dùng nói “máy tôi không báo”, cần đối chiếu **cùng revision, cùng cấu hình, cùng scope**, không chỉ chụp màn hình.

## 20. Cách ghi một quyết định điều chỉnh property có bằng chứng

Một mẫu cô đọng:

```text
POLICY_CHANGE_ID:
PROPERTY_OR_RULE:
OLD_VALUE:
NEW_VALUE:
CHANGE_TYPE: DETECTION / SEVERITY / GATE / EXCLUSION

RATIONALE:
  Vấn đề thực tế cần xử lý.

SCOPE:
  Repo/module/source set và các rule liên quan.

EVIDENCE:
  Analyzer + version:
  Revision used for comparison:
  Baseline artifact:
  Confirmed findings retained:
  False positives affected:
  New or missing findings:
  Tests / reproducible probes:

RISK_ASSESSMENT:
  Khả năng bỏ sót lỗi mới:
  Tác động lên security/correctness:
  Các module chưa được phân tích:

APPROVAL:
  Owner:
  Reviewer:
  Approved at:
  Revisit date:
  Rollback condition:
```

Nếu không có kết quả A/B hoặc không kiểm tra finding bị mất, có thể ghi **chưa đủ dữ liệu** và chưa áp dụng thay đổi với phạm vi rộng.

## 21. Bài tập thực hành

### Bài 1 — Phân loại thay đổi

Nhóm có ba đề xuất:

A. Tăng độ dài dòng tối đa từ 100 lên 120.

B. Giữ rule nullness nhưng giảm severity từ error xuống warning.

C. Không chạy analyzer trên module `payment-service`.

**Yêu cầu:** phân loại thay đổi và rủi ro.

**Gợi ý đáp án:** A thay detection threshold của style rule; B thay phân loại/gate tùy cấu hình, không nhất thiết thay phát hiện; C thay scope/coverage và có thể bỏ sót nhiều rule. C cần review ảnh hưởng nghiêm túc, đặc biệt nếu module xử lý dữ liệu nhạy cảm.

### Bài 2 — Ngưỡng ở biên

Rule minh họa báo khi `complexity > 12`. Method có complexity đúng 12.

**Yêu cầu:** có finding không? Nếu đổi điều kiện thành `>= 12` thì sao?

**Gợi ý đáp án:** với `> 12` thì không; với `>= 12` thì có. Đó là logic của ngưỡng minh họa, chưa khẳng định cách tính complexity của bất kỳ tool cụ thể nào.

### Bài 3 — Severity và tính đúng

Analyzer tìm được đường NPE có thể tái hiện. Nhóm chuyển rule từ high thành info.

**Yêu cầu:** lỗi đã được sửa chưa?

**Gợi ý đáp án:** chưa. Severity có thể đổi cách ưu tiên/chặn build, nhưng code và đường thực thi vẫn giữ nguyên. Cần sửa guard/hợp đồng và bổ sung test hoặc ghi nhận accepted risk nếu có căn cứ và thẩm quyền.

### Bài 4 — Tạo sanitizer sai

Một helper chỉ gọi `trim()` được khai báo là sanitizer SQL để giảm taint findings.

**Yêu cầu:** rủi ro gì và nên xử lý thế nào?

**Gợi ý đáp án:** cấu hình tạo false negative vì `trim` không tách dữ liệu khỏi cú pháp SQL. Bỏ khai báo sanitizer sai, dùng `PreparedStatement` với parameter cho SQL value, rà soát các finding đã bị che và bổ sung test/source-sink model.

### Bài 5 — Baseline không phải ngoại lệ vĩnh viễn

Có một SQL injection đã được xác nhận từ 2 năm trước, nằm trong baseline. Policy chỉ chặn issue mới.

**Yêu cầu:** có thể coi nó đã an toàn không?

**Gợi ý đáp án:** không. Baseline chỉ phân biệt finding có trước. Rủi ro đã xác nhận cần được owner đánh giá, ưu tiên và có kế hoạch khắc phục hoặc chấp nhận rủi ro theo thẩm quyền; không tự hạ xuống false positive.

### Bài 6 — Tình trạng incomplete

Scanner quét được 4/6 module, báo không có warning.

**Yêu cầu:** quality gate có nên báo “0 lỗi trong 6 module” không?

**Gợi ý đáp án:** không. Phải ghi phạm vi quét hoàn tất là 4/6, trạng thái INCOMPLETE và áp dụng chính sách fail/approval phù hợp; không gộp module chưa quét thành sạch lỗi.

### Bài 7 — Chọn phạm vi suppression

Một method xử lý dữ liệu bên ngoài có cảnh báo false positive về NPE đã chứng minh do guard mà tool không hiểu.

**Yêu cầu:** nên suppress một dòng/method hay tắt toàn bộ nullness rule?

**Gợi ý đáp án:** ưu tiên suppression hẹp nhất được công cụ hỗ trợ, ghi bằng chứng guard, rule ID, owner và điều kiện review lại. Không tắt nullness cho module hoặc toàn repo vì một false positive.

### Bài 8 — Chọn chỉ số đánh giá

Nhóm giảm tổng finding từ 1.000 xuống 100 bằng cách tắt 3 rule và exclude 20% code.

**Yêu cầu:** có thể kết luận chất lượng tăng 90% không?

**Gợi ý đáp án:** không. Detection và coverage đã đổi, nên số đếm không còn so sánh trực tiếp. Cần A/B cùng scope, xem những finding bị mất, giữ confirmed issue và đo tỷ lệ false positive trên mẫu có căn cứ.

### Bài 9 — Mapping severity

Công cụ A có `error/warning/info`; công cụ B có `critical/high/medium/low`.

**Yêu cầu:** có thể tự đổi `warning` thành `medium` cho mọi rule không?

**Gợi ý đáp án:** không có ánh xạ phổ quát. Cần xem semantics từng công cụ/rule, thuộc tính, impact, khả thi, confidence và lập bảng mapping có version. Severity là chính sách ưu tiên, không phải phép chứng minh.

### Bài 10 — Thay đổi rule version

Sau khi nâng cấp analyzer, 30 finding “đã sửa” biến mất mà source code không đổi.

**Yêu cầu:** phân loại như thế nào?

**Gợi ý đáp án:** chưa thể nói FIXED. Kiểm tra thay đổi rule/heuristic, cấu hình, scope, fingerprint và trạng thái scanner. Nếu code không đổi, sự biến mất có thể do công cụ hoặc cách báo; ghi nguyên nhân đúng.

### Bài 11 — Kiểm tra property trên fixture

Nhóm tăng ngưỡng `LineLength` từ 120 lên 140 nhưng chưa biết pipeline có đọc file cấu hình mới hay không.

**Yêu cầu:** bằng chứng tối thiểu nào giúp xác nhận?

**Gợi ý đáp án:** dùng fixture có các dòng quanh cả hai ngưỡng, chạy chính phiên bản Checkstyle qua job thật, xem diagnostics/rule ID và log config đã tải, bảo đảm same revision và rule scope. Chỉ chỉnh XML mà không chạy task không phải bằng chứng.

### Bài 12 — Accepted risk phải có gì?

Một cảnh báo resource leak có thể xảy ra trong tác vụ batch. Nhóm chấp nhận tạm vì job chạy một lần/ngày và có giới hạn tiến trình.

**Yêu cầu:** nên ghi những gì để quyết định có thể kiểm tra lại?

**Gợi ý đáp án:** xác định finding và đường leak, tần suất/tác động, resource limit, lý do chưa sửa, owner có thẩm quyền, ngày review/expiry, giám sát và kế hoạch remediation. Không gọi đó là false positive nếu đường leak là thật.

## 22. Checklist trước khi merge thay đổi policy

- [ ] Phân biệt rõ thay đổi **detection, threshold, severity, gate hay exclusion**.
- [ ] Ghi tên rule/property đúng phiên bản, không dùng tên cấu hình suy đoán.
- [ ] Biết thuộc tính chương trình mà rule thực sự kiểm tra.
- [ ] Kiểm tra tính đúng của source/sink/sanitizer và mô hình thư viện nếu là rule bảo mật.
- [ ] Xác định đúng các module và entrypoint phải được quét.
- [ ] Test cấu hình với một ca vi phạm chắc chắn và một ca hợp lệ nếu phù hợp.
- [ ] So sánh cùng revision/toolchain khi muốn đo tác động config.
- [ ] Xem finding **biến mất hoặc không còn chặn**, không chỉ tổng đếm.
- [ ] Đánh giá ảnh hưởng tới high-risk security/correctness findings.
- [ ] Phân biệt **false positive**, **accepted risk**, **baseline** và **fixed**.
- [ ] Ngoại lệ có lý do, bằng chứng, owner, phạm vi hẹp và ngày review lại.
- [ ] Scanner phải hoàn tất; timeout/error không được trở thành “0 lỗi”.
- [ ] IDE và CI có cấu hình đủ tương đồng để tránh drift nguy hiểm.
- [ ] Có đường dẫn tới artifact, config diff, người duyệt và phương án rollback.
- [ ] Chính sách không tạo động cơ che lỗi bằng cách tắt rule hoặc nâng ngưỡng tùy tiện.

## 23. Tổng kết

1. **Rule property, detection threshold, severity, quality gate và exception** là các lớp quyết định khác nhau. Không được dùng chúng thay thế nhau như thể đều có nghĩa “an toàn hơn”.
2. Thay **property** có thể đổi hẳn tập lỗi được phát hiện; thay **severity** có thể chỉ đổi cách báo hoặc chặn CI; thay **exclusion** có thể làm mất độ bao phủ.
3. **Ngưỡng** phải có định nghĩa metric, dữ liệu mẫu và điểm biên rõ ràng. Không có một ngưỡng complexity phổ quát đúng cho mọi ứng dụng Java.
4. **Severity** là cách ưu tiên công việc, không tự xác nhận khả năng xảy ra, tính khả thi của đường lỗi hoặc mức khai thác.
5. **Baseline** hỗ trợ quản lý nợ cũ nhưng không xóa rủi ro; mã mới nên có chính sách bảo vệ riêng và lỗi nghiêm trọng đã xác nhận vẫn cần xử lý.
6. **Ngoại lệ** phải có phạm vi nhỏ, lý do có bằng chứng, chủ sở hữu và điều kiện review. Accepted risk không phải false positive; suppression không phải fix.
7. **Cảnh báo bảo mật** không nên bị che bằng sanitizer model sai, giảm coverage hoặc hạ severity chỉ để dashboard xanh.
8. **Incomplete analysis** phải được báo riêng. Một pipeline không chạy đủ rule/module không chứng minh mã an toàn.
9. **Quy trình thay chính sách** nên giữ baseline, chạy so sánh trước–sau, kiểm tra các finding bị mất và lưu quyết định có thể audit.
10. **IDE, build, CI** chỉ đưa ra kết quả đáng tin khi biết tool/version/rule/profile, scope và trạng thái hoàn tất; lệnh `mvn -B clean verify` không tự bật mọi static analyzer.

Khi một nhóm đề nghị “hạ mức cảnh báo” hoặc “tăng ngưỡng”, câu hỏi đầu tiên không phải **“sẽ bớt bao nhiêu finding?”**, mà là **“chúng ta đang thay đổi phép phát hiện, cách ưu tiên hay điều kiện chặn, và bằng chứng nào cho thấy không che khuất rủi ro cần bảo vệ?”**. Cách suy nghĩ này giúp chính sách phân tích tĩnh Java vừa thực dụng trong vận hành, vừa minh bạch về những gì đã và chưa được kiểm tra.
