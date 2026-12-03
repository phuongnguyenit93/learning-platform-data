# Điểm an toàn, thời gian tạm dừng và nguyên nhân chờ

## 1. Vì sao garbage collection cần điểm an toàn?

Garbage collector (GC) phải xác định đối tượng nào còn được chương trình sử dụng và đối tượng nào có thể thu hồi. Trong lúc chương trình đang chạy, các thread có thể tạo đối tượng, thay đổi tham chiếu, giữ địa chỉ đối tượng trong thanh ghi hoặc đang thực hiện một thao tác ghi. Nếu collector quan sát trạng thái bộ nhớ đúng vào giữa một thay đổi, nó có thể bỏ sót tham chiếu đang còn hiệu lực hoặc di chuyển đối tượng trong khi mã ứng dụng vẫn dùng địa chỉ cũ.

Để tránh điều đó, nhiều runtime phối hợp với các thread đang thực thi tại những trạng thái mà runtime có thể **quan sát và xử lý tham chiếu một cách an toàn**. Những trạng thái hoặc vị trí phối hợp như vậy thường được gọi là **điểm an toàn (safepoint)**. Khi cần một pha thu gom không cho mã ứng dụng thay đổi heap, runtime yêu cầu các thread đi tới điểm an toàn hoặc chuyển sang trạng thái mà collector biết cách xử lý.

Bài học thuộc chương **Thu gom rác** của **RUNTIME_FUNDAMENTALS** — tìm hiểu runtime độc lập với ngôn ngữ lập trình. Runtime trong bài là runtime của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình. Cơ chế safepoint có thể xuất hiện trong runtime quản lý bộ nhớ, máy ảo, môi trường thực thi có GC và các hệ thống cần phối hợp thread khi kiểm tra hoặc di chuyển đối tượng.

**Ý chính:** safepoint là cơ chế phối hợp để runtime biết trạng thái tham chiếu của thread; pause là khoảng thời gian một phần hoặc toàn bộ mã ứng dụng bị tạm dừng; nguyên nhân chờ có thể nằm ở việc đợi thread tới safepoint, công việc GC, cấp phát bộ nhớ hoặc các điểm nghẽn khác. Ba khái niệm này liên quan nhưng không đồng nghĩa.

## 2. Safepoint là gì?

**Safepoint** là một vị trí hoặc trạng thái thực thi mà tại đó runtime có thể dừng hoặc kiểm tra thread theo quy tắc an toàn của nó. Đối với một GC có thể di chuyển đối tượng, runtime cần biết chính xác những tham chiếu nào đang tồn tại để cập nhật chúng nếu đối tượng đổi vị trí.

Safepoint có thể được thiết lập tại những vị trí do compiler/runtime kiểm soát, chẳng hạn:

- Một số điểm gọi hàm hoặc chuyển tiếp giữa các đoạn mã.
- Đầu/cuối vòng lặp hoặc cạnh quay lại của vòng lặp.
- Điểm cấp phát đối tượng có thể cần phối hợp với GC.
- Điểm chuyển giữa mã được quản lý và mã native/ngoại vi.
- Một điểm polling mà thread kiểm tra xem runtime có đang yêu cầu phối hợp hay không.

Các vị trí chính xác tùy compiler, runtime, kiến trúc và thuật toán GC. Không phải mọi lệnh máy đều là safepoint, và không phải mọi runtime đều dùng cùng một cơ chế.

### Safepoint không phải là một «khoảng nghỉ tùy ý»

Tại safepoint, runtime có thể xác định:

- Thread đang ở đâu trong mã thực thi.
- Những tham chiếu nào trong stack, thanh ghi hoặc vùng runtime cần được xem là root.
- Trạng thái nào có thể được dừng, quét, cập nhật hoặc tiếp tục.
- Thread có đang ở trong một vùng critical/native mà GC chưa thể xử lý trực tiếp không.

Safepoint vì vậy là một phần của hợp đồng giữa compiler, runtime, GC và thread; không đơn giản là đặt một lệnh sleep vào chương trình.

## 3. Vì sao collector không thể quét heap tùy ý?

Giả sử một thread đang chuyển tham chiếu từ biến A sang biến B:

```text
Trước thao tác:
    A ─────> Object X
    B = null

Thread đang cập nhật:
    B = A
    A = null

Sau thao tác:
    A = null
    B ─────> Object X
```

Nếu collector quan sát ở một trạng thái trung gian không được mô hình GC cho phép, nó có thể diễn giải sai đồ thị tham chiếu. Với collector di chuyển đối tượng, vấn đề còn nghiêm trọng hơn: khi object chuyển sang địa chỉ mới, mọi tham chiếu đang được giữ ở stack hoặc thanh ghi phải được nhận diện và cập nhật đúng.

Safepoint giúp runtime quan sát trạng thái thread ở một vị trí đã được xác định, khi các quy tắc lưu trữ tham chiếu và metadata của compiler cho phép collector làm việc an toàn.

### Có phải mọi GC đều dừng toàn bộ thread?

Không. Một số collector dùng **stop-the-world (STW)** cho một hoặc nhiều pha; một số collector thực hiện phần lớn công việc đồng thời với ứng dụng và chỉ dừng thread trong các pha ngắn; một số runtime dùng handshake hoặc cơ chế phối hợp hẹp hơn. Safepoint là một cách phối hợp phổ biến, nhưng chi tiết dừng và phạm vi dừng phụ thuộc thiết kế runtime.

## 4. Thread đi tới safepoint bằng cách nào?

Một mô hình thường gặp là **safepoint polling**:

