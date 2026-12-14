# Phân tích mã nguồn, bytecode và biểu diễn trung gian

Trong phân tích tĩnh Java, cùng một chương trình có thể được xem qua **mã nguồn** (`.java`), **bytecode JVM** (`.class`) hoặc một **biểu diễn trung gian** (intermediate representation — IR) do trình phân tích xây dựng. Mỗi cách biểu diễn làm nổi bật những thông tin khác nhau và ảnh hưởng trực tiếp đến loại quy tắc có thể triển khai, độ chính xác của cảnh báo và chi phí phân tích.

Bài này thuộc chương **Phân loại** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Mục tiêu là hiểu đường đi từ cú pháp Java đến luồng điều khiển, luồng dữ liệu và các phép kiểm tra lỗi/bảo mật; từ đó biết chọn công cụ, đọc cảnh báo và giải thích vì sao hai công cụ có thể đưa ra kết quả khác nhau trên cùng một đoạn mã.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt nội dung và giới hạn của AST/mô hình ngữ nghĩa từ mã nguồn, JVM bytecode và IR dùng cho phân tích.
2. Đọc ví dụ đơn giản ở cả ba mức, nhận ra nhánh điều kiện, lời gọi phương thức và vị trí hợp nhất luồng điều khiển.
3. Giải thích cách CFG, luồng dữ liệu và SSA hỗ trợ kiểm tra null, đường đi thực thi và nguồn–đích của dữ liệu không tin cậy.
4. Chọn cách tiếp cận phù hợp cho quy tắc về phong cách mã, lỗi tiềm ẩn và bảo mật; đánh giá giới hạn của các cảnh báo.

## 1. Ba cách nhìn của một chương trình

Một quy trình thường gặp:

```text
Source code (.java)
   │  parse + resolve symbol/type
   ▼
AST + mô hình ngữ nghĩa ───────► Phân tích trực tiếp trên mã nguồn
   │
   └── javac / trình biên dịch ─► JVM bytecode (.class, .jar)
                                  │
                                  ├────────► Phân tích trực tiếp bytecode
                                  │
                                  └── xây CFG, IR, SSA, call graph
                                                │
                                                ▼
                                      Phân tích luồng dữ liệu,
                                      diễn giải trừu tượng, taint

AST + mô hình ngữ nghĩa ───► xây CFG/IR ────────┘
```

Sơ đồ diễn tả **những lựa chọn**, không phải một đường ống bắt buộc: công cụ có thể tạo IR từ mã nguồn hoặc từ bytecode. AST cũng là một dạng biểu diễn trung gian ở nghĩa rộng, và bytecode là biểu diễn trung gian của quá trình biên dịch Java. Trong bài, **IR** được dùng theo nghĩa hẹp: dạng nội bộ được công cụ chuẩn hóa để suy luận về luồng điều khiển, giá trị và trạng thái chương trình.

| Góc nhìn | Đơn vị quan sát chủ yếu | Thông tin nổi bật | Điều cần lưu ý |
|---|---|---|---|
| **Mã nguồn** | Token, AST, biểu thức, khai báo, kiểu và symbol | Tên biến, cấu trúc viết bởi lập trình viên, chú thích, vị trí chính xác | Cần phân tích cú pháp và đôi khi cần classpath/build để phân giải kiểu, lời gọi |
| **Bytecode** | Class, field, method, lệnh JVM, bảng hằng, nhãn nhảy | Hành vi đã biên dịch, cả mã từ thư viện hoặc ngôn ngữ JVM khác | Nhiều chi tiết nguồn bị mất hoặc biến đổi; ánh xạ về dòng nguồn có thể thiếu |
| **IR cho phân tích** | Basic block, cạnh CFG, phép gán, định nghĩa–sử dụng, giá trị SSA | Quan hệ điều khiển và dữ liệu rõ ràng, thuận tiện cho phép suy luận | Là mô hình trừu tượng; độ chính xác phụ thuộc vào cách dựng CFG, call graph và giả định của công cụ |

Không nên suy ra rằng một công cụ dùng bytecode thì luôn chính xác hơn công cụ dùng mã nguồn, hoặc dùng SSA thì tự động phát hiện được mọi lỗi. **Quy tắc, mô hình thư viện, phân tích liên hàm và khả năng theo dõi từng nhánh** mới quyết định phần lớn kết quả.

## 2. Phân tích trên mã nguồn Java

### Từ văn bản đến mô hình có nghĩa

Một bộ phân tích mã nguồn thường thực hiện các bước:

