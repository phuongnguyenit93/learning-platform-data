# Chuyên biệt hóa dựa trên thông tin thực tế và kiểm tra giả định

Runtime có thể tối ưu mã dựa trên những gì nó quan sát được khi chương trình chạy. Ví dụ, một điểm gọi hàm thường xuyên nhận cùng một loại đối tượng; một nhánh gần như luôn đi theo một hướng; một vòng lặp thường xử lý mảng có cùng kiểu phần tử; hoặc một module thường được gọi với một tập tham số ổn định. Những quan sát này giúp hệ thống tạo đường thực thi chuyên biệt cho trường hợp phổ biến.

Tuy nhiên, dữ liệu đã quan sát chỉ mô tả quá khứ hoặc workload hiện tại. Nó không bảo đảm lần gọi tiếp theo vẫn có cùng kiểu, giá trị hay trạng thái. Vì vậy, tối ưu hóa dựa trên thông tin thực tế cần đi cùng **kiểm tra giả định** (*guard*). Nếu điều kiện còn đúng, runtime dùng đường mã nhanh; nếu điều kiện không còn đúng, nó chuyển sang đường tổng quát hoặc phục hồi trạng thái để tiếp tục thực thi an toàn.

Cách tiếp cận này xuất hiện trong JIT compiler, runtime có profiling, hệ thống tối ưu theo feedback và cả quy trình build sử dụng profile từ lần chạy trước. Nó giúp cải thiện hiệu năng mà vẫn giữ semantics của chương trình, miễn là mọi giả định được kiểm tra, theo dõi và vô hiệu hóa đúng lúc.

Bài học thuộc chương **Tối ưu mã** của **RUNTIME_FUNDAMENTALS**: tìm hiểu runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Trọng tâm là cách runtime thu thập thông tin thực tế, chuyên biệt hóa đường thực thi và kiểm tra giả định để bảo đảm chương trình vẫn đúng khi dữ liệu hoặc trạng thái thay đổi.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích specialization và lý do thông tin quan sát được có thể giúp tối ưu mã.
2. Phân biệt profiling, feedback-directed optimization, profile-guided optimization và speculative optimization.
3. Nhận diện các loại feedback như type, call-site, branch, value range và object shape.
4. Giải thích monomorphic, polymorphic và megamorphic call site.
5. Mô tả guard và cách guard bảo vệ một đường mã chuyên biệt.
6. Phân biệt fast path, generic path, deoptimization và invalidation.
7. Giải thích inline cache, dependency tracking và assumption lifetime.
8. Mô tả vai trò của warmup, representative workload và profile drift.
9. Đánh giá chi phí profiling, code specialization, guard và deoptimization.
10. Thiết kế phép đo và kiểm thử để xác nhận tối ưu hóa vừa nhanh vừa giữ nguyên semantics.

## 1. Specialization là gì?

**Specialization** là tạo hoặc chọn một đường thực thi tối ưu cho một trường hợp đã biết hoặc thường gặp. Thay vì xử lý mọi khả năng bằng cùng một đoạn mã tổng quát, runtime dùng thông tin về đầu vào, kiểu dữ liệu, trạng thái hoặc môi trường để rút gọn công việc.

Ví dụ:
- Một điểm gọi thường nhận đối tượng cùng một kiểu cụ thể.
- Một hàm thường được gọi với kích thước buffer nằm trong một khoảng nhỏ.
- Một nhánh điều kiện gần như luôn đúng trong workload đã quan sát.
- Một vòng lặp thường xử lý phần tử có layout ổn định.
- Một method dispatch thường trỏ tới cùng implementation.
- Một thao tác thường chạy trên CPU có tập instruction feature đã xác định.

### 1.1. Đường tổng quát và đường chuyên biệt

Đường tổng quát phải xử lý nhiều trường hợp. Đường chuyên biệt có thể bỏ bớt tra cứu hoặc kiểm tra lặp lại khi một số điều kiện đã được xác minh.

```mermaid
flowchart TD
    A["Lời gọi / dữ liệu đầu vào"] --> B{"Guard: giả định còn đúng?"}
    B -->|Đúng| C["Specialized fast path"]
    B -->|Sai| D["Generic path / fallback"]
    C --> E["Kết quả theo semantics chung"]
    D --> E
```

Ví dụ, nếu một điểm gọi chỉ gặp một loại đối tượng, runtime có thể kiểm tra type một lần rồi gọi trực tiếp implementation tương ứng. Khi gặp type khác, nó chuyển về cơ chế dispatch tổng quát.

### 1.2. Specialization không được thay đổi kết quả

Tối ưu hóa phải bảo toàn hành vi được chương trình cam kết. Nó có thể thay đổi:
- Số bước thực hiện.
- Cách tra cứu method.
- Cách bố trí instruction.
- Việc dùng cache hoặc code đã biên dịch.
- Đường đi cho trường hợp phổ biến.

Nó không được tùy tiện thay đổi kết quả, thứ tự side effect, lỗi quan sát được hoặc quy tắc đồng bộ mà chương trình phụ thuộc.

### 1.3. Chuyên biệt hóa khác với hard-code

Hard-code giả định một trường hợp luôn xảy ra và thường không có cơ chế xử lý khi giả định sai. Specialization đúng nghĩa đi kèm điều kiện áp dụng và fallback/deoptimization.

