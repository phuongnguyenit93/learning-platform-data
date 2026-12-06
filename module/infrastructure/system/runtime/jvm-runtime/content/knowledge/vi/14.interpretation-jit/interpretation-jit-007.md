# Code cache, mã được thay thế và khả năng thu hồi mã đã biên dịch

JVM có thể biên dịch bytecode của những phương thức thường được gọi thành mã máy để tăng tốc thực thi. Mã máy do JIT tạo ra cần một vùng lưu trữ riêng có thể thực thi, thường được gọi là **code cache**. Trong HotSpot, code cache chủ yếu chứa mã của các phương thức Java đã biên dịch (nmethod), cùng một số stub và đoạn mã nội bộ do runtime sinh ra.

Mã JIT không nhất thiết tồn tại mãi sau lần biên dịch đầu tiên. JVM có thể biên dịch lại phương thức ở mức tối ưu cao hơn, vô hiệu hóa mã khi giả định tối ưu không còn đúng, hoặc loại bỏ mã cũ khi không còn được sử dụng. Quá trình này giúp runtime thích ứng với hành vi ứng dụng, nhưng cũng tạo áp lực lên dung lượng code cache và cần một cơ chế thu hồi an toàn.

Để chẩn đoán hiệu năng JIT, cần hiểu ba việc riêng biệt: **biên dịch và cài đặt mã mới**, **ngừng sử dụng phiên bản mã cũ**, và **thu hồi vùng nhớ của mã cũ khi không còn frame nào thực thi nó**. Một phương thức bị đánh dấu không còn phù hợp để gọi không có nghĩa bộ nhớ chứa mã của nó lập tức được giải phóng.

## 1. Code cache là gì?

### 1.1 Vùng lưu trữ mã máy do JVM tạo ra

Code cache là vùng bộ nhớ native mà JVM dùng để lưu mã máy có thể thực thi do JIT compiler và một số thành phần runtime sinh ra. Khi một phương thức được biên dịch, compiler tạo mã máy cùng metadata cần thiết, sau đó runtime cài đặt kết quả vào code cache và cập nhật các entry point hoặc cấu trúc liên quan để những lần gọi phù hợp có thể chạy mã mới.

Trong HotSpot, code cache có thể chứa:

- Mã máy của phương thức Java được biên dịch bởi C1 hoặc C2.
- Các phiên bản mã khác nhau của cùng một phương thức, ví dụ mã ở các mức biên dịch khác nhau hoặc entry cho on-stack replacement (OSR).
- Runtime stub và đoạn mã hỗ trợ chuyển tiếp giữa các phần của VM.
- Adapter và các đoạn mã nội bộ khác tùy cấu hình, phiên bản và kiến trúc.

Code cache không phải là Java heap. Nó cũng không phải Metaspace và không phải vùng lưu bytecode gốc trong file `.class`. Bytecode và metadata lớp được quản lý theo các cơ chế khác; code cache lưu mã máy cùng dữ liệu nội bộ phục vụ việc thực thi mã đã biên dịch.

| Vùng nhớ | Nội dung chính | Cách quản lý |
|---|---|---|
| Java heap | Object và array Java. | Garbage collector quản lý theo reachability. |
| Metaspace | Metadata lớp trong HotSpot. | JVM quản lý vùng native metadata; class unloading có thể giải phóng phần liên quan. |
| Code cache | Mã máy JIT, nmethod và một số stub/adapter. | Code cache manager và sweeper quản lý vòng đời mã. |
| Native/direct memory | Bộ nhớ ngoài heap như direct buffer, JNI allocation và thư viện native. | API/runtime/native owner quản lý vòng đời. |

Một ứng dụng có thể còn nhiều Java heap trống nhưng code cache đã gần đầy. Ngược lại, code cache còn trống không có nghĩa Java heap hoặc native memory đang khỏe. Đây là các ngân sách riêng và cần quan sát riêng.

### 1.2 Code cache nằm trong native memory của tiến trình

Code cache sử dụng vùng địa chỉ native được JVM quản lý. Trên hệ điều hành hiện đại, runtime phải tuân thủ các cơ chế bảo vệ bộ nhớ và quyền thực thi trang nhớ. Việc cấp phát và chuyển trạng thái trang có thể khác nhau theo OS, CPU, kiến trúc và bản dựng JVM.

Không nên giả định toàn bộ dung lượng code cache đã reserve đều được commit hoặc cư trú trong RAM vật lý. Một số báo cáo tách dung lượng reserved, committed và used. Khi điều tra bộ nhớ, cần đọc đúng từng con số thay vì lấy `ReservedCodeCacheSize` làm lượng RAM chắc chắn đã tiêu thụ.

### 1.3 Code cache không chứa mọi mã native của tiến trình

Code cache chủ yếu quản lý mã do JVM sinh ra. Mã của thư viện native được nạp qua JNI thường nằm trong vùng thực thi của thư viện đó, không phải nmethod trong code cache. Tương tự, mã kernel hoặc mã của thư viện hệ điều hành không thuộc code cache của JVM.