1. **Lexing/parsing:** biến văn bản thành token rồi thành **abstract syntax tree** (AST).
2. **Phân giải ngữ nghĩa:** liên kết tên với khai báo (symbol resolution), xác định kiểu, overload được chọn, phạm vi biến; có thể cần dependency trên classpath.
3. **Áp dụng quy tắc:** duyệt cây, đối chiếu cấu trúc; với lỗi phức tạp, dựng thêm CFG hoặc chạy phân tích dữ liệu từ AST.
4. **Báo cáo:** gắn kết quả với file, dòng/cột và cách sửa mà người lập trình nhận diện được.

Ví dụ:

```java
class Example {
    int total(String value) {
        if (value == null) {
            return 0;
        }
        return value.length();
    }
}
```

AST có thể chứa các nút `MethodDeclaration`, `IfStatement`, `BinaryExpression`, `ReturnStatement`, `MethodInvocation` (tên nút cụ thể tùy thư viện). Trình phân giải kiểu biết `value` là `String` và `value.length()` là lời gọi đến `String.length()`. Một quy tắc cú pháp có thể tìm `if` không dùng ngoặc; còn kết luận rằng nhánh `return value.length()` an toàn trước null thì cần suy luận về **điều kiện và đường đi**, vượt ra ngoài việc chỉ tìm mẫu AST.

**Ưu điểm:** gần với cách viết của tác giả, vị trí lỗi và đề xuất sửa thường rõ; phù hợp kiểm tra convention, API misuse, chú thích/annotation, cấu trúc điều kiện và một số lỗi ngay lúc biên dịch. **Giới hạn:** phân giải một chương trình Java thực tế có thể cần module, dependency, code sinh bởi annotation processor và đúng cấu hình biên dịch. Chỉ nhìn văn bản mà không phân giải kiểu dễ nhầm các phương thức cùng tên thuộc lớp khác nhau.

Những nhóm công cụ điển hình gồm **Checkstyle** (quy ước và cấu trúc nguồn), **PMD** (quy tắc trên mã nguồn, gồm một số kiểm tra sâu hơn) và **Error Prone** (kiểm tra trong quá trình biên dịch Java, tận dụng ngữ nghĩa của `javac`). Không phải mọi quy tắc trong các công cụ đó đều dùng cùng kỹ thuật.

## 3. Phân tích trên JVM bytecode

### Bytecode giữ gì và mất gì?

Sau khi biên dịch, Java tạo các file `.class` chứa thông tin lớp, chữ ký phương thức, constant pool và chuỗi lệnh JVM. JVM là máy ảo **dựa trên ngăn xếp toán hạng** (operand stack): lệnh `aload` đẩy tham chiếu lên stack, `invokevirtual` lấy đối tượng/đối số ra để gọi phương thức, `ireturn` trả về số nguyên. Cấu trúc nhánh thể hiện qua các lệnh nhảy như `ifeq` và `goto`.

Bytecode cho phép kiểm tra thư viện `.jar` ngay cả khi không có `.java`, đồng thời phản ánh những gì trình biên dịch đã tạo: phương thức bridge/synthetic, mã sinh, phần khởi tạo và các dạng hạ cấp cú pháp. Tuy vậy, tên biến cục bộ và dòng nguồn chỉ còn khi có các thuộc tính debug tương ứng; chú thích thường mất, generic có **type erasure** ở mức mô tả JVM mặc dù một phần thông tin generic có thể còn trong thuộc tính `Signature`. Những tính năng Java mới cũng có thể biến thành cấu trúc bytecode không giống cú pháp gốc.

Ví dụ, dùng JDK đã cài và lớp có tên `Example`:

```bash
javac -g Example.java
javap -c -l -p Example
```

`-c` in lệnh bytecode, `-l` in thông tin dòng/biến cục bộ nếu có, `-p` cho phép xem cả thành viên không public. Kết quả là **cách trình bày bytecode đã biên dịch**, không phải bản dịch ngược bảo toàn cấu trúc nguồn.

Một bộ phân tích bytecode có thể dựng các cạnh nhảy từ instruction offset, mô phỏng operand stack, theo dõi các local slot và phân giải lời gọi. Nó vẫn cần classpath hoặc giả định về các lớp chưa có để phân tích liên hàm đáng tin cậy. **SpotBugs** là ví dụ công cụ phát hiện những mẫu lỗi trên Java bytecode; **ASM** là thư viện đọc/biến đổi class file, thường được dùng để xây công cụ chứ bản thân nó không phải bộ quy tắc lỗi hoàn chỉnh.

