# Đa luồng đồng thời trên phần cứng và giới hạn chia sẻ tài nguyên

Một bộ xử lý hiện đại có thể chạy nhiều luồng phần mềm đồng thời nhờ nhiều lõi CPU, nhiều ngữ cảnh phần cứng trên một lõi hoặc kết hợp cả hai. Tuy nhiên, số luồng có thể chạy không đồng nghĩa với số luồng có thể sử dụng tài nguyên độc lập. Các luồng trên cùng một lõi hoặc cùng một socket có thể chia sẻ pipeline, đơn vị thực thi, cache, TLB, băng thông bộ nhớ và nhiều cấu trúc vi kiến trúc khác.

**Đa luồng đồng thời trên phần cứng (hardware multithreading)** cho phép một lõi duy trì trạng thái của nhiều luồng phần cứng và chọn lệnh từ các luồng đó để đưa vào pipeline. Kỹ thuật này giúp tận dụng các khe thực thi khi một luồng bị chờ dữ liệu, phụ thuộc lệnh hoặc sự kiện khác. **Simultaneous multithreading (SMT)** là một dạng trong đó lệnh từ nhiều luồng phần cứng có thể cùng được phát hành hoặc thực thi trong một chu kỳ, nếu tài nguyên và điều kiện phụ thuộc cho phép.

Lợi ích của đa luồng phần cứng luôn chịu giới hạn bởi tài nguyên dùng chung. Hai luồng cùng chạy trên một lõi SMT có thể tăng throughput tổng, nhưng mỗi luồng thường không đạt hiệu năng như khi chạy một mình trên lõi đó. Khi nhiều luồng cùng truy cập cache hoặc DRAM, contention có thể làm latency tăng và throughput giảm.

Bài học này phân biệt luồng phần mềm, lõi vật lý và ngữ cảnh phần cứng; giải thích coarse-grained, fine-grained multithreading và SMT; phân tích những tài nguyên được chia sẻ hoặc phân vùng; rồi chỉ ra giới hạn do cache, TLB, execution units, băng thông bộ nhớ, NUMA và hệ điều hành. Người học sẽ biết cách đọc topology CPU, chọn số worker, đo throughput/latency và xác định khi nào thêm luồng có ích.

## 1. Ba khái niệm cần phân biệt

### 1.1. Luồng phần mềm (software thread)

Luồng phần mềm là đơn vị thực thi được hệ điều hành hoặc runtime quản lý. Một tiến trình có thể có một hoặc nhiều luồng. Mỗi luồng có trạng thái thực thi riêng như program counter, stack và tập thanh ghi được lưu khi chuyển ngữ cảnh.

Luồng phần mềm có thể:

- Chạy trên một lõi CPU khi được scheduler cấp thời gian.
- Bị tạm dừng và tiếp tục trên lõi khác.
- Chờ I/O, khóa, timer hoặc sự kiện.
- Được runtime quản lý trong thread pool hoặc task scheduler.

Số lượng software thread có thể lớn hơn số lõi CPU. Điều đó không có nghĩa mọi luồng đều chạy tại cùng một thời điểm.

### 1.2. Lõi vật lý (physical core)

Lõi vật lý là một đơn vị xử lý có các thành phần vi kiến trúc như pipeline, bộ giải mã lệnh, đơn vị thực thi, load/store unit và các cấu trúc cache nhất định. Cấu hình chính xác phụ thuộc thiết kế CPU.

Một lõi có thể hỗ trợ một hoặc nhiều hardware thread context. Nếu chỉ hỗ trợ một context, tại một thời điểm lõi thường chọn lệnh từ một luồng phần cứng. Nếu hỗ trợ SMT, lõi có thể duy trì nhiều context và khai thác lệnh từ nhiều luồng.

### 1.3. Luồng phần cứng (hardware thread context)

Hardware thread context là trạng thái kiến trúc mà CPU cần để tiếp tục một luồng: program counter, trạng thái thanh ghi và một số trạng thái điều khiển. Hệ điều hành thường nhìn mỗi context có thể lập lịch như một logical CPU hoặc logical processor.

Một CPU có 8 lõi vật lý và 2 hardware thread trên mỗi lõi có thể hiển thị 16 logical processors. Con số 16 mô tả số ngữ cảnh phần cứng có thể được hệ điều hành lập lịch; nó không có nghĩa CPU có 16 lõi vật lý độc lập.

Sơ đồ đánh số logical processor trong ví dụ chỉ để minh họa. Số thứ tự thực tế do firmware và hệ điều hành trình bày, không nhất thiết xếp hai SMT siblings cạnh nhau.

### 1.4. So sánh

| Khái niệm | Được quản lý bởi | Vai trò |
|---|---|---|
| Software thread | Hệ điều hành hoặc runtime | Đơn vị công việc của chương trình |
| Physical core | Thiết kế phần cứng | Cung cấp pipeline và tài nguyên xử lý |
| Hardware thread context | CPU và hệ điều hành | Trạng thái luồng mà lõi có thể luân phiên hoặc đồng thời khai thác |
| Logical processor | Hệ điều hành nhìn thấy | Đơn vị CPU scheduler có thể chọn để chạy software thread |

Không nên đồng nhất số software thread, số logical processor và số physical core. Chúng mô tả các lớp khác nhau.

## 2. Vì sao một lõi cần hỗ trợ nhiều luồng phần cứng?

Pipeline CPU có thể bị chờ dù chương trình vẫn còn nhiều lệnh cần thực hiện. Một số nguyên nhân:

- **Data dependency:** lệnh sau cần kết quả của lệnh trước chưa hoàn tất.
- **Cache miss:** dữ liệu chưa có trong cache và phải lấy từ tầng thấp hơn.
- **TLB miss hoặc page walk:** cần dịch địa chỉ trước khi truy cập dữ liệu.
- **Branch misprediction:** CPU phải loại bỏ một phần công việc đã thực hiện sai hướng và nạp lại lệnh.
- **Memory ordering hoặc fence:** lệnh phải chờ các điều kiện thứ tự bộ nhớ.
- **Resource contention:** lệnh chưa có đơn vị thực thi hoặc queue phù hợp.

Nếu lõi chỉ có một hardware thread context, một số chu kỳ có thể không tạo ra tiến triển hữu ích cho luồng đó. Với nhiều context, CPU có thể chọn lệnh từ luồng khác trong khi luồng đầu đang chờ.