1. Runtime đặt một cờ hoặc trạng thái báo hiệu yêu cầu safepoint.
2. Các thread đang chạy tới điểm polling trong mã đã được biên dịch.
3. Thread kiểm tra yêu cầu và chuyển sang trạng thái dừng/phối hợp.
4. Runtime đợi các thread thuộc phạm vi yêu cầu đều ở trạng thái an toàn.
5. GC hoặc thao tác runtime cần thiết được thực hiện.
6. Runtime bỏ yêu cầu; thread tiếp tục thực thi.

```mermaid
sequenceDiagram
    participant GC as Runtime / GC
    participant A as Thread A
    participant B as Thread B
    participant C as Thread C
    GC->>A: Yêu cầu safepoint
    GC->>B: Yêu cầu safepoint
    GC->>C: Yêu cầu safepoint
    A->>A: Đi tới polling point
    A-->>GC: Đã ở trạng thái an toàn
    B->>B: Đi tới polling point
    B-->>GC: Đã ở trạng thái an toàn
    C->>C: Hoàn tất vùng native / chuyển trạng thái
    C-->>GC: Đã ở trạng thái an toàn
    GC->>GC: Thực hiện pha cần dừng ứng dụng
    GC-->>A: Cho tiếp tục
    GC-->>B: Cho tiếp tục
    GC-->>C: Cho tiếp tục
```

Đây là trình tự khái niệm. Runtime có thể dùng polling page, cờ trong thread-local state, handshake, tín hiệu hoặc cơ chế nền tảng khác. Một số thread đang blocked hoặc đã ở trạng thái an toàn có thể không cần chạy tới polling point theo cùng cách với thread đang thực thi mã ứng dụng.

## 5. Safepoint polling và polling page

Một số runtime đặt một thao tác kiểm tra nhẹ tại các vị trí được compiler chọn. Trong trạng thái bình thường, thao tác này có chi phí thấp. Khi GC yêu cầu dừng, runtime thay đổi trạng thái của một vùng hoặc cờ mà thao tác polling quan sát được.

Một kỹ thuật có thể dùng là **polling page**: thread đọc một địa chỉ được ánh xạ đặc biệt. Bình thường, thao tác đọc diễn ra nhanh; khi cần phối hợp, runtime thay đổi quyền truy cập hoặc trạng thái trang để thread đi vào handler phù hợp.

Không phải runtime nào cũng dùng polling page. Cách hiện thực có thể là kiểm tra cờ trong thread-local data, một lệnh load có điều kiện, handshake hoặc một cơ chế khác.

### Tại sao vị trí polling quan trọng?

Nếu compiler chỉ đặt điểm polling ở các vị trí quá xa nhau, một thread chạy trong đoạn mã dài có thể mất nhiều thời gian mới tới điểm tiếp theo. Khi đó GC đã yêu cầu dừng nhưng vẫn phải chờ thread đó.

Mặt khác, polling quá thường xuyên có thể tăng chi phí kiểm tra trong đường thực thi bình thường. Compiler/runtime cần cân bằng giữa chi phí polling và độ trễ đạt safepoint.

## 6. Stack map và cách runtime tìm tham chiếu

Để collector quét chính xác các tham chiếu trong thread, compiler/runtime có thể tạo **stack map**, **oop map** hoặc metadata tương đương. Metadata này mô tả tại một vị trí thực thi cụ thể:

- Thanh ghi nào đang chứa tham chiếu tới đối tượng.
- Vị trí stack nào chứa tham chiếu.
- Vùng nào là dữ liệu thường, không phải pointer/reference.
- Một số trạng thái hoặc vị trí của frame có ý nghĩa gì với GC và unwinder.

Ví dụ khái niệm:

```text
Tại safepoint S:
  register R1 -> managed object reference
  stack slot +16 -> managed object reference
  stack slot +24 -> integer value (không phải reference)
  register R4 -> temporary pointer / trạng thái theo metadata
```

Nếu collector nhầm số nguyên thành pointer, nó có thể giữ đối tượng không cần thiết hoặc gây lỗi khi cập nhật tham chiếu. Nếu bỏ sót một tham chiếu thật, object đang được dùng có thể bị thu hồi hoặc di chuyển mà không cập nhật nơi giữ nó.

### Precise và conservative scanning

- **Precise GC** dùng metadata hoặc quy tắc biểu diễn để phân biệt tham chiếu với dữ liệu thông thường.
- **Conservative GC** có thể coi một số giá trị có vẻ giống địa chỉ là tham chiếu tiềm năng, nhằm tránh thu hồi nhầm nhưng có thể giữ lại đối tượng không cần thiết.

Safepoint và stack map thường đặc biệt quan trọng với runtime cần quét chính xác stack/register. Collector conservative có thể dùng cách quét khác, nhưng vẫn cần một mô hình an toàn để không thu hồi dữ liệu đang được sử dụng.

## 7. Stop-the-world pause là gì?

**Stop-the-world (STW)** là pha mà runtime tạm dừng các thread ứng dụng thuộc phạm vi quản lý để thực hiện công việc GC hoặc thao tác runtime cần một trạng thái ổn định.

Trong lúc STW:

- Thread ứng dụng không tiếp tục thực thi mã managed thuộc phạm vi đã dừng.
- GC worker hoặc runtime thread có thể tiếp tục làm việc.
- Một số thread blocked/native có thể được xử lý theo quy tắc riêng của runtime.
- Các hoạt động I/O ở bên ngoài process vẫn có thể tiếp diễn, nhưng callback hoặc xử lý tiếp theo trong thread bị dừng sẽ chờ.

