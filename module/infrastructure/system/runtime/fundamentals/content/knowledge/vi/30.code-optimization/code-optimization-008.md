# Hủy tối ưu và quay về cách thực thi tổng quát

Runtime có thể chọn một đường thực thi nhanh cho phần công việc thường gặp: dùng mã máy đã tối ưu, một thuật toán chuyên biệt, dữ liệu đã cache, lệnh vector của CPU hoặc một đường xử lý được thiết kế cho một nhóm điều kiện cụ thể. Nhưng điều kiện thực tế có thể thay đổi. Dữ liệu mới có thể có hình dạng khác, giả định về kiểu hoặc layout có thể không còn đúng, phần cứng có thể không hỗ trợ tính năng cần thiết, hoặc kết quả profiling ban đầu có thể không đại diện cho workload hiện tại.

Khi đường tối ưu không còn an toàn hoặc không còn phù hợp, runtime cần chuyển về một cách thực thi tổng quát có thể xử lý phạm vi đầu vào rộng hơn. Trong một số runtime, quá trình rời mã tối ưu và tiếp tục thực hiện từ trạng thái tương đương được gọi là **deoptimization (hủy tối ưu)**. Trong kiến trúc khác, hệ thống có thể đơn giản chọn generic path, hủy một cache hoặc chuyển sang implementation dự phòng mà không cần tái dựng stack frame.

Bài học thuộc chương **Tối ưu mã** của module **RUNTIME_FUNDAMENTALS**. Runtime trong phạm vi này là runtime của **chương trình và phần mềm nói chung**, không gắn với một ngôn ngữ lập trình riêng. JIT deoptimization được dùng làm ví dụ quan trọng, nhưng nguyên tắc rộng hơn còn áp dụng cho adaptive optimization, specialized execution path, hardware acceleration, cache và thuật toán tổng quát.

## 1. Đường thực thi tối ưu và đường thực thi tổng quát

Một chương trình có thể có nhiều cách thực hiện cùng một phép tính hoặc thao tác.

- **Generic path (đường tổng quát):** xử lý nhiều loại đầu vào và điều kiện; thường ít phụ thuộc vào giả định chuyên biệt.
- **Optimized path (đường tối ưu):** được thiết kế để nhanh hơn trong một tập điều kiện hoặc workload nhất định.
- **Fallback path (đường dự phòng):** được dùng khi đường chính không thể hoặc không nên tiếp tục.
- **Deoptimization:** trong runtime có tối ưu thích nghi, chuyển khỏi một dạng thực thi đã tối ưu và khôi phục trạng thái để tiếp tục bằng một dạng thực thi tổng quát hơn.

Ví dụ, một thư viện xử lý vector có thể dùng SIMD khi CPU hỗ trợ; nếu không, nó dùng vòng lặp scalar. Một runtime có JIT có thể biên dịch một đoạn code dựa trên giả định rằng dữ liệu thường có cùng kiểu; nếu lần chạy sau vi phạm giả định, runtime có thể thoát khỏi mã chuyên biệt và tiếp tục ở interpreter hoặc baseline code.

~~~mermaid
flowchart TD
    A["Nhận công việc"] --> B["Kiểm tra điều kiện / capability"]
    B --> C{"Đường tối ưu còn hợp lệ?"}
    C -- "Có" --> D["Thực thi optimized path"]
    C -- "Không" --> E["Chọn generic / fallback path"]
    D --> F["Trả kết quả"]
    E --> F
~~~

Đường tổng quát là nền tảng về tính đúng đắn. Đường tối ưu chỉ được dùng khi điều kiện của nó được thỏa mãn và có cơ chế xử lý khi điều kiện thay đổi.

## 2. Vì sao runtime cần hủy tối ưu?

Tối ưu thường dựa trên thông tin đã biết hoặc giả định có xác suất cao. Những giả định đó có thể không còn đúng trong suốt vòng đời chương trình.

Các nguyên nhân thường gặp:

- **Speculative assumption thất bại:** runtime dự đoán một kiểu dữ liệu, object layout hoặc nhánh sẽ thường xuyên xuất hiện nhưng lần thực thi hiện tại khác.
- **Guard không còn đúng:** điều kiện kiểm tra trước khi vào fast path thất bại.
- **Dependency bị thay đổi hoặc invalidated:** class metadata, method target, module, configuration hoặc code version mà optimized code dựa vào đã thay đổi.
- **Hardware capability không phù hợp:** CPU feature, alignment hoặc thiết bị tăng tốc không đáp ứng điều kiện.
- **Dữ liệu vượt phạm vi chuyên biệt:** kích thước, shape, encoding hoặc format nằm ngoài miền mà fast path hỗ trợ.
- **Cache hoặc specialization không còn hiệu quả:** cache entry đã stale, quá tải hoặc không còn khớp.
- **Profiling không còn đại diện:** workload thay đổi khiến lựa chọn tối ưu cũ gây chậm hơn đường tổng quát.

Hủy tối ưu có thể là quyết định về tính đúng đắn, chẳng hạn guard thất bại, hoặc quyết định về hiệu năng, chẳng hạn runtime nhận thấy specialization không còn đáng dùng. Hai trường hợp cần được phân biệt trong telemetry và chính sách tối ưu.

## 3. Deoptimization không chỉ là tắt một cờ tối ưu

Trong JIT runtime, optimized code có thể đã:
 
- Inline nhiều hàm thành một vùng mã.
- Loại bỏ một số biến trung gian.
- Giữ giá trị trong register thay vì stack.
- Gộp hoặc loại bỏ một số kiểm tra.
- Thay object allocation bằng scalar values.
- Chuyển loop thành dạng vectorized hoặc unrolled.
- Dựa trên giả định về kiểu, class hoặc target của lời gọi.

Vì vậy, khi cần rời optimized code, runtime có thể phải tái dựng một trạng thái tương đương với trạng thái mà chương trình tổng quát mong đợi. Chỉ nhảy về một địa chỉ interpreter bất kỳ là không đủ.