Ví dụ, “mọi đối tượng tại call site này đều là Type A” là một quan sát. Runtime có thể tối ưu cho Type A nhưng phải kiểm tra type trước khi dùng đường đó.

## 2. Profiling và nguồn thông tin thực tế

**Profiling** là thu thập thông tin về hành vi thực thi. Thông tin này có thể được dùng ngay trong runtime hoặc lưu lại để tối ưu ở lần build tiếp theo.

### 2.1. Các loại feedback

| Loại feedback | Điều được quan sát | Có thể hỗ trợ tối ưu |
| --- | --- | --- |
| Type feedback | Kiểu thực tế xuất hiện tại một điểm truy cập hoặc gọi. | Inline, direct dispatch, layout specialization. |
| Call-site feedback | Số lượng và tần suất implementation được gọi. | Monomorphic/polymorphic inline cache. |
| Branch feedback | Tần suất mỗi nhánh được chọn. | Branch layout, code placement, prediction hints. |
| Value-range feedback | Khoảng giá trị, kích thước hoặc miền dữ liệu thường gặp. | Bounds simplification, specialized loop. |
| Shape/layout feedback | Cấu trúc object hoặc schema thường gặp. | Field access specialization. |
| Allocation feedback | Loại và tần suất cấp phát. | Allocation fast path, object layout tuning. |
| Hotness feedback | Function, loop hoặc call site chạy nhiều. | JIT compilation, inlining, optimization budget. |
| CPU/environment feedback | Instruction feature, số core, memory topology hoặc runtime capability. | Chọn code variant phù hợp môi trường. |

Feedback không nhất thiết phải thu thập tất cả. Runtime cần cân bằng giá trị thông tin với chi phí instrumentation, lưu trữ và phân tích.

### 2.2. Instrumentation

Instrumentation thêm bộ đếm hoặc ghi nhận sự kiện vào đường thực thi:
- Tăng counter khi một nhánh được đi qua.
- Ghi type ID tại call site.
- Đếm số lần function được gọi.
- Theo dõi phân bố kích thước input.
- Ghi nhận cache hit/miss.

Ưu điểm là có thể thu thập thông tin chính xác theo vị trí. Nhược điểm là instrumentation làm thay đổi thời gian chạy, tăng memory và có thể ảnh hưởng concurrency.

### 2.3. Sampling

Sampling quan sát trạng thái chương trình theo những khoảng lấy mẫu thay vì ghi mọi sự kiện. Ví dụ profiler định kỳ lấy stack sample để xác định function nóng.

Sampling thường có overhead thấp hơn instrumentation dày đặc nhưng có thể bỏ sót hành vi ngắn hoặc hiếm. Kết quả là ước lượng thống kê, không phải bản ghi đầy đủ mọi lần thực thi.

### 2.4. Feedback tại runtime và feedback từ lần chạy trước

- **Runtime feedback:** thu thập trong tiến trình hiện tại; JIT hoặc adaptive runtime có thể dùng ngay.
- **Profile từ lần chạy trước:** lưu thông tin từ một workload rồi dùng trong build hoặc lần chạy sau.
- **Static analysis:** suy luận từ mã và cấu trúc mà không cần quan sát workload thực tế.
- **Hybrid:** kết hợp phân tích tĩnh với feedback runtime.

Profile từ lần chạy trước có thể giúp AOT compiler bố trí code hoặc tối ưu branch. JIT có thể dùng feedback trong process hiện tại để tạo code chuyên biệt. Hai cách khác nhau về thời điểm và cách xử lý khi profile không còn đại diện.

## 3. Feedback theo kiểu và call site

Type feedback là một nguồn quan trọng cho specialization vì nó cho biết loại dữ liệu hoặc đối tượng thực tế xuất hiện tại một vị trí cụ thể.

### 3.1. Monomorphic call site

Một call site là **monomorphic** khi nó chỉ quan sát một implementation/type trong workload được theo dõi.

Runtime có thể:
1. Ghi nhận type/implementation đã gặp.
2. Kiểm tra type tại lần gọi tiếp theo.
3. Gọi trực tiếp implementation đã biết nếu guard đúng.
4. Chuyển sang generic dispatch nếu guard sai.

### 3.2. Polymorphic call site

Một call site là **polymorphic** khi thường gặp một số ít type/implementation. Runtime có thể giữ nhiều nhánh guard:
- Nếu type A thì gọi implementation A.
- Nếu type B thì gọi implementation B.
- Trường hợp khác dùng generic dispatch.

Số nhánh chuyên biệt cần được giới hạn vì quá nhiều guard có thể làm code lớn và tăng chi phí kiểm tra.

### 3.3. Megamorphic call site

Một call site là **megamorphic** khi gặp quá nhiều type hoặc implementation khác nhau. Lúc đó inline cache nhiều nhánh có thể không còn hiệu quả. Runtime có thể dùng lookup tổng quát hoặc một cache khác phù hợp hơn.

Các ngưỡng monomorphic/polymorphic/megamorphic là quyết định triển khai, không phải con số cố định chung cho mọi runtime.

```mermaid
flowchart TD
    A["Quan sát call site"] --> B{"Số type/implementation"}
    B -->|"Một"| C["Monomorphic"]
    B -->|"Một vài"| D["Polymorphic"]
    B -->|"Nhiều"| E["Megamorphic"]
    C --> F["Guard + direct call"]
    D --> G["Một số guard + fallback"]
    E --> H["Generic lookup / shared cache"]
```