## 2. Nmethod và quá trình JIT cài đặt mã

### 2.1 Nmethod là gì?

Trong HotSpot, một phương thức Java đã được biên dịch thành mã máy thường được biểu diễn bởi cấu trúc nội bộ gọi là **nmethod**. Nmethod chứa vùng mã máy và metadata để JVM có thể quản lý, kiểm tra dependency, định vị thông tin debug, deoptimize và thu hồi mã.

Nmethod không chỉ là một dãy opcode của CPU. Nó có thể liên kết với:

- Thông tin method và class liên quan.
- Bản đồ vị trí để stack walker, exception handling và deoptimization diễn giải frame.
- Dependency tới class hierarchy hoặc các giả định mà compiler sử dụng.
- Thông tin relocation và entry point.
- Metadata phục vụ safepoint, GC root scanning và debug.

Các cấu trúc và tên trường cụ thể là chi tiết nội bộ HotSpot, có thể thay đổi theo phiên bản. Điều quan trọng ở góc nhìn vận hành là mã máy phải đi kèm metadata để VM có thể quản lý vòng đời và chuyển đổi giữa mã biên dịch với interpreter.

### 2.2 Từ interpreter tới mã biên dịch

Với HotSpot dùng tiered compilation, một phương thức thường bắt đầu được thực thi bằng interpreter. Runtime thu thập thông tin như số lần gọi, vòng lặp nóng và hành vi kiểu dữ liệu. Khi phương thức đủ nóng, JVM có thể biên dịch nó.

Một mô hình khái quát:

```mermaid
flowchart TD
    A[Class được nạp và xác minh] --> B[Thực thi bằng interpreter]
    B --> C[Thu thập profiling]
    C --> D{Đủ nóng để biên dịch?}
    D -- Chưa --> B
    D -- Có --> E[C1 biên dịch nhanh]
    E --> F[Thực thi mã C1 và tiếp tục profiling]
    F --> G{Cần tối ưu sâu hơn?}
    G -- Không --> F
    G -- Có --> H[C2 biên dịch tối ưu]
    H --> I[Cài đặt nmethod vào code cache]
    I --> J[Các lời gọi phù hợp chạy mã máy]
```

Các mức tier và chính sách ngưỡng phụ thuộc HotSpot, cờ JVM và phiên bản. Không nên hiểu sơ đồ là mọi phương thức đều phải đi qua đủ các bước hoặc luôn được C2 biên dịch.

### 2.3 C1 và C2 có thể tạo những phiên bản khác nhau

Trong cấu hình tiered phổ biến của HotSpot:

- C1 ưu tiên thời gian biên dịch thấp, có thể tạo mã nhanh hơn interpreter và thu thập profiling.
- C2 tập trung tối ưu sâu hơn dựa trên thông tin profiling, có thể thực hiện inlining, loop optimization, escape analysis và các phép tối ưu khác.

Một phương thức có thể có phiên bản mã ở các mức khác nhau trong suốt vòng đời. Khi một phiên bản tối ưu hơn được cài đặt, phiên bản cũ có thể không còn được chọn cho các lời gọi mới. Đây là một dạng thay thế mã đã biên dịch.

Không phải mọi JVM đều có C1/C2. Đây là chi tiết của HotSpot; JVM implementation khác có thể dùng compiler pipeline và code cache khác.

### 2.4 Cài đặt mã mới không đồng nghĩa ghi đè mã cũ tại chỗ

JVM thường cần đảm bảo mã đang được thực thi không bị ghi đè tùy tiện. Khi biên dịch một phiên bản mới, runtime có thể cấp phát vùng code cache mới cho nmethod mới, cập nhật entry point hoặc trạng thái method, rồi đánh dấu nmethod cũ không còn nhận lời gọi mới.

Vì vậy, trong một khoảng thời gian có thể cùng tồn tại nhiều phiên bản mã của một method. Điều này cần thêm dung lượng code cache nhưng giúp các frame đang chạy không bị hỏng khi runtime thay thế phiên bản.

## 3. On-stack replacement (OSR)

### 3.1 Vì sao cần OSR?

Một phương thức có thể chạy lâu trong interpreter, ví dụ một vòng lặp lớn. Nếu JVM chỉ dùng mã JIT ở lần gọi phương thức tiếp theo, vòng lặp đang chạy sẽ không được hưởng lợi ngay. **On-stack replacement (OSR)** cho phép JVM chuyển một frame đang hoạt động từ interpreter sang mã đã biên dịch tại một điểm phù hợp, thường ở điểm quay lại vòng lặp.

Compiler tạo một nmethod có entry point OSR gắn với bytecode index (BCI) tương ứng. Runtime chuyển trạng thái frame đang chạy sang phiên bản mã máy bằng cách ánh xạ local variables và operand stack theo metadata cần thiết.

