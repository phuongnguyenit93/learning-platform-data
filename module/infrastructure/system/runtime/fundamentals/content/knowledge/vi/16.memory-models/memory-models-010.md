# Phân biệt mô hình bộ nhớ phần cứng với hợp đồng của môi trường thực thi

## 1. Vì sao cần phân biệt hai mô hình bộ nhớ?

Trong chương trình đa luồng, một thread có thể ghi dữ liệu và thread khác đọc dữ liệu đó. Người viết thường kỳ vọng rằng nếu thread A ghi trước rồi thread B đọc sau, B sẽ luôn nhìn thấy giá trị mới. Nhưng CPU có cache, compiler có thể sắp xếp lại thao tác, và runtime có thể thực hiện tối ưu hóa để tăng hiệu năng. Thứ tự trong mã nguồn vì vậy không phải lúc nào cũng đồng nhất với thứ tự mà thread khác quan sát được.

Để hiểu điều gì được bảo đảm, cần phân biệt hai tầng:

- **Mô hình bộ nhớ phần cứng (hardware memory model):** quy định CPU, cache và hệ thống bộ nhớ được phép thực hiện, sắp xếp và làm cho các thao tác đọc/ghi hiển thị theo thứ tự nào.
- **Hợp đồng bộ nhớ của môi trường thực thi (runtime/execution-environment memory model):** quy định chương trình, thread và các thành phần đồng thời được phép giả định điều gì về tính nhìn thấy, thứ tự và tính nguyên tử của thao tác bộ nhớ.

Bài học thuộc chương **Mô hình bộ nhớ** của **RUNTIME_FUNDAMENTALS** — tìm hiểu runtime độc lập với ngôn ngữ lập trình. Runtime ở đây là runtime của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình. «Môi trường thực thi» có thể là runtime native, máy ảo, interpreter, framework đồng thời hoặc một API hệ thống có hợp đồng phối hợp thread.

**Ý chính:** phần cứng đặt ra các bảo đảm ở tầng máy; môi trường thực thi đưa ra hợp đồng mà mã chương trình được phép dựa vào. Compiler/runtime phải bảo toàn hợp đồng đó khi sinh mã máy. Không thể suy ra hành vi đa luồng chỉ từ việc CPU có cache coherence hoặc từ thứ tự câu lệnh nhìn thấy trong mã nguồn.

## 2. Mô hình bộ nhớ là một hợp đồng về quan sát

Một **memory model (mô hình bộ nhớ)** mô tả những kết quả nào được phép xảy ra khi nhiều tác nhân cùng truy cập bộ nhớ. Tác nhân có thể là:

- Các thread trong một process.
- Các core hoặc CPU đang thực thi thread.
- Các thành phần runtime/VM.
- Các tiến trình giao tiếp qua vùng nhớ chia sẻ.
- Trong một số hệ thống, thiết bị hoặc bộ xử lý tăng tốc cùng truy cập bộ nhớ.

Mô hình bộ nhớ trả lời các câu hỏi:

1. Khi một tác nhân ghi dữ liệu, tác nhân khác có thể nhìn thấy khi nào?
2. Những thao tác đọc/ghi nào có thể được quan sát theo thứ tự khác với mã nguồn?
3. Một thao tác có được bảo đảm không bị chia nhỏ bởi truy cập đồng thời khác không?
4. Cần cơ chế đồng bộ nào để thiết lập thứ tự và truyền dữ liệu giữa các tác nhân?
5. Compiler, runtime và phần cứng phải tuân thủ những giới hạn nào?

Một mô hình bộ nhớ không nhất thiết mô tả chính xác mọi mạch điện hoặc mọi bước của cache. Nó mô tả **hợp đồng quan sát được** mà các tầng bên trên có thể dựa vào.

## 3. Ba tầng cần nhìn cùng nhau

Khi phân tích một chương trình đồng thời, có thể chia thành ba tầng:

| Tầng | Thành phần | Trách nhiệm |
| --- | --- | --- |
| **Chương trình/môi trường thực thi** | API đồng bộ, runtime, VM, framework, quy tắc thread | Định nghĩa ý nghĩa của atomic, lock, acquire/release, visibility và data race |
| **Compiler/JIT** | Biên dịch mã nguồn hoặc mã trung gian thành mã máy | Tối ưu hóa nhưng phải giữ hành vi được hợp đồng runtime cho phép |
| **Phần cứng** | CPU, core, cache, memory controller, RAM | Thực hiện các lệnh máy theo memory model của kiến trúc |

```mermaid
flowchart TD
    APP["Chương trình đồng thời"]
    CONTRACT["Hợp đồng bộ nhớ của runtime / API"]
    COMPILER["Compiler / JIT"]
    ISA["Lệnh máy và memory ordering của ISA"]
    HW["CPU, cache, memory subsystem"]
    APP --> CONTRACT
    CONTRACT --> COMPILER
    COMPILER --> ISA
    ISA --> HW
    HW --> OBS["Kết quả đọc/ghi mà thread quan sát"]
    OBS --> APP
```

Mũi tên mô tả quan hệ hợp đồng và hiện thực, không phải một pipeline biên dịch duy nhất. Một runtime có thể thông dịch trực tiếp, dùng JIT, gọi thư viện native hoặc kết hợp nhiều cách.

## 4. Mô hình bộ nhớ phần cứng là gì?

**Hardware memory model** là tập hợp các bảo đảm mà kiến trúc CPU đưa ra về cách các thao tác load, store, atomic và fence được quan sát bởi các core khác.