Mục tiêu của hardware multithreading là tăng mức sử dụng tài nguyên có sẵn bằng cách tận dụng song song giữa các luồng. Nó không làm một lệnh đơn lẻ tự chạy nhanh hơn và không loại bỏ độ trễ bộ nhớ.

## 3. Các kiểu hardware multithreading

Ba mô hình thường dùng để giải thích cách CPU chuyển giữa các luồng phần cứng:

- Coarse-grained multithreading.
- Fine-grained hoặc interleaved multithreading.
- Simultaneous multithreading (SMT).

Tên gọi và cách triển khai cụ thể có thể khác nhau giữa các kiến trúc; đây là các mô hình khái niệm.

### 3.1. Coarse-grained multithreading

Coarse-grained multithreading thường chạy một luồng trên pipeline trong một khoảng thời gian. Khi luồng đó gặp stall dài, chẳng hạn cache miss tốn nhiều thời gian, CPU chuyển sang một hardware thread khác.

    Thời gian ---->
    Thread A: A A A A [stall]           A A
    Thread B:                 B B B B B

Ưu điểm:

- Có thể che giấu stall dài bằng cách chạy luồng khác.
- Cơ chế chuyển luồng có thể đơn giản hơn SMT trong một số thiết kế.
- Một luồng đang chạy có thể sử dụng phần lớn tài nguyên lõi trong khoảng thời gian của nó.

Hạn chế:

- Không nhất thiết khai thác được các khe trống ngắn giữa những lệnh liên tiếp.
- Chuyển luồng có thể làm pipeline phải nạp lại hoặc mất một phần trạng thái vi kiến trúc.
- Nếu không có stall dài, luồng khác có thể ít cơ hội chạy.

### 3.2. Fine-grained hoặc interleaved multithreading

Fine-grained multithreading chuyển luồng thường xuyên, có thể theo chu kỳ hoặc theo từng nhóm lệnh. CPU chọn một luồng khác ở các chu kỳ kế tiếp để giảm khả năng pipeline bị dừng vì một luồng chờ.

    Chu kỳ:       1  2  3  4  5  6  7  8
    Thread:       A  B  C  A  B  C  A  B
    Issue slot:   *  *  *  *  *  *  *  *

Ưu điểm:

- Có thể che giấu nhiều dạng latency bằng cách luân phiên luồng.
- Giảm phụ thuộc vào việc một luồng đơn lẻ luôn có lệnh sẵn sàng.
- Có thể giữ pipeline hoạt động đều khi các luồng có hành vi khác nhau.

Hạn chế:

- Một luồng đơn lẻ có thể tiến triển chậm hơn vì chỉ được chọn theo lượt.
- Nếu mọi luồng cùng chờ cùng loại tài nguyên, lợi ích giảm.
- Cần đủ số luồng độc lập và trạng thái phần cứng để luân phiên.

### 3.3. Simultaneous multithreading (SMT)

SMT cho phép CPU khai thác lệnh từ nhiều hardware thread context trong cùng một chu kỳ. Các lệnh được chọn vẫn phải thỏa phụ thuộc dữ liệu, giới hạn issue width, cổng thực thi và những quy tắc của vi kiến trúc.

    Một lõi SMT
    +----------------------------------+
    | Thread A state | Thread B state  |
    +----------------------------------+
             \             /
              \           /
               v         v
          Frontend / Issue logic
                   |
                   v
          Shared execution resources
                   |
                   v
              Cache / Memory

SMT có thể tăng throughput tổng nếu một luồng chưa sử dụng hết tài nguyên lõi và luồng khác có thể lấp các khe còn trống. Nhưng hai luồng cũng có thể tranh chấp execution ports, cache, load/store queue hoặc băng thông bộ nhớ.

### 3.4. So sánh các mô hình

| Mô hình | Cách chọn luồng | Cơ hội che giấu latency | Khả năng tranh chấp cùng chu kỳ |
|---|---|---|---|
| Coarse-grained | Chuyển khi gặp stall dài | Tốt với stall dài | Thường một luồng phát lệnh tại một thời điểm theo mô hình đơn giản |
| Fine-grained | Luân phiên thường xuyên | Có thể che giấu stall ngắn và dài | Thường luân phiên thay vì trộn lệnh nhiều luồng trong cùng chu kỳ |
| SMT | Có thể chọn lệnh từ nhiều luồng cùng chu kỳ | Tận dụng song song giữa các luồng | Có, nhiều luồng dùng chung tài nguyên lõi đồng thời |

SMT là mô hình phổ biến trong CPU máy chủ và desktop hiện đại, nhưng không phải mọi CPU đều hỗ trợ hoặc bật SMT. Cần kiểm tra thông tin của bộ xử lý và hệ điều hành đang dùng.

## 4. SMT không giống việc có thêm lõi vật lý

Giả sử một CPU có 4 lõi vật lý và SMT 2-way. Hệ điều hành có thể hiển thị 8 logical processors.

    Physical core 0: Logical CPU 0, 1
    Physical core 1: Logical CPU 2, 3
    Physical core 2: Logical CPU 4, 5
    Physical core 3: Logical CPU 6, 7

Hai logical CPU cùng một cặp thường chia sẻ nhiều tài nguyên trong cùng physical core. Chúng không có hai pipeline độc lập hoàn toàn.

Nếu workload cần nhiều phép tính trên cùng một loại execution unit, hai sibling thread có thể tranh chấp và không tăng throughput đáng kể. Nếu một thread thường chờ cache miss còn thread kia có nhiều lệnh độc lập, SMT có thể tận dụng tài nguyên đang rảnh và cải thiện tổng throughput.

Mức tăng hiệu năng không cố định. Nó phụ thuộc vi kiến trúc, loại lệnh, working set, số luồng, trạng thái CPU và workload.

## 5. Trạng thái riêng và tài nguyên dùng chung

Để chạy nhiều hardware thread, CPU cần giữ trạng thái kiến trúc riêng cho từng context, nhưng không nhân đôi toàn bộ lõi.

### 5.1. Những trạng thái thường được duy trì riêng

Tùy kiến trúc, mỗi hardware thread có thể có trạng thái riêng như:

- Program counter hoặc instruction pointer.
- Trạng thái thanh ghi kiến trúc.
- Stack pointer và một số thanh ghi điều khiển.
- Trạng thái exception/interrupt cần cho context.
- Một phần metadata nhận diện luồng trong pipeline.

Các trạng thái này cho phép hệ điều hành thấy các logical processor khác nhau và khôi phục đúng luồng khi lập lịch.

### 5.2. Những tài nguyên có thể được chia sẻ

Tài nguyên có thể chia sẻ hoặc phân vùng giữa các hardware thread:

- Instruction fetch/decode bandwidth.
- Micro-op cache hoặc instruction queue.
- Reorder buffer và scheduler/issue queue.
- Physical register file.
- Execution ports và arithmetic units.
- Load/store queue và miss-status handling resources.
- L1/L2/last-level cache tùy thiết kế.
- TLB và page-walk resources.
- Memory controller, interconnect và DRAM bandwidth.
- Branch prediction structures.

Không có một bảng chia sẻ chung đúng cho mọi CPU. Một số cấu trúc được nhân đôi, một số chia sẻ hoàn toàn, một số chia sẻ theo quota hoặc phân vùng động.

## 6. Frontend contention: fetch và decode

Frontend đưa lệnh từ instruction cache hoặc micro-op cache đến các giai đoạn tiếp theo. Trong lõi SMT, nhiều luồng có thể cùng cần băng thông fetch và decode.

Nếu một luồng có nhiều branch misprediction hoặc instruction cache miss, nó có thể tiêu thụ tài nguyên frontend trong khi luồng khác cũng cần lệnh.

Các giới hạn có thể gồm:

- Số byte lệnh hoặc số micro-op được lấy trong một chu kỳ.
- Số luồng có thể được fetch luân phiên.
- Băng thông decode.
- Dung lượng instruction queue.
- Khả năng dự đoán nhánh và lưu dấu vết lệnh.

Nếu frontend là bottleneck, thêm hardware thread có thể không tăng throughput. Hai luồng có thể cùng tranh băng thông nạp và giải mã lệnh.

## 7. Backend contention: issue và execution units

Sau khi lệnh được giải mã, CPU cần đưa lệnh đến execution unit phù hợp. Một lõi có thể có nhiều port hoặc đơn vị thực thi cho integer, floating point, vector, load/store và branch.

Hai luồng SMT cùng phát nhiều lệnh cần một port cụ thể có thể tranh chấp. Ví dụ, cả hai cùng thực hiện phép toán vector nặng; nếu vector execution units đã bão hòa, luồng thứ hai có thể chỉ làm tăng hàng đợi và giảm tốc độ riêng của cả hai.

Ngược lại, nếu Thread A chủ yếu chờ dữ liệu trong khi Thread B dùng execution unit còn rảnh, SMT có thể cải thiện mức sử dụng phần cứng.

### 7.1. Issue width không tăng gấp đôi

Nếu một lõi có thể phát hành tối đa một số micro-op trong một chu kỳ, việc bật hai hardware thread không tự động nhân đôi giới hạn đó. Scheduler chọn tổ hợp lệnh từ các luồng nhưng vẫn bị giới hạn bởi issue width và tài nguyên vật lý của lõi.

Vì vậy, SMT tăng cơ hội lấp các slot còn trống; nó không biến một lõi rộng N issue thành lõi rộng 2N issue.

### 7.2. Reorder buffer và register file

Out-of-order CPU dùng reorder buffer (ROB), physical register file và các queue để theo dõi lệnh đang chờ hoặc đã thực thi nhưng chưa commit.

Khi nhiều luồng cùng hoạt động, các cấu trúc này có thể:

- Chia sẻ dung lượng giữa các thread.
- Được phân vùng tĩnh hoặc động.
- Có giới hạn riêng cho mỗi thread để bảo đảm công bằng.

Nếu một luồng chiếm nhiều entry hoặc giữ tài nguyên lâu, luồng kia có thể bị giảm cơ hội đưa lệnh vào pipeline. Cách phân bổ chính xác là quyết định vi kiến trúc, không thể suy ra chỉ từ số logical CPU.

## 8. Load/store, cache và TLB contention

Các luồng đồng thời thường tranh chấp tài nguyên bộ nhớ ngay cả khi phép tính của chúng độc lập.

### 8.1. Load/store queue

CPU theo dõi các lệnh load/store đang chờ qua những cấu trúc như load queue, store queue hoặc load/store buffer. Số lượng yêu cầu bộ nhớ có thể được duy trì đồng thời là hữu hạn.

Nếu hai luồng cùng phát nhiều load độc lập, chúng có thể chiếm hết các entry. Lệnh mới phải chờ dù DRAM còn băng thông. Nếu cả hai có chuỗi pointer chasing phụ thuộc, latency có thể chi phối thay vì số lượng request.

### 8.2. Cache capacity và cache bandwidth

Hai thread trên cùng lõi có thể chia sẻ một số cấp cache. Nếu working set kết hợp lớn hơn dung lượng cache hiệu dụng, các line của luồng này có thể đẩy line của luồng kia ra ngoài.

Hệ quả:

- Cache miss tăng.
- Lượng truy cập L2/LLC/DRAM tăng.
- Latency của cả hai luồng tăng.
- Một luồng có thể làm giảm hiệu năng của luồng còn lại dù không ghi vào cùng biến.

Dung lượng cache được quảng cáo không đồng nghĩa mỗi thread được toàn bộ dung lượng đó. Cache có thể được chia sẻ giữa các lõi hoặc được phân vùng bằng cơ chế phần cứng/OS.

### 8.3. TLB và page-walk resources

TLB lưu ánh xạ địa chỉ ảo. Nhiều luồng cùng truy cập working set lớn có thể tranh chấp TLB entries hoặc tài nguyên page walk. TLB miss không phải lúc nào cũng gây page fault, nhưng page-table walk vẫn tốn tài nguyên và có thể truy cập bộ nhớ.

### 8.4. Memory bandwidth

Các lõi và hardware thread cuối cùng thường chia sẻ memory controller và băng thông DRAM. Khi workload đã đạt gần giới hạn băng thông, thêm thread có thể không tăng throughput. Nó có thể làm latency tăng do hàng đợi bộ nhớ dài hơn.