### 3.2 OSR khác với thay thế entry thông thường

Một nmethod thông thường được gọi khi phương thức bắt đầu từ entry point chuẩn. Nmethod OSR được dùng để tiếp tục một frame đã chạy tới một vị trí bytecode cụ thể. Hai loại mã có thể cùng tồn tại vì chúng phục vụ điểm vào khác nhau.

Do đó, khi xem danh sách mã biên dịch, có thể thấy nhiều bản ghi cho cùng một phương thức. Không phải tất cả đều là duplicate lỗi; một số là phiên bản OSR hoặc mức biên dịch khác nhau.

### 3.3 OSR có vòng đời riêng

Khi một phiên bản OSR không còn được dùng hoặc bị thay thế, nó cũng phải đi qua cơ chế ngừng sử dụng và thu hồi an toàn. Mã OSR có thể giữ code cache ngay cả khi method entry thông thường đang dùng phiên bản khác.

## 4. Vì sao mã JIT bị thay thế hoặc vô hiệu hóa?

Mã đã biên dịch có thể bị thay thế hoặc không còn hợp lệ vì nhiều nguyên nhân. Cần phân biệt **recompilation** (biên dịch lại để tạo phiên bản mới) với **invalidation** (mã cũ không còn an toàn để tiếp tục được gọi theo các giả định đã dùng).

### 4.1 Biên dịch lại ở mức tối ưu cao hơn

JVM có thể ban đầu tạo mã C1, sau đó profiling cho thấy phương thức đủ nóng để C2 biên dịch. Khi nmethod mới được cài đặt, các lời gọi mới có thể chuyển sang phiên bản mới. Phiên bản trước đó được đánh dấu không còn nhận lời gọi mới và sẽ được thu hồi sau khi an toàn.

### 4.2 Giả định tối ưu không còn đúng

JIT thường tối ưu dựa trên các giả định thu được từ profiling hoặc cấu trúc class hierarchy. Ví dụ:

- Một call site thường chỉ thấy một kiểu receiver (monomorphic call site).
- Một class hiện tại không có subclass override method nào.
- Một nhánh hiếm gần như không xảy ra.
- Một giá trị hoặc điều kiện được suy luận ổn định trong một khoảng thực thi.

Nếu hành vi thực tế thay đổi và giả định không còn đúng, JVM có thể cần deoptimization, invalidation hoặc biên dịch lại. Ví dụ, một class mới được nạp làm thay đổi class hierarchy assumption mà mã C2 từng dựa vào.

Không phải mọi thay đổi dữ liệu đều làm nmethod mất hiệu lực. Các giả định có thể được bảo vệ bằng dependency và guard; chỉ khi điều kiện liên quan bị vi phạm thì runtime mới cần xử lý.

### 4.3 Deoptimization và uncommon trap

**Deoptimization** là quá trình chuyển một hoặc nhiều frame đang chạy mã biên dịch trở lại trạng thái mà JVM có thể tiếp tục bằng interpreter hoặc một mức thực thi khác. Runtime dùng metadata do compiler tạo ra để khôi phục trạng thái local variables, operand stack và vị trí bytecode.

Uncommon trap là một cơ chế liên quan: khi một đường thực thi được xem là hiếm nhưng bất ngờ xảy ra, mã tối ưu có thể chuyển điều khiển tới runtime để deoptimize hoặc điều chỉnh cách thực thi. Tùy tình huống, JVM có thể cập nhật profiling và sau đó biên dịch lại.

Deoptimization không đồng nghĩa lập tức xóa mã máy. Một nmethod có thể bị đánh dấu không còn nhận lời gọi mới nhưng vẫn cần tồn tại trong code cache trong khi frame cũ còn tham chiếu tới nó hoặc cho tới khi các điều kiện thu hồi được đáp ứng.

### 4.4 Redefinition, retransformation và thay đổi class

Các công cụ instrumentation, agent hoặc cơ chế hot reload có thể redefine/retransform class trong những giới hạn JVM cho phép. Việc thay đổi bytecode hoặc metadata lớp có thể khiến một số mã biên dịch phụ thuộc vào class đó cần bị invalidated hoặc biên dịch lại.

Khả năng và tác động cụ thể phụ thuộc API instrumentation, loại thay đổi class được phép và implementation JVM. Không nên giả định mọi thay đổi class đều có thể redefine hoặc mọi nmethod liên quan đều bị xóa đồng thời.

### 4.5 Class unloading

Khi một defining class loader không còn reachable và JVM thực hiện class unloading, metadata và mã biên dịch liên quan tới các class do loader đó định nghĩa có thể được thu hồi. Đây là một con đường giải phóng code cache gắn với vòng đời class loader.

Class unloading khác với việc một phương thức chỉ ít được gọi. Một class còn reachable thường vẫn được định nghĩa; nmethod của nó có thể được giữ hoặc quét theo chính sách code cache, nhưng không thể suy ra class sẽ unload chỉ vì không còn hot.