Deoptimization trong JIT thường gồm:
 
1. Phát hiện guard hoặc dependency không còn hợp lệ.
2. Dừng hoặc rời optimized code tại một điểm an toàn.
3. Đọc metadata mô tả trạng thái đã tối ưu.
4. Tái dựng frame, local values và logical call stack.
5. Chuyển quyền điều khiển sang interpreter, baseline code hoặc một tier tổng quát hơn.
6. Tiếp tục thực hiện mà không làm mất hoặc lặp lại side effect đã xảy ra.

Không phải mọi fallback đều cần các bước tái dựng phức tạp này. Một SIMD dispatch có thể kiểm tra capability trước khi bắt đầu và chọn scalar implementation; đây là fallback selection chứ không nhất thiết là JIT deoptimization.

## 4. Guard và speculative optimization

**Speculative optimization** là tối ưu dựa trên một giả định có thể đúng trong phần lớn lần chạy, nhưng runtime vẫn phải kiểm tra để bảo đảm tính đúng đắn khi giả định sai.

**Guard** là điều kiện kiểm tra giả định đó. Nếu guard đúng, optimized path tiếp tục. Nếu guard sai, runtime chuyển sang đường xử lý có thể hỗ trợ trường hợp mới.

Ví dụ giả định về kiểu dữ liệu:
 
~~~text
if input has expected representation:
    execute specialized numeric operation
else:
    execute generic operation
~~~

Ví dụ về CPU feature:
 
~~~text
if CPU supports required vector instructions
   and buffer alignment is sufficient:
    use vectorized implementation
else:
    use portable scalar implementation
~~~

Guard có thể kiểm tra:
 
- Kiểu hoặc representation của giá trị.
- Object shape hoặc layout version.
- Class/method identity.
- Bounds của array hoặc buffer.
- Alignment và kích thước.
- CPU feature hoặc accelerator availability.
- Cache generation hoặc dependency version.
- Trạng thái cấu hình.
 
Guard phải được đặt trước thao tác phụ thuộc vào giả định. Nếu kiểm tra quá muộn, optimized path có thể đã đọc sai memory hoặc thực hiện side effect không hợp lệ.

### 4.1. Guard thất bại

Một guard failure không nhất thiết là lỗi chương trình. Nếu runtime đã dự kiến trường hợp đó và có fallback đúng, nó chỉ là tín hiệu rằng fast path không áp dụng được cho lần này.

Ví dụ:
 
1. Runtime biên dịch một phép cộng dựa trên giả định hai toán hạng là số nguyên nhỏ.
2. Lần gọi tiếp theo nhận một kiểu giá trị khác.
3. Guard phát hiện representation không phù hợp.
4. Runtime rời mã chuyên biệt và thực hiện phép cộng theo semantics tổng quát.

Nếu guard failure xảy ra thường xuyên, specialization có thể không còn hữu ích và runtime có thể hạ tier hoặc loại bỏ optimized code.

### 4.2. Guard phải bảo vệ cả tính đúng và an toàn bộ nhớ

Guard không chỉ phục vụ hiệu năng. Nó có thể ngăn:
 
- Truy cập ngoài bounds.
- Dùng sai object layout.
- Gọi nhầm method target.
- Sử dụng vector instruction không được CPU hỗ trợ.
- Truy cập buffer sai alignment.
- Dùng cache entry đã hết hiệu lực.

Không được bỏ guard chỉ vì profile cho thấy điều kiện thường đúng. Profiling là bằng chứng thống kê, không phải bảo đảm cho mọi lần chạy.

## 5. Dependency và invalidation của optimized code

Optimized code có thể phụ thuộc vào những thông tin nằm ngoài chính đoạn mã:
 
- Class hierarchy hoặc type metadata.
- Method implementation.
- Module version.
- Layout của object.
- Runtime configuration.
- Hardware capability.
- Cache entry hoặc compiled helper.
- Function target hoặc callback address.

Nếu dependency thay đổi, optimized code có thể cần bị **invalidated (đánh dấu không còn hợp lệ)**.

Ví dụ, runtime tối ưu một lời gọi vì tại thời điểm biên dịch chỉ có một implementation phù hợp. Sau đó module mới được nạp và làm thay đổi tập implementation. Runtime phải bảo đảm mã cũ không tiếp tục giả định rằng target duy nhất vẫn là target cũ.

~~~mermaid
flowchart TD
    A["Optimized code"] --> D["Dependency registry"]
    D --> C["Metadata / method / layout"]
    C --> U{"Dependency thay đổi?"}
    U -- "Không" --> V["Code tiếp tục hợp lệ"]
    U -- "Có" --> I["Invalidate optimized code"]
    I --> G["Guard / safepoint / deopt"]
    G --> F["Generic hoặc baseline execution"]
~~~

### 5.1. Invalidation khác deoptimization

- **Invalidation:** đánh dấu code hoặc cache không còn được dùng cho các lần thực thi mới.
- **Deoptimization:** đưa một lần thực thi đang ở optimized code về trạng thái có thể tiếp tục bằng đường tổng quát.
- **Recompilation:** tạo lại optimized code dựa trên profile hoặc dependency mới.

Một runtime có thể invalidate code trước, rồi những frame đang chạy code đó deopt tại điểm an toàn. Một số runtime trì hoãn việc thu hồi code cho tới khi không còn thread nào thực thi nó.

### 5.2. Dependency tracking

Runtime có thể lưu dependency của optimized code:
 
~~~text
compiled_unit:
    code_version = 17
    depends_on:
        method_table_generation = 8
        object_layout_generation = 4
        cpu_feature_set = AVX2
~~~

Khi một generation thay đổi hoặc capability không còn hợp lệ, runtime so sánh metadata và quyết định code có thể tiếp tục hay phải invalidated. Đây là mô hình minh họa; hệ thống thực tế có thể dùng dependency graph, watchpoint, inline cache hoặc patchable guard.