### 3.4. Inline cache

**Inline cache (IC)** lưu kết quả tra cứu gần đây tại call site để giảm chi phí dispatch lặp lại.

Một IC có thể:
- Ghi type đã thấy và target tương ứng.
- Kiểm tra type trước khi dùng target.
- Mở rộng thành nhiều cặp type-target.
- Chuyển sang trạng thái megamorphic khi có quá nhiều loại.
- Bị invalidated khi type/module relation thay đổi.

Inline cache không có nghĩa cache kết quả của hàm. Nó thường cache thông tin để tìm implementation hoặc xử lý một thao tác nhanh hơn.

### 3.5. Type feedback có thể lỗi thời

Workload ban đầu có thể chỉ dùng Type A, nhưng sau đó plugin mới hoặc dữ liệu mới đưa Type B vào. Runtime không được xem feedback cũ là chân lý. Guard và cơ chế cập nhật IC giúp nhận diện thay đổi.

## 4. Branch và value feedback

Không chỉ kiểu dữ liệu mới có thể được chuyên biệt hóa. Runtime hoặc compiler có thể dùng phân bố nhánh và miền giá trị để chọn code layout hoặc tạo fast path.

### 4.1. Branch probability

Nếu một nhánh được chọn gần như mọi lần, compiler có thể:
- Đặt nhánh phổ biến trên đường fall-through.
- Sắp xếp block để giảm jump.
- Tối ưu instruction layout.
- Tạo fast path cho điều kiện phổ biến.

Tuy nhiên, nhánh hiếm vẫn phải có hành vi đúng. Branch probability là thông tin hiệu năng, không phải điều kiện đúng/sai của semantics.

### 4.2. Value range

Nếu profiler quan sát rằng độ dài buffer thường nhỏ hơn một ngưỡng, compiler có thể tạo đường nhanh cho kích thước đó. Guard xác minh độ dài hiện tại nằm trong miền đã giả định.

Ví dụ khái niệm:

```text
if length <= SMALL_LIMIT:
    process_small_buffer_fast(data, length)
else:
    process_general_buffer(data, length)
```

Đường nhanh và đường tổng quát phải cho cùng kết quả theo hợp đồng. Guard không được bỏ qua overflow, bounds hoặc validation cần thiết.

### 4.3. Shape feedback

Một số runtime quan sát object shape hoặc layout:
- Tập field hiện có.
- Offset của field.
- Cách property được lưu.
- Kiểu hoặc representation thường gặp.

Nếu shape ổn định, field access có thể được rút gọn thành load từ offset đã biết sau khi kiểm tra shape/version.

Khi object thêm field, đổi representation hoặc đi qua transition khác, shape guard phải thất bại hoặc cache phải được cập nhật.

### 4.4. Feedback không đại diện cho mọi dữ liệu

Nếu profile chỉ thu thập trên input nhỏ, tối ưu value-range có thể không phù hợp khi production nhận input lớn. Profile cần bao phủ các nhóm dữ liệu và trạng thái thực tế, đồng thời guard phải xử lý trường hợp ngoài profile.

## 5. Guard: kiểm tra giả định trước khi dùng fast path

**Guard** là phép kiểm tra điều kiện mà một tối ưu hóa phụ thuộc vào. Guard bảo đảm runtime chỉ dùng code chuyên biệt khi điều kiện áp dụng còn đúng.

### 5.1. Các loại guard thường gặp

- Type guard: object có đúng type hoặc type set đã giả định không?
- Shape guard: object có layout/version như dự kiến không?
- Value guard: giá trị có nằm trong range không?
- Null guard: reference có khác null không?
- Bounds guard: index và length có thỏa điều kiện không?
- Dependency guard: module, method table hoặc class hierarchy còn như lúc tối ưu không?
- Environment guard: CPU feature hoặc runtime capability cần thiết có hiện diện không?
- Version guard: dữ liệu/configuration vẫn thuộc version được code chuyên biệt hỗ trợ không?

### 5.2. Guard và fallback

Khi guard thành công, runtime đi theo fast path. Khi thất bại, runtime có thể:
- Chạy generic path.
- Cập nhật feedback và inline cache.
- Tạo specialized variant mới.
- Deoptimize về interpreter hoặc code tổng quát.
- Báo lỗi nếu điều kiện vi phạm chính hợp đồng của chương trình.

Guard failure không nhất thiết là lỗi chương trình. Nó có thể chỉ có nghĩa workload đã thay đổi.

### 5.3. Guard phải kiểm tra đúng điều kiện

Một guard quá yếu có thể cho fast path chạy khi giả định không còn đúng. Một guard quá mạnh có thể khiến fast path thất bại thường xuyên và làm mất lợi ích.

Ví dụ nếu specialization giả định object layout có version V, kiểm tra chỉ tên type có thể chưa đủ khi cùng type identity cho phép shape transition. Guard cần kiểm tra đủ identity và layout assumption mà code phụ thuộc.

### 5.4. Guard placement

Guard thường được đặt trước thao tác phụ thuộc vào giả định. Nếu một đoạn code có nhiều thao tác cùng phụ thuộc một điều kiện, runtime có thể kiểm tra một lần rồi dùng kết quả trong phạm vi an toàn.