## 5. Vòng đời của một nmethod

HotSpot có các trạng thái nội bộ thể hiện nmethod còn được dùng hay đã ngừng hoạt động. Tên và chi tiết chuyển trạng thái là implementation detail, nhưng các khái niệm `in-use`, `not-entrant` và `zombie` rất hữu ích khi hiểu cơ chế thu hồi.

### 5.1 In-use: còn được phép gọi

Nmethod ở trạng thái đang dùng có thể được chọn cho các lần gọi phù hợp. Entry point hoặc call site có thể trỏ tới mã này. Các frame đang thực thi cũng có thể đang chạy bên trong nmethod.

### 5.2 Not-entrant: không nhận lời gọi mới

Khi mã cần được thay thế hoặc invalidated, JVM có thể đánh dấu nmethod là **not-entrant**. Điều này ngăn các lời gọi mới đi vào phiên bản mã đó.

Nhưng not-entrant không có nghĩa vùng mã được giải phóng ngay. Một frame đã đi vào nmethod trước đó có thể vẫn đang chạy hoặc giữ trạng thái cần thiết để hoàn tất/deoptimize. Runtime phải bảo đảm không có luồng nào còn thực thi vùng mã trước khi thu hồi.

### 5.3 Zombie: không còn frame hoạt động

Khi không còn activation/frame nào đang dùng nmethod not-entrant và các điều kiện nội bộ khác đã thỏa mãn, HotSpot có thể chuyển nmethod sang trạng thái **zombie**. Zombie không được gọi như mã hoạt động nữa; nó đang chờ hoặc đủ điều kiện cho bước thu hồi vùng code cache.

Tên `zombie` là trạng thái nội bộ HotSpot, không phải khái niệm được Java language specification định nghĩa. Không nên dùng trạng thái này trong logic ứng dụng.

### 5.4 Reclaimed: vùng code cache được tái sử dụng

Code cache sweeper có thể giải phóng block mã và metadata liên quan khi nmethod không còn cần thiết. Vùng đó trở thành dung lượng có thể tái sử dụng cho các lần biên dịch sau.

Quá trình khái quát:

```mermaid
stateDiagram-v2
    [*] --> InUse: JIT cài đặt nmethod
    InUse --> NotEntrant: Thay thế hoặc invalidation
    NotEntrant --> NotEntrant: Frame cũ vẫn còn hoạt động
    NotEntrant --> Zombie: Không còn activation cần mã
    Zombie --> Reclaimed: Sweeper thu hồi block
    Reclaimed --> [*]
```

Các bước thực tế có thể có trạng thái trung gian và đồng bộ nội bộ khác nhau. Sơ đồ nhấn mạnh nguyên tắc: **ngừng nhận lời gọi mới xảy ra trước khi vùng mã được thu hồi**.

## 6. Code cache sweeper và thu hồi mã

### 6.1 Sweeper làm gì?

Code cache sweeper là cơ chế của HotSpot quét các nmethod để xác định mã không còn được dùng, cập nhật trạng thái và thu hồi vùng nhớ khi an toàn. Sweeper cũng có thể hỗ trợ các quyết định liên quan đến việc giữ hay loại bỏ mã dựa trên trạng thái và tuổi sử dụng.

Việc quét giúp tái sử dụng code cache thay vì chỉ tăng dung lượng mã mãi theo thời gian. Khi ứng dụng có nhiều lần biên dịch, recompilation, class unloading hoặc deoptimization, sweeper đóng vai trò quan trọng trong việc giữ code cache hoạt động ổn định.

### 6.2 Vì sao không thể xóa ngay nmethod cũ?

Giả sử luồng A đang thực thi một nmethod. Luồng B phát hiện giả định tối ưu không còn đúng và cập nhật entry point để lời gọi mới không vào nmethod cũ. Nếu runtime giải phóng vùng mã ngay, luồng A có thể tiếp tục chạy vào vùng nhớ đã bị tái sử dụng cho mã khác. Điều đó gây lỗi nghiêm trọng.

Vì vậy, runtime cần theo dõi activation đang tồn tại, đồng bộ các luồng ở những điểm an toàn và chỉ thu hồi sau khi chắc chắn mã không còn được thực thi hoặc tham chiếu theo cách nguy hiểm.

### 6.3 Sweeping không phải Java garbage collection

Code cache sweeper và Java heap GC đều thu hồi tài nguyên không còn cần, nhưng chúng quản lý những vùng và loại dữ liệu khác nhau:

| Java heap GC | Code cache sweeper |
|---|---|
| Thu hồi object/array không còn reachable theo quy tắc GC. | Thu hồi mã JIT/nmethod không còn cần và đã an toàn để giải phóng. |
| Dựa trên object graph, roots và thuật toán collector. | Dựa trên trạng thái nmethod, activation, dependency và cơ chế quản lý code cache. |
| Có thể di chuyển object tùy collector. | Quản lý block mã máy; không phải quá trình compact object heap. |
| Theo dõi heap occupancy và GC cycles. | Theo dõi code cache occupancy, nmethod state và sweeping. |