## 6. Deoptimization point và safe point

Runtime không phải lúc nào cũng có thể rời optimized code ở bất kỳ instruction nào. Nó cần biết trạng thái tại điểm chuyển đổi và phải bảo đảm các thao tác đang dở không để lại trạng thái sai.

**Deoptimization point** là vị trí mà runtime có thể chuyển từ optimized execution sang trạng thái tổng quát đã được mô tả.

**Safe point** là điểm mà runtime có thể thực hiện một số công việc quản lý như garbage collection, thread coordination hoặc deoptimization theo quy tắc của hệ thống. Hai khái niệm có liên quan nhưng không phải lúc nào cũng đồng nhất.

Một runtime có thể:
 
- Chèn guard tại vị trí cần kiểm tra giả định.
- Chèn poll hoặc safepoint check trong loop.
- Ghi metadata tại call site.
- Giữ stack map mô tả register và stack values.
- Chuyển đổi tại exception/deopt exit được compiler tạo sẵn.

### 6.1. Vì sao cần điểm an toàn?

Giả sử optimized code đang cập nhật một cấu trúc dữ liệu. Nếu runtime chuyển sang generic path giữa lúc chỉ một phần invariant được cập nhật, generic code có thể quan sát trạng thái không hợp lệ.

Runtime cần chọn điểm mà:
 
- Các thao tác không thể bị chia cắt đã hoàn tất hoặc có semantics rõ.
- Register và stack state có thể được diễn giải.
- Side effect đã thực hiện được xác định.
- Lock và ownership vẫn đúng.
- Các thread khác không nhìn thấy trạng thái trung gian sai.

### 6.2. Deoptimization không đồng nghĩa rollback

Nếu optimized code đã ghi file, gửi message hoặc cập nhật dữ liệu bên ngoài, deoptimization không tự hoàn tác những side effect đó. Runtime phải tiếp tục từ trạng thái sau các side effect đã xảy ra, hoặc dùng transaction/compensation riêng nếu nghiệp vụ yêu cầu hoàn tác.

Đây là khác biệt quan trọng giữa chuyển đường thực thi và recovery của dữ liệu.

## 7. Reconstructing state: tái dựng trạng thái chương trình

Một JIT có thể tối ưu bằng cách xóa hoặc biến đổi biểu diễn của một số giá trị. Khi deopt, runtime cần khôi phục các giá trị logic mà interpreter hoặc baseline frame mong đợi.

Metadata có thể mô tả:
 
- Logical function/frame đang hoạt động.
- Program counter hoặc bytecode/source position tương ứng.
- Local variables và operand stack.
- Giá trị nằm trong register nào.
- Giá trị nằm trong stack slot nào.
- Hằng số có thể tái tạo.
- Biểu thức có thể tính lại (rematerialization).
- Object đã được scalar-replace cần materialize.
- Quan hệ giữa frame đã inline và logical call stack.

### 7.1. Register map và stack map

Compiler có thể lưu mapping từ giá trị logic sang vị trí vật lý:
 
~~~text
logical value       physical location
-------------------------------------
local_0             register R1
local_1             stack slot [SP + 24]
temporary_2         constant 10
object_field_a      rematerialize from scalar values
return_position     deopt metadata entry
~~~

Mapping này giúp runtime tái tạo frame sau khi optimized code dừng. Vị trí cụ thể thay đổi theo kiến trúc và compiler.

### 7.2. Rematerialization

Một giá trị đơn giản có thể được tính lại thay vì được lưu trong memory. Ví dụ một hằng số hoặc phép tính không có side effect có thể được tạo lại khi deopt.

Rematerialization giảm register pressure hoặc memory traffic trong optimized code, nhưng chỉ an toàn nếu biểu thức có thể tái tạo đúng tại thời điểm chuyển đổi và không phụ thuộc vào trạng thái đã thay đổi.

### 7.3. Materialization của object ảo

Compiler có thể loại bỏ allocation object bằng cách giữ các field như scalar values. Khi deopt, generic execution có thể cần object thật để tiếp tục.

Runtime khi đó materialize object:
 
1. Cấp phát object theo layout phù hợp.
2. Gán các field từ scalar values đã giữ.
3. Thiết lập reference và metadata cần thiết.
4. Đưa object vào frame hoặc heap theo semantics.
 
Không phải mọi optimized object đều cần materialize. Nếu generic continuation không cần object đó, runtime có thể không phải tạo lại.

### 7.4. Logical frames sau inlining

Compiler có thể inline hàm B vào hàm A. Machine stack khi đó không có frame B riêng, nhưng logical execution vẫn phải thể hiện B khi runtime tái dựng stack.

Metadata deopt có thể mô tả chuỗi logical frame và vị trí tiếp tục cho từng frame. Nhờ vậy, debugger, exception handler hoặc interpreter có thể tiếp tục với call stack phù hợp.

## 8. Ví dụ deoptimization do giả định kiểu dữ liệu

Giả sử runtime thường thấy một phép tính nhận hai số nguyên và đã tạo specialized code:
 
~~~text
specialized_add(a, b):
    guard a is integer
    guard b is integer
    return machine_integer_add(a, b)
~~~

Lần sau chương trình truyền một giá trị không thuộc representation đó:
 
~~~mermaid
sequenceDiagram
    participant C as Caller
    participant J as Optimized code
    participant R as Runtime
    participant G as Generic execution
    C->>J: add(value_a, value_b)
    J->>J: Guard type/representation
    J-->>R: Guard thất bại
    R->>R: Khôi phục logical frame và values
    R->>G: Tiếp tục phép cộng tổng quát
    G-->>C: Trả kết quả theo semantics chung
~~~

Generic path có thể xử lý số lớn, giá trị khác kiểu, overflow hoặc quy tắc chuyển đổi mà specialized path không hỗ trợ. Kết quả phải tương đương với semantics của chương trình, kể cả khi cách thực hiện khác nhau.

