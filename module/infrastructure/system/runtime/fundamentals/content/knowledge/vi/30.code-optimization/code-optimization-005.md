# Nội tuyến lời gọi và ảnh hưởng đến chuỗi lời gọi quan sát được

## Mục tiêu học tập

Trong chương **Tối ưu mã** thuộc **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**, bài này giúp bạn:

1. Giải thích function inlining và phân biệt nó với việc chỉ khai báo một hàm là inline hoặc yêu cầu compiler ưu tiên nội tuyến.
2. Mô tả cách compiler hoặc JIT thay thân hàm vào call site và những điều kiện ảnh hưởng quyết định này.
3. Phân biệt call frame vật lý trong máy với logical frame mà debugger, profiler hoặc stack trace có thể hiển thị.
4. Hiểu inlining ảnh hưởng đến stack trace, debugging, profiling, exception, stack unwinding và instrumentation như thế nào.
5. Nhận biết lợi ích về call overhead và tối ưu liên tiếp, cùng chi phí code size, instruction cache, register pressure và thời gian biên dịch.
6. Phân biệt inlining với tail-call optimization, devirtualization và inline caching.
7. Đánh giá ranh giới module, thư viện động, ABI và khả năng quan sát khi tối ưu liên thủ tục.
8. Kiểm chứng hiệu quả bằng benchmark và công cụ quan sát phù hợp.

> **Phạm vi:** Runtime trong module này là môi trường thực thi của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình. Inlining có thể được thực hiện bởi compiler trước khi tạo binary, linker trong tối ưu liên module, hoặc JIT trong lúc chương trình chạy. Cú pháp và khả năng quan sát cụ thể phụ thuộc compiler, runtime, object format, debug information và công cụ.

## 1. Function call tạo ra điều gì?

Một lời gọi hàm thường tạo ra một ranh giới thực thi giữa caller và callee. Ở mức khái niệm, khi caller gọi callee, chương trình cần:

- Chuyển tham số theo calling convention.
- Chuyển quyền điều khiển tới phần code của callee.
- Thiết lập trạng thái cần thiết cho lần thực thi, thường gồm return address và một phần call frame.
- Thực hiện thân hàm.
- Trả kết quả hoặc truyền trạng thái lỗi.
- Khôi phục trạng thái và tiếp tục ở vị trí sau lời gọi.

Không phải mọi lời gọi đều cần tạo một stack frame đầy đủ. Compiler có thể dùng register, loại bỏ frame pointer, tái sử dụng stack slot hoặc tối ưu lời gọi thành dạng khác. Tuy nhiên, call boundary vẫn là một ranh giới quan trọng trong mô hình mã nguồn và công cụ quan sát.

Ví dụ:

~~~text
main()
  -> calculate()
       -> validate()
       -> compute()
  -> display()
~~~

Chuỗi này mô tả quan hệ gọi ở mức logic. Khi chạy, chương trình có thể tạo các frame tương ứng trên stack, nhưng tối ưu hóa có thể làm một số frame không tồn tại dưới dạng vật lý.

## 2. Inlining là gì?

**Function inlining (nội tuyến hàm)** là tối ưu hóa trong đó compiler thay một lời gọi hàm bằng phần thân của hàm được gọi ngay tại vị trí gọi (call site), sau khi áp dụng các biến đổi cần thiết.

Trước inlining:

~~~text
function calculate_total(x):
    return normalize(x) + tax(x)

function normalize(x):
    return x * 2
~~~

Sau khi nội tuyến normalize tại call site:

~~~text
function calculate_total(x):
    return (x * 2) + tax(x)
~~~

Đây là mô tả khái niệm. Compiler có thể giữ một số phép kiểm tra, biến đổi kiểu, debug metadata hoặc đường fallback. Inlining không đơn giản là copy nguyên văn source code vào chỗ gọi.

### Call site là gì?

Call site là vị trí trong chương trình phát sinh một lời gọi. Cùng một hàm có thể được gọi từ nhiều call site khác nhau:

~~~text
parse_request():
    parse_header()       // call site A
    parse_payload()      // call site B

reload_config():
    parse_header()       // call site C
~~~

Compiler có thể nội tuyến hàm ở A nhưng giữ lời gọi thực ở C. Quyết định được đưa ra cho từng call site dựa trên lợi ích và ràng buộc tại vị trí đó.

## 3. Inlining khác với từ khóa hoặc gợi ý inline

Trong một số ngôn ngữ, từ khóa hoặc annotation có tên inline biểu đạt gợi ý, ràng buộc hoặc một quy tắc ngôn ngữ liên quan đến hàm. Nó không luôn có nghĩa compiler chắc chắn thay thân hàm tại mọi call site.

Cần phân biệt:

- **Inline request/hint:** tác giả đề xuất hoặc cho phép compiler nội tuyến.
- **Inlining decision:** compiler thực sự quyết định thay thân hàm ở một call site.
- **Inline expansion:** phần thân hàm được mở rộng vào code của caller.
- **Inline metadata:** thông tin debug hoặc runtime giúp công cụ tái dựng logical frame sau tối ưu.

Compiler có thể từ chối inline dù có hint vì hàm quá lớn, có đệ quy, có đặc tính không phù hợp hoặc làm code tăng quá nhiều. Ngược lại, compiler có thể tự nội tuyến một hàm dù source không có từ khóa inline.

Do đó, chỉ nhìn source code hoặc annotation không đủ để kết luận binary đã được nội tuyến. Cần xem optimization report, assembly, disassembly hoặc profiler.

## 4. Inlining thay đổi luồng điều khiển ra sao?

Trước tối ưu, caller chuyển quyền điều khiển sang một địa chỉ code riêng của callee rồi quay lại sau khi hàm kết thúc.

~~~mermaid
flowchart TD
    A["Caller"] --> B["Call callee"]
    B --> C["Callee body"]
    C --> D["Return"]
    D --> E["Caller tiếp tục"]
~~~

Sau inlining, phần thân callee nằm ngay trong đường thực thi của caller:

~~~mermaid
flowchart TD
    A["Caller"] --> B["Inline-expanded body"]
    B --> C["Caller tiếp tục"]
~~~

Điều này có thể loại bỏ:

- Một số thao tác call/return.
- Một số lần truyền tham số và thiết lập frame.
- Một số nhánh điều khiển qua địa chỉ hàm.
- Ranh giới khiến compiler khó nhìn thấy quan hệ giữa giá trị đầu vào và phép tính bên trong callee.

Inlining thường có giá trị lớn hơn việc tiết kiệm một lệnh call. Khi thân hàm xuất hiện trong caller, optimizer có thể tiếp tục đơn giản hóa biểu thức, loại bỏ nhánh, truyền hằng số và loại bỏ dữ liệu trung gian.

## 5. Vì sao inlining có thể tăng tốc?

### Giảm chi phí call boundary

Với hàm rất nhỏ và được gọi thường xuyên, chi phí gọi hàm có thể chiếm tỷ lệ đáng kể so với công việc thực tế. Inlining có thể loại bỏ một phần chi phí này.

### Mở rộng cơ hội tối ưu

Khi compiler nhìn thấy cả caller và callee trong cùng một vùng tối ưu, nó có thể:

- Constant propagation: truyền hằng số vào thân hàm.
- Dead-code elimination: loại bỏ nhánh hoặc phép tính không còn cần.
- Common subexpression elimination: dùng lại kết quả đã tính.
- Scalar replacement: thay object nhỏ bằng các giá trị riêng lẻ khi phù hợp.
- Loop optimization: đưa phép tính vào hoặc ra khỏi vòng lặp.
- Branch simplification: loại bỏ điều kiện đã biết.

Ví dụ:

~~~text
caller:
    result = is_positive(5)

is_positive(value):
    return value > 0
~~~

Sau khi inline và constant-fold, kết quả có thể được rút gọn thành giá trị true mà không cần thực thi một lời gọi hàm riêng.

### Loại bỏ abstraction overhead

Một API có thể được thiết kế thành nhiều hàm nhỏ để phân chia trách nhiệm. Nếu mỗi hàm chỉ kiểm tra một điều kiện hoặc chuyển một giá trị, call overhead có thể trở nên đáng kể trong đường code nóng. Inlining giúp giữ cấu trúc API dễ đọc mà vẫn cho optimizer nhìn thấy phần triển khai.

Tuy nhiên, compiler không nhất thiết inline mọi lớp abstraction; cần đo xem abstraction thực sự nằm trên hot path hay không.

## 6. Inlining có thể làm chương trình chậm hơn

Inlining không miễn phí. Khi thân hàm được nhân vào nhiều call site, kích thước code có thể tăng.

Các chi phí có thể gồm:

- **Code bloat:** binary hoặc vùng code được sinh ra lớn hơn.
- **Instruction-cache pressure:** nhiều code hơn cần nằm trong instruction cache.
- **Instruction TLB pressure:** tăng áp lực lên translation lookaside buffer cho code.
- **Register pressure:** nhiều giá trị sống cùng lúc hơn, có thể làm tăng spill ra stack.
- **Compile-time cost:** optimizer phải xử lý vùng code lớn hơn.
- **Branch layout changes:** bố trí code và dự đoán nhánh có thể kém hơn.
- **Debug complexity:** source và machine code khó đối chiếu hơn.

Nếu một hàm lớn được inline tại hàng trăm call site, lợi ích giảm call overhead có thể nhỏ hơn chi phí code footprint và cache miss.