STW không có nghĩa toàn bộ máy tính ngừng hoạt động. Hệ điều hành vẫn lập lịch tiến trình khác, thiết bị vẫn có thể hoàn tất I/O và GC worker có thể đang sử dụng CPU.

### Pause ảnh hưởng tới ứng dụng thế nào?

Nếu request đang được xử lý bởi thread bị dừng, thời gian phản hồi của request có thể tăng thêm khoảng thời gian pause và các chi phí liên quan. Nếu nhiều request cùng phụ thuộc vào thread pool bị dừng, độ trễ có thể xuất hiện thành đợt.

Một pause ngắn vẫn có thể ảnh hưởng đáng kể tới p99 latency nếu nó xảy ra đúng lúc request quan trọng đang chờ.

## 8. Safepoint time và GC pause time khác nhau thế nào?

Các runtime và công cụ quan sát có thể dùng tên metric khác nhau. Cần đọc định nghĩa cụ thể, nhưng có thể phân biệt các khoảng thời gian:

| Khoảng thời gian | Nội dung |
| --- | --- |
| **Safepoint synchronization time** | Thời gian từ lúc phát yêu cầu tới khi các thread cần thiết đạt trạng thái an toàn |
| **Time at safepoint / pause duration** | Thời gian thread ứng dụng ở trạng thái dừng trong vùng safepoint |
| **GC work time** | Thời gian collector thực hiện mark, scan, copy, compact hoặc công việc khác |
| **Concurrent GC time** | Thời gian GC làm việc đồng thời với ứng dụng; không nhất thiết là pause |
| **Total wall-clock impact** | Tổng tác động tới request/throughput, có thể gồm chờ safepoint, pause, CPU contention và thời gian phục hồi |

Trong một số log, «safepoint duration» có thể bao gồm cả thời gian đồng bộ và thời gian thao tác; trong công cụ khác, hai phần được báo riêng. Không nên so sánh số liệu giữa runtime hoặc phiên bản công cụ khi chưa biết cách đo.

Một pause được ghi là 20 ms không nhất thiết có nghĩa toàn bộ hoạt động liên quan GC chỉ tốn 20 ms. Collector có thể đã chạy concurrent trong nhiều giây trước đó, hoặc thread ứng dụng có thể còn chịu chi phí sau khi được tiếp tục.

## 9. Vì sao runtime phải chờ thread tới safepoint?

Khi runtime yêu cầu STW, nó cần mọi thread thuộc phạm vi cần thiết ở trạng thái an toàn. Thời gian chờ thường bị quyết định bởi thread chậm nhất đạt trạng thái đó.

Các nguyên nhân thường gặp:

- Thread đang chạy vòng lặp dài mà không có polling point phù hợp.
- Thread ở trong đoạn mã native/foreign chưa chuyển về trạng thái mà runtime quản lý.
- Thread đang giữ một vùng critical hoặc pinning không thể bị dừng theo cách thông thường.
- Thread bị scheduler trì hoãn do CPU quá tải.
- Thread đang chờ lock hoặc thực hiện thao tác đồng bộ kéo dài.
- Một thread đang ở trạng thái chuyển tiếp giữa managed và native.

### Ví dụ một thread làm chậm safepoint

```text
Thread A: polling point → safepoint reached
Thread B: polling point → safepoint reached
Thread C: long-running native call -----------------> returns
                                                        |
                                                        v
                                               safepoint reached

GC: request ────────────────────────────────────────────┘
    waits for A, B and C before beginning STW work
```

Thread A và B đã sẵn sàng, nhưng runtime vẫn có thể phải chờ C vì C đang ở trong vùng chưa thể quét hoặc dừng an toàn. Khi C quay lại trạng thái được quản lý, runtime mới tiếp tục.

## 10. Thread đang ở native code hoặc blocked state

Ứng dụng có thể gọi thư viện native, driver, hệ thống I/O hoặc API bên ngoài runtime. Trong thời gian đó, thread có thể không chạy mã managed và không đi qua polling point managed thông thường.

Runtime thường cần biết thread đang ở trạng thái nào:

- **Managed/runnable:** đang thực thi mã mà GC có thể phối hợp qua safepoint.
- **Blocked/waiting:** đang chờ I/O, lock, condition hoặc sự kiện; runtime có thể xem trạng thái này là an toàn nếu các tham chiếu cần thiết đã được ghi nhận.
- **Native/foreign:** đang thực thi mã bên ngoài runtime; cần quy tắc chuyển trạng thái, pinning hoặc handle để GC không di chuyển/thu hồi dữ liệu mà native code đang dùng.
- **At safepoint:** đã tới trạng thái phối hợp cần thiết.

Các tên trạng thái khác nhau theo runtime. Điểm quan trọng là **blocked không tự động đồng nghĩa với an toàn**, và **native code không tự động làm GC bị kẹt**. Runtime có thể hỗ trợ native transition, handle, pinning hoặc handshake để xử lý các trường hợp này.

### Critical native section

Một số API cho phép native code truy cập trực tiếp vùng dữ liệu được GC quản lý trong một khoảng thời gian. Nếu runtime không thể di chuyển đối tượng khi native code đang giữ địa chỉ thô, nó có thể pin đối tượng hoặc trì hoãn một số công việc. Pinning quá nhiều hoặc kéo dài có thể làm giảm hiệu quả compaction và tăng phân mảnh.

## 11. Handshake và phối hợp hẹp hơn safepoint toàn cục