### Những điểm dễ làm sai khi đọc cảnh báo bytecode

- **Dòng báo lỗi không trùng biểu thức nguồn:** một dòng Java có thể thành nhiều lệnh; mã sinh có thể không có dòng nguồn tương ứng.
- **Không thấy đầy đủ ý định tác giả:** tên cục bộ/chú thích nguồn có thể mất, nên thông báo thiên về method, field và opcode.
- **Không chỉ gồm Java viết tay:** mã Kotlin/Scala hay mã do công cụ sinh cũng tạo bytecode JVM; phân tích bytecode nhìn thấy cả các cấu trúc được biên dịch đó.
- **Không đồng nghĩa chạy chương trình:** đọc file `.class` và suy luận tĩnh khác với việc gắn agent, instrument bytecode hoặc quan sát khi ứng dụng thật sự chạy.

## 4. Biểu diễn trung gian: CFG, ba địa chỉ và SSA

Thực thi phép kiểm tra sâu trực tiếp trên AST hoặc ngăn xếp JVM thường phức tạp. Công cụ vì vậy chuyển chương trình sang IR để phép gán, nhánh và quan hệ phụ thuộc trở nên tường minh.

### Control-flow graph (CFG)

**Basic block** là chuỗi lệnh có một điểm vào và một lối ra điều khiển thông thường. **CFG** nối các block bằng cạnh có thể thực thi: nhánh đúng/sai, nhảy đến block khác, trả về; nếu mô hình đủ chi tiết còn có cạnh ngoại lệ. Chẳng hạn:

```text
          [B0: kiểm tra normalize]
                   /       \
               true         false
                |             |
       [B1: gọi trim()]     [B2: giữ raw]
                \             /
                 [B3: gọi length()]
                           |
                        [Return]
```

CFG trả lời câu hỏi **“có thể đi đến câu lệnh nào từ câu lệnh nào?”**, chứ riêng nó chưa trả lời **“giá trị ở đó có thể là null không?”**. Câu sau cần phân tích luồng dữ liệu.

### Dạng ba địa chỉ và SSA

**Three-address code** tách biểu thức phức tạp thành các bước gán đơn giản như `t1 = call trim(raw)` hoặc `t2 = length(value)`. **Static single assignment** (SSA) yêu cầu mỗi phiên bản biến được gán đúng một lần. Khi hai nhánh gán những giá trị khác nhau rồi hợp nhất, SSA biểu diễn lựa chọn bằng hàm **φ (phi)**: chọn giá trị đến từ nhánh điều khiển đã thực sự đi qua.

SSA giúp xác định **điểm định nghĩa → điểm sử dụng** (def–use), dễ thực hiện constant propagation, nullness analysis hoặc taint analysis. Không phải công cụ nào cũng dùng SSA; một số dùng stack IR, register IR, AST mở rộng hoặc biểu diễn chuyên dụng. Việc **chuyển sang SSA không tự động đảm bảo phân tích nhạy đường đi** (path-sensitive): vẫn phải lưu/khôi phục các điều kiện của nhánh để loại đường đi không khả thi.

### Dữ liệu trừu tượng chạy trên IR

Ví dụ, phép kiểm tra null có thể gắn cho mỗi giá trị một trạng thái trong miền `{NULL, NON_NULL, MAYBE_NULL}`. Lệnh kiểm tra `x == null` giúp thu hẹp trạng thái riêng theo từng nhánh; phép nối (`join`) tại điểm hợp nhất tổng hợp các trạng thái đến. Một vòng lặp thường đòi hỏi chạy đến **điểm cố định** (fixpoint); phân tích lớn có thể dùng kỹ thuật xấp xỉ để hội tụ.

Tương tự, phép phân tích **taint** đánh dấu dữ liệu đến từ nguồn không tin cậy và theo dõi nó qua gán, nhánh, lời gọi cho đến **sink** nguy hiểm, chẳng hạn truy vấn SQL ghép chuỗi chưa được tham số hóa. Độ chính xác phụ thuộc vào mô hình hàm làm sạch (sanitizer), thư viện, lời gọi động và cách kết hợp đường đi. Những nguyên lý này áp dụng bất kể IR ban đầu được tạo từ AST hay bytecode.

## 5. Đi xuyên suốt một ví dụ Java

Xét phương thức sau:

```java
static int lengthOf(String raw, boolean normalize) {
    String value = raw;
    if (normalize) {
        value = raw.trim();
    }
    return value.length();
}
```

Ở mức **mã nguồn**, ta nhận ra một `if`, hai lần gán vào `value`, và hai lời gọi phương thức. Không có hợp đồng đầu vào nào ở đây bảo đảm `raw != null`.