Java heap GC có thể gián tiếp ảnh hưởng code cache khi class unloading loại bỏ mã gắn với class loader không còn dùng. Tuy nhiên, một full GC không đồng nghĩa mọi mã JIT không hot sẽ lập tức bị xóa.

## 7. Segmented code cache trong HotSpot

### 7.1 Phân vùng code cache

Các HotSpot hiện đại có thể dùng **segmented code cache** để chia code heap thành các vùng theo loại mã. Cấu hình phổ biến có các nhóm:

| Nhóm code heap | Nội dung điển hình |
|---|---|
| Non-nmethod | Runtime stub, adapter và mã nội bộ không phải nmethod thông thường. |
| Profiled nmethods | Mã biên dịch có profiling hoặc các mức biên dịch nhất định. |
| Non-profiled nmethods | Mã biên dịch tối ưu hơn, thường không cần giữ profiling data theo cách tương tự. |

Mục đích là giảm cạnh tranh và phân mảnh giữa các loại mã có đặc điểm vòng đời khác nhau. Không phải mọi JVM hoặc mọi cấu hình đều dùng đúng cách chia này; cần kiểm tra runtime cụ thể.

### 7.2 Dung lượng tổng còn trống chưa nói hết tình trạng

Trong segmented code cache, từng code heap có thể có dung lượng và mức sử dụng riêng. Một segment có thể chịu áp lực trong khi segment khác còn chỗ. Vì vậy, chỉ xem một tỷ lệ sử dụng tổng có thể che khuất vấn đề của một vùng cụ thể.

Khi chẩn đoán, hãy xem:

- Tổng dung lượng reserved, committed và used.
- Dung lượng còn trống theo từng code heap nếu runtime hiển thị.
- Số lượng nmethod và xu hướng tăng theo thời gian.
- Tần suất sweeping, invalidation và recompilation.
- Thời điểm compiler ngừng nhận thêm công việc do thiếu chỗ.

## 8. Khi code cache gần đầy hoặc đầy

### 8.1 Dấu hiệu thường gặp

Khi code cache thiếu dung lượng, HotSpot có thể ghi cảnh báo tương tự:

```text
CodeCache is full. Compiler has been disabled.
```

Thông điệp và cách xử lý cụ thể phụ thuộc phiên bản và cấu hình. Runtime có thể tăng cường sweeping hoặc flushing nếu được hỗ trợ và bật; nếu không giải phóng đủ chỗ, compiler có thể bị tạm dừng hoặc vô hiệu hóa để tránh tiếp tục làm đầy code cache.

Ứng dụng vẫn có thể tiếp tục chạy các mã đã biên dịch còn hợp lệ và có thể thực thi bằng interpreter cho những phương thức chưa được biên dịch. Hệ quả thường là hiệu năng giảm, thời gian xử lý tăng hoặc throughput không đạt như kỳ vọng; code cache đầy không đồng nghĩa Java heap đã hết chỗ.

### 8.2 Nguyên nhân tiềm ẩn

- Ứng dụng có rất nhiều method được biên dịch hoặc nhiều class được nạp.
- Hot reload/plugin tạo nhiều class loader và class identity trong thời gian dài.
- Recompilation tạo nhiều phiên bản mã trước khi phiên bản cũ được thu hồi.
- Profiling hoặc workload thay đổi khiến nhiều phương thức nóng lên theo từng giai đoạn.
- Một số mã có vòng đời dài hoặc frame hoạt động lâu khiến nmethod cũ chưa thể thu hồi.
- Code cache được cấu hình quá nhỏ so với quy mô ứng dụng và đặc điểm workload.
- Sweeping/flushing bị tắt hoặc bị giới hạn bởi cấu hình, phiên bản hoặc tình trạng runtime.

Không nên kết luận ngay rằng ứng dụng bị memory leak chỉ từ cảnh báo code cache. Cần kiểm tra số lượng class/method, class loader lifecycle, compiler activity và khả năng thu hồi mã cũ.

### 8.3 Tác động tới hiệu năng

Khi compiler bị giới hạn, phương thức mới hoặc phương thức cần biên dịch lại có thể tiếp tục chạy bằng interpreter hoặc phiên bản mã hiện có. Những đường xử lý trước đó nhanh nhờ C1/C2 có thể trở nên chậm hơn nếu mất cơ hội tối ưu.

Code cache pressure cũng có thể đi cùng class loader leak hoặc workload tạo quá nhiều phiên bản code. Trong trường hợp đó, tăng dung lượng có thể trì hoãn vấn đề nhưng không giải quyết nguyên nhân giữ class loader hoặc nmethod lâu bất thường.