### Một ví dụ về đánh đổi

Giả sử một hàm tiện ích có thân 40 instruction và được gọi tại 100 call site. Nội tuyến toàn bộ có thể tạo thêm một lượng code đáng kể. Nếu hàm chỉ chạy hiếm khi, phần code nhân bản có thể không đáng.

Ngược lại, một hàm 2-3 instruction nằm trong vòng lặp rất nóng có thể hưởng lợi rõ từ inlining và constant propagation.

Không có ngưỡng kích thước hàm phổ quát. Compiler thường dùng heuristic dựa trên số instruction ước lượng, tần suất call site, profile, mức tối ưu và giới hạn code growth.

## 7. Inlining và call frame vật lý

Call stack vật lý mô tả các frame hoặc trạng thái gọi thực sự mà runtime/OS có thể đi qua khi stack walking.

Trước inlining:

~~~text
Physical call stack:
    main
      calculate_total
        normalize
~~~

Sau inlining normalize vào calculate_total:

~~~text
Physical call stack:
    main
      calculate_total
~~~

Ở mức machine code, không còn một call riêng tới normalize tại call site đó, nên không có frame vật lý riêng cho lần gọi này.

Điều đó không có nghĩa logic chương trình không còn khái niệm normalize. Debug metadata có thể giữ thông tin để công cụ hiển thị một logical inline frame như thể hàm vẫn được gọi.

### Physical frame và logical frame

| Khái niệm | Ý nghĩa |
| --- | --- |
| **Physical frame** | Frame hoặc trạng thái gọi thực sự được stack walker tái dựng từ stack/register/code |
| **Logical frame** | Frame ở mức source hoặc mô hình thực thi mà debug metadata/runtime tái dựng |
| **Inline frame** | Logical frame đại diện cho hàm đã được nội tuyến vào một hàm khác |

Một stack trace có thể hiển thị nhiều logical frame dù số frame vật lý ít hơn. Công cụ khác có thể chỉ hiển thị physical frames.

## 8. Ảnh hưởng đến stack trace

Inlining có thể làm stack trace khác với call chain mà lập trình viên hình dung từ source.

Ví dụ source:

~~~text
main
  -> handle_request
       -> validate
            -> parse_field
~~~

Nếu validate và parse_field được inline, stack trace không có debug metadata có thể chỉ hiển thị:

~~~text
main
  -> handle_request
~~~

Nếu debug information chứa inline call-site metadata, debugger hoặc symbolizer có thể tái dựng:

~~~text
main
  -> handle_request
       -> validate [inlined]
            -> parse_field [inlined]
~~~

### Vì sao stack trace có thể khác nhau giữa build?

- Build debug có thể tắt hoặc hạn chế inlining.
- Build release thường bật tối ưu hóa mạnh hơn.
- Debug information có thể giữ hoặc bỏ inline metadata.
- Symbol stripping có thể làm mất tên hoặc thông tin source.
- Runtime có thể có stack walker riêng.
- JIT có thể thay đổi code theo thời gian và profile.

Do đó, hai build từ cùng source có thể cho stack trace khác nhau. Điều này không nhất thiết chứng minh control flow nghiệp vụ khác nhau.

## 9. Ảnh hưởng đến debugger và source stepping

Khi hàm được inline, debugger không còn một call instruction thông thường để bước vào. Tuy nhiên, debug metadata có thể mô tả vùng machine code tương ứng với từng dòng và inline call site.

Debugger có thể:

- Hiển thị inline function trong call stack.
- Cho phép step vào logical inline frame.
- Hiển thị biến cục bộ đã được giữ trong register hoặc đã bị tối ưu loại bỏ.
- Báo rằng một biến không còn vị trí vật lý duy nhất.
- Nhảy qua nhiều dòng source vì chúng đã được gộp hoặc tối ưu.

### Vì sao step-over/step-into có thể gây bất ngờ?

Một hàm inline có thể không có call instruction. Debugger cần dựa vào debug metadata để quyết định cách mô phỏng step-into. Nếu metadata không đầy đủ, thao tác có thể đi thẳng qua thân hàm hoặc hiển thị vị trí không trực quan.

Với build tối ưu, một dòng source có thể tương ứng nhiều vùng code, hoặc một vùng code có thể đại diện cho nhiều biểu thức nguồn. Vì vậy, source stepping không luôn là phép đi từng lệnh theo thứ tự source.

## 10. Ảnh hưởng đến profiler và attribution

Profiler có thể lấy mẫu instruction pointer hoặc stack để xác định code đang tiêu thụ CPU.

Inlining làm instruction pointer của hàm được nội tuyến nằm trong code range của caller. Nếu profiler chỉ dựa vào địa chỉ machine code mà không có inline metadata, chi phí có thể bị tính cho caller và không hiển thị callee như một frame riêng.