Đoạn **bytecode minh họa** dưới đây chỉ thể hiện cấu trúc chính (bỏ qua chỉ số instruction và thông tin constant pool; lệnh chính xác có thể khác theo trình biên dịch):

```text
aload_0                 ; đưa raw lên stack
astore_2                ; value = raw
iload_1                 ; đưa normalize lên stack
ifeq L_join             ; nếu false thì bỏ qua trim
aload_0
invokevirtual String.trim:()Ljava/lang/String;
astore_2                ; value = kết quả trim
L_join:
aload_2
invokevirtual String.length:()I
ireturn
```

Đổi sang **SSA dạng giả mã**:

```text
B0:
  v0 = raw
  if normalize goto B1 else B2

B1:
  v1 = call String.trim(v0)   // có thể ném NPE nếu v0 == null
  goto B3

B2:
  v2 = v0
  goto B3

B3:
  v3 = phi(B1: v1, B2: v2)
  result = call String.length(v3) // có thể ném NPE nếu v3 == null
  return result
```

Ở đây, ký hiệu `call String.trim(v0)` là IR đã đơn giản hóa cho lời gọi có receiver; trong JVM thực, receiver nằm trên operand stack khi gọi. `phi` không phải lệnh bytecode JVM, mà là phép chọn giá trị được công cụ đưa vào IR tại điểm hợp nhất.

| Đường đi | Đầu vào | Điều có thể xảy ra |
|---|---|---|
| `normalize = true` | `raw = null` | `raw.trim()` ném `NullPointerException` trước khi đến `length()` |
| `normalize = false` | `raw = null` | `value` vẫn null; `value.length()` ném `NullPointerException` |
| Một trong hai nhánh | `raw != null` | Các lời gọi trên chuỗi hợp lệ; phương thức trả độ dài tương ứng |

Sửa phụ thuộc hợp đồng mong muốn. Nếu **null có nghĩa là chuỗi rỗng**, có thể xử lý ngay ở đầu vào:

```java
static int lengthOf(String raw, boolean normalize) {
    if (raw == null) {
        return 0;
    }
    String value = normalize ? raw.trim() : raw;
    return value.length();
}
```

Nếu `null` là lỗi của caller thì có thể yêu cầu `Objects.requireNonNull(raw, "raw")` ngay đầu phương thức để báo lỗi sớm và rõ ràng; đó là **khẳng định hợp đồng đầu vào**, không phải chấp nhận giá trị null. Phân tích trên AST có thể thấy guard, phân tích trên CFG/IR có thể suy ra `raw` không null trên những nhánh đi tiếp. Một bộ quy tắc chỉ tìm mẫu `x.length()` không phân biệt được hai phiên bản một cách đáng tin cậy.

## 6. Chọn góc phân tích theo loại vấn đề

| Nhu cầu | Góc nhìn phù hợp để bắt đầu | Lý do và giới hạn |
|---|---|---|
| Chuẩn đặt tên, import, format, cấu trúc cú pháp | Mã nguồn / AST | Cần biết cách lập trình viên viết mã; bytecode thường không giữ các chi tiết này |
| Phát hiện API dùng sai trong lúc compile | Mã nguồn + kiểu/symbol | Có ngữ cảnh type, overload và vị trí sửa; cần môi trường biên dịch phù hợp |
| Quét thư viện chỉ có `.class`/`.jar` | Bytecode | Có thể phân tích artifact biên dịch khi không có mã nguồn; cần dependency để hiểu lời gọi |
| Null dereference, nhánh chết, tài nguyên chưa đóng | CFG + phân tích dữ liệu trên source IR hoặc bytecode IR | Phải xét quan hệ đường đi và trạng thái; các lời gọi không rõ hành vi làm giảm độ chắc chắn |
| Dữ liệu không tin cậy chảy đến SQL/command sink | IR + taint/interprocedural analysis | Cần nguồn, đích, sanitizer và mô hình qua hàm; không thể chỉ grep theo tên API |
| Lỗi chỉ xuất hiện do trình biên dịch hoặc class được sinh | Bytecode và/hoặc so sánh hai mức | Bytecode cho biết thứ thực sự được tạo, nhưng thiếu ngữ cảnh tác giả |