Điểm cốt lõi: guard thất bại làm thay đổi cách thực thi, không thay đổi ý nghĩa phép tính mà chương trình yêu cầu.

## 9. Tiered execution và fallback giữa các tầng

Một runtime có thể có nhiều tầng thực thi:
 
- Interpreter hoặc generic engine.
- Baseline compiler tạo mã nhanh với ít tối ưu.
- Optimizing compiler tạo mã chuyên biệt hơn dựa trên profile.
- Specialized code cho một số call site hoặc workload.

~~~mermaid
flowchart TD
    A["Bắt đầu thực thi"] --> I["Interpreter / generic tier"]
    I --> P["Thu thập profile"]
    P --> B["Baseline compiled tier"]
    B --> O["Optimizing tier"]
    O --> G{"Giả định còn hợp lệ?"}
    G -- "Có" --> F["Tiếp tục optimized code"]
    G -- "Không" --> D["Deoptimization"]
    D --> B
    D --> I
~~~

Sơ đồ chỉ minh họa một kiến trúc. Không phải runtime nào cũng có đủ các tier hoặc chuyển về đúng tier như hình. Một runtime có thể deopt về interpreter, baseline code hoặc generic native implementation.

### 9.1. Vì sao không luôn chạy mã tối ưu nhất?

Mã tối ưu sâu có thể tốn:
 
- Thời gian profiling.
- Thời gian compile.
- Memory cho code cache và metadata.
- Chi phí guard và dependency tracking.
- Chi phí deoptimization khi giả định sai.

Với đoạn code chạy ít lần, interpreter hoặc baseline code có thể nhanh hơn tổng thể vì không cần trả chi phí compile. Tiering giúp cân bằng startup latency với steady-state performance.

### 9.2. Fallback tier

Fallback không nhất thiết là interpreter. Nó có thể là:
 
- Baseline machine code.
- Generic implementation đã biên dịch.
- Scalar path thay cho SIMD.
- CPU implementation thay cho GPU implementation.
- Thuật toán tổng quát thay cho thuật toán chuyên biệt.
- Uncached lookup thay cho cached lookup.
- Code path có kiểm tra đầy đủ thay cho speculative fast path.

Điều quan trọng là fallback phải giữ đúng contract, dù hiệu năng hoặc mức chuyên biệt khác.

## 10. On-stack replacement và deoptimization

**On-stack replacement (OSR)** là kỹ thuật chuyển một lần thực thi đang ở giữa hàm hoặc loop sang một dạng code khác mà không cần chờ hàm kết thúc.

OSR thường được dùng để chuyển loop đang chạy trong interpreter/baseline sang optimized code sau khi runtime thu thập đủ profile.

Deoptimization có thể thực hiện chiều ngược lại: một loop đang chạy optimized code thoát về generic/baseline execution khi guard hoặc dependency không còn hợp lệ.

### 10.1. Chuyển tier tại loop

~~~text
loop:
    update state
    process next item
    check optimization / deopt condition
    continue
~~~

Khi OSR hoặc deopt xảy ra, runtime cần ánh xạ trạng thái loop:
 
- Chỉ số iteration.
- Local variables.
- Accumulator.
- Iterator hoặc cursor state.
- Exception/cleanup state.
- Vị trí tiếp tục trong loop.

Nếu ánh xạ sai, chương trình có thể bỏ qua hoặc xử lý lặp một iteration, gây sai kết quả.

### 10.2. OSR và deoptimization không giống nhau

- OSR chuyển từ dạng thực thi hiện tại sang code khác, thường để tăng tốc phần còn lại.
- Deoptimization rời một dạng code tối ưu vì assumption hoặc dependency không còn phù hợp.
 
Cả hai đều cần chuyển trạng thái giữa representation khác nhau, nhưng mục tiêu và hướng chuyển đổi khác nhau.

## 11. Fallback trong tối ưu phần cứng

Nguyên tắc fallback không chỉ xuất hiện trong JIT.

Một thư viện có thể có:
 
- SIMD implementation.
- GPU implementation.
- Hardware crypto acceleration.
- Vectorized database kernel.
- Compressed hoặc specialized decoder.
- Generic CPU implementation.

Ví dụ:
 
~~~text
initialize:
    detect CPU capabilities

process(buffer):
    if vector feature available
       and input length is suitable
       and alignment contract is met:
        vectorized_process(buffer)
    else:
        generic_process(buffer)
~~~

Nếu capability chỉ được kiểm tra một lần khi khởi động, runtime phải bảo đảm process không chuyển sang môi trường có capability khác trong suốt lifetime của code đó, hoặc phải có cơ chế kiểm tra lại khi context thay đổi.

### 11.1. Fallback phải giữ semantics

SIMD path và scalar path cần tạo cùng kết quả theo contract. Có thể khác về:
 
- Thứ tự phép toán.
- Rounding.
- Overflow.
- NaN handling.
- Alignment.
- Kích thước block.
- Error reporting.

Nếu phép toán floating-point có khác biệt do thứ tự tính toán, contract cần xác định mức sai số được chấp nhận. Không nên gọi hai path là tương đương nếu chúng có semantics khác mà không được tài liệu hóa.

### 11.2. Fallback khi accelerator mất kết nối

Một tác vụ GPU có thể thất bại vì device reset hoặc context bị mất. CPU fallback có thể xử lý lại công việc, nhưng cần biết:
 
- GPU đã thực hiện một phần chưa?
- Buffer nào còn đang được device sử dụng?
- Completion event đã được nhận chưa?
- Có thể retry mà không lặp side effect không?
- Output dở dang cần được loại bỏ hay xác minh?

Đây là vấn đề lifecycle và recovery của tài nguyên, ngoài việc chọn implementation thay thế.

## 12. Fallback trong cache và specialized lookup