Nó có thể quy định:

- Thứ tự tương đối giữa các thao tác đọc và ghi.
- Những trường hợp CPU được phép thực hiện/hiển thị thao tác theo thứ tự khác với thứ tự chương trình.
- Những bảo đảm của lệnh atomic hoặc read-modify-write.
- Tác dụng của memory barrier/fence.
- Các điều kiện đồng bộ giữa core và cách quan sát bộ nhớ chia sẻ.

Mỗi kiến trúc có đặc tính riêng. Một số kiến trúc cung cấp mô hình tương đối mạnh; một số cho phép nhiều dạng reorder hơn để tăng hiệu năng. Phần mềm phải tuân theo tài liệu ISA và dùng đúng lệnh đồng bộ khi cần bảo đảm cụ thể.

### Ví dụ khái quát

Core A thực hiện:

```text
store data = 42
store ready = 1
```

Core B thực hiện:

```text
if load ready == 1:
    print(load data)
```

Người viết có thể mong đợi rằng nếu B thấy `ready == 1`, B chắc chắn thấy `data == 42`. Nhưng nếu không có quan hệ đồng bộ thích hợp, mô hình phần cứng và compiler có thể cho phép B quan sát cờ ready trước khi quan sát được dữ liệu tương ứng. Cần một cơ chế ordering phù hợp để thiết lập bảo đảm đó.

## 5. Cache coherence không đồng nghĩa memory consistency

Hai khái niệm thường bị đánh đồng:

- **Cache coherence (nhất quán cache):** phối hợp các bản cache của cùng một vị trí/địa chỉ bộ nhớ để các core không sử dụng những bản ghi mâu thuẫn theo quy tắc coherence của hệ thống.
- **Memory consistency/ordering (nhất quán/thứ tự bộ nhớ):** quy định thứ tự mà các thao tác trên một hoặc nhiều vị trí bộ nhớ được phép quan sát giữa các tác nhân.

Coherence thường tập trung vào **một vị trí bộ nhớ**; consistency còn xét quan hệ thứ tự **giữa nhiều vị trí**.

Ví dụ, hệ thống có thể bảo đảm rằng các core cuối cùng thống nhất giá trị của biến `data`, nhưng vẫn không bảo đảm rằng một lần ghi `data` luôn được quan sát trước lần ghi một biến cờ `ready`. Muốn dùng cờ để công bố dữ liệu, cần quy tắc ordering và synchronization.

### Vì sao phân biệt này quan trọng?

Một hệ thống cache coherent không có nghĩa chương trình đa luồng được tự do đọc/ghi dữ liệu không đồng bộ mà luôn nhận được thứ tự mong muốn. Coherence không tự tạo quan hệ happens-before, không tự làm mọi thao tác thành atomic và không thay thế lock/atomic API.

## 6. Ba thuộc tính: visibility, ordering và atomicity

Khi nói về mô hình bộ nhớ, nên tách ba thuộc tính:

| Thuộc tính | Câu hỏi | Ví dụ vấn đề |
| --- | --- | --- |
| **Visibility (tính nhìn thấy)** | Thread B có quan sát được giá trị mà thread A đã ghi không? | A cập nhật dữ liệu nhưng B tiếp tục đọc giá trị cũ |
| **Ordering (thứ tự)** | Các thao tác được quan sát theo thứ tự nào? | B thấy cờ báo sẵn sàng trước dữ liệu được công bố |
| **Atomicity (tính nguyên tử)** | Một thao tác có được quan sát như một đơn vị không bị xé nhỏ không? | Hai thread cùng tăng counter làm mất cập nhật |

Ba thuộc tính liên quan nhưng không thay thế nhau:

- Một thao tác atomic có thể không tạo ordering cho các thao tác khác.
- Một memory fence có thể tạo ràng buộc ordering nhưng không tự biến một chuỗi đọc-sửa-ghi thành atomic.
- Một lần ghi cuối cùng có thể trở nên visible nhưng không có bảo đảm rằng các thao tác liên quan được quan sát đúng thứ tự.

## 7. Compiler cũng có thể thay đổi thứ tự thao tác

Ngay cả khi CPU có memory model mạnh, compiler vẫn có thể tối ưu hóa chương trình. Trong một thread đơn, compiler có thể di chuyển phép tính hoặc thao tác đọc/ghi nếu kết quả quan sát được của chương trình đơn luồng vẫn được giữ theo hợp đồng.

Ví dụ:

```text
x = load(shared_value)
if (condition_is_false):
    use(x)
```

Compiler có thể đưa một phép đọc lên trước hoặc giữ giá trị trong thanh ghi nếu điều đó không thay đổi hành vi được phép trong ngữ cảnh đã biết. Khi có thread khác thay đổi `shared_value`, hành vi đồng thời còn phụ thuộc hợp đồng memory model và cơ chế đồng bộ.

### Compiler reordering và hardware reordering khác nhau

- **Compiler reordering:** compiler thay đổi vị trí hoặc cách thực hiện thao tác khi sinh mã máy.
- **Hardware reordering/visibility effects:** CPU hoặc hệ thống bộ nhớ thực hiện và làm hiển thị thao tác theo quy tắc của kiến trúc.

Một chương trình cần được bảo vệ ở cả hai tầng. Chỉ dựa vào việc CPU thường thực hiện lệnh theo một thứ tự quen thuộc không ngăn compiler tối ưu hóa; chỉ yêu cầu compiler giữ thứ tự cũng không nhất thiết đủ để điều khiển phần cứng nếu ISA cần barrier.