Trong hệ sinh thái Java, **SpotBugs** thường được đặt sau bước biên dịch để quét class file; **PMD/Checkstyle** ưu tiên nhìn mã nguồn; **Error Prone** làm việc trong `javac`. Các framework như **Soot** và **WALA** cung cấp biểu diễn chương trình và hạ tầng phân tích, có thể dùng để xây phép kiểm tra phức tạp. Chúng là những **ví dụ về điểm khởi đầu**, không phải quy tắc cứng buộc mọi sản phẩm vào đúng một ô.

Khi tích hợp công cụ vào IDE/build/CI, hãy kiểm tra **thời điểm chạy** và **dữ liệu đầu vào**: công cụ trên source nên chạy khi có đúng source set và classpath; công cụ trên bytecode phải được cấp class đã biên dịch và dependency cần thiết. Một warning chỉ xuất hiện ở CI nhưng không có trong IDE có thể bắt nguồn từ JDK, classpath, generated code hoặc phiên bản rule khác nhau, trước cả khi xét đến false positive.

## 7. Đọc kết quả và nhận diện giới hạn

Khi gặp một cảnh báo SAST, có thể tự kiểm tra theo thứ tự:

1. **Đầu vào là gì?** Rule chạy trên `.java`, `.class`, hay IR được dựng từ chúng? Có dependency, generated code và annotation đầy đủ không?
2. **Vị trí được báo là gì?** Dòng nguồn có ánh xạ chính xác với instruction không? Có method bridge/synthetic hoặc code đã biến đổi không?
3. **Bằng chứng thuộc mức nào?** Chỉ trùng mẫu cú pháp, hay đã phân giải kiểu, đường đi, trạng thái dữ liệu, lời gọi qua hàm?
4. **Điều kiện để lỗi xảy ra?** Biến có thể null hay chỉ bị coi là chưa biết? Có guard hoặc sanitizer mà mô hình công cụ bỏ sót không?
5. **Xử lý thế nào?** Nếu lỗi khả thi, sửa đúng hợp đồng và thử lại; nếu false positive, ghi rõ bằng chứng về đường đi/điều kiện, cấu hình hoặc mô hình thiếu trước khi suppress.

Ví dụ: cảnh báo null ở `value.length()` của phiên bản đầu là hợp lý nếu caller được phép truyền null. Trái lại, cùng cảnh báo ở phiên bản đã kiểm tra `raw == null` và `return` sớm có thể phản ánh bộ phân tích không theo dõi điều kiện hoặc không xây đúng CFG. **Cảnh báo khả nghi chưa chắc là false positive:** cần chứng minh đường đi gây lỗi không thể xảy ra dưới những giả định đầu vào thực tế.

Đối với cảnh báo bảo mật, còn phải kiểm tra nguồn dữ liệu có thực sự không tin cậy, đường đến sink có khả thi, và phép làm sạch hoặc ràng buộc kiểu có hiệu lực trên **đúng đường đi** hay không. Việc biết bộ phân tích dùng source, bytecode hay IR giúp lý giải thiếu sót, nhưng không thay thế việc đọc bằng chứng của từng phát hiện.

## 8. Câu hỏi tự kiểm tra

1. Vì sao quy tắc cấm wildcard import nên kiểm tra source/AST thay vì bytecode?
2. Nếu chỉ có `.jar` của thư viện, bạn có thể xem những thông tin nào để phân tích lỗi và những thông tin nguồn nào có nguy cơ mất?
3. Trong ví dụ `lengthOf`, hàm `phi` chọn giá trị gì khi `normalize = false`? Nó có phải instruction JVM không?
4. Một CFG không có phân tích dữ liệu có đủ để khẳng định lời gọi `length()` an toàn với null không? Vì sao?
5. Vì sao hai công cụ cùng phát hiện null nhưng đưa ra số lượng cảnh báo khác nhau dù quét cùng một dự án?

**Gợi ý đáp án:** (1) `import` là chi tiết cú pháp không giữ nguyên trong class file; (2) có thể đọc lệnh, method, field, metadata còn lưu, nhưng thiếu comment và có thể thiếu tên biến/dòng nguồn; (3) giá trị từ nhánh `B2`, và `phi` chỉ có trong IR; (4) không, phải theo dõi trạng thái null trên các cạnh; (5) khác representation, classpath, quy tắc, mô hình thư viện, độ nhạy đường đi và cấu hình.

**Điểm cần ghi nhớ:** mã nguồn phản ánh ý định và cú pháp, bytecode phản ánh chương trình đã biên dịch, còn IR làm quan hệ điều khiển/dữ liệu dễ suy luận hơn. Trong một bộ phân tích Java thực tế, các mức này thường **kết hợp** để vừa tìm lỗi có cơ sở vừa báo cáo được vị trí sửa hữu ích.