Cache hoặc inline cache có thể lưu kết quả lookup để tránh tìm kiếm tổng quát mỗi lần.

Ví dụ:
 
~~~text
if cache key matches current object shape:
    use cached target
else:
    perform generic lookup
    update cache if policy allows
~~~

Khi cache không khớp, generic lookup bảo đảm vẫn tìm đúng kết quả. Cache miss không phải lỗi; nó là trường hợp bình thường cần được xử lý đúng.

### 12.1. Monomorphic, polymorphic và megamorphic behavior

Một call site có thể:
 
- Thường chỉ gặp một target.
- Gặp một số ít target.
- Gặp nhiều target đa dạng.

Runtime có thể dùng specialization tương ứng. Nếu call site trở nên quá đa dạng, optimized monomorphic code có thể bị invalidated hoặc chuyển sang lookup tổng quát hơn.

### 12.2. Cache invalidation

Khi dependency thay đổi, cache entry cũ có thể không còn hợp lệ. Runtime cần:
 
- Xác định entry phụ thuộc vào dữ liệu nào.
- Invalidate hoặc cập nhật entry.
- Bảo đảm thread khác không tiếp tục dùng entry stale.
- Có fallback nếu cache bị bỏ.
 
Cache invalidation không nhất thiết yêu cầu deopt toàn bộ hàm. Runtime có thể chỉ bỏ cache entry và dùng generic lookup cho call site đó.

## 13. Khi nào fallback là lựa chọn về hiệu năng?

Có trường hợp optimized path vẫn đúng nhưng không còn nhanh:
 
- Input quá nhỏ để vectorization có lợi.
- Batch quá ít để amortize overhead.
- Cache hit rate giảm.
- Branch prediction kém.
- Dữ liệu không còn locality tốt.
- GPU transfer overhead lớn hơn lợi ích tính toán.
- Code specialization làm tăng instruction cache pressure.

Runtime hoặc thư viện có thể chọn generic path dựa trên kích thước, profile hoặc telemetry.

### 13.1. Không tối ưu quá mức

Một specialization có thể giúp workload A nhưng làm workload B chậm hơn. Quá nhiều specialization còn làm tăng code size và instruction cache pressure.

Một chiến lược tốt có thể:
 
- Giữ generic path đơn giản và ổn định.
- Chỉ tạo specialization khi có bằng chứng profile.
- Đặt guard rõ ràng.
- Đo tần suất fallback.
- Loại bỏ specialization ít được dùng.
- Hạn chế số biến thể đồng thời.

## 14. Deoptimization storm và optimization thrashing

Nếu runtime liên tục tối ưu rồi deopt rồi tối ưu lại, nó có thể rơi vào trạng thái **thrashing**.

Ví dụ:
 
1. Profile cho thấy kiểu A chiếm đa số.
2. Runtime compile code chuyên biệt cho A.
3. Workload đổi sang kiểu B, guard thất bại.
4. Runtime deopt và profile lại.
5. Profile tạm thời nghiêng về B, runtime compile specialization B.
6. Workload lại đổi về A.

Kết quả là tốn compile time, code cache và transition overhead nhưng không thu được lợi ích ổn định.

### 14.1. Giảm thrashing

Một số kỹ thuật:
 
- **Hysteresis:** yêu cầu ngưỡng rõ ràng trước khi đổi tier.
- **Cooldown:** không compile lại ngay sau một lần deopt.
- **Profile window:** dùng cửa sổ đo đủ dài để giảm phản ứng với biến động ngắn.
- **Polymorphic specialization:** hỗ trợ một số dạng input phổ biến thay vì chỉ một dạng.
- **Generic fallback:** dùng generic path khi workload quá đa dạng.
- **Deopt reason tracking:** phân biệt guard fail, invalidation và các nguyên nhân khác.

Không nên dùng một ngưỡng cố định cho mọi workload. Chính sách cần dựa trên chi phí compile, chi phí fallback và tính biến động của dữ liệu.

## 15. Deoptimization và exception/error là các cơ chế khác nhau

Một guard failure có thể được xử lý bằng deoptimization mà không phải báo lỗi cho người dùng. Ngược lại, một exception hoặc error có thể xảy ra ngay trong generic path mà không liên quan đến deoptimization.

| Tình huống | Mục tiêu | Kết quả |
| --- | --- | --- |
| Guard failure | Rời specialized code vì assumption sai | Tiếp tục ở generic/baseline path |
| Code invalidation | Ngừng dùng code phụ thuộc đã stale | Code mới hoặc generic path được dùng |
| Exception | Biểu diễn một điều kiện lỗi theo semantics chương trình | Handler hoặc error propagation |
| Cancellation | Dừng công việc theo yêu cầu | Cleanup và kết thúc theo cancellation contract |
| Rollback | Hoàn tác thay đổi trong transaction | Trạng thái trước commit được khôi phục nếu hỗ trợ |
| Process crash | Process không còn tiếp tục thực thi | Supervisor/recovery có thể khởi động lại |

Không nên bắt một exception thông thường rồi gọi đó là deoptimization. Deoptimization là chuyển đổi representation/thực thi; exception là luồng điều khiển hoặc kết quả lỗi theo semantics của chương trình.

## 16. Side effect và tính đúng đắn khi chuyển đường thực thi

Deoptimization phải bảo đảm chương trình không mất hoặc lặp side effect.

Giả sử optimized code thực hiện:
 
1. Tính toán giá trị.
2. Ghi một record.
3. Gọi một service ngoài.
4. Tiếp tục tính toán.
5. Guard thất bại.
 
Runtime không thể quay lại generic path trước bước 1 rồi thực hiện lại toàn bộ nếu điều đó khiến record hoặc service call bị lặp.

Runtime cần biết program position và side effect nào đã hoàn tất để tiếp tục từ điểm tương đương. Với JIT, metadata và deopt point giúp ánh xạ machine state về logical state. Với hệ thống distributed hoặc hardware fallback, có thể cần operation ID, transaction hoặc idempotency.