Không phải mọi thao tác runtime đều cần dừng tất cả thread. Một số runtime dùng **thread handshake** hoặc cơ chế phối hợp cục bộ để yêu cầu một thread cụ thể thực hiện thao tác ở điểm an toàn của chính nó.

Ví dụ, runtime có thể cần:

- Cập nhật một trạng thái thread-local.
- Thu thập thông tin stack của một thread.
- Thực hiện một thao tác quản lý tham chiếu giới hạn.
- Đồng bộ một trạng thái runtime mà không cần dừng toàn bộ ứng dụng.

Handshake có thể giảm phạm vi ảnh hưởng so với global safepoint, nhưng không loại bỏ mọi chi phí phối hợp. Nếu thao tác cần trạng thái toàn cục nhất quán, runtime vẫn có thể phải phối hợp nhiều thread hoặc dùng pha dừng rộng hơn.

## 12. Các pha GC có thể tạo pause

Một chu kỳ GC có thể gồm nhiều pha. Tên gọi và thứ tự phụ thuộc thuật toán:

| Pha khái quát | Công việc | Có thể cần pause? |
| --- | --- | --- |
| **Initial mark/root snapshot** | Ghi nhận tập root ban đầu hoặc trạng thái bắt đầu marking | Thường có thể cần pause ngắn |
| **Concurrent marking** | Duyệt đồ thị đối tượng trong khi ứng dụng tiếp tục chạy | Thường chạy đồng thời |
| **Remark/final mark** | Hoàn tất những thay đổi tham chiếu phát sinh trong lúc concurrent marking | Có thể cần pause |
| **Reference processing** | Xử lý weak/soft/phantom hoặc loại tham chiếu đặc biệt theo runtime | Có thể nằm trong hoặc ngoài pause |
| **Evacuation/copying** | Di chuyển đối tượng sống sang vùng mới | Có thể cần pause hoặc phối hợp đồng thời tùy collector |
| **Pointer update/relocation** | Cập nhật tham chiếu sau khi di chuyển | Có thể cần pause, barrier hoặc cơ chế concurrent |
| **Compaction** | Gom vùng nhớ để giảm phân mảnh | Thường có thể cần phối hợp mạnh; cách làm tùy collector |
| **Cleanup/reclaim** | Thu hồi vùng không còn dùng và cập nhật metadata | Có thể chạy concurrent hoặc trong pause |

Không phải collector nào cũng có tất cả các pha trên. Ví dụ, collector không di chuyển có thể không cần evacuation; collector concurrent có thể dùng read/write barrier để giảm công việc dừng; collector thế hệ có thể thu gom một vùng nhỏ thay vì toàn heap.

## 13. Vì sao một số pha cần dừng ứng dụng?

Một số công việc cần trạng thái heap nhất quán hoặc cần cập nhật tham chiếu mà ứng dụng không thể đồng thời ghi vào cùng vị trí:

- Chụp chính xác root ban đầu.
- Hoàn tất đánh dấu sau khi các thread đã tạo/thay đổi tham chiếu.
- Di chuyển object và cập nhật tất cả tham chiếu mà không để thread dùng địa chỉ cũ.
- Chuyển quyền sở hữu vùng nhớ hoặc thay đổi bảng ánh xạ đối tượng.
- Thực hiện compaction theo cách không có read/write barrier hỗ trợ đồng thời.

Các collector concurrent có thể thay thế một phần pause bằng barrier, metadata hoặc giao thức đồng bộ phức tạp hơn. Điều đó không có nghĩa pause biến mất hoàn toàn; thường vẫn có những pha ngắn cần phối hợp.

### Write barrier và read barrier

- **Write barrier** là thao tác được thực hiện khi mã ghi tham chiếu, giúp GC ghi nhận thay đổi hoặc duy trì invariant trong lúc concurrent marking.
- **Read barrier** là thao tác khi mã đọc tham chiếu, có thể giúp phát hiện hoặc xử lý tham chiếu tới object đã di chuyển.

Barrier cho phép collector làm việc đồng thời với mutator trong một số thiết kế, nhưng có chi phí cho đường đọc/ghi và yêu cầu runtime/compiler tuân thủ giao thức chính xác.

## 14. Nguyên nhân chờ không phải lúc nào cũng là GC pause

Khi thấy thread «đứng» hoặc request chậm, không nên quy mọi thời gian chờ cho STW. Có thể phân loại:

| Nguyên nhân | Điều xảy ra | Dấu hiệu |
| --- | --- | --- |
| **Safepoint synchronization** | Runtime chờ thread tới trạng thái an toàn | Log cho thấy thời gian sync lớn hơn thời gian GC work |
| **STW GC work** | Thread ứng dụng bị dừng trong pha GC | Pause event có nguyên nhân và thời lượng rõ |
| **Allocation stall** | Thread cần cấp phát nhưng chưa có vùng phù hợp hoặc phải chờ GC/reclaim | Độ trễ tăng quanh allocation, heap pressure cao |
| **Mutator assist** | Thread ứng dụng tự làm một phần công việc GC để hỗ trợ collector | Thread chạy nhưng throughput nghiệp vụ giảm |
| **GC worker contention** | GC worker tranh CPU hoặc tài nguyên với ứng dụng | GC duration tăng khi CPU saturation cao |
| **Lock contention** | Thread chờ mutex/monitor/allocator lock | Stack trace hoặc profiler cho thấy thời gian chờ lock |
| **OS scheduling delay** | Thread chưa được CPU lập lịch kịp | CPU run queue cao, thread runnable nhưng không chạy |
| **Paging/swap** | Trang nhớ cần thiết phải được nạp từ backing store | Page fault, disk I/O hoặc memory pressure |
| **I/O hoặc downstream wait** | Thread chờ mạng, đĩa hoặc dịch vụ ngoài | Thời gian blocked tăng, không nhất thiết có GC event |