## 8. Hợp đồng bộ nhớ của môi trường thực thi

**Runtime/execution-environment memory model** mô tả những bảo đảm mà chương trình được phép dựa vào khi nhiều thread hoặc tác nhân cùng truy cập dữ liệu.

Hợp đồng này có thể được định nghĩa bởi:

- Đặc tả của ngôn ngữ hoặc môi trường biên dịch.
- Runtime/VM và quy tắc quản lý thread.
- API atomic, mutex, monitor, semaphore hoặc condition variable.
- Framework xử lý song song hoặc hệ thống task.
- API hệ điều hành cho shared memory và đồng bộ liên tiến trình.

Các quy tắc thường mô tả:

- Truy cập nào cần đồng bộ.
- Thao tác nào được bảo đảm atomic.
- Khi nào thao tác ghi của một thread trở nên visible với thread khác.
- Quan hệ thứ tự nào được tạo bởi lock, atomic hoặc message passing.
- Chương trình được phép kỳ vọng gì khi có data race.

Hợp đồng có thể mạnh hơn, yếu hơn hoặc trừu tượng hơn memory model phần cứng. Compiler/runtime có trách nhiệm ánh xạ hợp đồng đó thành lệnh máy phù hợp.

## 9. Hợp đồng runtime không nhất thiết trùng với một ngôn ngữ

Một số môi trường định nghĩa memory model trong đặc tả ngôn ngữ; môi trường khác dựa vào API đồng bộ hoặc hợp đồng của runtime. Bài học này dùng khái niệm **hợp đồng của môi trường thực thi** theo nghĩa chung:

- Một VM có thể quy định cách thread nhìn thấy biến được chia sẻ.
- Một runtime native có thể cung cấp atomic và lock với semantics xác định.
- Một framework có thể quy định task chỉ truyền dữ liệu sau khi hoàn tất một bước đồng bộ.
- Một hệ thống IPC có thể yêu cầu process dùng semaphore hoặc mutex liên tiến trình khi truy cập shared memory.

Không nên lấy một quy tắc riêng của một ngôn ngữ rồi coi đó là quy tắc phổ quát cho mọi runtime. Cần xác định API, runtime và nền tảng cụ thể trước khi áp dụng.

## 10. Program order và observed order

**Program order** là thứ tự các thao tác theo mô hình chương trình của một thread. **Observed order** là thứ tự mà một thread khác có thể suy ra khi quan sát kết quả.

Nếu chương trình có:

```text
Thread A:
    data = 42
    ready = true

Thread B:
    while ready == false:
        wait
    print(data)
```

Thứ tự trong Thread A là ghi `data` rồi ghi `ready`. Nhưng nếu `data` và `ready` không được truy cập qua cơ chế đồng bộ phù hợp, Thread B không nhất thiết được bảo đảm thấy dữ liệu mới chỉ vì nó đã thấy cờ ready đổi.

**Program order không tự động tạo ra quan hệ thứ tự liên thread.** Memory model quy định những cạnh đồng bộ nào có thể nối các thao tác giữa thread.

## 11. Happens-before: cách diễn đạt quan hệ thứ tự giữa thread

Nhiều memory model dùng quan hệ **happens-before** để mô tả khi nào một thao tác được bảo đảm xảy ra trước thao tác khác theo hợp đồng quan sát.

Một quan hệ happens-before thường được hình thành từ:

- **Program order:** thứ tự các thao tác trong cùng một thread theo quy tắc runtime.
- **Synchronizes-with:** quan hệ đồng bộ giữa các thread, ví dụ unlock/lock trên cùng mutex hoặc release/acquire phù hợp.
- **Transitivity (tính bắc cầu):** nếu A happens-before B và B happens-before C, thì A happens-before C.

Ví dụ:

```text
Thread A                         Thread B
write payload = 42               acquire lock
unlock mutex  ─────────────────> lock mutex
                                 read payload
```

Nếu hai thao tác lock/unlock tương ứng theo hợp đồng mutex, việc unlock của A đồng bộ với lần lock thành công tiếp theo của B. Khi đó, thao tác ghi payload trước unlock có thể được bảo đảm happens-before thao tác đọc payload sau lock.

### Happens-before không phải thời gian đồng hồ

«A happens-before B» không nhất thiết có nghĩa hai thao tác cách nhau một khoảng thời gian vật lý lớn hoặc một thread nhìn thấy timestamp sớm hơn. Đây là quan hệ thứ tự trong mô hình bộ nhớ, không phải phép so sánh thời gian tường.

## 12. Data race và race condition

Hai thuật ngữ này liên quan nhưng không đồng nghĩa:

- **Data race:** nhiều thread truy cập cùng một vị trí bộ nhớ, có ít nhất một thao tác ghi, và các truy cập xung đột không được thứ tự hóa/đồng bộ theo hợp đồng liên quan.
- **Race condition:** kết quả nghiệp vụ phụ thuộc vào thứ tự hoặc thời điểm các hoạt động đồng thời xảy ra.

Một chương trình có thể có race condition dù từng thao tác bộ nhớ đều atomic, ví dụ hai giao dịch cùng kiểm tra số dư rồi cùng quyết định rút tiền. Ngược lại, data race là vấn đề ở cấp truy cập bộ nhớ và có thể khiến giả định của compiler/runtime không còn được bảo đảm.