## 9. Các cờ JVM liên quan đến code cache

Các cờ dưới đây là tùy chọn HotSpot; khả năng hỗ trợ, giá trị mặc định và cách chia vùng phụ thuộc JDK, vendor, nền tảng và cấu hình compiler.

| Cờ | Vai trò tổng quát |
|---|---|
| `-XX:ReservedCodeCacheSize` | Giới hạn dung lượng code cache được reserve. |
| `-XX:InitialCodeCacheSize` | Dung lượng code cache ban đầu theo cách quản lý của HotSpot. |
| `-XX:+UseCodeCacheFlushing` | Cho phép cơ chế flushing mã khi code cache chịu áp lực, nếu phiên bản hỗ trợ. |
| `-XX:+SegmentedCodeCache` | Bật code cache phân đoạn trên các bản HotSpot hỗ trợ; có thể là mặc định trong một số cấu hình. |
| `-XX:ProfiledCodeHeapSize` | Dung lượng dành cho vùng profiled nmethods khi segmented code cache được dùng. |
| `-XX:NonProfiledCodeHeapSize` | Dung lượng dành cho vùng non-profiled nmethods khi segmented code cache được dùng. |
| `-XX:NonNMethodCodeHeapSize` | Dung lượng dành cho vùng mã không phải nmethod trong segmented code cache. |

Ví dụ tăng giới hạn tổng:

```bash
java -XX:ReservedCodeCacheSize=512m -jar service.jar
```

Con số 512 MB chỉ là ví dụ cú pháp, không phải khuyến nghị chung. Trước khi tăng, hãy xác nhận code cache thực sự là bottleneck, kiểm tra giới hạn native memory của container/host và quan sát tỷ lệ sử dụng theo thời gian.

Để xem các giá trị hiệu lực:

```bash
java -XX:+PrintFlagsFinal -version
```

Hoặc với tiến trình đang chạy:

```bash
jcmd <pid> VM.flags -all
```

Không nên tắt flushing hoặc tự chia các code heap nếu chưa hiểu workload. Một thay đổi cờ có thể làm thay đổi compiler behavior, dung lượng từng segment và khả năng thu hồi.

## 10. Quan sát code cache bằng công cụ HotSpot

### 10.1 Xem dung lượng và mức sử dụng

Với các bản HotSpot hỗ trợ diagnostic command tương ứng:

```bash
jcmd <pid> Compiler.codecache
```

Lệnh này hiển thị thông tin về code cache, như vùng nhớ, dung lượng và mức sử dụng; định dạng output thay đổi theo phiên bản. Hãy lưu snapshot theo thời gian để so sánh tốc độ tăng và khả năng thu hồi.

### 10.2 Liệt kê mã đã biên dịch

```bash
jcmd <pid> Compiler.codelist
```

Lệnh có thể liệt kê các phương thức đã biên dịch cùng thông tin mức biên dịch hoặc địa chỉ/size tùy bản dựng. Dùng nó để xem một method có nhiều phiên bản hay không, nhưng tránh giả định output là một API ổn định giữa các JDK.

### 10.3 Xem hàng đợi compiler

```bash
jcmd <pid> Compiler.queue
```

Thông tin queue giúp biết compiler có đang nhận nhiều yêu cầu biên dịch hay không. Queue lớn có thể liên quan tới workload nóng lên nhanh, compiler không theo kịp hoặc tài nguyên CPU hạn chế; bản thân queue lớn không chứng minh code cache đầy.

### 10.4 Theo dõi compilation

HotSpot có thể in log compilation trong một số cấu hình:

```bash
java -XX:+PrintCompilation -jar service.jar
```

Unified logging trên các JDK hiện đại có thể cung cấp thông tin chi tiết hơn:

```bash
java -Xlog:codecache*=debug,compilation*=debug,deoptimization*=debug -jar service.jar
```

Tag và mức log được hỗ trợ phụ thuộc phiên bản; dùng `java -Xlog:help` để xem các tag có sẵn. Log chi tiết có thể rất lớn và ảnh hưởng hiệu năng/IO, nên chỉ bật trong khoảng điều tra phù hợp.

## 11. Quan sát compilation và deoptimization bằng JFR

Java Flight Recorder (JFR) có thể ghi các sự kiện liên quan tới compilation, deoptimization và code cache trên các phiên bản hỗ trợ. Một recording profile có thể giúp đối chiếu thời điểm compilation tăng, deoptimization xuất hiện hoặc code cache phát cảnh báo.

Khởi động recording cùng ứng dụng:

```bash
java -XX:StartFlightRecording=filename=jit-runtime.jfr,settings=profile,duration=120s \
     -jar service.jar
```

Hoặc attach vào tiến trình:

```bash
jcmd <pid> JFR.start name=jit settings=profile duration=120s filename=jit-runtime.jfr
```

Sau đó mở file trong Java Mission Control để xem compilation, compiler phase, deoptimization, code cache và các sự kiện liên quan nếu recording/JDK có cung cấp.