Nếu profiler đọc được debug info hoặc JIT metadata, nó có thể tách sample thành logical inline frame.

### Hai cách attribution có thể khác nhau

| Cách hiển thị | Kết quả |
| --- | --- |
| Chỉ physical frame | Sample được quy cho caller chứa code đã inline |
| Có inline-aware symbolization | Sample có thể được quy cho logical callee đã inline |

Khi so sánh profile giữa hai build, hãy kiểm tra profiler có hỗ trợ inline frame hay không. Nếu không, một hàm biến mất khỏi call tree có thể chỉ là đã được inline, không phải đã ngừng tiêu thụ CPU.

### Inclusive và exclusive time

Inlining cũng có thể làm cách đọc inclusive/exclusive time thay đổi. Một công cụ inline-aware có thể gán thời gian cho cả caller và logical callee; công cụ chỉ đọc physical stack có thể gán toàn bộ sample cho vùng code của caller.

Không cộng thời gian các frame inclusive như thể chúng độc lập; một sample có thể được tính ở nhiều cấp trong cùng call chain.

## 11. Exception, stack unwinding và xử lý lỗi

Trong các runtime có exception hoặc cơ chế unwind, call stack thường được dùng để tìm handler, chạy cleanup hoặc dựng trạng thái khi thoát khỏi hàm.

Inlining thay đổi hình dạng vật lý của call stack nhưng compiler/runtime phải giữ đúng semantics của ngôn ngữ hoặc ABI:

- Exception phải tìm đúng handler theo quy tắc.
- Cleanup/destructor/finally phải chạy đúng thứ tự.
- Stack unwinding phải đi qua các vùng code đã được tối ưu đúng cách.
- Debugger và crash reporter có thể cần logical inline frame để giải thích lỗi.

Inlining không cho phép compiler bỏ qua cleanup hoặc thay đổi hành vi lỗi quan sát được theo hợp đồng ngôn ngữ. Nó chỉ thay đổi cách code được biểu diễn và thực thi.

### Unwind metadata

Một số nền tảng dùng unwind metadata để mô tả cách khôi phục register và trạng thái stack tại các địa chỉ code. Compiler cần tạo metadata phù hợp cho code đã tối ưu để exception unwinding, profiler hoặc debugger có thể stack-walk.

Inline metadata và unwind metadata có vai trò khác nhau:

- Unwind metadata giúp tái dựng trạng thái qua physical frames.
- Inline debug metadata giúp tái dựng logical frames đã được nội tuyến.

Không nên coi hai loại metadata là một.

## 12. Inlining và quan sát call chain ở runtime

Một số hệ thống quan sát chuỗi gọi theo nhiều cách:

- Stack trace lấy từ stack walker.
- Profiler sampling.
- Tracing instrumentation tại function entry/exit.
- Hook hoặc interposition ở symbol boundary.
- Crash dump và postmortem symbolization.
- API cho phép ứng dụng hỏi caller hoặc stack hiện tại.

Inlining có thể làm thay đổi kết quả của các cơ chế này:

1. Hàm inline không còn một entry/exit machine call riêng tại call site.
2. Hook gắn vào symbol hoặc địa chỉ hàm có thể không bắt được đường code đã inline.
3. Stack trace vật lý có thể không chứa callee.
4. Profiler có thể quy code về caller nếu không hỗ trợ inline metadata.
5. Runtime có thể tái dựng logical frame nếu có metadata thích hợp.

### Call chain có phải luôn là API ổn định?

Thông thường, call stack được xem là thông tin chẩn đoán chứ không phải hợp đồng nghiệp vụ. Nếu chương trình dựa vào caller name hoặc độ sâu stack để quyết định quyền truy cập, hành vi có thể thay đổi giữa build tối ưu và build debug.

Một số nền tảng có API stack inspection hoặc caller introspection với semantics riêng. Khi dùng, cần hiểu compiler có thể inline, loại frame hoặc biến đổi call chain và cần dùng cơ chế đánh dấu/no-inline được nền tảng hỗ trợ nếu hợp đồng thực sự yêu cầu.

Không nên dùng chuỗi stack trace làm định danh ổn định cho caller nếu có API truyền context hoặc identity tường minh.

## 13. Instrumentation, tracing và profiling hook

Instrumentation có thể được gắn ở:

- Source level qua wrapper hoặc decorator.
- Compiler pass hoặc instrumentation pass.
- Function entry/exit trong binary.
- Symbol boundary thông qua linker/loader hoặc dynamic interposition.
- Runtime/JIT method event.
- Sampling tại instruction pointer.

Nếu một hàm được inline, instrumentation gắn riêng vào function entry có thể không còn chạy tại mọi call site. Tùy compiler, instrumentation có thể:

- Chặn inlining.
- Được chèn vào mỗi inline expansion.
- Được đặt ở một vùng code chung.
- Chỉ đo các call thực còn lại.
- Dựa vào metadata để tái dựng logical call.

Đây là lý do benchmark có profiler hoặc sanitizer có thể tạo binary và hiệu năng khác build production. Hãy biết instrumentation đang thay đổi quyết định tối ưu ra sao.

### Hook qua dynamic symbol không luôn bắt được inline call

Nếu công cụ thay thế hoặc intercept một exported symbol, lời gọi đã được inline trong caller có thể không đi qua symbol đó. Hook chỉ quan sát được những call thực còn tồn tại hoặc những đường gọi đi qua symbol boundary.

Nếu cần quan sát mọi logical invocation, cần instrumentation ở compiler/runtime hoặc thiết kế API telemetry rõ ràng, không chỉ dựa vào dynamic symbol hook.

## 14. Inlining và ranh giới thư viện

Inlining dễ thực hiện nhất khi compiler nhìn thấy thân hàm tại thời điểm tối ưu. Nếu caller và callee nằm trong các translation unit hoặc module khác nhau, cần cơ chế tối ưu liên thủ tục.

Các cơ chế thường gặp:

- Link-time optimization (LTO).
- Whole-program optimization.
- Profile-guided optimization (PGO).
- JIT compilation khi runtime có thể quan sát code và profile.
- Module/package optimization trong một số toolchain.

### Vì sao ranh giới shared library thường hạn chế inlining?

Caller được build riêng có thể chỉ biết symbol và ABI của thư viện, không có thân hàm. Dynamic loader giải quyết symbol lúc chạy, nên compiler không thể luôn copy code từ shared library vào caller khi build.

Một số cơ chế có thể mở rộng tối ưu qua ranh giới:

- LTO khi có intermediate representation và quyền tối ưu các module cùng lúc.
- Header hoặc module interface cung cấp thân hàm.
- PGO giúp quyết định call site nào đáng tối ưu.
- JIT hoặc runtime specialization có thể inline sau khi quan sát target thực tế.

Inlining qua ranh giới module có thể làm tăng coupling tới implementation và yêu cầu quản lý version/ABI cẩn thận.

## 15. Inlining trong JIT runtime

Trong runtime có JIT, inlining có thể xảy ra sau khi chương trình đã chạy:

1. Runtime thu thập profile về số lần gọi và target.
2. JIT xác định call site nóng hoặc target thường gặp.
3. JIT tạo phiên bản code đã inline.
4. Code mới được đưa vào sử dụng.
5. Nếu giả định không còn đúng, runtime có thể deoptimize hoặc chuyển về đường code tổng quát.

### Guard và deoptimization

JIT có thể inline một lời gọi đa hình dựa trên giả định rằng target thường là một implementation cụ thể. Nó có thể chèn guard kiểm tra target. Nếu guard thất bại, runtime chuyển sang đường xử lý tổng quát hoặc deoptimization.

Điều này giúp tận dụng profile thực tế nhưng tạo thêm yêu cầu:

- Guard phải kiểm tra đúng điều kiện.
- Deoptimization phải khôi phục state logic cần thiết.
- Stack trace cần tái dựng logical frame phù hợp.
- Debugger/profiler phải hiểu code version và inline metadata.

### Inlining không phải inline caching

Hai khái niệm liên quan nhưng khác nhau:

- **Inlining:** đưa thân hàm vào call site.
- **Inline cache:** lưu thông tin target đã gặp tại call site để tăng tốc dispatch, thường trong runtime động.

Một JIT có thể dùng inline cache để xác định target rồi inline target đó. Nhưng inline cache tự nó không có nghĩa thân hàm đã được chèn vào caller.

## 16. Điều kiện khiến compiler chọn hoặc từ chối inlining

Compiler có thể xét:

- Kích thước thân hàm.
- Số lượng call site.
- Tần suất gọi theo profile.
- Call site nằm trong vòng lặp nóng hay không.
- Có thể xác định callee tại compile time không.
- Hàm có đệ quy hoặc nhiều nhánh phức tạp không.
- Chi phí register và code size dự kiến.
- Optimization level và giới hạn code growth.
- Ranh giới module và khả năng truy cập IR/source.
- Debug, sanitizer hoặc instrumentation mode.

Các trường hợp thường thuận lợi:

- Hàm nhỏ, gọi thường xuyên.
- Hàm wrapper hoặc accessor đơn giản.
- Callee đã biết chắc tại compile time.
- Call nằm trong hot loop.
- Inline giúp loại bỏ nhánh hoặc phép tính tiếp theo.

Các trường hợp thường kém thuận lợi:

- Hàm lớn hoặc nhiều nhánh ít được dùng.
- Call site hiếm khi chạy.
- Inlining làm tăng register pressure đáng kể.
- Hàm đệ quy khó hoặc không thể mở rộng hữu hạn.
- Callee chỉ được xác định động và runtime không có cơ chế specialization.
- Code growth vượt ngân sách.

Đây là heuristic, không phải luật chung. Hai compiler hoặc hai phiên bản compiler có thể đưa ra quyết định khác nhau.

## 17. Inlining, devirtualization và specialization

Inlining thường phối hợp với các tối ưu hóa khác.

### Devirtualization

Devirtualization biến một lời gọi gián tiếp/virtual thành lời gọi trực tiếp khi compiler hoặc runtime có thể xác định target phù hợp.

Khi target đã biết, compiler có thể inline thân hàm. Vì vậy, devirtualization có thể mở đường cho inlining.

### Specialization

Specialization tạo một phiên bản code tối ưu cho kiểu dữ liệu, tham số hoặc điều kiện cụ thể. Phiên bản chuyên biệt có thể được inline vào caller để loại bỏ kiểm tra tổng quát.

### Constant propagation

Nếu tham số đã biết tại call site, sau khi inline compiler có thể thay tham số bằng hằng số và loại bỏ nhánh không cần thiết.

~~~mermaid
flowchart TD
    A["Call site"] --> B["Devirtualization nếu có thể"]
    B --> C["Xác định callee"]
    C --> D["Inlining"]
    D --> E["Constant propagation / dead-code elimination"]
    E --> F["Code đã tối ưu"]
~~~

Không phải mọi lời gọi gián tiếp đều được devirtualize; target có thể thay đổi hoặc không thể chứng minh an toàn. Runtime có thể dùng guard và fallback nếu tối ưu dựa trên profile.

## 18. Inlining khác tail-call optimization

**Tail-call optimization (TCO)** là tối ưu một lời gọi nằm ở vị trí cuối của hàm, nơi caller không còn việc gì cần làm sau khi callee trả về. Runtime/compiler có thể tái sử dụng frame hoặc chuyển quyền điều khiển mà không tăng call stack theo cách thông thường.

So sánh:

| Tối ưu | Thao tác chính | Ảnh hưởng call chain |
| --- | --- | --- |
| **Inlining** | Thay call bằng thân callee tại call site | Callee có thể mất physical frame riêng |
| **Tail-call optimization** | Tái sử dụng hoặc loại frame caller khi chuyển sang callee | Caller có thể không còn trong physical stack |
| **Devirtualization** | Xác định target của lời gọi gián tiếp | Có thể mở đường cho direct call hoặc inlining |

Một tail call có thể không được inline. Một hàm được inline cũng không nhất thiết là tail call. Cả hai đều có thể làm stack trace khác với call chain source, nhưng bằng cơ chế khác nhau.

## 19. Đệ quy và giới hạn inlining

Hàm đệ quy gọi lại chính nó hoặc tạo chuỗi gọi có chu kỳ. Nếu compiler mở rộng vô hạn, code sẽ không thể được sinh ra hữu hạn.

Compiler có thể:

- Không inline lời gọi đệ quy.
- Inline một số mức hữu hạn rồi giữ call thực ở điểm sâu hơn.
- Biến đổi đệ quy thành loop nếu có thể chứng minh tương đương.
- Dùng specialization hoặc partial inlining.

Partial inlining cũng có thể xảy ra với hàm có nhánh nóng/lạnh: compiler đưa phần đường nóng vào caller nhưng giữ phần lạnh trong hàm riêng.

Vì vậy, việc một hàm xuất hiện inline ở một số frame không có nghĩa mọi lần gọi đệ quy hoặc mọi đường thực thi đều đã bị loại bỏ.

## 20. Khi nào không nên dựa vào call chain vật lý?

Không nên dùng physical stack như một định danh ổn định vì:

- Inlining có thể loại frame.
- Tail-call optimization có thể loại caller frame.
- Compiler có thể loại bỏ frame pointer hoặc biến đổi stack layout.
- JIT có thể thay code version.
- Symbol stripping làm mất tên.
- Async/await hoặc continuation có thể tách logical flow khỏi thread stack hiện tại.
- Signal/exception/unwind có thể tạo stack view khác nhau theo thời điểm.

Nếu cần biết ai gọi API, hãy truyền context hoặc caller identity tường minh. Nếu cần tracing, dùng trace/span ID. Nếu cần phân quyền, dùng security context được xác thực thay vì kiểm tra tên hàm trong stack.

Một API stack inspection có thể có mục đích chẩn đoán hoặc compatibility riêng, nhưng phải chấp nhận giới hạn của tối ưu hóa và metadata.