Một request có thể chịu nhiều nguyên nhân nối tiếp nhau. Ví dụ, GC pause làm thread pool ngừng xử lý; queue tăng; sau khi resume, request tiếp tục nhưng phải chờ database. Chỉ nhìn thời gian request tổng sẽ không xác định được phần nào do GC.

## 15. Allocation pressure và GC trigger

Một nguyên nhân phổ biến khiến GC bắt đầu là **allocation pressure**: chương trình tạo đối tượng nhanh hơn tốc độ thu hồi hoặc vùng cấp phát hiện tại sắp hết.

GC có thể được kích hoạt khi:

- Eden/young generation hoặc allocation region hết chỗ.
- Heap đạt ngưỡng occupancy hoặc trigger threshold.
- Một yêu cầu cấp phát lớn cần vùng đủ phù hợp.
- Runtime nhận thấy mức sử dụng heap hoặc native resource vượt ngưỡng.
- Có yêu cầu explicit collection từ API hoặc công cụ.
- Một chu kỳ concurrent cần bắt đầu sớm để tránh cạn vùng trống.

Khi allocation không thể hoàn tất ngay, thread có thể phải chờ một pha GC, lấy thêm vùng nhớ hoặc xử lý đường cấp phát chậm. Đây là **allocation stall**, có thể xảy ra ngay cả khi GC event không tạo một pause dài tương ứng.

### Cấp phát lớn

Một object rất lớn có thể cần vùng liên tục hoặc vùng đặc biệt tùy allocator/collector. Nếu vùng phù hợp không có sẵn, runtime có thể kích hoạt collection, tìm vùng khác, compact hoặc báo lỗi cấp phát. Không phải mọi GC đều xử lý object lớn giống nhau.

## 16. Mutator assist: ứng dụng tham gia làm công việc GC

Trong một số collector concurrent, thread ứng dụng (*mutator*) có thể phải thực hiện một phần công việc GC thay vì chỉ tiếp tục logic nghiệp vụ. Cơ chế này thường được gọi là **mutator assist** hoặc allocation assist.

Ví dụ, khi một thread cấp phát nhiều đối tượng, runtime có thể yêu cầu thread đó hỗ trợ marking hoặc copying để collector theo kịp tốc độ cấp phát.

Điều này có thể khiến:

- CPU time của thread tăng nhưng throughput nghiệp vụ không tăng tương ứng.
- Độ trễ một số request tăng dù không có STW pause dài.
- Allocation rate cao làm công việc assist tăng.
- Một số thread làm nhiều GC work hơn thread khác tùy workload.

Mutator assist không nhất thiết là lỗi. Nó là cách phân phối công việc để GC đáp ứng mục tiêu bộ nhớ, nhưng có thể ảnh hưởng latency và cần được nhận diện trong profiler/GC metrics.

## 17. Concurrent GC giảm pause nhưng có đánh đổi

**Concurrent GC** thực hiện một phần công việc thu gom trong khi thread ứng dụng vẫn chạy. Nó có thể giảm thời gian STW, nhưng thường phải trả chi phí khác:

- Dùng CPU song song với ứng dụng.
- Dùng barrier khi đọc/ghi tham chiếu.
- Có thể phải đánh dấu lại do mutator tiếp tục thay đổi đồ thị đối tượng.
- Có thể cần vùng nhớ dự phòng trong khi object đang được đánh dấu/di chuyển.
- Có thể gặp allocation stall nếu collector không thu hồi kịp tốc độ cấp phát.

### Concurrent không có nghĩa zero-pause

Một collector có thể có:

1. Pause ngắn để chụp root.
2. Marking đồng thời.
3. Pause ngắn để remark.
4. Evacuation hoặc update references theo cách concurrent hay theo từng vùng.
5. Pause ngắn để hoàn tất một số chuyển đổi trạng thái.

Mục tiêu thường là giảm pause dài hoặc kiểm soát độ trễ, không nhất thiết loại bỏ mọi lần dừng.

## 18. Những yếu tố làm pause dài hơn

| Yếu tố | Vì sao có thể kéo dài pause |
| --- | --- |
| **Heap/object graph lớn** | Cần quét hoặc xử lý nhiều tham chiếu hơn |
| **Nhiều thread** | Cần phối hợp nhiều thread và thu thập trạng thái của chúng |
| **Thread chậm tới safepoint** | Runtime phải đợi thread cuối cùng trong phạm vi yêu cầu |
| **Nhiều root/handle** | Tập root lớn làm tăng công việc scan |
| **Object graph dày đặc** | Nhiều cạnh tham chiếu cần duyệt/cập nhật |
| **Nhiều object sống** | Marking/copying/compaction có thể phải xử lý nhiều dữ liệu |
| **Pinning/native critical region** | Một số object hoặc vùng nhớ khó di chuyển/thu hồi |
| **CPU contention** | GC worker hoặc thread phối hợp không nhận đủ CPU |
| **Memory pressure** | Cấp trang, paging hoặc reclaim làm công việc chậm |
| **Reference/finalizer processing** | Một số loại tham chiếu hoặc cleanup cần xử lý thêm |

Không thể kết luận pause dài chỉ vì heap lớn. Một heap lớn nhưng ít object sống và có collector phù hợp có thể có pause ngắn; một heap nhỏ với nhiều root, thread bị kẹt hoặc CPU quá tải vẫn có thể tạo pause đáng kể.