Nhưng không được di chuyển guard qua side effect hoặc điểm đồng bộ theo cách làm thay đổi semantics. Việc đặt guard cần tính tới exception, concurrency và khả năng trạng thái thay đổi giữa check và use.

### 5.5. Check-then-use và concurrency

Nếu điều kiện có thể thay đổi đồng thời, guard thành công tại thời điểm kiểm tra chưa chắc bảo đảm điều kiện còn đúng lúc sử dụng. Runtime cần:
- Lock hoặc synchronization phù hợp.
- Version/epoch check.
- Immutable metadata.
- Dependency invalidation có phối hợp.
- Cơ chế đảm bảo code và descriptor sống đủ lâu.

Không được dùng một guard đọc trạng thái không đồng bộ rồi mặc định trạng thái đó không thể đổi.

## 6. Speculative optimization

**Speculative optimization** là tối ưu dựa trên giả định được suy ra từ profile hoặc trạng thái hiện tại, với điều kiện có guard và đường phục hồi nếu giả định sai.

Ví dụ:
- Giả định call site thường nhận Type A để inline method A.
- Giả định branch X phổ biến để sắp xếp code theo X.
- Giả định object shape không đổi để dùng offset cố định.
- Giả định một dependency method chưa bị thay thế để gọi trực tiếp.
- Giả định một value nằm trong range để dùng phép toán đơn giản hơn.

### 6.1. Quy trình speculative optimization

```mermaid
flowchart TD
    A["Thu thập profile / feedback"] --> B["Chọn giả định có lợi"]
    B --> C["Sinh specialized code"]
    C --> D["Gắn guard và dependency"]
    D --> E["Thực thi"]
    E --> F{"Giả định còn đúng?"}
    F -->|Đúng| G["Fast path"]
    F -->|Sai| H["Fallback / deoptimization"]
    H --> I["Cập nhật feedback"]
    I --> B
```

### 6.2. Vì sao speculative optimization hữu ích?

Nhiều chương trình có tính locality:
- Một call site thường thấy một vài kiểu.
- Một function thường chạy trên một miền dữ liệu.
- Một dependency ít thay đổi trong khoảng thời gian dài.
- Một branch thường có xác suất lệch rõ.

Specialization tận dụng tính ổn định thực tế để giảm dispatch, lookup, branch hoặc kiểm tra lặp lại.

### 6.3. Rủi ro khi giả định sai

Nếu không có guard, code có thể:
- Gọi nhầm implementation.
- Đọc field theo offset sai.
- Bỏ qua validation cần thiết.
- Dùng instruction CPU không được hỗ trợ.
- Trả kết quả sai khi value vượt range.
- Dùng module/code đã unload.

Do đó, speculative optimization chỉ an toàn khi giả định được kiểm tra hoặc được bảo vệ bằng dependency contract có hiệu lực.

## 7. Deoptimization và phục hồi trạng thái

**Deoptimization** là quá trình rời khỏi code đã tối ưu khi một giả định không còn đúng hoặc runtime cần quay về cách thực thi tổng quát hơn.

### 7.1. Vì sao cần deoptimization?

Code tối ưu có thể đã:
- Inline nhiều function.
- Loại bỏ check dựa trên guard.
- Giữ giá trị trong register.
- Loại bỏ hoặc gộp một số frame.
- Dùng representation chuyên biệt.
- Dựa vào type hoặc dependency đã quan sát.

Khi guard thất bại, runtime cần tiếp tục chương trình như thể các tối ưu đó chưa làm thay đổi semantics.

### 7.2. Deoptimization cần reconstruct state

Runtime có thể cần khôi phục:
- Vị trí thực thi logic tương ứng.
- Giá trị local variable.
- Operand stack hoặc frame state.
- Object representation.
- Exception/cancellation context.
- Quan hệ giữa inline frame và function gốc.

Metadata như stack map, deoptimization map hoặc safepoint information có thể hỗ trợ việc tái dựng này.

### 7.3. Deoptimization không phải rollback side effect

Deoptimization chuyển cách thực thi, không tự động hoàn tác I/O, ghi database hoặc side effect đã xảy ra. Runtime cần bảo đảm điểm deopt và thứ tự side effect sao cho không thực hiện lặp hoặc bỏ mất thao tác.

### 7.4. On-stack replacement (OSR)

Một runtime có thể bắt đầu chạy function bằng interpreter hoặc code tổng quát rồi chuyển một vòng lặp đang chạy sang code tối ưu. Cơ chế này thường gọi là **On-Stack Replacement (OSR)**.

OSR cần chuyển trạng thái đang chạy sang representation mới tại một điểm an toàn. Nó bổ sung cho việc biên dịch toàn bộ function trước khi bắt đầu chạy.

### 7.5. Guard failure khác deoptimization bắt buộc

Một guard failure có thể chỉ chuyển một call site sang generic dispatch mà không deoptimize cả function. Deoptimization rộng hơn cần thiết khi code đã tối ưu dựa trên giả định ở nhiều vị trí hoặc runtime không thể tiếp tục an toàn trong compiled frame hiện tại.

## 8. Dependency tracking và invalidation

Một số tối ưu hóa phụ thuộc vào metadata hoặc trạng thái có thể thay đổi sau khi code được sinh ra. Runtime cần theo dõi dependency để biết khi nào phải vô hiệu hóa code/cache.

### 8.1. Dependency là gì?