Đây là giới hạn phổ biến với streaming workload: nhiều luồng cùng đọc/ghi mảng lớn, mỗi luồng có ít phép tính trên mỗi byte.

## 9. Shared last-level cache và memory hierarchy

Trên nhiều CPU, L1 và L2 có thể riêng cho từng lõi hoặc từng hardware thread theo thiết kế, trong khi last-level cache (LLC, thường là L3) được chia sẻ giữa nhiều lõi. Cấu trúc cụ thể thay đổi giữa các thế hệ CPU.

Shared LLC giúp các lõi trao đổi dữ liệu qua cache coherence và tái sử dụng dữ liệu chung. Nhưng nó cũng tạo contention:

- Nhiều thread cùng quét dữ liệu lớn có thể đẩy nhau khỏi LLC.
- Một workload có working set lớn có thể chiếm phần lớn cache.
- Các luồng cùng đọc một tập dữ liệu chung có thể hưởng lợi từ cache hit.
- Các luồng ghi vào nhiều vùng khác nhau có thể làm tăng traffic coherence và writeback.

Một số nền tảng có Cache Allocation Technology hoặc cơ chế tương tự để phân vùng cache theo lớp workload. Các cơ chế này không phổ biến trên mọi CPU và cần cấu hình, đo lường cụ thể.

## 10. Memory controller, interconnect và NUMA

Khi cache không đáp ứng được yêu cầu, dữ liệu phải đi qua memory controller và các đường kết nối đến DRAM. Nhiều lõi cùng truy cập RAM có thể chia sẻ:

- Số kênh bộ nhớ.
- Băng thông từng kênh.
- Hàng đợi đọc/ghi.
- Interconnect giữa lõi, cache và memory controller.
- Các giới hạn công suất và nhiệt.

### 10.1. NUMA

Trong hệ thống NUMA, bộ nhớ được chia thành các node gần những nhóm CPU khác nhau. CPU truy cập RAM local thường có latency thấp hơn và băng thông tốt hơn so với RAM remote qua interconnect.

Nếu thread chạy trên node 0 nhưng dữ liệu được cấp phát ở node 1, truy cập có thể đi qua kết nối giữa node. Nhiều thread remote cùng truy cập có thể bão hòa interconnect hoặc memory controller của node đích.

### 10.2. First-touch và placement

Trên nhiều hệ Linux NUMA, chính sách first-touch có thể đặt trang vật lý gần node của CPU thực hiện lần ghi đầu tiên. Nếu một thread khởi tạo toàn bộ mảng rồi các thread khác xử lý song song trên các node, dữ liệu có thể tập trung ở node khởi tạo.

Có thể cải thiện locality bằng cách:

- Khởi tạo mỗi partition từ worker dự kiến xử lý partition đó.
- Phân vùng dữ liệu theo NUMA node.
- Giữ worker gần vùng dữ liệu khi locality quan trọng.
- Dùng memory policy phù hợp khi ứng dụng cần placement rõ ràng.

Không nên cố định affinity cứng nếu workload biến động và cần cân bằng tải. Locality tốt phải được cân bằng với khả năng phân phối công việc.

## 11. Cache coherence, false sharing và tranh chấp dữ liệu

Cache coherence giúp các lõi duy trì quy tắc nhất quán cho cache line khi nhiều lõi đọc/ghi cùng vùng nhớ. Nhưng việc phối hợp quyền sở hữu line có thể tạo traffic và độ trễ.

### 11.1. True sharing

True sharing xảy ra khi nhiều thread truy cập cùng một biến hoặc vùng dữ liệu có ý nghĩa chung. Nếu có ghi, ứng dụng cần đồng bộ đúng; cache coherence phối hợp bản sao cache nhưng không thay thế mutex, atomic hoặc memory ordering của ngôn ngữ.

Ví dụ, nhiều thread cùng tăng một counter atomic. Chương trình có thể đúng nhưng cache line chứa counter phải chuyển quyền sở hữu giữa các lõi, làm throughput giảm khi số thread tăng.

### 11.2. False sharing

False sharing xảy ra khi các thread cập nhật những biến logic khác nhau nhưng các biến nằm trên cùng cache line. Cache coherence theo dõi quyền sở hữu ở mức line, nên các lõi vẫn phải trao đổi line.

Ví dụ:

~~~c
struct Counters {
    long count_a;
    long count_b;
};

struct Counters counters;
~~~

Nếu thread A liên tục ghi count_a và thread B ghi count_b, hai trường có thể nằm trong cùng cache line. Padding hoặc tách counter theo vùng cache line có thể giảm false sharing, nhưng kích thước line phụ thuộc kiến trúc và padding làm tăng footprint bộ nhớ.

### 11.3. False sharing khác data race

- Data race là lỗi đồng bộ, có thể làm kết quả sai hoặc tạo hành vi không xác định theo memory model.
- False sharing là vấn đề hiệu năng do nhiều lõi tranh chấp cùng cache line.

Một chương trình có thể không có data race nhưng vẫn bị false sharing. Ngược lại, padding không tự sửa một data race nếu các luồng vẫn truy cập chung dữ liệu mà không đồng bộ.

## 12. Branch predictor và frontend state

Một số cấu trúc dự đoán nhánh và frontend có thể được chia sẻ giữa hardware thread. Nếu hai luồng có mẫu nhánh khác nhau, chúng có thể cạnh tranh hoặc ảnh hưởng trạng thái dự đoán tùy kiến trúc.

Branch misprediction làm pipeline phải loại bỏ công việc sai hướng và nạp lại lệnh. Với workload nhiều nhánh khó dự đoán, SMT có thể giúp khi một luồng đang chờ pipeline refill và luồng kia có lệnh sẵn sàng. Nhưng nếu cả hai đều có branch-heavy behavior, chúng vẫn tranh frontend và tài nguyên thực thi.

Không nên khẳng định một branch predictor luôn được chia sẻ hoặc luôn tách riêng giữa SMT siblings. Cấu trúc này là chi tiết vi kiến trúc và có thể thay đổi theo CPU.

## 13. Power, thermal và frequency scaling

Khi nhiều thread hoạt động, CPU tiêu thụ nhiều điện năng hơn và sinh nhiều nhiệt hơn. Bộ điều khiển công suất có thể điều chỉnh tần số để giữ giới hạn nhiệt, điện áp hoặc công suất.