## 21. Kiểm chứng inlining trong binary

Không nên kết luận inlining chỉ dựa trên source hoặc thời gian chạy.

Các cách kiểm chứng:

1. Bật optimization report của compiler để xem quyết định inline.
2. Kiểm tra intermediate representation nếu toolchain cung cấp.
3. Disassemble vùng code quanh call site.
4. Xác định còn call instruction tới symbol hay không.
5. Xem debug information có inline call-site metadata không.
6. Dùng profiler có khả năng hiển thị inline frame.
7. So sánh build bật/tắt một tối ưu hóa trong điều kiện benchmark kiểm soát.

### Lưu ý khi đọc assembly

Không thấy một lệnh call tới hàm không đủ để kết luận hàm đã inline. Compiler cũng có thể:

- Loại bỏ toàn bộ lời gọi vì kết quả không còn cần.
- Biến đổi lời gọi thành jump hoặc tail call.
- Dùng intrinsic hoặc instruction đặc biệt.
- Hợp nhất nhiều phép tính.
- Chọn một implementation khác.

Hãy kết hợp optimization report, disassembly và debug metadata.

## 22. Đo lường hiệu quả

Một benchmark có ích cần trả lời cả hai câu hỏi:

- Inlining có giảm chi phí ở hot path không?
- Code growth và cache pressure có làm workload tổng thể chậm hơn không?

Nên đo:

| Chỉ số | Mục đích |
| --- | --- |
| **Throughput** | Số thao tác hoàn tất trong một đơn vị thời gian |
| **Latency p50/p95/p99** | Phân bố thời gian hoàn tất |
| **CPU cycles / instruction count** | Chi phí thực thi trên CPU |
| **Branch misses** | Chất lượng dự đoán nhánh |
| **Instruction-cache misses** | Áp lực lên instruction cache |
| **Instruction TLB misses** | Áp lực dịch địa chỉ code |
| **Code size / text size** | Mức tăng vùng code |
| **Register spills** | Giá trị phải chuyển ra stack do thiếu register |
| **Compile time** | Chi phí build |
| **Profile attribution** | Cách profiler quy thời gian cho inline frame |

### Benchmark có kiểm soát

- Dùng cùng dữ liệu đầu vào và cùng workload.
- Chạy đủ lâu để giảm nhiễu do khởi động.
- Đo cả hot path và workload tổng thể.
- Giữ compiler version, optimization flags và máy chạy cố định.
- Kiểm soát CPU frequency, thermal throttling và background load nếu có thể.
- Không để profiler hoặc sanitizer làm thay đổi một build nhưng không thay đổi build kia.
- Lặp nhiều lần và xem phân bố, không chỉ một con số.

Một microbenchmark chỉ đo một hàm nhỏ có thể cho thấy inlining tốt, nhưng workload thật có thể chậm hơn vì code footprint lớn hoặc cache behavior thay đổi.

## 23. Ví dụ thực tế

### Ví dụ A — Hàm accessor trong vòng lặp nóng

Một accessor chỉ trả về field của object và được gọi hàng triệu lần. Inlining có thể loại call overhead, cho phép compiler giữ giá trị trong register và tối ưu vòng lặp.

Nếu accessor nằm ngoài hot path, lợi ích có thể không đáng kể.

### Ví dụ B — Hàm lớn bị inline quá nhiều

Một hàm xử lý có nhiều nhánh được gọi từ nhiều nơi. Nội tuyến toàn bộ làm text section tăng mạnh, instruction cache miss tăng và hiệu năng tổng thể giảm.

Compiler có thể giới hạn code growth, chỉ inline đường nóng hoặc giữ call boundary.

### Ví dụ C — Stack trace thiếu một hàm

Source có A gọi B, B gọi C. Release build inline B và C vào A. Crash stack chỉ hiện A. Build debug không inline nên stack trace hiện đủ A, B, C.

Nếu release binary giữ inline debug metadata, symbolizer có thể dựng lại logical frames. Nếu không, call chain nguồn không thể được khôi phục đầy đủ từ physical stack.

### Ví dụ D — Hook không bắt được lời gọi

Một công cụ intercept symbol của hàm helper trong shared library. Caller đã được build với LTO và inline helper vào code riêng. Đường thực thi đó không đi qua exported symbol, nên hook không quan sát được invocation đã inline.

Muốn quan sát đầy đủ cần instrumentation ở compiler/runtime hoặc một ranh giới API được giữ lại có chủ đích.

### Ví dụ E — JIT inline target thường gặp

Một call site ban đầu có thể gọi nhiều implementation. Profile cho thấy hầu hết request dùng cùng một target. JIT chèn guard và inline target phổ biến; nếu target khác xuất hiện, runtime dùng fallback hoặc deoptimization.