### 16.1. Deopt không phải restart function

Restart toàn bộ hàm từ đầu thường không tương đương với deoptimization. Hàm có thể đã:
 
- Cập nhật state.
- Tiêu thụ input stream.
- Gửi message.
- Tăng counter.
- Cấp phát resource.
- Thay đổi trạng thái thiết bị.

Chỉ tiếp tục từ một logical point hợp lệ mới bảo toàn semantics, trừ khi hàm được thiết kế rõ để retry idempotent từ đầu.

## 17. Concurrency và code invalidation

Một runtime đa luồng có thể có nhiều thread đang thực thi cùng một optimized code version khi dependency bị invalidated.

Runtime phải bảo đảm:
 
- Thread mới không bắt đầu dùng code đã invalidated.
- Thread đang chạy có thể tiếp tục tới safe point hoặc deopt theo policy.
- Code memory không bị thu hồi khi thread vẫn có thể nhảy tới đó.
- Metadata deopt còn tồn tại cho tới khi mọi frame liên quan đã rời code.
- Dependency generation được quan sát nhất quán.
 
### 17.1. Safepoint coordination

Một số runtime yêu cầu thread đi qua safepoint hoặc poll trước khi thực hiện invalidation/deoptimization toàn cục. Thread có thể phải tạm dừng tại vị trí mà runtime biết cách quan sát trạng thái.

Một số runtime dùng guard patching, epoch hoặc cơ chế khác để tránh dừng toàn bộ process. Cơ chế cụ thể phụ thuộc thiết kế runtime và kiến trúc.

### 17.2. Code cache reclamation

Sau khi optimized code bị invalidated, không phải lúc nào runtime cũng có thể giải phóng vùng nhớ code ngay. Một thread có thể đang ở trong code đó hoặc giữ return address trỏ vào đó.

Runtime có thể trì hoãn reclamation cho tới khi:
 
- Không còn active frame tham chiếu code.
- Các thread đã đi qua grace period.
- Reference count hoặc epoch cho thấy code không còn được dùng.
- Callback/function pointer liên quan đã được unregister.

Giải phóng code quá sớm có thể khiến thread nhảy tới vùng nhớ không còn hợp lệ.

## 18. Profile-guided reoptimization

Sau khi deopt, runtime có thể tiếp tục thu thập profile và quyết định tối ưu lại.

Quy trình có thể là:
 
1. Deopt do guard thất bại.
2. Ghi nhận nguyên nhân và input shape mới.
3. Chạy generic/baseline path.
4. Thu thập profile thêm.
5. Xác định có specialization phù hợp hay không.
6. Compile một phiên bản mới hoặc giữ generic path.
 
~~~mermaid
flowchart TD
    A["Optimized code"] --> B["Guard failure"]
    B --> C["Deopt to generic tier"]
    C --> D["Collect updated profile"]
    D --> E{"Có pattern ổn định và có lợi?"}
    E -- "Có" --> F["Compile new specialization"]
    E -- "Không" --> G["Giữ generic / baseline path"]
    F --> H["Chạy code version mới"]
    G --> I["Tiếp tục tổng quát"]
~~~

### 18.1. Không phải deopt nào cũng cần recompile

Nếu input đa dạng hoặc specialization không đem lại lợi ích, runtime có thể giữ generic code. Recompile chỉ vì một lần guard fail có thể tạo thêm overhead và thrashing.

### 18.2. Code version và generation

Một runtime có thể gắn generation/version cho optimized code. Khi compile phiên bản mới, runtime cập nhật code pointer hoặc entry point cho lần gọi mới. Các frame cũ có thể tiếp tục tới điểm an toàn hoặc deopt, tùy chính sách.

Quản lý version giúp tránh nhầm code cũ với code mới và hỗ trợ diagnostics.

## 19. Debugging và observability

Deoptimization có thể là hành vi bình thường. Vì vậy cần đo cả số lần xảy ra lẫn nguyên nhân.

Các metric hữu ích:
 
- Số lần compile theo tier.
- Số lần deoptimization.
- Deopt count theo function/call site.
- Guard failure count theo loại.
- Invalidation count theo dependency.
- Thời gian compile.
- Thời gian chạy generic sau deopt.
- Số lần reoptimization.
- Code cache size và số code version còn sống.
- Fallback frequency cho SIMD/GPU/cache path.
- Latency trước và sau khi fallback.
 
### 19.1. Deoptimization reason

Nên phân loại nguyên nhân:
 
- Type/representation mismatch.
- Shape/layout mismatch.
- Bounds hoặc guard failure.
- Dependency invalidation.
- Hardware capability mismatch.
- Code version stale.
- Resource pressure.
- Profile-based downgrade.
 
Nếu chỉ có một counter tổng, khó phân biệt runtime đang phản ứng đúng với workload hay đang có lỗi dependency hoặc guard.

### 19.2. Source position và logical stack

Khi deopt, runtime có thể ghi nhận:
 
- Function hoặc code unit.
- Source/bytecode position.
- Logical inline frames.
- Guard ID.
- Dependency generation.
- Tier trước và sau chuyển đổi.
- Thread/task ID.
 
Thông tin này giúp liên kết event deopt với profile, trace và lỗi ứng dụng. Không nên log toàn bộ giá trị dữ liệu nhạy cảm chỉ để chẩn đoán.

## 20. Đo hiệu năng trước và sau fallback

Một deoptimization có thể tăng latency tức thời vì phải tái dựng frame hoặc chuyển tier. Nhưng nếu optimized code không còn phù hợp, generic path có thể nhanh hơn trong dài hạn.

Cần so sánh:
 
- Compile cost.
- Warmup time.
- Steady-state latency.
- Deopt transition cost.
- Generic fallback latency.
- Reoptimization cost.
- Memory/code cache overhead.
- Tail latency khi workload đổi.
 