Điều này tạo ra một trade-off:

- Một thread chạy đơn lẻ có thể đạt xung nhịp boost cao.
- Nhiều thread đồng thời có thể làm xung nhịp toàn lõi hoặc toàn package giảm.
- Throughput tổng vẫn có thể tăng dù tần số mỗi lõi thấp hơn.
- Nếu nhiệt độ hoặc giới hạn công suất bị chạm, kết quả benchmark dài có thể khác benchmark ngắn.

Vì vậy, không thể chỉ nhìn xung nhịp danh nghĩa để suy ra hiệu năng đa luồng. Cần đo cả tần số hiệu dụng, nhiệt độ, power limit và throughput trong khoảng thời gian đủ dài.

## 14. Hệ điều hành lập lịch software thread lên logical processor

OS scheduler chọn software thread runnable và gán nó lên logical processor. Với CPU có SMT, hai logical processor cùng physical core thường chia sẻ một số tài nguyên. Scheduler cần cân nhắc topology để quyết định đặt thread ở đâu.

Các mục tiêu có thể gồm:

- Giữ CPU bận khi có công việc sẵn sàng.
- Cân bằng tải giữa các lõi.
- Giữ cache locality và affinity.
- Hạn chế chuyển thread không cần thiết.
- Đáp ứng priority, fairness và latency.
- Tôn trọng CPU set, affinity mask hoặc quota của tiến trình/container.

### 14.1. SMT siblings

Hai logical processor thuộc cùng một physical core thường được gọi là SMT siblings. Nếu một thread CPU-bound đã dùng gần hết execution resources của lõi, đặt thêm thread nặng lên sibling có thể không tốt bằng đặt thread đó lên một physical core khác còn rảnh.

Ngược lại, nếu thread đầu chủ yếu chờ cache miss hoặc I/O, thread thứ hai trên sibling có thể tận dụng tài nguyên đang rảnh và tăng throughput.

### 14.2. Core scheduling và security

Một số hệ điều hành có cơ chế hoặc chính sách để kiểm soát việc các workload thuộc mức tin cậy khác nhau cùng chạy trên SMT siblings. Lý do là một số tài nguyên vi kiến trúc được chia sẻ có thể tạo kênh side-channel.

Mức độ rủi ro và biện pháp giảm thiểu phụ thuộc CPU, microcode, OS và threat model. Tắt SMT có thể giảm một số bề mặt chia sẻ nhưng cũng giảm throughput hoặc hiệu quả sử dụng CPU; đây là quyết định bảo mật/vận hành cần dựa trên yêu cầu cụ thể.

### 14.3. Affinity và pinning

CPU affinity giới hạn hoặc gợi ý tập logical processor mà thread được phép chạy. Pinning có thể giúp benchmark ổn định và giữ dữ liệu gần CPU, nhưng pin sai có thể:

- Đặt nhiều thread nặng trên cùng physical core.
- Bỏ trống các physical core khác.
- Tạo remote NUMA access.
- Làm mất khả năng scheduler cân bằng tải.

Chỉ nên pin khi đã hiểu topology và có số liệu chứng minh lợi ích.

## 15. Đọc topology CPU

Để biết số lõi và quan hệ giữa logical processors, cần xem topology chứ không chỉ xem tổng số CPU logic.

### 15.1. Linux

Các lệnh thường dùng:

~~~sh
lscpu
lscpu -e
cat /sys/devices/system/cpu/cpu0/topology/thread_siblings_list
~~~

 lscpu hiển thị số socket, core, thread và cache theo cách kernel nhận diện. lscpu -e giúp xem mapping từng CPU logic. thread_siblings_list cho biết các logical CPU cùng một core theo sysfs trên Linux.

### 15.2. Windows

Task Manager có thể hiển thị số Cores và Logical processors. Công cụ Coreinfo của Sysinternals có thể hiển thị quan hệ giữa logical processor, core, socket và cache.

### 15.3. Không suy luận từ tên CPU

Tên thương mại hoặc số logical processor không đủ để biết:

- SMT có được bật không.
- Cache nào được chia sẻ.
- Các core có cùng loại hay không.
- CPU có hybrid performance/efficiency cores hay không.
- Process/container bị giới hạn vào nhóm CPU nào.

Hãy đọc topology trên chính máy triển khai và kiểm tra cgroup/CPU set nếu chạy trong container.

Một số CPU dùng kiến trúc hybrid với các loại core khác nhau, chẳng hạn nhóm performance core và efficiency core. Không phải loại core nào cũng có cùng khả năng SMT hoặc cùng hiệu năng mỗi chu kỳ. Vì vậy, tổng số logical processor không đủ để mô tả capacity đồng nhất; cần xem core type, affinity và chính sách scheduler trên hệ thống cụ thể.

## 16. Oversubscription và số luồng

Oversubscription xảy ra khi số software thread runnable vượt đáng kể số logical processor được phép sử dụng. Khi đó OS phải chia thời gian CPU giữa nhiều thread.

Oversubscription có thể hữu ích với workload có nhiều thread thường xuyên chờ I/O, nhưng có thể gây hại cho workload CPU-bound:

- Context switch tăng.
- Cache locality giảm.
- Queue và lock contention tăng.
- Latency và tail latency tăng.
- Bộ nhớ stack và metadata của thread tăng.

Không có một tỷ lệ thread/CPU tối ưu chung. Số worker cần dựa trên loại workload, mức block, CPU quota, số lõi vật lý, SMT và băng thông bộ nhớ.

## 17. Throughput, latency và công bằng giữa các luồng

Đánh giá đa luồng cần phân biệt hiệu năng tổng và hiệu năng của từng luồng.

- **Throughput:** số công việc hoàn tất trong một đơn vị thời gian.
- **Latency:** thời gian một công việc hoặc request cần để hoàn tất.
- **Fairness:** mức độ chia sẻ tài nguyên giữa các thread hoặc tenant.
- **Utilization:** tỷ lệ thời gian tài nguyên được sử dụng.
- **IPC:** số instruction đã retire trên mỗi chu kỳ, thường được đo cho một core hoặc một thread tùy công cụ.