Profiler cần hiểu code version và inline metadata để attribution chính xác.

## 24. Nguyên tắc thực hành

1. **Đo trước khi ép inline:** xác định call site có thực sự nằm trên hot path không.
2. **Phân biệt hint với kết quả:** xem optimization report hoặc binary để biết compiler đã làm gì.
3. **Cân bằng call overhead và code size:** không inline hàm lớn ở quá nhiều nơi chỉ vì giảm số call.
4. **Theo dõi cache và register pressure:** đo instruction-cache miss, code size và spills.
5. **Hiểu physical và logical frames:** stack trace có thể cần inline metadata để tái dựng source call chain.
6. **Dùng profiler inline-aware:** tránh kết luận sai khi callee biến mất khỏi physical call tree.
7. **Giữ semantics khi unwind:** exception, cleanup và stack walking phải theo hợp đồng runtime/ABI.
8. **Cẩn thận với hook/interposition:** inline call có thể bỏ qua symbol boundary mà hook đang quan sát.
9. **Xem xét ranh giới module:** LTO, PGO và JIT có thể mở rộng inlining nhưng tăng coupling và code growth.
10. **Phân biệt tối ưu liên quan:** inlining, devirtualization, inline caching và tail-call optimization không phải cùng một việc.
11. **Không dùng stack làm identity bảo mật:** truyền context và identity tường minh.
12. **Benchmark workload thật:** kiểm tra throughput, tail latency, code footprint và compile cost.

## 25. Bài tập tự kiểm tra

**Câu 1.** Function inlining là gì?

**Gợi ý trả lời:** Compiler thay một lời gọi bằng phần thân callee tại call site sau khi áp dụng các biến đổi cần thiết.

**Câu 2.** Từ khóa inline có bảo đảm compiler sẽ nội tuyến mọi lời gọi không?

**Gợi ý trả lời:** Không nhất thiết. Nó có thể là hint hoặc quy tắc ngôn ngữ; quyết định thực tế phụ thuộc compiler, call site và ràng buộc tối ưu.

**Câu 3.** Vì sao inlining có thể giúp optimizer đơn giản hóa nhiều hơn việc bỏ một lệnh call?

**Gợi ý trả lời:** Compiler nhìn thấy cả caller và callee, có thể truyền hằng số, loại nhánh, loại phép tính và tối ưu dữ liệu xuyên ranh giới hàm.

**Câu 4.** Vì sao inlining quá nhiều có thể làm chương trình chậm?

**Gợi ý trả lời:** Code bloat làm tăng instruction-cache/ITLB pressure, register pressure, branch effects và có thể gây spill.

**Câu 5.** Vì sao stack trace có thể không hiển thị một hàm đã có trong source?

**Gợi ý trả lời:** Hàm có thể đã được inline và không còn physical frame; debug metadata có thể hoặc không thể tái dựng logical inline frame.

**Câu 6.** Physical frame và logical inline frame khác nhau như thế nào?

**Gợi ý trả lời:** Physical frame phản ánh trạng thái gọi thực tế; logical inline frame được debugger/symbolizer tái dựng từ metadata để thể hiện call chain nguồn.

**Câu 7.** Inlining khác tail-call optimization ở đâu?

**Gợi ý trả lời:** Inlining thay call bằng thân callee; TCO loại hoặc tái sử dụng frame caller khi lời gọi ở vị trí tail.

**Câu 8.** Vì sao dynamic symbol hook có thể không thấy một lời gọi đã inline?

**Gợi ý trả lời:** Code đã inline chạy trong caller và không đi qua symbol boundary mà hook intercept.

**Câu 9.** Khi đánh giá inlining cần đo những gì ngoài số lệnh call?

**Gợi ý trả lời:** Throughput, latency, CPU cycles, branch/cache misses, code size, register spills, compile time và cách profiler attribution.

## 26. Ghi nhớ

**Inlining** thay lời gọi hàm bằng phần thân callee tại một call site. Nó có thể giảm call overhead và mở thêm cơ hội constant propagation, dead-code elimination hoặc specialization. Nhưng inlining cũng làm tăng code size, instruction-cache pressure, register pressure và chi phí biên dịch; compiler quyết định theo từng call site và có thể từ chối một inline hint.

Inlining làm thay đổi ranh giới call frame vật lý. Stack trace, debugger, profiler, unwinder và instrumentation có thể cần metadata để tái dựng logical inline frame; nếu không, một hàm trong source có thể biến mất khỏi call chain quan sát được. **Physical call chain không phải lúc nào cũng là bản sao đầy đủ của call chain logic.** Hãy phân biệt inlining với tail-call optimization, devirtualization và inline caching; kiểm chứng bằng optimization report, binary và benchmark workload thật trước khi kết luận hiệu quả.