Tùy môi trường, data race có thể làm hành vi không xác định, không được đặc tả, hoặc bị giới hạn theo những quy tắc riêng. Không nên giả định rằng mọi runtime đều xử lý data race giống nhau.

### Ví dụ lost update

```text
counter = 0

Thread A: read counter (0)
Thread B: read counter (0)
Thread A: write counter = 1
Thread B: write counter = 1

Kết quả cuối: 1
Kết quả mong đợi nếu cộng hai lần: 2
```

Vấn đề không phải chỉ ở việc đọc có nhìn thấy giá trị mới hay không; chuỗi đọc-sửa-ghi không được thực hiện như một thao tác nguyên tử.

## 13. Atomicity không tự tạo ordering

Một thao tác **atomic** được quan sát như một đơn vị theo hợp đồng của nó. Ví dụ, atomic increment có thể bảo đảm hai thread cùng tăng counter thì không làm mất một lần cập nhật.

Nhưng atomicity và memory ordering là hai chiều riêng:

- Atomicity bảo đảm thao tác trên chính đối tượng atomic không bị xé nhỏ theo cách mà hợp đồng cấm.
- Ordering xác định thao tác đó tạo hoặc yêu cầu quan hệ thứ tự nào với các thao tác bộ nhớ khác.

Một atomic operation với ordering yếu (chẳng hạn relaxed trong các mô hình hỗ trợ) có thể bảo đảm giá trị atomic của counter nhưng không tự công bố những dữ liệu khác cho thread đọc counter.

### Ví dụ

```text
Thread A:
    payload = 42
    atomic_store(flag, 1, relaxed)

Thread B:
    if atomic_load(flag, relaxed) == 1:
        read payload
```

Atomic flag giúp thao tác đọc/ghi flag có tính nguyên tử theo hợp đồng, nhưng relaxed ordering không tự thiết lập quan hệ công bố payload. Nếu cần B nhìn thấy payload đã được chuẩn bị trước khi flag được đặt, cần semantics release/acquire hoặc cơ chế đồng bộ tương đương.

## 14. Acquire và release: công bố dữ liệu an toàn

Một cặp semantics thường gặp là **release** và **acquire**:

- **Release operation:** công bố các thao tác trước nó theo quy tắc memory model.
- **Acquire operation:** khi đồng bộ phù hợp với release, bảo đảm các thao tác sau nó không được quan sát như thể xảy ra trước điểm acquire, và có thể nhìn thấy dữ liệu được công bố.

Ví dụ khái niệm:

```text
Thread A (producer)               Thread B (consumer)
payload = 42
store_release(ready, true)  ────> ready = load_acquire()
                                  if ready:
                                      read payload
```

Nếu acquire đọc giá trị được công bố bởi release theo hợp đồng của atomic đó, các thao tác ghi payload trước release được bảo đảm happens-before các thao tác đọc payload sau acquire.

Điều kiện liên kết giữa release và acquire rất quan trọng. Chỉ dùng một thao tác acquire ở bất kỳ đâu không tự đồng bộ với mọi release; nó phải quan sát giá trị hoặc sự kiện đồng bộ tương ứng theo quy tắc của runtime.

## 15. Các mức memory ordering thường gặp

Một số API atomic cung cấp nhiều mức ordering. Tên và chi tiết khác nhau theo môi trường, nhưng có thể hiểu khái quát:

| Mức ordering | Bảo đảm chính | Khi nào có thể phù hợp |
| --- | --- | --- |
| **Relaxed** | Bảo đảm atomicity của đối tượng atomic, không tự tạo ordering cho dữ liệu không liên quan | Bộ đếm thống kê hoặc trạng thái không dùng để công bố dữ liệu khác |
| **Acquire** | Ràng buộc các thao tác sau acquire; có thể nhận dữ liệu đã công bố bởi release tương ứng | Consumer đọc trạng thái sẵn sàng |
| **Release** | Công bố các thao tác trước release | Producer công bố dữ liệu đã chuẩn bị |
| **Acquire-release** | Kết hợp hai chiều trên một thao tác read-modify-write phù hợp | Cập nhật atomic vừa nhận trạng thái trước vừa công bố trạng thái mới |
| **Sequentially consistent (SC)** | Cung cấp thứ tự toàn phần nhất quán cho các thao tác SC theo mô hình tương ứng, ngoài các bảo đảm khác | Khi cần mô hình dễ suy luận hơn và chấp nhận chi phí |

Không phải API nào cũng cung cấp đủ các mức trên. Một số runtime dùng lock/monitor thay vì để người dùng chọn ordering. Chọn ordering yếu hơn mức cần thiết có thể gây lỗi khó tái hiện; chọn mức mạnh hơn có thể tăng chi phí hoặc giảm khả năng tối ưu.

## 16. Sequential consistency là gì?

**Sequential consistency (SC)** là mô hình trong đó kết quả của các thao tác đồng thời có thể được giải thích bằng một thứ tự toàn phần duy nhất, sao cho:

- Thứ tự của thao tác trong từng thread được giữ theo program order liên quan.
- Mọi thread quan sát cùng một thứ tự SC đối với các thao tác thuộc phạm vi đó.

SC dễ suy luận hơn vì người đọc có thể tưởng tượng các thao tác được xếp thành một chuỗi chung. Tuy nhiên, SC không phải mặc định của mọi phần cứng hoặc mọi runtime; để đạt bảo đảm này, compiler/runtime có thể cần dùng lệnh mạnh hơn hoặc thêm đồng bộ.