### 20.1. Không đánh giá bằng deopt count đơn lẻ

Nhiều deopt không nhất thiết là xấu. Một runtime có thể deopt một lần khi workload đổi rồi chọn được generic path tốt hơn. Ngược lại, chỉ một deopt có thể gây latency spike lớn trong một request quan trọng.

Cần đo tác động lên user-visible latency, throughput và tài nguyên, không chỉ đếm số event.

### 20.2. Benchmark phải có nhiều pha

Một benchmark phù hợp có thể gồm:
 
1. Cold start.
2. Warmup và profile collection.
3. Steady-state workload.
4. Workload shift làm guard thất bại.
5. Generic fallback period.
6. Reoptimization nếu có.
7. Recovery hoặc restart nếu dependency thay đổi.
 
Chỉ đo steady-state của optimized path có thể bỏ qua chi phí chuyển đổi và hành vi khi input thay đổi.

## 21. Thiết kế generic fallback đáng tin cậy

Generic path là nền tảng để hệ thống có thể xử lý các trường hợp mà fast path không bao phủ.

Một generic implementation tốt nên:
 
- Đúng theo semantics của API.
- Xử lý toàn bộ miền input được hỗ trợ.
- Kiểm tra bounds và representation.
- Có error behavior rõ ràng.
- Không phụ thuộc vào assumption riêng của optimized path.
- Có thể được kiểm thử độc lập.
- Có hiệu năng đủ chấp nhận được khi dùng lâu dài.
 
Không nên xem generic path là mã tạm hoặc đường ít được kiểm thử. Nếu optimized path bị invalidated thường xuyên, generic path có thể trở thành đường thực thi chính.

### 21.1. Contract giữa optimized và generic path

Cả hai đường phải thống nhất:
 
- Input domain.
- Output semantics.
- Error conditions.
- Side effects.
- Ordering.
- Resource ownership.
- Cancellation behavior.
- Thread safety.
- Numerical precision nếu liên quan.
 
Nếu optimized path có hành vi khác, cần xác định đó là một optimization hợp lệ theo contract hay một bug.

### 21.2. Differential testing

Có thể chạy cùng input qua generic path và optimized path trong test để so sánh kết quả:
 
~~~text
for each test_input:
    expected = generic_implementation(test_input)
    actual = optimized_implementation(test_input)
    assert equivalent(expected, actual)
~~~

So sánh cần tính tới semantics như floating-point tolerance, ordering không xác định hoặc side effect. Không nên chạy hai path đồng thời trên cùng external resource nếu thao tác không idempotent.

## 22. Các chiến lược fallback thường gặp

| Chiến lược | Cách chuyển | Ví dụ |
| --- | --- | --- |
| Guarded fast path | Kiểm tra điều kiện trước, nếu sai đi generic | Kiểu dữ liệu, bounds |
| Deoptimization | Khôi phục logical state và tiếp tục ở tier khác | JIT speculative code |
| Code invalidation | Ngừng dùng code phụ thuộc stale | Method/layout version thay đổi |
| Tier downgrade | Chuyển sang compiler tier ít tối ưu hơn | Optimizing code về baseline |
| Capability dispatch | Chọn implementation theo phần cứng | SIMD hoặc crypto acceleration |
| Cache fallback | Lookup tổng quát khi cache miss/stale | Inline cache hoặc memoization |
| Algorithm fallback | Dùng thuật toán tổng quát khi special case không áp dụng | Specialized sort/search |
| Device fallback | Chuyển sang CPU hoặc thiết bị khác | GPU context unavailable |
| Resource fallback | Dùng đường ít tốn tài nguyên hơn | Giảm parallelism hoặc bỏ cache |
 
Các chiến lược này có thể kết hợp. Ví dụ, guard thất bại làm JIT deopt; generic path sau đó có thể dùng một thuật toán scalar đã chọn theo capability.

## 23. Chẩn đoán các vấn đề thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Deopt xảy ra liên tục | Input shape thay đổi hoặc guard quá chuyên biệt | Phân tích deopt reason và profile theo call site |
| Startup chậm | Compile quá sớm hoặc quá nhiều code | Đo cold start, compile time và tier thresholds |
| Latency spike khi workload đổi | Deopt transition hoặc compile đồng thời | Trace transition, safepoint và compile activity |
| Generic path chậm bất thường | Fallback ít được tối ưu hoặc có overhead không cần thiết | Benchmark generic path độc lập |
| Optimized code dùng dữ liệu sai | Guard thiếu hoặc dependency không được theo dõi | Kiểm tra assumption và invalidation coverage |
| Crash khi module thay đổi | Code cũ còn dùng symbol/layout đã stale | Kiểm tra dependency tracking và active frame |
| Crash sau khi unload code | Code cache/module bị thu hồi khi còn reference | Kiểm tra code lifetime và in-flight call |
| Kết quả bị lặp sau deopt | Continuation sai hoặc side effect bị thực hiện lại | Kiểm tra deopt metadata và logical program position |
| Recompile liên tục | Optimization thrashing | Kiểm tra profile window, hysteresis và cooldown |
| SIMD path sai trên một CPU | Capability detection hoặc alignment guard sai | Kiểm tra feature dispatch và test target |
| GPU fallback trả dữ liệu thiếu | Device operation chưa hoàn tất hoặc buffer lifetime sai | Kiểm tra completion, cancellation và output state |
| Cache stale vẫn được dùng | Invalidation không đồng bộ | Kiểm tra generation, synchronization và cache publication |

### 23.1. Quy trình điều tra

1. Xác định optimized path hoặc tier nào đang chạy.
2. Ghi nhận guard/dependency nào dẫn tới fallback.
3. Xác định logical state và side effect tại thời điểm chuyển.
4. So sánh kết quả với generic implementation.
5. Kiểm tra code version và dependency generation.
6. Đo transition cost và generic path performance.
7. Kiểm tra concurrency, code lifetime và cleanup.
8. Quyết định giữ generic path, điều chỉnh guard hay reoptimize.