## 19. Safepoint latency và safepoint bias

**Safepoint latency** là thời gian cần để các thread đạt trạng thái an toàn sau khi runtime yêu cầu. Đây là phần khác với thời gian collector thực sự làm công việc trong pause.

Một thread có thể làm tăng safepoint latency nếu:

- Nó ở trong vòng lặp dài không có polling point phù hợp.
- Nó chạy mã native chưa báo trạng thái.
- Nó đang ở vùng critical không thể chuyển trạng thái.
- Nó bị scheduler trì hoãn.
- Nó giữ một trạng thái runtime cần được giải phóng trước khi phối hợp.

Một số log hoặc công cụ dùng khái niệm **safepoint bias** để chỉ chênh lệch/thiên lệch giữa thời điểm yêu cầu safepoint và thời điểm thread thực sự ghi nhận hoặc phản hồi yêu cầu, hoặc cách thời gian được quy vào pha đồng bộ. Cách định nghĩa cụ thể phụ thuộc runtime và công cụ; cần đọc tài liệu metric trước khi diễn giải.

### Phân tích theo thread

Nếu một event có thời gian sync dài, hãy tìm:

- Thread nào là thread cuối cùng đạt safepoint?
- Thread đó đang chạy managed code, native code hay blocked?
- Có stack trace hoặc native stack tại thời điểm yêu cầu không?
- Có một vòng lặp nóng hoặc đoạn xử lý dài không yield/poll không?
- CPU có bị bão hòa khiến thread không được lập lịch không?

Không nên chỉ tăng tần suất GC hoặc thay heap size nếu nguyên nhân thực sự là một thread không tới safepoint đúng lúc.

## 20. Safepoint trong vòng lặp dài và native call

Một vòng lặp xử lý rất dài có thể khiến thread ở xa điểm polling tiếp theo. Một đoạn native call kéo dài cũng có thể không đi qua cơ chế polling của runtime managed.

Ví dụ pseudocode:

    while has_more_data():
        process_large_chunk_without_runtime_polling()

Nếu compiler/runtime không đặt điểm phối hợp đủ phù hợp trong vòng lặp này, thread có thể phản hồi safepoint chậm. Cách xử lý không phải tùy tiện thêm sleep, mà cần xem:

- Runtime có hỗ trợ safepoint poll hoặc yield trong vòng lặp không?
- Có thể chia công việc thành batch nhỏ hơn không?
- Native API có cơ chế báo trạng thái blocked/transition không?
- Có thể tránh giữ con trỏ managed thô qua thời gian native call không?
- Có cần pin object hoặc dùng handle theo hợp đồng runtime không?

Đây là vấn đề tích hợp giữa mã ứng dụng, compiler, runtime và thư viện native.

## 21. Finalizer và reference processing có thể tạo thêm công việc

Một số runtime có các loại tham chiếu đặc biệt hoặc cơ chế finalization. Collector có thể phải:

- Xác định đối tượng chỉ còn được giữ bởi weak/soft/phantom reference.
- Xử lý hàng đợi reference.
- Lên lịch finalizer hoặc cleanup callback.
- Phối hợp với thread chuyên trách thực hiện cleanup.

Các công việc này có thể xảy ra trong pha GC, concurrent phase hoặc sau pause tùy runtime. Finalizer chậm hoặc bị chặn có thể khiến đối tượng chưa được thu hồi đúng lúc, làm tăng bộ nhớ giữ lại dù GC đã phát hiện đối tượng không còn được dùng thông thường.

Không nên giả định finalizer chạy ngay khi object trở nên unreachable hoặc chạy trong cùng thread với GC. Cơ chế và thời điểm phụ thuộc runtime.

## 22. Đọc log và metric GC

Khi phân tích GC, cần ghép các metric thay vì chỉ xem một con số pause:

| Metric | Câu hỏi cần trả lời |
| --- | --- |
| **GC cause/reason** | Vì sao chu kỳ hoặc pha GC bắt đầu? |
| **Safepoint sync time** | Mất bao lâu để các thread phối hợp? |
| **Pause duration** | Thread ứng dụng bị dừng trong bao lâu? |
| **GC work duration** | Collector làm việc bao lâu và ở pha nào? |
| **Heap before/after** | GC thu hồi được bao nhiêu và còn bao nhiêu object sống? |
| **Allocation rate** | Ứng dụng tạo dữ liệu mới nhanh tới mức nào? |
| **Promotion/survival rate** | Bao nhiêu object sống qua các thế hệ/vùng? |
| **Concurrent CPU time** | GC chiếm bao nhiêu CPU khi ứng dụng vẫn chạy? |
| **Allocation stall/assist** | Thread ứng dụng có phải chờ hoặc làm GC work không? |
| **Thread state/stack** | Thread nào làm chậm safepoint hoặc đang chờ tài nguyên? |

Tên metric và đơn vị có thể khác giữa các runtime. Một công cụ có thể ghi pause là thời gian STW thuần; công cụ khác có thể gộp synchronization hoặc cleanup. Luôn kiểm tra định nghĩa event.

## 23. Ví dụ đọc một sự kiện safepoint

Giả sử log khái niệm ghi:

```text
Safepoint operation: GC collection
Requested at: 10:00:00.000
All threads safe at: 10:00:00.085
GC pause work: 10:00:00.085 - 10:00:00.112
Resume: 10:00:00.114

Synchronization: 85 ms
Pause work: 27 ms
Release/resume overhead: 2 ms
```

Diễn giải:

- Runtime mất 85 ms để tất cả thread cần thiết đạt trạng thái an toàn.
- Công việc dừng ứng dụng trong pha GC mất 27 ms.
- Việc giải phóng trạng thái và cho thread tiếp tục mất thêm 2 ms.
- Tác động wall-clock từ lúc yêu cầu tới lúc resume là khoảng 114 ms.

Trong ví dụ này, thời gian đợi thread tới safepoint lớn hơn thời gian GC work. Tối ưu thuật toán GC có thể không giải quyết nguyên nhân chính; cần điều tra thread làm chậm đồng bộ.

Các số liệu trên chỉ minh họa cách tách pha, không phải ngưỡng chuẩn hay số đo từ runtime cụ thể.

## 24. Ví dụ: pause ngắn nhưng request latency vẫn cao

Một dịch vụ có GC pause 15 ms, nhưng p99 request latency tăng thêm 200 ms trong đợt tải cao. Có thể tồn tại nhiều nguyên nhân:

1. Safepoint synchronization mất thêm thời gian trước pause.
2. GC concurrent sử dụng CPU khiến thread xử lý request chậm.
3. Allocation stall khiến request chờ vùng nhớ.
4. Mutator assist làm thread ứng dụng thực hiện GC work.
5. Sau khi pause kết thúc, queue backlog tăng và request phải chờ worker.
6. Database hoặc dịch vụ ngoài đang có latency cao cùng thời điểm.

Để phân biệt, cần đối chiếu timeline request, GC log, thread state, allocation rate, queue depth và downstream latency. Một tương quan thời gian không tự chứng minh GC là nguyên nhân duy nhất.

## 25. Cách điều tra pause dài hoặc chờ lâu

Một quy trình điều tra có thể thực hiện theo thứ tự:

1. **Xác định loại thời gian tăng:** pause, safepoint sync, concurrent GC, allocation stall hay request latency?
2. **Xem GC cause:** chu kỳ được kích hoạt bởi allocation pressure, threshold, explicit request hay nguyên nhân khác?
3. **Tách các pha:** initial mark, remark, evacuation, cleanup hoặc pha riêng của collector.
4. **Tìm thread chậm:** xác định thread cuối cùng đạt safepoint và trạng thái của nó.
5. **Kiểm tra thread native/blocked:** có native call dài, critical section, pinning hoặc lock không?
6. **Đối chiếu tải CPU:** thread có runnable nhưng không được scheduler cấp CPU không?
7. **Xem heap và allocation:** object sống, allocation rate, promotion và mức thu hồi có bất thường không?
8. **Xem mutator assist/stall:** thread nghiệp vụ có đang làm GC work hoặc chờ cấp phát không?
9. **Ghép timeline ứng dụng:** request latency, queue depth, I/O và downstream service.
10. **Thử lại với cùng workload:** xác nhận thay đổi có làm giảm đúng phần thời gian đang gây vấn đề không.

### Dữ liệu nên thu thập

- GC log/event theo timestamp và cause.
- Safepoint synchronization và pause duration nếu runtime cung cấp.
- Thread dump/stack trace gần thời điểm pause.
- Native stack hoặc trạng thái transition nếu có native call.
- CPU utilization, run queue và memory pressure.
- Heap occupancy, allocation rate và object survival.
- Request latency percentile, queue depth và downstream timing.

## 26. Các biện pháp giảm pause và thời gian chờ

Biện pháp phù hợp phụ thuộc nguyên nhân:

| Nguyên nhân đã xác định | Hướng xử lý có thể cân nhắc |
| --- | --- |
| Thread tới safepoint chậm trong vòng lặp dài | Chia nhỏ công việc, dùng polling/yield được runtime hỗ trợ, kiểm tra compiler/runtime |
| Native call giữ thread lâu | Dùng API transition/blocked-state phù hợp, giảm thời gian giữ critical region |
| Heap/object graph lớn | Giảm allocation không cần thiết, kiểm soát object lifetime, chọn collector phù hợp |
| Allocation rate quá cao | Giảm tạo object tạm, tái sử dụng có giới hạn, stream/batch dữ liệu |
| Mutator assist cao | Xem allocation pressure, collector throughput và CPU capacity |
| Concurrent GC tranh CPU | Điều chỉnh concurrency/capacity theo đo đạc, tránh oversubscription |
| Nhiều object sống/promotion cao | Xem cache, queue, retention và tuổi thọ dữ liệu |
| Pinning kéo dài | Giảm thời gian giữ pin hoặc dùng handle/copy theo hợp đồng runtime |
| Queue backlog sau pause | Áp dụng backpressure và capacity phù hợp |

Không nên tối ưu chỉ để giảm số pause mà bỏ qua throughput, CPU, footprint và độ trễ tổng thể. Một collector có pause ngắn hơn nhưng dùng nhiều CPU concurrent hơn có thể làm request chậm hơn trong hệ thống đang bão hòa.