### SC không có nghĩa toàn bộ chương trình chạy tuần tự

Các thread vẫn có thể chạy song song. SC quy định cách kết quả của những thao tác được đánh dấu/định nghĩa theo SC phải tương thích với một thứ tự logic chung; nó không bắt buộc CPU thực hiện mọi lệnh của mọi thread lần lượt trên một core.

## 17. Memory fence/barrier có tác dụng gì?

**Memory fence/barrier** là thao tác đồng bộ dùng để giới hạn cách các thao tác bộ nhớ được sắp xếp hoặc quan sát quanh một điểm. Nó có thể ngăn một số thao tác trước/sau bị di chuyển qua ranh giới theo quy tắc kiến trúc/runtime.

Các loại thường gặp ở mức khái niệm:

- **Acquire fence:** ràng buộc các thao tác đọc/ghi phía sau.
- **Release fence:** ràng buộc các thao tác đọc/ghi phía trước.
- **Full fence:** áp đặt ràng buộc ordering mạnh hơn giữa các thao tác ở hai phía.

Tên lệnh và semantics cụ thể phụ thuộc ISA và API. Một fence phần cứng và một fence ở API runtime có thể có cùng mục đích khái quát nhưng khác cách hiện thực.

### Fence không phải phép màu

- Fence không tự biến một thao tác đọc-sửa-ghi thành atomic.
- Fence không tự khóa vùng dữ liệu để loại trừ thread khác.
- Fence không tự đồng bộ với một thread khác nếu không có giao thức/điều kiện liên kết phù hợp.
- Fence không sửa được ownership sai hoặc vòng đời đối tượng sai.

Trong nhiều trường hợp, dùng mutex hoặc atomic acquire/release sẽ rõ nghĩa hơn việc tự xây giao thức bằng fence thuần.

## 18. Mô hình mạnh và mô hình yếu

Mô hình bộ nhớ **mạnh** thường cho phép ít cách reorder/quan sát hơn; mô hình **yếu/relaxed** cho phép nhiều cách hơn để phần cứng hoặc compiler tối ưu hiệu năng.

| Khía cạnh | Mô hình mạnh hơn | Mô hình yếu hơn |
| --- | --- | --- |
| Reordering được phép | Ít hơn theo hợp đồng | Nhiều hơn |
| Yêu cầu fence | Một số trường hợp có thể ít hơn | Thường cần đồng bộ tường minh hơn |
| Suy luận từ thứ tự mã máy | Có thể dễ hơn trong phạm vi bảo đảm | Cần đọc kỹ quy tắc ordering |
| Tiềm năng tối ưu phần cứng | Có thể hạn chế một số tối ưu | Có thể cho phép tối ưu rộng hơn |
| Khả năng lỗi do giả định sai | Vẫn tồn tại | Dễ lộ ra hơn nếu chương trình thiếu đồng bộ |

Ví dụ thường được nhắc tới là x86-TSO có một số bảo đảm ordering mạnh hơn so với một số mô hình ARM/POWER truyền thống. Tuy nhiên, chi tiết phụ thuộc phiên bản ISA, loại lệnh và cấu hình; không nên dựa vào một khẩu quyết như «x86 không reorder» hoặc «ARM luôn reorder». Luôn dựa vào tài liệu kiến trúc và semantics của lệnh cụ thể.

### Vì sao chương trình chạy trên một CPU nhưng lỗi trên CPU khác?

Một chương trình thiếu đồng bộ có thể tình cờ hoạt động trên nền tảng có ordering mạnh hơn. Khi chuyển sang nền tảng cho phép nhiều reorder hơn, hành vi lỗi dễ xuất hiện. Đây không nhất thiết là lỗi của CPU mới; chương trình đã dựa vào bảo đảm mà hợp đồng không cung cấp.

## 19. Runtime phải ánh xạ hợp đồng xuống phần cứng như thế nào?

Giả sử runtime cung cấp API `store_release` và `load_acquire`. Compiler/JIT có thể hiện thực bằng:

- Một lệnh store/load có semantics acquire/release của ISA.
- Một lệnh load/store thường kết hợp fence phù hợp.
- Một chuỗi lệnh khác theo kiến trúc.
- Một cơ chế đồng bộ runtime nếu phần cứng không có primitive trực tiếp tương ứng.

Mục tiêu là bảo đảm **hợp đồng runtime đúng trên mọi nền tảng được hỗ trợ**. Mã nguồn không cần biết mỗi CPU dùng lệnh nào, nhưng compiler/runtime phải chọn cách hiện thực đúng.

### Tối ưu hóa không được phá hợp đồng

Compiler có thể tối ưu mạnh trong vùng không có đồng bộ, nhưng phải giữ các quan hệ được memory model yêu cầu. Ví dụ, nếu release phải công bố các thao tác ghi trước nó, compiler không được đưa các thao tác đó sang sau release theo cách làm mất bảo đảm.

JIT cũng phải tuân thủ quy tắc tương tự khi tối ưu mã ở runtime. Việc một đoạn mã ban đầu được thông dịch rồi sau đó được biên dịch không được làm thay đổi semantics đồng bộ quan sát được.

## 20. Mô hình bộ nhớ trong shared memory giữa các process

Memory model không chỉ liên quan tới thread trong cùng process. Hai process có thể ánh xạ cùng một vùng shared memory và trao đổi dữ liệu qua đó.

Tuy nhiên, hợp đồng cần xét thêm:

- API tạo/mở vùng chia sẻ.
- Cách đồng bộ liên tiến trình (process-shared mutex, semaphore, atomic hoặc protocol phù hợp).
- Quyền truy cập và namespace.
- Cách khởi tạo cấu trúc dữ liệu và nhận biết phiên bản.
- Điều gì xảy ra khi một process chết giữa thao tác.
- Memory ordering của primitive liên tiến trình trên nền tảng mục tiêu.

Không nên giả định một mutex chỉ dùng trong process tự động đồng bộ được giữa các process. Primitive phải được thiết kế/cấu hình cho phạm vi liên tiến trình theo tài liệu hệ thống.

### Ví dụ producer-consumer qua shared memory

```text
Process A (producer)              Process B (consumer)
write payload into shared region
publish ready with synchronization ──> wait/acquire ready
                                      read payload
                                      acknowledge consumption
```

Nếu chỉ ghi một cờ trong shared memory mà không có cơ chế ordering/synchronization được hỗ trợ, consumer có thể thấy trạng thái cờ mà chưa có bảo đảm phù hợp về payload.

## 21. Volatile, atomic và synchronization không phải một

Một số nền tảng có khái niệm hoặc từ khóa **volatile**, nhưng semantics của nó không phổ quát:

- Có môi trường dùng volatile để bảo đảm một số lần đọc/ghi không bị loại bỏ hoặc giữ trong thanh ghi theo cách nhất định.
- Có môi trường gắn volatile với một phần memory ordering.
- Có môi trường chỉ dùng volatile cho vùng nhớ thiết bị hoặc tương tác đặc biệt.
- Có môi trường không xem volatile là primitive đồng bộ giữa thread.

Vì vậy, **volatile không thể mặc định thay thế atomic hoặc mutex**. Cần đọc hợp đồng cụ thể của API/runtime.

| Cơ chế | Mục tiêu chính | Điều không nên tự suy ra |
| --- | --- | --- |
| **Volatile-like access** | Kiểm soát một số tối ưu hóa/quan sát truy cập theo semantics nền tảng | Không mặc nhiên bảo đảm mọi thao tác compound atomic |
| **Atomic** | Thao tác trên giá trị được thực hiện nguyên tử theo hợp đồng | Ordering với dữ liệu khác phụ thuộc memory order |
| **Mutex/lock** | Loại trừ tương hỗ và thường tạo quan hệ đồng bộ khi unlock/lock | Không tự bảo vệ dữ liệu nếu một số đường truy cập bỏ qua lock |
| **Fence** | Ràng buộc ordering | Không tự cung cấp mutual exclusion |
| **Semaphore/event** | Phối hợp tiến trình/thread và báo hiệu | Không tự định nghĩa ownership của mọi dữ liệu khác |

## 22. Ví dụ tổng hợp: công bố một đối tượng

Một producer tạo đối tượng cấu hình rồi báo consumer rằng cấu hình đã sẵn sàng.

### Cách thiếu đồng bộ

```text
Producer:
    config.field = 42
    ready = true

Consumer:
    if ready:
        use(config.field)
```

Nếu `ready` và `config` là dữ liệu chia sẻ bình thường không được đồng bộ, consumer có thể đọc trạng thái không được bảo đảm. Ngoài ra, truy cập đồng thời có thể tạo data race theo hợp đồng runtime.

### Cách có release/acquire

```text
Producer:
    config.field = 42
    atomic_store_release(ready, true)

Consumer:
    if atomic_load_acquire(ready):
        use(config.field)
```

Nếu consumer acquire đọc giá trị được công bố bởi producer release theo semantics của atomic, thao tác ghi config trước release happens-before thao tác đọc config sau acquire. Khi đó, consumer được bảo đảm thấy trạng thái đã công bố theo hợp đồng.

### Cách dùng mutex

```text
Producer:
    lock(mutex)
    config.field = 42
    ready = true
    unlock(mutex)

Consumer:
    lock(mutex)
    if ready:
        use(config.field)
    unlock(mutex)
```

Lock/unlock thiết lập vùng truy cập được bảo vệ và quan hệ đồng bộ theo hợp đồng mutex. Cách này thường dễ mở rộng khi có nhiều trường dữ liệu cần được đọc/ghi như một trạng thái thống nhất.

## 23. Các lỗi suy luận phổ biến

| Giả định sai | Vì sao sai | Cách suy luận đúng |
| --- | --- | --- |
| «Cache coherent nên mọi thread luôn thấy mọi ghi theo đúng thứ tự mã nguồn.» | Coherence không đồng nghĩa ordering giữa nhiều địa chỉ | Dùng synchronization theo memory model |
| «CPU thực hiện store trước nên thread khác chắc chắn thấy trước.» | Compiler và phần cứng có thể reorder/hoãn visibility theo hợp đồng | Xét cả compiler, ISA và runtime |
| «Atomic counter nghĩa mọi dữ liệu khác cũng được công bố.» | Atomicity không tự tạo ordering cho dữ liệu khác | Chọn acquire/release hoặc lock khi cần |
| «Có memory fence là không còn data race.» | Fence không tự loại trừ truy cập xung đột | Thiết kế atomic/lock/protocol cho dữ liệu |
| «Một thread ghi xong rồi thread kia đọc sau theo đồng hồ là đủ.» | Thời gian thực không tự tạo happens-before | Cần quan hệ đồng bộ được định nghĩa |
| «Chạy đúng trên x86 thì đúng trên mọi CPU.» | Các ISA có memory ordering khác nhau | Tuân theo hợp đồng runtime và kiểm tra ISA |
| «Compiler không được thay đổi thứ tự câu lệnh.» | Compiler được tối ưu nếu giữ semantics được phép | Đồng bộ hóa đúng để tạo ràng buộc |
| «Volatile luôn là cách đồng bộ thread.» | Semantics volatile tùy môi trường và có thể không đủ | Dùng primitive đồng bộ có hợp đồng rõ |
| «Mutex chỉ khóa CPU, không ảnh hưởng visibility.» | Lock/unlock thường tạo quan hệ đồng bộ và ordering | Dùng đúng cùng primitive trên mọi đường truy cập |
| «SC nghĩa là tất cả thread chạy lần lượt.» | SC là thứ tự logic của các thao tác thuộc phạm vi SC | Thread vẫn có thể chạy song song |