## 24. Những ngộ nhận thường gặp

**“Deoptimization là một exception.”** Không. Deoptimization là chuyển đổi representation/thực thi; nó có thể diễn ra bình thường và không báo lỗi cho caller.

**“Hủy tối ưu nghĩa là chương trình chạy lại từ đầu.”** Không. JIT deoptimization thường tái dựng logical state và tiếp tục từ vị trí tương đương để tránh lặp side effect.

**“Generic path luôn là interpreter.”** Không. Nó có thể là baseline code, scalar implementation, generic algorithm hoặc implementation dự phòng khác.

**“Guard failure có nghĩa chương trình sai.”** Không. Guard được thiết kế để phát hiện khi giả định của fast path không còn đúng.

**“Profile cho thấy điều kiện luôn đúng nên có thể bỏ guard.”** Không. Profile không bảo đảm input tương lai; bỏ guard có thể phá tính đúng đắn hoặc an toàn bộ nhớ.

**“Invalidation và deoptimization là một việc.”** Không. Invalidation làm code không còn phù hợp cho sử dụng; deoptimization chuyển các lần thực thi đang ở code đó sang trạng thái khác.

**“Deoptimization rollback các side effect.”** Không. Side effect đã xảy ra vẫn tồn tại; deopt phải tiếp tục từ trạng thái sau chúng.

**“Mọi guard failure đều cần compile lại.”** Không. Generic path có thể phù hợp hơn nếu workload đa dạng hoặc specialization không còn lợi ích.

**“Nhiều deopt luôn chứng minh runtime có bug.”** Không. Deopt có thể là phản ứng đúng khi input hoặc dependency thay đổi; cần xem nguyên nhân và chi phí.

**“Process hoặc thread khác có thể dùng code đã invalidated vì nó vẫn nằm trong memory.”** Không nên giả định như vậy. Code validity và code memory lifetime là hai vấn đề riêng; runtime phải kiểm soát cả hai.

**“Fallback tự động bảo đảm cùng kết quả.”** Không. Các implementation phải được thiết kế và kiểm thử để giữ semantics, bao gồm side effect và error behavior.

**“Deopt thành công nghĩa workload sẽ nhanh hơn.”** Không. Deopt ưu tiên tính đúng hoặc khả năng tiếp tục; hiệu năng sau chuyển đổi cần được đo riêng.

## 25. Câu hỏi tự kiểm tra

**Tình huống 1.** Runtime đã chuyên biệt hóa một phép toán cho integer, nhưng lần gọi mới nhận một representation khác. Guard thất bại. Điều gì nên xảy ra?

Runtime rời fast path và xử lý bằng generic path hoặc deopt sang tier có thể hỗ trợ representation mới. Kết quả phải tuân theo semantics chung của phép toán.

**Tình huống 2.** Một optimized function đã inline nhiều hàm và giữ local values trong register. Vì sao không thể chỉ nhảy về interpreter entry point?

Interpreter cần logical call stack, local values và program position. Runtime phải dùng deopt metadata để tái dựng các frame và giá trị tương đương.

**Tình huống 3.** Dependency của optimized code bị invalidated khi một thread khác đang chạy code đó. Runtime cần bảo đảm điều gì?

Không cho execution mới bắt đầu dùng code stale; thread đang chạy phải rời code tại điểm an toàn hoặc theo protocol; metadata và code memory phải còn sống cho tới khi không còn active reference.

**Tình huống 4.** Một SIMD implementation không hỗ trợ alignment của buffer hiện tại. Có nên báo lỗi ngay không?

Nếu contract hỗ trợ mọi alignment qua generic path, runtime nên chuyển sang scalar/generic implementation. Chỉ báo lỗi nếu alignment là điều kiện bắt buộc của API.

**Tình huống 5.** Deopt xảy ra sau khi optimized code đã gửi một message ra ngoài. Có nên chạy lại hàm từ đầu không?

Không, trừ khi operation được thiết kế idempotent và retry từ đầu là hợp lệ. Deopt phải tiếp tục từ logical state sau side effect đã xảy ra.

**Tình huống 6.** Một call site thay đổi target liên tục và optimized code bị deopt nhiều lần. Có những hướng xử lý nào?

Thu thập profile dài hơn, dùng specialization hỗ trợ nhiều target, áp dụng hysteresis/cooldown hoặc giữ generic lookup nếu workload quá đa dạng.

**Tình huống 7.** Vì sao invalidated code chưa thể bị giải phóng ngay?

Có thể còn thread đang chạy trong code, return address hoặc callback còn tham chiếu tới code đó. Runtime phải đợi active reference kết thúc trước khi thu hồi memory.

**Tình huống 8.** Generic path trả kết quả khác optimized path ở một input hợp lệ. Điều đó cho thấy điều gì?

Có thể optimized path vi phạm semantics hoặc generic path có bug. Cần kiểm tra contract, guard, numerical rules và chạy differential test để xác định implementation sai.

## Tổng kết

Hủy tối ưu là cơ chế giúp runtime rời một đường thực thi chuyên biệt khi giả định hoặc dependency không còn phù hợp. Trong JIT, deoptimization có thể cần guard, safe point, metadata, stack map và state reconstruction để tiếp tục ở interpreter hoặc baseline tier mà không mất hay lặp side effect. Trong các hệ thống khác, fallback có thể đơn giản là chọn scalar path, generic algorithm, cache lookup hoặc CPU implementation.

Generic path phải giữ đúng semantics và đủ đáng tin để trở thành đường thực thi lâu dài. Runtime cần theo dõi invalidation, quản lý code lifetime trong môi trường đồng thời, đo chi phí chuyển đổi và tránh optimization thrashing. **Tối ưu chỉ an toàn khi luôn có cách xác định lúc nào giả định còn đúng và một đường tiếp tục hợp lệ khi giả định không còn đúng.**