Có thể in một số sự kiện bằng công cụ `jfr`:

```bash
jfr summary jit-runtime.jfr
jfr print --events jdk.Compilation,jdk.Deoptimization,jdk.CodeCacheFull jit-runtime.jfr
```

Tên sự kiện và khả năng ghi nhận phụ thuộc JDK và cấu hình recording. Nếu một sự kiện không tồn tại trong bản dựng, hãy xem `jfr metadata` hoặc danh sách sự kiện trong JMC thay vì giả định mọi runtime đều hỗ trợ cùng schema.

## 12. Quy trình điều tra code cache pressure

Khi thấy compiler bị disabled, compilation giảm bất thường hoặc nghi ngờ code cache tăng liên tục, có thể đi theo quy trình:

1. **Xác nhận JVM:** ghi lại vendor, version, VM implementation, kiến trúc và cờ compiler/code cache.
2. **Chụp code cache:** chạy `jcmd <pid> Compiler.codecache`; lưu số liệu tổng và theo segment nếu có.
3. **Kiểm tra compilation:** dùng `Compiler.codelist`, `Compiler.queue`, compilation log hoặc JFR để xác định method/phiên bản được tạo nhiều.
4. **Kiểm tra xu hướng:** chụp nhiều snapshot trong cùng workload; phân biệt tăng tạm thời khi warmup với tăng liên tục.
5. **Kiểm tra class loader:** xem ứng dụng có tạo loader liên tục, hot reload hoặc plugin không được unload không.
6. **Kiểm tra invalidation/recompilation:** tìm deoptimization, class hierarchy changes và nhiều nmethod của cùng method.
7. **Đánh giá sweeping:** xem mã not-entrant/zombie có được thu hồi theo thời gian không và flushing có được bật/hỗ trợ không.
8. **Chọn giải pháp:** sửa lifecycle class loader hoặc workload trước; chỉ tăng code cache khi số liệu cho thấy dung lượng hiện tại thực sự không đủ.
9. **Xác minh sau thay đổi:** đo code cache occupancy, compilation rate, CPU, throughput, latency và native memory dưới cùng workload.

Một snapshot duy nhất thường không đủ. Code cache có thể tăng trong warmup rồi ổn định; điều đáng quan tâm là xu hướng sau khi workload đã đạt trạng thái ổn định và liệu sweeper có tái sử dụng được dung lượng hay không.

## 13. Ví dụ: hot reload làm code cache tăng

Giả sử một ứng dụng phát triển có plugin được reload sau mỗi lần cập nhật. Mỗi lần reload tạo một class loader mới để nạp phiên bản plugin mới. Nếu thread, listener, static registry hoặc object của plugin cũ vẫn được giữ tham chiếu, class loader cũ không thể được thu hồi.

Hệ quả có thể là:

- Class cũ vẫn được giữ trong metaspace.
- Nmethod gắn với class cũ không thể được thu hồi theo đường class unloading.
- Loader mới tiếp tục tạo class identity và mã JIT mới.
- Code cache occupancy tăng theo số lần reload.

```mermaid
flowchart TD
    A[Reload plugin] --> B[Tạo ClassLoader mới]
    B --> C[Nạp class và biên dịch method]
    C --> D[Code cache giữ nmethod]
    D --> E{Loader cũ còn reachable?}
    E -- Có --> F[Class cũ chưa unload; mã liên quan còn bị giữ]
    E -- Không --> G[Class unloading có thể diễn ra]
    G --> H[Nmethod liên quan đủ điều kiện invalidation/reclaim]
    F --> I[Code cache pressure tăng theo các lần reload]
    H --> J[Sweeper thu hồi khi an toàn]
```

Hướng xử lý không chỉ là tăng `ReservedCodeCacheSize`. Cần xác định và gỡ các tham chiếu giữ loader cũ: dừng thread, unregister listener, xóa `ThreadLocal`, đóng resource và xóa entry trong registry. Sau khi loader thực sự unreachable, class unloading và thu hồi mã liên quan vẫn phụ thuộc GC/sweeper và điều kiện runtime.

## 14. Phân biệt code cache đầy với các vấn đề bộ nhớ khác

| Triệu chứng | Vùng/khái niệm cần kiểm tra | Gợi ý |
|---|---|---|
| `CodeCache is full` hoặc compiler disabled | Code cache native | `Compiler.codecache`, codelist, compilation/JFR và code cache flags. |
| `OutOfMemoryError: Java heap space` | Java heap | Heap dump, live set, dominator tree và GC logs. |
| `OutOfMemoryError: Metaspace` | Class metadata | Class loader lifecycle, class count, metaspace metrics và class unloading. |
| Không tạo được native thread | OS/native resources và thread stack | Thread count, `-Xss`, process limits và native memory. |
| Direct buffer memory exhausted | Direct/native memory | Buffer pool metrics, direct memory limit và lifecycle. |