SMT có thể tăng aggregate throughput nhưng làm latency của từng thread tăng. Ví dụ, hai thread cùng chia sẻ một lõi có thể hoàn thành tổng cộng nhiều công việc hơn một thread đơn lẻ, nhưng mỗi request riêng lẻ mất lâu hơn vì phải chia sẻ execution resources.

### 17.1. IPC không phải thước đo duy nhất

IPC cao có thể cho thấy CPU retire nhiều instruction mỗi chu kỳ, nhưng không đồng nghĩa chương trình hoàn tất nhanh hơn nếu:

- Số instruction cần thực hiện tăng.
- Instruction mix thay đổi.
- CPU chạy ở tần số thấp hơn.
- Cache miss hoặc memory stall tăng.
- Công việc hữu ích trên mỗi instruction giảm.

Khi so sánh SMT, cần xem cycles, instructions, elapsed time, throughput và latency cùng nhau. Cũng cần xác định counter được tính theo logical CPU, core hay toàn package.

### 17.2. Aggregate IPC và per-thread IPC

Trong SMT, tổng số instruction retire của hai thread có thể tăng trong khi IPC riêng của từng thread giảm. Điều này không nhất thiết là xấu nếu mục tiêu là throughput tổng.

Nếu mục tiêu là latency của một workload quan trọng, việc thêm thread đồng thời có thể làm kết quả xấu đi dù aggregate IPC tăng.

### 17.3. Công bằng

Một thread có thể chiếm nhiều cache hoặc execution resources hơn thread khác. CPU có thể dùng cơ chế phân bổ động hoặc giới hạn theo thread để tránh một thread độc chiếm mọi tài nguyên, nhưng mức fairness phụ thuộc vi kiến trúc.

Ở cấp hệ điều hành, CPU scheduler cũng cần chia thời gian giữa các thread. Công bằng về thời gian CPU không bảo đảm công bằng về bandwidth cache hoặc DRAM.

## 18. Mô hình hiệu năng và giới hạn mở rộng

Trong trường hợp lý tưởng, nếu công việc song song hoàn toàn và tài nguyên độc lập, P worker có thể rút thời gian xuống gần T1/P. Thực tế có phần tuần tự, đồng bộ, contention và overhead.

Một mô hình khái niệm:

\[
T(P) \approx \frac{W}{P} +
T_{\text{serial}} +
T_{\text{sync}} +
T_{\text{contention}} +
T_{\text{memory}}
\]

Các thành phần có thể chồng lấn và công thức không phải dự báo chính xác. Mục đích là nhắc rằng tăng P không chỉ làm giảm W/P; nó còn có thể làm các chi phí khác tăng.

### 18.1. Amdahl's Law

Nếu phần f của chương trình bắt buộc tuần tự, speedup lý tưởng bị giới hạn:

\[
S(P) \leq \frac{1}{f + \frac{1-f}{P}}
\]

SMT không loại bỏ phần tuần tự. Nếu bottleneck nằm ở một đoạn chỉ chạy một thread, thêm hardware context có thể ít tác dụng.

### 18.2. Contention làm scaling cong xuống

Khi số thread tăng:

1. Ban đầu, các lõi bổ sung xử lý thêm công việc độc lập.
2. Sau đó, cache, memory controller, lock hoặc execution units bắt đầu tranh chấp.
3. Throughput tăng chậm hơn số thread.
4. Khi tài nguyên bão hòa, throughput gần như không tăng.
5. Nếu contention và overhead tiếp tục tăng, throughput có thể giảm.

Đây là lý do đường scaling thường không tuyến tính.

### 18.3. Strong scaling và weak scaling

- **Strong scaling:** giữ nguyên tổng kích thước bài toán rồi tăng số worker. Mục tiêu là hoàn tất cùng công việc nhanh hơn.
- **Weak scaling:** tăng kích thước bài toán theo số worker, giữ lượng việc trên mỗi worker gần như không đổi. Mục tiêu là duy trì thời gian khi quy mô bài toán tăng.

SMT có thể giúp một số workload weak-scaling bằng cách tăng khả năng che giấu latency, nhưng nếu bandwidth hoặc cache đã bão hòa, tăng hardware thread vẫn không duy trì được hiệu năng tuyến tính.

## 19. Khi SMT có lợi và khi nào có thể bất lợi?

### 19.1. Workload có thể hưởng lợi

SMT thường có cơ hội cải thiện throughput khi:

- Một thread thường xuyên chờ cache miss hoặc dependency dài.
- Các thread có instruction mix bổ trợ nhau.
- Một thread ít dùng một số execution unit mà thread khác cần.
- Có nhiều lệnh độc lập nhưng một thread không tạo đủ memory-level parallelism.
- Tổng working set vẫn phù hợp với cache và băng thông còn dư.

Ví dụ, thread A chủ yếu xử lý integer trong khi thread B có thể tận dụng tài nguyên khác; hoặc A có nhiều memory stall trong khi B có lệnh sẵn sàng. Hiệu quả cụ thể phụ thuộc CPU.

### 19.2. Workload có thể không hưởng lợi

SMT có thể ít tác dụng hoặc làm chậm khi:

- Một thread đã bão hòa execution units của lõi.
- Cả hai thread đều dùng cùng loại vector/FP unit nặng.
- Cả hai cùng quét dữ liệu lớn và đã bão hòa memory bandwidth.
- Working set kết hợp vượt cache hiệu dụng.
- Hai thread tranh chấp cùng cache line hoặc khóa.
- Latency của từng request quan trọng hơn throughput tổng.

### 19.3. SMT không phải nút tăng tốc miễn phí

SMT cung cấp thêm cơ hội sử dụng tài nguyên lõi, nhưng không nhân đôi mọi tài nguyên. Cần xem số liệu theo workload và CPU đích, không áp dụng một hệ số tăng tốc cố định cho mọi chương trình.

## 20. Ví dụ: CPU-bound và memory-bound

### 20.1. CPU-bound

Một workload tính toán số học nhiều trên dữ liệu đã ở cache có thể bão hòa execution units. Nếu hai thread có cùng instruction mix, SMT có thể làm mỗi thread chậm hơn và aggregate throughput chỉ tăng ít.

Nếu hai thread dùng các loại đơn vị thực thi khác nhau, chúng có thể bổ trợ nhau và tăng throughput. Điều này phụ thuộc cách compiler tạo lệnh và khả năng phát lệnh của CPU.