Ví dụ dependency:
- Method implementation của một type.
- Quan hệ class/interface hierarchy.
- Module version.
- Object layout/shape version.
- CPU capability.
- Configuration hoặc feature flag.
- Symbol target trong dynamic library.

Code chuyên biệt có thể ghi nhận rằng nó phụ thuộc vào những điều kiện nào.

### 8.2. Invalidation

Khi dependency thay đổi, runtime có thể:
- Đánh dấu inline cache là stale.
- Patch call site để quay về dispatcher.
- Đánh dấu compiled code không còn hợp lệ.
- Chờ thread đang chạy tới safepoint.
- Deoptimize frame phụ thuộc.
- Biên dịch lại với profile mới.

### 8.3. Invalidation và concurrency

Một thread có thể đang thực thi code trong khi thread khác cập nhật metadata hoặc unload module. Runtime cần phối hợp:
- Không giải phóng code khi còn thread đang chạy.
- Không để call site nhảy tới entry stale.
- Đồng bộ publication của code mới.
- Đảm bảo cache invalidation có hiệu lực theo memory ordering.
- Drain callback/frame trước khi unload dependency.

### 8.4. Version và epoch

Version counter hoặc epoch có thể giúp guard nhận biết trạng thái đã thay đổi. Khi metadata cập nhật, version tăng; code chuyên biệt so version hiện tại với version mà nó đã giả định.

Cơ chế này cần xử lý overflow, lifetime và publication nhất quán. Version chỉ có ý nghĩa nếu mọi thay đổi liên quan đều cập nhật nó theo hợp đồng.

## 9. Profile-Guided Optimization và Feedback-Directed Optimization

Các thuật ngữ này mô tả việc dùng dữ liệu thực tế để hướng dẫn compiler/runtime.

### 9.1. Profile-Guided Optimization (PGO)

PGO thường gồm:
1. Build chương trình có instrumentation hoặc khả năng thu profile.
2. Chạy workload đại diện.
3. Lưu profile.
4. Build lại hoặc tối ưu code dựa trên profile.
5. Kiểm tra profile còn phù hợp với bản build và workload mục tiêu.

Compiler có thể dùng profile để tối ưu branch layout, inline decision, code placement và những lựa chọn khác.

### 9.2. Feedback-Directed Optimization (FDO)

FDO là cách gọi rộng cho tối ưu hóa được hướng dẫn bởi feedback thực tế. Feedback có thể được thu từ profile build-time hoặc từ runtime. PGO thường là một dạng workflow dùng profile để hướng dẫn build.

### 9.3. JIT adaptive optimization

JIT có thể:
- Theo dõi hotness.
- Thu type feedback.
- Chọn function/loop đáng tối ưu.
- Sinh specialized code.
- Cập nhật inline cache.
- Deoptimize khi guard fail.
- Biên dịch lại khi profile thay đổi.

JIT có thể phản ứng với workload của process hiện tại mà không cần build lại toàn bộ ứng dụng.

### 9.4. AOT với profile

AOT compiler có thể dùng profile đã thu từ lần chạy trước để tạo code tối ưu trước khi chương trình khởi động. Điều này giảm một phần chi phí warmup nhưng profile có thể không khớp workload mới.

### 9.5. So sánh khái quát

| Cách tiếp cận | Khi thu feedback | Khi tạo code tối ưu | Cách xử lý profile thay đổi |
| --- | --- | --- | --- |
| Static optimization | Không cần runtime profile. | Build time. | Rebuild khi source/target đổi. |
| PGO/AOT | Trước đó từ workload. | Build time. | Thu profile mới và rebuild. |
| JIT adaptive | Trong process. | Khi chạy. | Update profile, specialize hoặc deoptimize. |
| Hybrid | Build-time và runtime. | Cả build time và runtime. | Kết hợp guard, invalidation và rebuild. |

## 10. Warmup và chất lượng profile

Runtime có thể cần thời gian để thu thập đủ feedback và biên dịch code nóng. Giai đoạn này thường gọi là **warmup**.

### 10.1. Cold path và hot path

- Cold path ít chạy, thường chưa đáng đầu tư tối ưu.
- Hot path chạy thường xuyên hoặc tiêu tốn nhiều tài nguyên.
- Warmup giúp runtime nhận ra hot path và thu thập đủ thông tin để quyết định specialization.

Không phải mọi runtime đều có warmup. Với AOT/PGO, một phần quyết định đã được thực hiện trước khi process chạy. Tuy nhiên, cache, allocator và dữ liệu ứng dụng vẫn có thể có trạng thái cold/warm.

### 10.2. Profile đại diện

Một profile chỉ hữu ích nếu workload dùng để thu thập gần với workload triển khai. Cần xem xét:
- Phân bố input.
- Tỷ lệ request theo loại.
- Tập type/object shape.
- Branch frequency.
- Concurrency và số worker.
- Kích thước dữ liệu.
- Tỷ lệ lỗi và timeout.
- Dependency và feature configuration.

Profile từ test chỉ dùng một loại dữ liệu có thể làm code tối ưu quá mức cho test đó.

### 10.3. Profile drift

Profile drift xảy ra khi workload hiện tại khác đáng kể với workload đã thu thập:
- Người dùng mới tạo phân bố input khác.
- Feature mới thay đổi call graph.
- Plugin mới xuất hiện.
- Traffic theo mùa thay đổi.
- Dependency hoặc cấu hình thay đổi.
- Dữ liệu tăng kích thước.