## 27. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| «Safepoint là lúc thread ngủ.» | Đó là trạng thái runtime có thể quan sát/phối hợp thread an toàn; không đơn thuần là sleep. |
| «Mọi chỉ thị máy đều là safepoint.» | Safepoint thường ở những vị trí compiler/runtime xác định; không nhất thiết có tại mọi lệnh. |
| «GC bắt đầu là mọi thread lập tức dừng.» | Runtime có thể phải chờ thread tới safepoint hoặc chuyển sang trạng thái an toàn. |
| «Safepoint sync time và GC pause time là một.» | Một phần là thời gian chờ thread phối hợp; phần kia là thời gian ứng dụng bị dừng trong công việc runtime theo định nghĩa metric. |
| «Thread blocked luôn an toàn với GC.» | Còn phụ thuộc trạng thái tham chiếu, native transition, pinning và hợp đồng runtime. |
| «Concurrent GC không có pause.» | Nhiều collector concurrent vẫn cần các pha dừng ngắn. |
| «Pause dài luôn do heap quá lớn.» | Thread chậm tới safepoint, CPU saturation, root scan, pinning hoặc pha GC khác cũng có thể là nguyên nhân. |
| «Page fault luôn là lỗi truy cập bộ nhớ.» | Có page fault được xử lý bình thường, ví dụ demand paging hoặc COW; cần xem loại fault. |
| «GC pause ngắn nghĩa request chắc chắn nhanh.» | Allocation stall, mutator assist, CPU contention, queue và I/O vẫn có thể làm latency cao. |
| «Tăng heap luôn làm pause giảm.» | Heap lớn hơn có thể giảm tần suất một số GC nhưng cũng có thể tăng lượng dữ liệu cần xử lý hoặc footprint. |
| «Một thread native không thể làm chậm safepoint.» | Nếu runtime chưa ghi nhận trạng thái native an toàn hoặc thread giữ vùng critical, nó có thể trì hoãn phối hợp. |
| «Finalizer chạy ngay khi object unreachable.» | Thời điểm và thread chạy cleanup phụ thuộc runtime; finalization có thể trì hoãn thu hồi. |

## 28. Tự kiểm tra

**Câu 1.** Vì sao collector cần các safepoint khi muốn quét chính xác tham chiếu trong stack và thanh ghi?

**Câu 2.** Runtime yêu cầu STW lúc 10:00:00.000 nhưng thread cuối cùng chỉ tới safepoint lúc 10:00:00.090. Khoảng thời gian này phản ánh điều gì?

**Câu 3.** Một GC pause work mất 20 ms nhưng safepoint synchronization mất 150 ms. Nên điều tra phần nào trước?

**Câu 4.** Một thread đang ở trong native call dài. Vì sao nó có thể làm runtime chờ trước khi bắt đầu pha GC?

**Câu 5.** Concurrent GC có thể giảm pause bằng cách nào và phải đánh đổi điều gì?

**Câu 6.** Một thread đang chờ I/O. Có thể mặc định nó luôn an toàn để GC di chuyển object không?

**Câu 7.** Một thread cấp phát nhiều object và đồng thời thực hiện marking theo yêu cầu runtime. Cơ chế này có thể được gọi là gì?

**Câu 8.** Pause thấp nhưng p99 latency cao. Cần đối chiếu những loại metric nào?

### Gợi ý đáp án

1. Để runtime biết chính xác vị trí và các tham chiếu còn sống, đồng thời tránh quan sát trạng thái cập nhật dở dang hoặc bỏ sót tham chiếu cần cập nhật.
2. Đây là **thời gian đồng bộ safepoint** — runtime đang chờ thread cần thiết đạt trạng thái an toàn.
3. Điều tra thread làm chậm safepoint trước: thread state, native call, vòng lặp dài, critical region và scheduler delay.
4. Thread có thể đang giữ tham chiếu thô hoặc ở trạng thái runtime chưa thể quét/cập nhật; runtime cần native transition, handle, pinning hoặc cơ chế phối hợp tương ứng.
5. Thực hiện marking/cleanup đồng thời với ứng dụng và dùng barrier; đánh đổi CPU, barrier overhead, metadata và khả năng vẫn cần pause ngắn.
6. **Không.** Runtime cần biết trạng thái tham chiếu và native/blocked transition; chỉ trạng thái chờ không chứng minh mọi tham chiếu đã an toàn.
7. **Mutator assist/allocation assist** — thread ứng dụng tham gia một phần công việc GC.
8. Đối chiếu safepoint sync, pause, concurrent GC CPU, allocation stall/assist, thread scheduling, queue depth và downstream I/O latency.

## 29. Ghi nhớ

Khi thấy GC hoặc ứng dụng «đứng», hãy hỏi:

1. **Runtime đang yêu cầu điều gì?** Safepoint, STW collection, handshake hay thao tác khác?
2. **Các thread đã ở trạng thái an toàn chưa?** Có thread nào tới safepoint chậm hoặc đang ở native/critical region không?
3. **Thời gian nằm ở đâu?** Synchronization, pause work, concurrent GC, allocation stall hay chờ tài nguyên?
4. **Collector đang làm pha nào?** Mark, remark, reference processing, evacuation, relocation hay cleanup?
5. **Tác động lên ứng dụng là gì?** Pause trực tiếp, CPU cạnh tranh, assist, backlog hay downstream latency?

Safepoint cho runtime một trạng thái phối hợp để quan sát và xử lý tham chiếu; stop-the-world pause là khoảng ứng dụng bị dừng để thực hiện một số công việc cần trạng thái đó. Thời gian chờ tới safepoint có thể lớn hơn thời gian GC thực hiện, còn concurrent GC vẫn có thể tiêu thụ CPU và gây allocation stall hoặc mutator assist. Phân biệt các khoảng thời gian và nguyên nhân giúp chẩn đoán đúng thay vì quy mọi độ trễ cho một con số «GC pause».

Đối với **runtime của chương trình và phần mềm nói chung**, hiểu safepoint, thread state và GC pause giúp giải thích vì sao một collector cần phối hợp với luồng thực thi, vì sao một thread native có thể trì hoãn pha thu gom và vì sao request latency có thể cao dù pause được báo cáo khá ngắn.