Các vấn đề có thể đồng thời xảy ra. Ví dụ class loader leak có thể làm tăng cả Metaspace và code cache; tăng code cache limit có thể làm giảm phần native memory còn lại cho các vùng khác trong container.

## 15. Cách điều chỉnh code cache an toàn

Chỉ cân nhắc tăng dung lượng khi có bằng chứng:

- Code cache thường xuyên đạt giới hạn trong workload ổn định.
- Sweeper/flushing đã hoạt động nhưng không thể giải phóng đủ vùng cần thiết.
- Số lượng method/class và nhu cầu biên dịch phù hợp với quy mô ứng dụng.
- Native memory budget của tiến trình còn đủ chỗ.
- Đã loại trừ class loader leak hoặc vòng đời plugin sai.

Khi tăng `ReservedCodeCacheSize`, cần tính tổng native memory cùng heap, metaspace, thread stacks, direct buffers, compiler/runtime structures và native libraries. Nếu ứng dụng chạy trong container, hãy đối chiếu với memory limit chứ không chỉ RAM của host.

Không nên:

- Tăng code cache để che một class loader leak chưa được xử lý.
- Tắt flushing khi chưa đo tác động.
- Dùng một con số code cache cố định cho mọi service hoặc mọi JDK.
- So sánh code cache occupancy giữa các phiên bản JDK mà không xem cách phân đoạn và báo cáo khác nhau.
- Bật log compilation/deoptimization chi tiết liên tục trong production nếu chưa đánh giá overhead và dung lượng log.

## 16. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| Code cache là một phần Java heap. | Trong HotSpot, code cache là vùng native riêng cho mã máy và một số cấu trúc runtime. |
| Mỗi method chỉ có một bản mã JIT. | Có thể có phiên bản ở nhiều mức biên dịch và entry OSR. |
| Khi nmethod bị thay thế, code cũ bị xóa ngay. | Mã cũ có thể còn frame đang chạy; runtime phải đợi tới khi thu hồi an toàn. |
| `not-entrant` nghĩa là vùng mã đã được giải phóng. | Nó ngăn lời gọi mới; frame cũ vẫn có thể đang hoạt động. |
| Code cache sweeper là Java GC. | Sweeper quản lý mã JIT; GC quản lý object heap, dù class unloading có thể liên hệ tới việc thu hồi nmethod. |
| Full GC luôn xóa toàn bộ mã JIT không hot. | Mã được thu hồi theo trạng thái, dependency, activation và chính sách sweeper; không chỉ theo mức độ hot. |
| Code cache đầy đồng nghĩa heap đầy. | Đây là ngân sách native riêng; hai vùng có thể đầy độc lập. |
| Tăng `ReservedCodeCacheSize` luôn cải thiện hiệu năng. | Nó có thể trì hoãn compiler exhaustion nhưng không sửa leak hoặc invalidation churn; còn phải tính native memory budget. |
| Thấy nhiều bản ghi cùng method trong codelist là lỗi. | Chúng có thể là tiered versions hoặc OSR entries hợp lệ. |

## 17. Những điểm cần ghi nhớ

- Code cache trong HotSpot lưu nmethod, mã máy JIT và một số stub/adapter; đây là vùng native riêng, không phải Java heap hay Metaspace.
- JIT có thể cài đặt nhiều phiên bản mã của cùng phương thức qua tiered compilation hoặc OSR.
- OSR cho phép chuyển một frame đang chạy trong interpreter sang mã biên dịch tại điểm phù hợp, thường trong vòng lặp nóng.
- Recompilation tạo phiên bản mới; invalidation làm mã cũ không còn phù hợp vì dependency hoặc giả định tối ưu thay đổi.
- Deoptimization khôi phục trạng thái frame để JVM tiếp tục thực thi bằng interpreter hoặc mức khác; nó không đồng nghĩa lập tức giải phóng code cache.
- Nmethod có thể chuyển qua các trạng thái như in-use, not-entrant và zombie trong HotSpot; not-entrant ngăn lời gọi mới nhưng không chứng minh không còn frame đang chạy.
- Code cache sweeper chỉ thu hồi block mã khi an toàn; đây là cơ chế khác với Java heap GC.
- Segmented code cache có thể chia vùng non-nmethod, profiled nmethod và non-profiled nmethod; cần xem mức sử dụng từng vùng nếu runtime cung cấp.
- Code cache pressure có thể làm compiler bị disabled và khiến phương thức mới tiếp tục chạy bằng interpreter hoặc phiên bản hiện có; không nhất thiết gây heap OOME.
- Dùng `jcmd Compiler.codecache`, `Compiler.codelist`, `Compiler.queue`, compilation logs và JFR để quan sát trước khi thay đổi flags.
- Tăng code cache chỉ sau khi loại trừ class loader leak, kiểm tra sweeping và tính đủ ngân sách native memory của tiến trình/container.