Runtime có thể thích nghi bằng feedback mới; AOT/PGO cần thu profile và build lại theo chu kỳ phù hợp.

### 10.4. Profile hygiene

Profile cần được gắn với:
- Build identity.
- Version compiler/runtime.
- Kiến trúc và target feature.
- Workload/test suite.
- Thời điểm thu thập.
- Cấu hình liên quan.
- Tỷ lệ và phạm vi instrumentation.

Không nên ghép profile từ những build hoặc target không tương thích mà không có quy tắc rõ.

## 11. Lựa chọn specialization: lợi ích và chi phí

Specialization có thể giảm công việc trên đường nóng nhưng cũng tạo thêm code và state cần quản lý.

### 11.1. Lợi ích

- Giảm dynamic dispatch.
- Giảm lookup và branch không cần thiết.
- Tăng cơ hội inlining.
- Tận dụng layout hoặc value range phổ biến.
- Chọn instruction phù hợp target CPU.
- Cải thiện locality và code placement.
- Giảm overhead ở các call site nóng.

### 11.2. Chi phí

- Profiling/instrumentation overhead.
- Guard trên đường chạy.
- Tăng kích thước code.
- Tăng thời gian compile/JIT.
- Metadata và inline cache memory.
- Deoptimization khi giả định sai.
- Invalidation và đồng bộ.
- Warmup latency.
- Cache pressure do nhiều code variant.

### 11.3. Code bloat

Nếu tạo quá nhiều variant cho mỗi kiểu, shape hoặc value range, instruction cache có thể chịu áp lực và thời gian compile tăng. Runtime cần giới hạn số variant hoặc chuyển sang generic path khi specialization không còn đáng giá.

### 11.4. Tỷ lệ hit của guard

Một specialized path có lợi khi guard thường thành công và phần công việc tiết kiệm đủ lớn. Nếu guard fail liên tục, chi phí kiểm tra, fallback và deoptimization có thể làm hiệu năng kém hơn đường tổng quát.

### 11.5. Không tối ưu chỉ theo số lần gọi

Một function được gọi nhiều lần nhưng mỗi lần rất rẻ có thể không phải bottleneck. Một function ít gọi nhưng xử lý dữ liệu lớn hoặc chờ dependency lâu có thể quan trọng hơn. Cần kết hợp hotness với CPU time, allocation, latency và critical path.

## 12. Đo lường hiệu quả specialization

Tối ưu hóa cần được xác minh bằng workload và metric phù hợp.

### 12.1. Baseline

Trước khi tối ưu, ghi nhận:
- Throughput.
- Latency p50/p95/p99.
- CPU time và cycles nếu có.
- Allocation và memory footprint.
- Compile/JIT time.
- Startup/warmup time.
- Error rate và correctness.
- Profile của hot path.

### 12.2. Metrics riêng cho specialization

- Số lần specialized code được gọi.
- Guard success/failure rate.
- Inline cache hit/miss.
- Số lần deoptimization.
- Số code variant.
- Code cache usage.
- Invalidation count.
- Thời gian profiling và compilation.
- Generic fallback frequency.

### 12.3. A/B và workload matrix

So sánh phiên bản bật/tắt specialization trên cùng workload, cùng cấu hình và cùng môi trường. Thử:
- Workload đại diện.
- Workload lệch profile.
- Input nhỏ và lớn.
- Call site mono/poly/mega.
- Tải thấp và cao.
- Cold start và steady state.
- Trường hợp guard fail thường xuyên.

### 12.4. Kiểm tra correctness

Hiệu năng tốt hơn không đủ nếu kết quả thay đổi. Cần so sánh:
- Output.
- Side effect và ordering.
- Exception/error behavior.
- Cancellation/deadline semantics.
- Race và thread safety.
- Hành vi trên input ngoài profile.

## 13. Những lỗi thiết kế thường gặp

### 13.1. Tin profile như một bảo đảm

Profile nói “đã thường xảy ra”, không nói “sẽ luôn xảy ra”. Không được bỏ guard chỉ vì dữ liệu huấn luyện hoặc production trước đây chưa gặp trường hợp khác.

### 13.2. Guard không bao phủ dependency

Code có thể giả định method target không đổi nhưng chỉ kiểm tra object type. Nếu module reload hoặc method override có thể thay target, guard/dependency tracking phải bao phủ cả quan hệ method.

### 13.3. Invalidation không đồng bộ

Một thread cập nhật metadata nhưng thread khác vẫn chạy code dựa trên cache cũ. Có thể dẫn tới gọi code sai hoặc truy cập descriptor đã giải phóng. Cần phối hợp invalidation với active frame và module lifetime.

### 13.4. Profile không đại diện

Profile thu từ một workload hẹp khiến compiler tối ưu sai trọng tâm. Kết quả có thể nhanh trong benchmark nhưng chậm ở production.

### 13.5. Quá nhiều specialization

Tạo variant cho mọi giá trị hoặc type có thể làm code bloat, compile chậm và tăng cache miss. Nên ưu tiên một số trường hợp có lợi ích đo được, còn lại dùng generic path.

### 13.6. Deoptimization lặp lại

Nếu workload liên tục đổi type hoặc shape, code có thể specialize rồi deoptimize nhiều lần. Cần nhận diện call site không ổn định và chuyển sang strategy tổng quát hơn thay vì liên tục biên dịch lại.