### 20.2. Memory-bound

Một workload đọc nhiều mảng lớn có thể bão hòa băng thông DRAM. Khi số thread tăng, throughput có thể đạt plateau. Thêm SMT sibling không tạo thêm kênh RAM.

Nếu workload bị giới hạn bởi latency của nhiều load phụ thuộc, SMT có thể giúp che giấu một phần latency bằng cách cho thread khác chạy. Nhưng nếu mọi thread cùng chờ cùng một memory controller hoặc interconnect, lợi ích sẽ giảm.

### 20.3. Lock-bound

Một workload có critical section dài hoặc nhiều thread cùng cập nhật một counter có thể bị giới hạn bởi khóa và cache coherence. SMT không làm critical section biến mất; thêm thread có thể tăng thời gian chờ và context switching.

Hướng tối ưu thường là giảm chia sẻ trạng thái, dùng local accumulation rồi reduction, chia partition dữ liệu hoặc giảm thời gian giữ khóa.

## 21. Ví dụ C: nhiều worker và giới hạn chia sẻ

Đoạn mã sau minh họa các worker cộng trên những vùng riêng của mảng. Đây là workload streaming đơn giản, có thể trở thành memory-bandwidth-bound khi số worker đủ lớn.

~~~c
#include <pthread.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

typedef struct {
    const uint64_t *data;
    size_t begin;
    size_t end;
    uint64_t sum;
} Worker;

static void *sum_range(void *arg) {
    Worker *worker = (Worker *)arg;
    uint64_t local = 0;

    for (size_t i = worker->begin; i < worker->end; ++i) {
        local += worker->data[i];
    }

    worker->sum = local;
    return NULL;
}

int main(void) {
    const size_t n = 64UL * 1024 * 1024;
    const size_t workers_count = 4;
    uint64_t *data = malloc(n * sizeof(*data));
    pthread_t *threads = calloc(workers_count, sizeof(*threads));
    Worker *workers = calloc(workers_count, sizeof(*workers));

    if (!data || !threads || !workers) {
        perror("allocation");
        return 1;
    }

    for (size_t i = 0; i < n; ++i) {
        data[i] = (uint64_t)(i & 1023);
    }

    for (size_t t = 0; t < workers_count; ++t) {
        size_t begin = n * t / workers_count;
        size_t end = n * (t + 1) / workers_count;
        workers[t] = (Worker){data, begin, end, 0};
        pthread_create(&threads[t], NULL, sum_range, &workers[t]);
    }

    uint64_t total = 0;
    for (size_t t = 0; t < workers_count; ++t) {
        pthread_join(threads[t], NULL);
        total += workers[t].sum;
    }

    printf("sum = %llu\n", (unsigned long long)total);
    free(workers);
    free(threads);
    free(data);
    return 0;
}
~~~

Ví dụ minh họa cách mỗi worker ghi kết quả vào một cấu trúc riêng rồi main thread cộng kết quả sau khi join. Nó tránh việc tất cả worker cập nhật cùng một biến tổng trong vòng lặp.

Đoạn mã đã lược bỏ kiểm tra lỗi chi tiết của pthread_create và pthread_join. Trong chương trình thực tế cần kiểm tra mọi mã trả về và dọn dẹp tài nguyên đúng cách khi khởi tạo thất bại.

### 21.1. Thử số worker

Thay workers_count bằng 1, 2, 4, 8 hoặc các mức phù hợp với CPU. Ghi:

- Thời gian tổng.
- Throughput theo byte/giây.
- CPU utilization.
- Memory bandwidth nếu công cụ hỗ trợ.
- Số physical core và logical processor được phép dùng.

Nếu throughput dừng tăng khi số worker tăng, có thể băng thông DRAM đã bão hòa. Nếu thời gian tăng mạnh, kiểm tra oversubscription, NUMA placement và tải nền.

## 22. Ví dụ false sharing và cách giảm

Giả sử mỗi worker tăng một counter riêng. Nếu các counter nằm sát nhau, chúng có thể cùng cache line:

~~~c
struct Counter {
    uint64_t value;
};

struct Counter counters[8];
~~~

Một cách thử giảm false sharing là đặt counter cách nhau theo một stride phù hợp với cache line của máy. Không nên cố định 64 byte cho mọi nền tảng nếu code cần portable; có thể dùng hằng số cấu hình theo kiến trúc hoặc API alignment phù hợp.

Sau đó đo hai phiên bản:

- Counter liền kề.
- Counter được padding/alignment để giảm chia sẻ cache line.

Nếu workload quá nhỏ hoặc compiler/CPU đã bố trí khác dự kiến, padding có thể không giúp. Hãy đo bằng nhiều lần chạy và kiểm tra layout thực tế.

## 23. Đo hiệu năng SMT một cách công bằng

Để biết SMT có lợi cho workload, cần so sánh các cấu hình có điều kiện tương đương.

### 23.1. Các cấu hình nên so sánh

1. Một worker trên một physical core.
2. Một worker trên mỗi physical core.
3. Hai worker trên cùng một physical core SMT.
4. Một worker trên mỗi logical processor khả dụng.
5. SMT bật và tắt nếu nền tảng cho phép thay đổi an toàn.

Không phải hệ thống nào cũng cho phép bật/tắt SMT khi đang chạy. Nếu cần thay đổi firmware/BIOS, phải theo quy trình quản trị máy; không thay đổi trên môi trường production chỉ để thử benchmark.

### 23.2. Kiểm soát topology và affinity

- Xác định logical CPU nào là SMT siblings.
- Không so sánh hai thread trên cùng core với hai thread trên hai core khác nhau mà không ghi rõ.
- Ghi CPU set và quota của container.
- Cố định hoặc kiểm soát affinity khi mục tiêu là benchmark vi kiến trúc.
- Kiểm tra NUMA placement của dữ liệu.

### 23.3. Kiểm soát workload

- Dùng cùng dữ liệu đầu vào.
- Tách thời gian khởi tạo khỏi thời gian xử lý nếu không thuộc workload.
- Warm-up và chạy đủ lâu để quan sát trạng thái ổn định.
- Lặp nhiều lần và báo median, p95 hoặc độ phân tán.
- Kiểm tra kết quả đầu ra để bảo đảm mọi cấu hình làm cùng công việc.
- Ghi compiler flags, runtime, kernel, CPU model và trạng thái SMT.