## 24. Quy trình phân tích một lỗi memory ordering

Khi một chương trình có hành vi không ổn định giữa máy, compiler hoặc mức tối ưu hóa, hãy phân tích theo thứ tự:

1. **Xác định dữ liệu chia sẻ:** những biến/vùng nhớ nào được nhiều thread hoặc process truy cập?
2. **Liệt kê thao tác:** ai đọc, ai ghi, có thao tác compound hoặc read-modify-write không?
3. **Tìm data race:** các truy cập xung đột có được atomic hoặc đồng bộ hóa không?
4. **Xác định quan hệ happens-before:** lock, release/acquire, message passing hoặc primitive nào tạo cạnh đồng bộ?
5. **Đọc hợp đồng runtime/API:** semantics chính xác của atomic, volatile, lock và fence là gì?
6. **Đọc memory model ISA:** compiler có thể dùng lệnh nào và lệnh đó bảo đảm ordering ra sao?
7. **Xem tối ưu hóa compiler/JIT:** có biến bị giữ trong thanh ghi, inline hoặc reorder không?
8. **Kiểm tra nhiều nền tảng:** thử kiến trúc và mức tối ưu khác nhau để phát hiện giả định không hợp đồng.
9. **Dùng công cụ phù hợp:** race detector, thread sanitizer, stress test, disassembly hoặc profiler.
10. **Sửa ở tầng hợp đồng:** ưu tiên primitive đồng bộ đúng thay vì chèn delay hoặc dựa vào hành vi tình cờ.

Một lỗi memory ordering có thể khó tái hiện vì phụ thuộc lịch thread, CPU, tải, compiler và tối ưu hóa. Việc chạy stress test nhiều lần không chứng minh chương trình đúng nếu hợp đồng đồng bộ vẫn thiếu.

## 25. Hướng dẫn thiết kế để tránh phụ thuộc vào hành vi tình cờ

- Dùng mutex/monitor khi cần bảo vệ một trạng thái gồm nhiều trường.
- Dùng atomic với memory order rõ ràng cho cờ, bộ đếm hoặc cấu trúc lock-free.
- Dùng release/acquire để công bố dữ liệu khi semantics phù hợp.
- Không dùng volatile như primitive đồng bộ nếu tài liệu runtime không bảo đảm điều đó.
- Tránh chia sẻ dữ liệu mutable nếu có thể truyền bản sao bất biến hoặc chuyển quyền sở hữu.
- Khi dùng shared memory liên process, chọn primitive được hỗ trợ cho phạm vi đó.
- Viết rõ invariant: dữ liệu nào phải được thiết lập trước cờ nào, ai có quyền ghi và ai được đọc.
- Không dựa vào một CPU cụ thể hoặc mức tối ưu hóa cụ thể để có kết quả đúng.
- Đọc tài liệu của runtime, compiler, API và ISA ở đúng phiên bản triển khai.

## 26. Checklist đọc một memory model

Khi đọc tài liệu của runtime hoặc nền tảng, hãy tìm:

- [ ] Những loại truy cập nào được bảo đảm atomic?
- [ ] Có phân biệt atomicity với memory ordering không?
- [ ] Những primitive nào tạo synchronizes-with hoặc happens-before?
- [ ] Semantics của relaxed, acquire, release và sequential consistency là gì?
- [ ] Lock/unlock có bảo đảm visibility nào?
- [ ] Volatile có ý nghĩa gì trong môi trường này?
- [ ] Compiler/JIT được phép tối ưu hóa các truy cập không đồng bộ ra sao?
- [ ] Runtime hỗ trợ shared memory liên process bằng primitive nào?
- [ ] Data race được định nghĩa và xử lý thế nào?
- [ ] Fence nào cần thiết trên các ISA được hỗ trợ?
- [ ] Công cụ nào phát hiện race hoặc kiểm tra ordering?