## 14. Ví dụ tổng hợp: chuyên biệt hóa một điểm gọi

Giả sử một runtime quan sát một call site thường nhận object Type A. Method được gọi qua interface và dispatch tổng quát phải tra bảng method.

### 14.1. Đường tổng quát

```text
function invoke(receiver, argument):
    target = lookup_method(receiver.runtime_type, METHOD_ID)
    return call(target, receiver, argument)
```

### 14.2. Đường chuyên biệt có guard

```text
function optimized_invoke(receiver, argument):
    if receiver.runtime_type == TYPE_A:
        return call(TYPE_A_METHOD, receiver, argument)

    return generic_invoke(receiver, argument)
```

Guard bảo đảm direct call chỉ dùng khi receiver có type đã giả định. Nếu Type B xuất hiện, generic path vẫn xử lý đúng.

### 14.3. Khi hierarchy thay đổi

Nếu runtime hỗ trợ nạp module hoặc thay đổi method relation, chỉ kiểm tra type có thể chưa đủ. Code có thể phụ thuộc vào method target hoặc hierarchy version. Runtime cần dependency guard hoặc invalidation khi hierarchy thay đổi.

### 14.4. Khi call site trở nên polymorphic

Nếu Type B xuất hiện thường xuyên, runtime có thể cập nhật inline cache thành hai nhánh:
- Type A gọi method A.
- Type B gọi method B.
- Các type khác dùng generic lookup.

Nếu call site tiếp tục thấy nhiều type, runtime có thể chuyển sang megamorphic dispatch để tránh tạo quá nhiều code variant.

## 15. Kiểm thử specialization và guard

Kiểm thử cần chứng minh cả fast path lẫn fallback đều đúng, và việc thay đổi profile không làm runtime mất tính nhất quán.

### 15.1. Kiểm thử guard

- Guard đúng và fast path được chọn.
- Guard sai và generic path được chọn.
- Giá trị ở đúng biên và ngoài biên range.
- Type thay đổi sau warmup.
- Object shape thay đổi.
- Dependency version tăng.
- CPU feature không còn khả dụng trong target context nếu runtime hỗ trợ nhiều code variant.

### 15.2. Kiểm thử deoptimization

- Guard fail trong compiled frame.
- Reconstruct local state và inline frame.
- Side effect trước deopt không bị lặp.
- Exception/cancellation vẫn đúng.
- OSR chuyển từ generic loop sang optimized loop.
- Deoptimization khi nhiều thread đang chạy code liên quan.

### 15.3. Kiểm thử invalidation

- Method hoặc module được thay đổi.
- Type hierarchy thay đổi.
- Plugin unload.
- Cache entry stale.
- Code variant bị invalidated trong lúc có active frame.
- Function pointer hoặc callback còn tham chiếu module.

### 15.4. Kiểm thử profile

- Profile thiếu dữ liệu.
- Profile lỗi hoặc không đúng build identity.
- Workload lệch so với profile.
- Profile drift sau deployment.
- Sampling noise hoặc instrumentation overhead.
- Hotness threshold thay đổi.

### 15.5. Kiểm thử hiệu năng

Đo baseline và optimized build trên cùng môi trường, bao gồm warmup, steady state, cold start, guard failure và code cache pressure. Không chỉ báo cáo best-case fast path.

## 16. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác hơn |
| --- | --- |
| "Profile cho thấy một trường hợp luôn xảy ra." | Profile chỉ mô tả workload đã quan sát; runtime vẫn cần guard hoặc fallback. |
| "Specialization là hard-code một type." | Specialization tạo đường nhanh có điều kiện và phải xử lý trường hợp ngoài giả định. |
| "Guard thành công một lần thì luôn đúng." | State hoặc dependency có thể đổi; guard cần kiểm tra tại phạm vi và thời điểm phù hợp. |
| "Inline cache lưu kết quả của function." | Inline cache thường lưu thông tin tra cứu target/dispatch tại call site. |
| "Monomorphic call site sẽ luôn monomorphic." | Workload có thể thay đổi; type mới có thể làm call site polymorphic hoặc megamorphic. |
| "Guard failure luôn là bug." | Guard failure có thể là thay đổi hợp lệ của input hoặc trạng thái; fallback phải xử lý được. |
| "Deoptimization rollback mọi side effect." | Deoptimization khôi phục cách thực thi, không tự hoàn tác I/O hoặc transaction đã xảy ra. |
| "PGO và JIT là cùng một cơ chế." | PGO thường dùng profile để tối ưu lúc build; JIT có thể thu feedback và biên dịch khi chạy. |
| "Profile càng lớn càng tốt." | Profile cần đại diện và đúng build/target; dữ liệu nhiễu hoặc lệch có thể dẫn tới quyết định sai. |
| "Warmup chỉ là chờ cache nóng." | Warmup có thể gồm profiling, thresholding, compilation và cập nhật code variant. |
| "Nhiều specialization luôn nhanh hơn." | Code bloat, guard cost, compile time và cache pressure có thể làm hệ thống chậm hơn. |
| "Invalidation chỉ cần xóa cache." | Code đang chạy, frame, callback và module lifetime cũng cần được phối hợp. |
| "Một benchmark fast path đủ chứng minh hiệu quả." | Cần đo fallback, guard failure, cold start, tail latency và workload lệch profile. |
| "Runtime checks có thể bỏ vì profile đã xác nhận dữ liệu." | Profile không bảo đảm input tương lai; bỏ check chỉ hợp lệ khi có chứng minh an toàn khác. |