### 23.4. Metrics cần thu thập

- Elapsed time và throughput.
- Latency p50/p95/p99 nếu workload theo request.
- Instructions, cycles và IPC.
- Cache references/misses và TLB misses.
- Context switches và CPU migrations.
- Memory bandwidth và NUMA remote traffic nếu có.
- CPU frequency, temperature và power nếu công cụ hỗ trợ.

Không có một counter duy nhất giải thích mọi trường hợp. Performance counter có thể khác tên và cách đếm theo CPU; cần đọc tài liệu của kiến trúc.

## 24. Các công cụ quan sát

### 24.1. Linux

~~~sh
lscpu
lscpu -e
taskset -pc <PID>
perf stat -e cycles,instructions,cache-references,cache-misses \
  ./program
~~~

lscpu và lscpu -e giúp xem topology. taskset hiển thị hoặc điều chỉnh affinity của tiến trình. perf stat thu thập counter được CPU và kernel hỗ trợ.

Các counter generic như cache-misses có thể không phản ánh cùng một loại cache hoặc cùng một định nghĩa trên mọi vi kiến trúc. Khi cần phân tích sâu, chọn event cụ thể theo CPU đích.

### 24.2. Windows

Task Manager hiển thị logical processors và mức sử dụng CPU. Resource Monitor và Performance Monitor có thể giúp xem CPU, context switch, processor queue và một số bộ đếm cache/bộ nhớ tùy hệ thống.

Coreinfo của Sysinternals giúp xem topology processor, core, logical processor và cache. Có thể dùng Windows Performance Recorder/Analyzer để phân tích scheduling và contention sâu hơn.

## 25. Hướng tối ưu theo loại bottleneck

| Bottleneck quan sát được | Hướng tối ưu thường thử |
|---|---|
| Execution units bão hòa | Tối ưu instruction mix, vectorization hoặc phân phối công việc |
| Cache miss tăng khi thêm thread | Tăng locality, giảm working set, partition dữ liệu |
| DRAM bandwidth bão hòa | Giảm byte truyền, tăng tái sử dụng cache, tránh thêm thread vô ích |
| TLB miss tăng | Cải thiện locality theo trang, kiểm tra layout và page size |
| Lock contention | Giảm critical section, local accumulation, sharding |
| False sharing | Padding/alignment hoặc tách counter theo worker |
| NUMA remote access | First-touch và partition theo node |
| Oversubscription | Giảm worker, dùng thread pool có giới hạn |
| SMT siblings tranh chấp | Thử đặt workload nặng lên physical core khác |
| Latency đơn luồng tăng khi SMT | Cân nhắc ưu tiên latency hoặc giới hạn concurrent workload |

## 26. Những nhầm lẫn thường gặp

- **Logical processor không phải physical core.** SMT có thể tạo nhiều logical CPU trên cùng một lõi.
- **SMT không nhân đôi toàn bộ tài nguyên.** Nhiều cấu trúc lõi vẫn được chia sẻ hoặc phân vùng.
- **Nhiều software thread không đồng nghĩa nhiều thread chạy đồng thời.** Chúng có thể chờ hoặc luân phiên theo OS scheduler.
- **SMT không làm một thread đơn lẻ nhanh gấp đôi.** Nó chủ yếu tăng cơ hội khai thác tài nguyên khi một thread chưa dùng hết.
- **Aggregate throughput tăng không có nghĩa latency từng thread giảm.** Hai mục tiêu có thể đánh đổi nhau.
- **CPU utilization cao không chứng minh CPU đang làm nhiều công việc hữu ích.** Thread có thể spin hoặc chờ lock.
- **Hai SMT siblings không tương đương hai core riêng.** Chúng chia sẻ tài nguyên vi kiến trúc.
- **Băng thông RAM không tăng chỉ vì bật SMT.** Memory controller và số kênh RAM vẫn có giới hạn vật lý.
- **Cache coherence không thay thế synchronization.** Nó không tự sửa data race.
- **False sharing không phải data race.** Nó là contention hiệu năng ở mức cache line.
- **Affinity có thể giúp locality nhưng cũng có thể làm mất cân bằng tải.**
- **Số worker tối ưu phụ thuộc workload và quota.** Không có quy tắc luôn đặt worker bằng số logical processor.
- **Tắt SMT không phải giải pháp mặc định.** Cần cân nhắc threat model, latency và throughput.

## 27. Tự kiểm tra

1. Software thread, physical core và hardware thread context khác nhau như thế nào?
2. Vì sao một lõi có thể duy trì nhiều hardware thread context?
3. Coarse-grained, fine-grained và simultaneous multithreading khác nhau ở cách chọn lệnh ra sao?
4. Vì sao SMT không tương đương có thêm một physical core?
5. Những trạng thái nào cần riêng cho từng hardware thread và tài nguyên nào có thể chia sẻ?
6. Frontend contention và backend contention khác nhau như thế nào?
7. ROB, register file, execution port và load/store queue có thể giới hạn SMT ra sao?
8. Vì sao hai thread cùng streaming dữ liệu có thể bão hòa memory bandwidth?
9. Shared LLC và TLB có thể tạo contention như thế nào?
10. NUMA và first-touch ảnh hưởng hiệu năng đa luồng ra sao?
11. True sharing và false sharing khác nhau thế nào?
12. Vì sao aggregate throughput có thể tăng trong khi latency mỗi thread tăng?
13. Amdahl's Law và resource contention giới hạn scaling ra sao?
14. Khi nào SMT có thể giúp workload và khi nào có thể làm chậm?
15. OS scheduler sử dụng topology và affinity như thế nào?
16. Oversubscription gây ra những chi phí nào?
17. Cần kiểm soát những yếu tố nào để benchmark SMT công bằng?
18. Khi throughput ngừng tăng, cần kiểm tra những counter và bottleneck nào?

Khi trả lời được các câu hỏi này, người học có thể mô tả cách nhiều hardware thread chia sẻ một lõi, phân biệt lợi ích che giấu latency với giới hạn tài nguyên, giải thích contention ở pipeline/cache/memory/NUMA và đánh giá SMT bằng throughput, latency, IPC cùng benchmark có kiểm soát.