## 27. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| «Hardware memory model và runtime memory model là một.» | Một cái mô tả bảo đảm của kiến trúc; cái kia là hợp đồng cho chương trình và được ánh xạ xuống phần cứng. |
| «Runtime memory model chỉ dành cho một ngôn ngữ lập trình.» | Hợp đồng có thể đến từ VM, runtime native, framework hoặc API hệ thống. |
| «Cache coherence bảo đảm mọi thứ tự ghi.» | Coherence và consistency/ordering là hai khái niệm khác nhau. |
| «Visibility tự động kéo theo atomicity.» | Một giá trị có thể được nhìn thấy nhưng chuỗi thao tác vẫn không nguyên tử. |
| «Atomicity tự động kéo theo happens-before.» | Ordering phụ thuộc semantics của atomic operation. |
| «Happens-before nghĩa là xảy ra sớm hơn theo đồng hồ.» | Đây là quan hệ thứ tự logic được memory model định nghĩa. |
| «Compiler không reorder khi mã nguồn có thứ tự rõ.» | Compiler được phép tối ưu nếu không vi phạm hợp đồng quan sát. |
| «CPU mạnh hơn thì chương trình thiếu đồng bộ vẫn an toàn.» | Mô hình phần cứng mạnh không sửa data race hoặc compiler assumptions. |
| «Fence thay thế mutex.» | Fence ràng buộc ordering nhưng không tự cung cấp mutual exclusion. |
| «Sequential consistency nghĩa là chỉ một thread chạy tại một thời điểm.» | SC là thứ tự quan sát logic; thực thi vật lý vẫn có thể song song. |
| «Một chương trình chạy đúng trên máy phát triển đã chứng minh ordering đúng.» | Lịch thread và nền tảng có thể che lỗi; cần chứng minh theo hợp đồng. |

## 28. Tự kiểm tra

**Câu 1.** Cache coherence và memory consistency khác nhau ở điểm trọng tâm nào?

**Câu 2.** Vì sao một chương trình cần xét cả compiler reordering lẫn hardware reordering?

**Câu 3.** Một atomic counter dùng relaxed ordering có tự công bố payload được ghi trước đó cho thread khác không?

**Câu 4.** Quan hệ happens-before thường được hình thành từ những thành phần nào?

**Câu 5.** Vì sao thấy `ready == true` không đủ để kết luận payload đã được công bố an toàn nếu cờ không có synchronization?

**Câu 6.** Acquire/release phối hợp thế nào để consumer nhìn thấy dữ liệu producer đã chuẩn bị?

**Câu 7.** Memory fence có tự làm thao tác tăng counter trở thành atomic không?

**Câu 8.** Vì sao chương trình có thể chạy đúng trên một kiến trúc nhưng lỗi trên kiến trúc khác?

**Câu 9.** Một runtime dùng volatile để bảo đảm một số lần đọc không bị loại bỏ. Có thể kết luận volatile thay thế mutex không?

**Câu 10.** Trong shared memory giữa hai process, vì sao cần kiểm tra primitive đồng bộ có hỗ trợ liên tiến trình?

### Gợi ý đáp án

1. Coherence tập trung vào sự nhất quán của một vị trí/địa chỉ; consistency quy định thứ tự quan sát các thao tác trên một hoặc nhiều vị trí.
2. Compiler có thể thay đổi mã khi sinh lệnh; CPU có thể thực hiện/hiển thị thao tác theo ISA. Cần bảo vệ hợp đồng ở cả hai tầng.
3. **Không.** Relaxed thường bảo đảm atomicity của chính counter nhưng không tạo ordering để công bố payload.
4. Program order, quan hệ synchronizes-with và tính bắc cầu của happens-before.
5. Vì thao tác ghi payload và ghi cờ có thể chưa được nối bằng quan hệ ordering; consumer có thể thấy cờ nhưng không có bảo đảm cần thiết cho payload.
6. Producer ghi payload rồi release-store cờ; consumer acquire-load quan sát giá trị được công bố tương ứng; thao tác ghi trước release happens-before thao tác đọc sau acquire.
7. **Không.** Fence ràng buộc thứ tự; thao tác read-modify-write cần primitive atomic hoặc lock.
8. Các ISA có memory ordering khác nhau; nền tảng có mô hình mạnh hơn có thể che giả định thiếu đồng bộ vốn bị lộ trên mô hình yếu hơn.
9. **Không.** Semantics volatile phụ thuộc môi trường và không mặc nhiên cung cấp mutual exclusion hay ordering đầy đủ.
10. Primitive chỉ dùng trong một process có thể không phối hợp đúng giữa các process; cần API và thuộc tính được thiết kế cho shared memory liên tiến trình.

## 29. Ghi nhớ

Khi phân tích thao tác bộ nhớ đồng thời, hãy hỏi:

1. **Phần cứng bảo đảm gì?** ISA cho phép những thứ tự, atomic và fence nào?
2. **Runtime cam kết gì?** API/VM định nghĩa visibility, ordering và data race ra sao?
3. **Compiler/JIT có thể làm gì?** Các tối ưu hóa nào được phép trước khi sinh lệnh máy?
4. **Quan hệ đồng bộ nằm ở đâu?** Có happens-before qua lock, release/acquire hoặc message passing không?
5. **Thuộc tính nào đang thiếu?** Visibility, ordering hay atomicity?

Mô hình bộ nhớ phần cứng mô tả cách CPU và hệ thống bộ nhớ thực hiện các thao tác; hợp đồng bộ nhớ của môi trường thực thi mô tả những gì chương trình được phép dựa vào. Cache coherence không thay thế memory ordering; atomicity không tự tạo visibility cho dữ liệu khác; fence không tự cung cấp mutual exclusion. Compiler, runtime và phần cứng phải phối hợp để bảo toàn hợp đồng ở mọi nền tảng được hỗ trợ.

Đối với **runtime của chương trình và phần mềm nói chung**, phân biệt hai tầng này giúp thiết kế giao tiếp giữa thread/process an toàn, tránh dựa vào thứ tự tình cờ của một CPU và hiểu vì sao một chương trình có thể lỗi khi đổi compiler, mức tối ưu hóa hoặc kiến trúc phần cứng.