## 17. Bài tập tự kiểm tra

### Bài 1. Monomorphic call site

Một call site đã quan sát 10 triệu lần đều nhận Type A.

- Runtime có thể tối ưu gì?
- Vì sao vẫn cần guard?
- Khi Type B xuất hiện, điều gì nên xảy ra?

**Gợi ý:** Dùng inline cache và direct call/inlining cho Type A; guard kiểm tra type; Type B đi generic path hoặc cập nhật cache/specialization.

### Bài 2. Branch feedback

Một nhánh được chọn 99% trong profile nhưng production mới có phân bố gần 50/50.

- Profile cũ có thể làm tối ưu nào kém hiệu quả?
- Vì sao semantics vẫn phải đúng?
- Cần đo lại những gì?

**Gợi ý:** Branch layout/hot-cold placement có thể không còn phù hợp. Cả hai nhánh vẫn phải đúng; thu profile mới và đo branch behavior, throughput, latency.

### Bài 3. Guard và object shape

Code chuyên biệt đọc field ở offset cố định. Object có thể thêm field và đổi shape khi chạy.

- Guard nào cần có?
- Nếu guard fail, runtime xử lý thế nào?
- Vì sao type identity có thể chưa đủ?

**Gợi ý:** Kiểm tra shape/layout version hoặc dependency tương ứng. Fallback hoặc deopt; cùng type có thể có nhiều shape.

### Bài 4. Timeout dependency invalidation

JIT inline một method dựa trên giả định module không thay đổi. Sau đó module được reload.

- Dependency nào cần theo dõi?
- Invalidation cần phối hợp với thread đang chạy ra sao?
- Khi nào code cũ được giải phóng?

**Gợi ý:** Theo dõi module/method version và hierarchy. Patch/invalidate entry, deopt hoặc đợi active frame drain; chỉ giải phóng khi không còn borrower.

### Bài 5. Profile drift

Profile thu từ test chỉ dùng input dưới 1 KB. Production bắt đầu nhận buffer tới 10 MB.

- Specialization nào có thể bị lệch?
- Guard và generic path bảo vệ điều gì?
- Nên bổ sung workload nào?

**Gợi ý:** Value-range/small-buffer specialization có thể không còn đại diện. Guard chọn fast path trong range; generic path xử lý dữ liệu lớn. Bổ sung phân bố kích thước production và đo memory/latency.

### Bài 6. Deoptimization và side effect

Một function đã ghi file rồi guard ở đoạn sau thất bại và runtime deoptimize.

- Có được chạy lại từ đầu function không?
- Cần metadata hoặc điểm deopt nào?
- Side effect được bảo toàn ra sao?

**Gợi ý:** Không được lặp thao tác ghi. Deopt tại điểm có state reconstruction chính xác, tiếp tục sau side effect đã thực hiện và giữ thứ tự semantics.

### Bài 7. Code bloat

Runtime tạo 30 code variant cho một function vì nhiều type/value profile khác nhau.

- Những chi phí nào có thể tăng?
- Khi nào nên chuyển sang generic path?
- Metrics nào giúp quyết định?

**Gợi ý:** Code cache, instruction cache, compile time và memory tăng. Dùng generic path khi guard hit thấp hoặc lợi ích nhỏ; đo variant count, code size, hit/fail, latency và compile cost.

### Bài 8. Thiết kế kiểm thử

Thiết kế một test xác minh specialization đúng với Type A và vẫn đúng khi Type B xuất hiện sau warmup.

- Cần kiểm tra output và side effect nào?
- Làm sao xác nhận guard failure đã đi fallback?
- Cần kiểm tra profile/cache state nào?

**Gợi ý:** So sánh semantics với generic implementation, xác minh target/fallback bằng instrumentation hoặc counters, kiểm tra IC chuyển trạng thái và không có stale dependency.

## Ghi nhớ

- Specialization tạo đường thực thi tối ưu cho trường hợp thường gặp dựa trên feedback thực tế.
- Profile mô tả workload đã quan sát, không bảo đảm input hoặc trạng thái tương lai.
- Type, call-site, branch, value-range, object-shape và hotness feedback có thể hướng dẫn tối ưu.
- Monomorphic, polymorphic và megamorphic mô tả mức đa dạng của call site; inline cache giúp giảm dispatch lặp lại.
- Guard xác minh giả định trước khi dùng fast path; khi guard fail, runtime cần fallback hoặc deoptimization an toàn.
- Speculative optimization chỉ đúng khi giả định được kiểm tra và dependency được theo dõi.
- Deoptimization khôi phục trạng thái thực thi, không rollback side effect đã xảy ra.
- Invalidation cần phối hợp code cache, metadata, active frame, callback và module lifetime.
- PGO/AOT dùng profile từ workload trước; JIT adaptive có thể thu feedback và specialize trong process hiện tại.
- Warmup và profile quality ảnh hưởng kết quả; workload phải đại diện và cần theo dõi profile drift.
- Đánh giá specialization bằng correctness, guard hit/fail, deoptimization, code size, warmup, throughput và tail latency.
- Các nguyên tắc này áp dụng cho **runtime của chương trình và phần mềm nói chung**, không gắn riêng với một ngôn ngữ lập trình.
