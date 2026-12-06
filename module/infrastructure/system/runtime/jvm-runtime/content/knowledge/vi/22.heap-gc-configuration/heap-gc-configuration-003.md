# Phân bổ đủ chỗ cho dữ liệu sống và đợt tăng cấp phát

Chọn heap size không chỉ là đặt giới hạn Xmx đủ lớn để ứng dụng khởi động. JVM cần đủ chỗ cho object còn sống, object mới được tạo trong khi chờ lần thu gom tiếp theo, các đợt tăng cấp phát ngắn hạn và phần dự trữ mà collector cần để hoàn tất công việc. Nếu heap quá sát lượng dữ liệu sống, một đợt tăng traffic hoặc promotion có thể đẩy JVM vào GC liên tục, allocation stall, evacuation failure hoặc Full GC.

Ngược lại, đặt heap quá lớn có thể làm tăng memory footprint, khiến container thiếu chỗ cho Metaspace, thread stack, code cache, direct buffer và native library. Heap lớn hơn cũng không sửa được memory leak hoặc allocation rate không kiểm soát.

Để phân bổ heap hợp lý, cần ước lượng bốn yếu tố:

1. **Live set:** lượng object ứng dụng cần giữ sau khi GC đã thu gom phần không còn reachable.
2. **Allocation rate và burst:** tốc độ tạo object trong điều kiện bình thường và trong các đợt tăng tải.
3. **Reclamation delay:** thời gian từ lúc object được tạo tới khi collector có thể thu hồi vùng nhớ đó.
4. **GC reserve/headroom:** khoảng trống để collector di chuyển object, xử lý promotion và tiếp tục cấp phát trong khi GC hoạt động.

Bài học thuộc chương **Heap và cấu hình GC** của module RUNTIME_JVM_RUNTIME. Nội dung tập trung vào cách ước lượng dung lượng cần thiết, đọc dấu hiệu thiếu headroom và điều chỉnh heap theo workload thực tế.

## 1. Heap occupancy không chỉ là live set

### 1.1 Live set là gì?

**Live set** là lượng bộ nhớ đang được các object còn reachable giữ lại. Trong thực tế vận hành, ta thường ước lượng live set từ heap occupancy sau một lần GC phù hợp, khi phần lớn object rác đã được thu gom.

Ví dụ:

- Trước GC, heap đang dùng 5 GiB.
- Sau GC, heap còn 2,8 GiB.
- Phần chênh lệch khoảng 2,2 GiB là lượng bộ nhớ được thu hồi trong chu kỳ đó.
- 2,8 GiB là một quan sát gần đúng về lượng object đang sống tại thời điểm đo.

Con số sau GC không phải lúc nào cũng bằng chính xác live set toàn ứng dụng. Nó phụ thuộc loại GC, pha GC, thời điểm lấy mẫu, object đang được giữ bởi stack/register, concurrent marking, vùng chưa được thu hồi và cách log báo occupancy.

Live set có thể thay đổi theo:

- Cache tăng hoặc giảm.
- Số session/request đang hoạt động.
- Queue và backlog.
- Batch đang xử lý.
- Object được giữ bởi ThreadLocal hoặc static reference.
- Buffer, object pool và cấu trúc dữ liệu dùng chung.
- Thời điểm snapshot trong một chu kỳ nghiệp vụ.

Do đó, không nên dùng một lần đo sau GC làm đại diện cho mọi thời điểm. Hãy quan sát nhiều chu kỳ và nhiều mức tải.

### 1.2 Heap occupancy trước GC gồm live data và garbage

~~~text
Heap đang sử dụng
    |
    +-- Object còn reachable (live set)
    |
    +-- Object không còn reachable nhưng chưa được thu hồi
~~~

GC thu hồi phần không còn reachable khi collector thực hiện các pha phù hợp. Nếu ứng dụng tạo object nhanh hơn tốc độ thu gom, occupancy có thể tăng dù live set không đổi.

Điều này giải thích vì sao hai ứng dụng có cùng live set 3 GiB vẫn có thể cần heap khác nhau:

- Ứng dụng A tạo 50 MiB object mỗi giây.
- Ứng dụng B tạo 800 MiB object mỗi giây.

Nếu object của B tồn tại đủ lâu để cùng lúc có nhiều thế hệ object tạm thời chưa được thu hồi, B cần nhiều headroom hơn dù lượng dữ liệu sống cuối cùng giống A.

### 1.3 Live set khác allocation rate

| Đại lượng | Câu hỏi trả lời | Đơn vị thường dùng |
|---|---|---|
| Live set | Có bao nhiêu dữ liệu phải tiếp tục giữ? | MiB/GiB |
| Allocation rate | Ứng dụng tạo dữ liệu mới nhanh đến đâu? | MiB/s hoặc bytes/s |
| Allocation burst | Trong khoảng ngắn, ứng dụng có thể tạo thêm bao nhiêu dữ liệu? | MiB/GiB trong một cửa sổ thời gian |
| Reclamation delay | Object phải chờ bao lâu mới được thu hồi? | ms/s |
| Headroom | Còn bao nhiêu chỗ để chịu cấp phát và GC? | MiB/GiB hoặc tỷ lệ heap |

Chỉ nhìn live set sẽ bỏ qua áp lực cấp phát. Chỉ nhìn allocation rate sẽ bỏ qua lượng dữ liệu cần giữ lâu dài. Heap cần đáp ứng cả hai.

## 2. Allocation rate và các đợt tăng cấp phát

### 2.1 Allocation rate bình thường

Allocation rate là lượng bộ nhớ heap được cấp phát trong một đơn vị thời gian. Nó có thể được ước lượng từ GC logs, JFR, profiler hoặc các metrics của runtime.

Ví dụ, nếu một service cấp phát trung bình 300 MiB mỗi giây, trong 10 giây nó tạo ra khoảng 3 GiB dữ liệu mới. Phần lớn có thể được thu hồi nhanh, nhưng trong khoảng trước khi GC xử lý chúng, các object này vẫn tiêu thụ heap.

Allocation rate thay đổi theo:

- Request rate và concurrency.
- Kích thước payload.
- Số object trung gian khi parse/serialize.
- Boxing, string construction và collection resizing.
- Cache miss và object graph được tạo.
- Batch size và số task chạy đồng thời.

### 2.2 Burst allocation

**Burst allocation** là một đợt cấp phát tăng mạnh trong thời gian ngắn. Các tình huống thường gặp:

- Traffic tăng đột ngột sau khi mở một chiến dịch.
- Nhiều request cùng deserialize payload lớn.
- Batch job bắt đầu một partition mới.
- Cache warmup tải nhiều dữ liệu.
- Một đợt fan-out tạo nhiều task và response object.
- Nhiều file hoặc message được xử lý đồng thời.
- Retry storm làm một lượng request được xử lý lặp lại.

Average allocation rate có thể che giấu burst. Ví dụ, service trung bình cấp phát 200 MiB/s nhưng trong 2 giây cao điểm có thể lên 1,2 GiB/s. Heap được sizing theo trung bình có thể không đủ chỗ cho peak.

### 2.3 Đo peak theo cửa sổ thời gian

Thay vì chỉ ghi một giá trị trung bình toàn phiên, hãy xem allocation rate theo nhiều cửa sổ:

| Cửa sổ | Mục đích |
|---|---|
| 1–5 giây | Phát hiện burst ngắn do request/payload đồng thời. |
| 30–60 giây | Đánh giá peak kéo dài và khả năng GC theo kịp. |
| 5–15 phút | Xem xu hướng theo traffic, batch hoặc chu kỳ nghiệp vụ. |
| Toàn phiên | Ước lượng trung bình và tổng allocation. |

Các khoảng trên chỉ là ví dụ. Chọn cửa sổ phù hợp với thời gian phản hồi của collector, nhịp traffic và SLA của ứng dụng.

## 3. Reclamation delay và lượng headroom cần thiết

### 3.1 Vì sao thời gian tới lần thu hồi quan trọng?

Object không được giải phóng ngay khi code không còn cần nó. GC phải xác định object không reachable và thực hiện pha thu hồi tương ứng. Tùy collector, điều này có thể cần một chu kỳ young GC, một chu kỳ marking concurrent, một pha remark hoặc một lần mixed/full collection.

Trong khoảng chờ đó, ứng dụng vẫn có thể tiếp tục cấp phát. Với collector concurrent, mutator threads có thể tiếp tục tạo object trong lúc GC đang đánh dấu hoặc chuẩn bị thu hồi. Với collector STW, ứng dụng tạm dừng trong pause nhưng tiếp tục cấp phát sau khi pause kết thúc.

Vì vậy, heap cần đủ khoảng trống để chịu lượng allocation tích lũy trước khi vùng nhớ có thể được tái sử dụng.

### 3.2 Ước lượng headroom theo allocation rate

Một phép ước lượng ban đầu:

\[
H_{\text{allocation}} \approx A_{\text{peak}} \times T_{\text{reclaim}}
\]

Trong đó:

- \(A_{\text{peak}}\) là allocation rate trong giai đoạn tải cao đại diện.
- \(T_{\text{reclaim}}\) là khoảng thời gian bảo thủ từ lúc allocation tăng cho tới khi collector thu hồi đủ vùng nhớ để tiếp tục.
- \(H_{\text{allocation}}\) là dung lượng dự trữ cho allocation trong khoảng đó.

Đây là mô hình sizing gần đúng, không phải công thức chính xác của một collector. Thời gian reclaim có thể thay đổi theo heap occupancy, live set, CPU quota, GC worker, collector phase và tốc độ allocation.

Nếu object được thu hồi sớm hơn hoặc collector xử lý concurrent hiệu quả, lượng headroom thực tế có thể thấp hơn. Nếu nhiều object sống sót hoặc promotion tăng, nhu cầu có thể cao hơn.

### 3.3 Cộng thêm burst ngoài mức nền

Nếu allocation rate đã được đo trong lúc burst, không cộng lại toàn bộ burst lần thứ hai. Một cách tách thành phần:

\[
H_{\text{allocation}} \approx
A_{\text{base}} \times T_{\text{reclaim}} + B_{\text{extra}}
\]

Trong đó \(B_{\text{extra}}\) là phần allocation tăng thêm so với mức nền trong cùng cửa sổ thời gian.

Ví dụ:

- Allocation nền: 250 MiB/s.
- Khoảng thời gian tới khi GC thu hồi đủ: 2 giây.
- Burst tăng thêm so với nền: 600 MiB.

Khi đó:

\[
H_{\text{allocation}} \approx 250 \times 2 + 600
= 1100\ \text{MiB}
\]

Khoảng 1.1 GiB là headroom ước lượng cho allocation trong kịch bản này. Cần kiểm chứng bằng log và workload thực tế.

### 3.4 Headroom không chỉ dành cho object tạm

Ngoài allocation trong lúc chờ thu hồi, collector có thể cần khoảng trống để:

- Copy object sống từ vùng nguồn sang vùng đích.
- Promote object từ young generation sang old generation.
- Evacuate region trong G1.
- Tiếp tục allocation trong khi concurrent GC đang chạy.
- Xử lý biến động live set và sai số đo.

Do đó, một mô hình tổng quát để lập ngân sách:

\[
H_{\text{total}} \approx
H_{\text{allocation}} +
H_{\text{promotion}} +
H_{\text{evacuation}} +
H_{\text{safety}}
\]

Các thành phần có thể chồng lấn tùy collector và cách đo. Không cộng máy móc nếu một khoản đã bao gồm khoản khác. Mục đích là buộc người sizing xem xét từng nguồn áp lực và kiểm tra bằng dữ liệu.

## 4. Ước lượng heap từ live set và headroom

### 4.1 Công thức khởi đầu

Một mô hình sizing thực tế:

\[
Xmx_{\text{target}} \geq
L_{\text{peak}} + H_{\text{total}}
\]

Trong đó:

- \(L_{\text{peak}}\): live set cao nhất có tính đại diện trong workload mục tiêu.
- \(H_{\text{total}}\): headroom cho allocation, promotion, evacuation và sai số.
- \(Xmx_{\text{target}}\): giới hạn heap cần xem xét.

Đây là điểm bắt đầu để xây dựng giả thuyết. Heap ergonomics, collector reserve, fragmentation, large object allocation và memory limit của container có thể khiến yêu cầu thực tế khác đi.

### 4.2 Ví dụ tính sơ bộ

Giả sử đo một service trong giai đoạn peak:

| Thành phần | Ước lượng |
|---|---:|
| Live set peak sau GC | 3.2 GiB |
| Allocation nền 350 MiB/s trong 2 giây reclaim | 0.684 GiB |
| Burst tăng thêm | 0.7 GiB |
| Promotion/evacuation reserve ước lượng | 0.8 GiB |

Tổng sơ bộ:

\[
3.2 + 0.684 + 0.7 + 0.8
= 5.384\ \text{GiB}
\]

Có thể bắt đầu thử nghiệm với một heap max lớn hơn mức ước lượng này, chẳng hạn một mức làm tròn phù hợp với container và collector. Không nên coi 5.384 GiB là con số chính xác cần đặt thành Xmx; các thành phần reserve phải được xác minh bằng GC logs và peak test.

### 4.3 Sizing theo percentile và worst-case hợp lý

Không phải mọi spike cực hiếm đều cần được đáp ứng bằng heap tối đa. Hãy phân loại:

- **Bình thường:** workload hằng ngày và peak theo mùa vụ.
- **Peak dự kiến:** đợt traffic hoặc batch đã biết trước.
- **Sự cố bất thường:** retry storm, backlog không giới hạn, input độc hại hoặc downstream mất khả năng phục vụ.

Heap nên chịu được peak dự kiến với biên an toàn hợp lý. Các tình huống bất thường cần thêm backpressure, giới hạn concurrency, quota payload hoặc shedding thay vì chỉ tăng heap để hấp thụ vô hạn.

## 5. Promotion và khoảng trống của old generation

### 5.1 Young objects có thể sống lâu hơn dự kiến

Object mới thường được cấp phát ở young generation. Object sống qua một hoặc nhiều young GC có thể được chuyển sang survivor space hoặc promote lên old generation.

Nếu một đợt burst tạo nhiều object và phần lớn object còn sống qua các chu kỳ young GC, promotion rate có thể tăng nhanh. Old generation cần đủ chỗ để tiếp nhận lượng object này.

### 5.2 Promotion headroom

Một phép ước lượng:

\[
H_{\text{promotion}} \approx
P_{\text{peak}} \times T_{\text{between-old-reclaim}}
\]

Trong đó \(P_{\text{peak}}\) là tốc độ promotion trong giai đoạn cao điểm, còn \(T_{\text{between-old-reclaim}}\) là khoảng thời gian bảo thủ giữa các lần old-generation reclamation có thể tạo lại đủ chỗ.

Không phải mọi collector đều có old generation và promotion theo cùng mô hình. Với collector generational, chỉ số promotion có ý nghĩa trực tiếp; với collector khác, hãy dùng metric tương ứng như allocation vào region, live region hoặc relocation reserve.

### 5.3 Dấu hiệu thiếu chỗ cho promotion

- Young GC vẫn hoàn tất nhưng old occupancy tăng nhanh.
- Promotion failed hoặc allocation không thể tìm được vùng đích phù hợp.
- Full GC xuất hiện sau một đợt tăng tải.
- Old generation sau GC vẫn có live occupancy cao.
- Pause tăng khi object sống sót nhiều hơn.

Khi thấy các dấu hiệu này, kiểm tra survivor sizing, tenuring behavior, live set, cache retention và tốc độ tạo object sống lâu. Tăng young generation có thể giảm tần suất young GC nhưng cũng thay đổi lượng object được giữ và promotion pressure; cần đo toàn chu kỳ.

## 6. Collector cần headroom theo cách khác nhau

### 6.1 Parallel GC

Parallel GC thực hiện các pha thu gom chính theo kiểu stop-the-world. Trong pause, mutator threads dừng cấp phát; GC workers xử lý object sống và tái sử dụng vùng nhớ. Heap vẫn cần đủ chỗ cho:

- Allocation giữa các lần young GC.
- Object sống sót được copy sang survivor.
- Object được promote lên old generation.
- Live set và allocation burst trước khi lần GC tiếp theo có thể tạo đủ chỗ.

Nếu old generation gần đầy hoặc promotion không đủ chỗ, JVM có thể phải thực hiện old/full GC. Headroom quá thấp làm GC xảy ra dồn dập và tăng nguy cơ allocation failure.

### 6.2 G1 GC

G1 chia heap thành các region và thu gom theo collection set. Trong evacuation pause, object sống từ region nguồn được copy sang region đích. G1 cần có đủ free regions để evacuation hoàn tất.

Nếu không đủ chỗ cho object sống được di chuyển, có thể xảy ra evacuation failure hoặc tình huống khiến collector phải thực hiện recovery/Full GC. Vì vậy, free space không chỉ dành cho allocation của ứng dụng; một phần phải sẵn sàng cho evacuation.

G1 có các cơ chế reserve và chính sách đánh dấu/thu gom theo occupancy. Các flags như **-XX:G1ReservePercent** và **-XX:InitiatingHeapOccupancyPercent** có ảnh hưởng tới hành vi trên các bản HotSpot hỗ trợ. Không nên thay đổi chúng theo công thức chung; hãy đọc GC logs và tài liệu của đúng JDK.

### 6.3 ZGC và Shenandoah

ZGC và Shenandoah thực hiện nhiều công việc concurrent để giảm pause. Vì ứng dụng vẫn cấp phát trong khi GC làm việc, collector cần headroom để xử lý object và tiếp tục cấp phát trước khi vùng nhớ có thể được tái sử dụng.

Nếu allocation rate cao hơn khả năng thu gom trong thời gian đủ dài, free space có thể cạn dù collector có nhiều pha concurrent. Concurrent không có nghĩa là không cần headroom hoặc không thể gặp allocation stall.

### 6.4 Không so sánh Xmx một cách tách rời collector

Một heap 8 GiB trên Parallel GC và một heap 8 GiB trên ZGC không nhất thiết có cùng đặc điểm về vùng dự trữ, cách tổ chức heap, native overhead hay lượng RAM cư trú. Khi đổi collector, phải đo lại:

- Live set và allocation rate.
- Free space trong các pha GC.
- Pause distribution và allocation stall.
- Native memory và RSS.
- CPU overhead của concurrent GC.

## 7. Large objects và G1 humongous allocation

G1 xử lý object có kích thước lớn so với region theo một đường riêng. Object có kích thước từ khoảng một nửa region trở lên được xem là **humongous object** trong G1 và cần các humongous regions liên tiếp theo quy tắc của collector.

Ví dụ, một byte array rất lớn được tạo cho payload hoặc serialization buffer có thể chiếm nhiều region. Nếu nhiều large object xuất hiện trong một burst:

- Heap occupancy có thể tăng nhanh.
- Cần các region liền kề đủ lớn.
- Free space tổng có thể còn nhưng không đáp ứng được yêu cầu vùng liên tiếp.
- Reclamation/fragmentation của humongous regions có thể ảnh hưởng allocation.

Không nên giải quyết mọi humongous allocation bằng cách tăng Xmx. Kiểm tra payload size, số buffer đồng thời, lifetime và khả năng xử lý theo chunk hoặc streaming.

## 8. Phân biệt Xms, Xmx, committed heap và RSS

### 8.1 Xms và Xmx

- **-Xms** đặt kích thước heap ban đầu và là mức heap tối thiểu theo cấu hình JVM.
- **-Xmx** đặt giới hạn heap tối đa.

Ví dụ:

~~~bash
java -Xms2g -Xmx6g -jar service.jar
~~~

JVM có thể mở rộng heap từ mức ban đầu tới giới hạn tối đa khi cần và khi chính sách runtime cho phép.

### 8.2 Reserved, committed và used

Ba con số này mô tả những khía cạnh khác nhau:

| Thuật ngữ | Ý nghĩa khái quát |
|---|---|
| Reserved | Vùng địa chỉ mà JVM dành trước cho một mục đích. |
| Committed | Vùng nhớ JVM đã cam kết sử dụng theo cơ chế quản lý của runtime/OS. |
| Used | Phần heap hiện đang chứa object hoặc được tính là đã sử dụng theo metric. |

Xmx là giới hạn heap, không đồng nghĩa toàn bộ dung lượng đó luôn resident trong RAM vật lý. Committed và RSS cũng không nhất thiết bằng nhau do paging, page touching, huge pages và cơ chế cấp phát của OS.

### 8.3 RSS của tiến trình lớn hơn heap

RSS có thể bao gồm các trang vật lý của:

- Java heap.
- Metaspace và class metadata.
- Code cache.
- Thread stacks.
- Direct ByteBuffers và native allocations.
- JIT/compiler/runtime structures.
- Native libraries và memory-mapped regions.
- Các vùng nhớ khác của tiến trình.

Vì vậy, container memory limit không thể được đặt bằng Xmx một cách máy móc.

## 9. Lập ngân sách heap trong container

### 9.1 Tính tổng bộ nhớ tiến trình

Một mô hình ngân sách:

\[
M_{\text{container}} \geq
M_{\text{heap}} +
M_{\text{metaspace}} +
M_{\text{code}} +
M_{\text{stacks}} +
M_{\text{direct/native}} +
M_{\text{overhead}}
\]

Các thành phần biến động theo workload và JVM. Hãy để thêm headroom cho native allocations, OS accounting, sidecar nếu chúng nằm cùng cgroup và những spike ngoài heap.

### 9.2 Ví dụ ngân sách

Giả sử container có memory limit 8 GiB:

| Thành phần | Ngân sách minh họa |
|---|---:|
| Java heap max | 5.5 GiB |
| Metaspace, code cache và JVM runtime | 0.6 GiB |
| Thread stacks | 0.5 GiB |
| Direct/native buffers và thư viện | 0.7 GiB |
| Khoảng trống cho OS/accounting và biến động | 0.7 GiB |
| Tổng | 8.0 GiB |

Đây chỉ là phép chia ngân sách để minh họa. Số liệu thực tế phải lấy từ metrics và native memory tracking. Nếu heap dùng gần Xmx trong khi direct memory hoặc thread count tăng, container vẫn có thể bị OOMKilled dù Java heap chưa báo OutOfMemoryError: Java heap space.

### 9.3 Container-aware ergonomics

Các HotSpot hiện đại có thể nhận diện giới hạn container và dùng các giá trị đó cho ergonomics. Một số flags liên quan:

- **-XX:MaxRAMPercentage**
- **-XX:InitialRAMPercentage**
- **-XX:MinRAMPercentage**
- **-XX:+UseContainerSupport** trên các bản có cờ này

Giá trị mặc định và khả năng hỗ trợ phụ thuộc JDK/vendor. Các phần trăm thường áp dụng trên giới hạn bộ nhớ mà JVM nhận diện, nhưng không tự động tính chính xác mọi native memory của ứng dụng.

Kiểm tra giá trị thực tế:

~~~bash
java -XX:+PrintFlagsFinal -version
jcmd <pid> VM.flags
jcmd <pid> VM.info
~~~

Không giả định JVM nhận diện đúng mọi cấu hình cgroup hoặc orchestrator. Đối chiếu với memory limit thực tế, RSS, heap committed và native memory.

## 10. Đọc GC logs để xác định thiếu headroom

### 10.1 Bật unified GC logging

Trên HotSpot JDK 9 trở lên:

~~~bash
java -Xlog:gc*,gc+heap=info,gc+ergo=debug:file=gc.log:time,uptime,level,tags -jar service.jar
~~~

Tag và mức chi tiết có thể khác giữa các phiên bản. Dùng **java -Xlog:help** để xem khả năng của runtime. Log debug có thể tạo nhiều dữ liệu và overhead.

### 10.2 Những chỉ số cần theo dõi

- Heap occupancy trước và sau từng collection.
- Used, committed và max heap.
- Young/old occupancy hoặc region occupancy theo collector.
- Allocation rate và thời gian giữa các collection.
- Promotion rate hoặc lượng object sống sót.
- Pause duration và thời gian GC concurrent.
- Evacuation failure, to-space exhaustion hoặc allocation failure.
- Full GC frequency và heap sau Full GC.
- Tốc độ tăng live set qua nhiều chu kỳ.

### 10.3 Dấu hiệu và giả thuyết

| Dấu hiệu | Giả thuyết cần kiểm tra |
|---|---|
| GC diễn ra liên tục, heap sau GC thấp và ổn định | Allocation rate cao nhưng live set có thể bình thường. |
| Heap sau GC tăng dần qua các chu kỳ | Live set tăng, cache/queue giữ object hoặc memory leak. |
| Free space giảm nhanh trong peak | Burst allocation vượt headroom hiện tại. |
| Promotion tăng mạnh sau burst | Nhiều object sống lâu hơn hoặc survivor space không đủ. |
| G1 evacuation failure/to-space exhaustion | Không đủ vùng đích cho object sống cần di chuyển hoặc reserve bị thiếu. |
| Full GC lặp lại nhưng heap sau GC vẫn cao | Live set gần Xmx hoặc retention cần điều tra. |
| Heap ổn định nhưng container OOMKilled | Kiểm tra direct/native memory, thread stack, Metaspace và RSS. |
| Allocation stall với collector concurrent | Allocation vượt khả năng thu gom trong thời gian đó hoặc headroom quá thấp. |

Một dấu hiệu đơn lẻ không đủ để kết luận. Đối chiếu nhiều chu kỳ, workload, JFR và container metrics.

## 11. Dùng JFR và heap dump để hiểu live set

### 11.1 JFR allocation profiling

JFR có thể ghi allocation sampling và stack trace để tìm class/method tạo nhiều object. Dùng recording trong peak workload để xác định burst đến từ serializer, collection, string, ORM, framework hay logic ứng dụng.

~~~bash
java -XX:StartFlightRecording=filename=heap-sizing.jfr,settings=profile,duration=120s -jar service.jar
~~~

Hoặc attach:

~~~bash
jcmd <pid> JFR.start name=heap-sizing settings=profile duration=120s filename=heap-sizing.jfr
~~~

Allocation sampling không nhất thiết ghi mọi object. Dùng nó để tìm nguồn áp lực, không coi số sample là tổng allocation chính xác nếu chưa hiểu sampling semantics.

### 11.2 Heap dump và retained size

Nếu heap sau GC tăng dần, heap dump giúp tìm object graph đang giữ dữ liệu. Trong MAT hoặc công cụ tương đương, xem:

- Dominator tree.
- Retained heap size.
- Path to GC roots.
- Collection, cache và queue có kích thước lớn.
- ThreadLocal hoặc static references.
- Object được giữ bởi session/request chưa kết thúc.

Heap dump có thể chứa dữ liệu nhạy cảm và cần nhiều dung lượng lưu trữ. Thu thập theo quy trình bảo vệ dữ liệu của hệ thống. Heap dump thường phản ánh một snapshot; hãy so sánh các snapshot theo thời gian nếu cần tìm xu hướng.

### 11.3 Native memory không nằm trong heap dump

Heap dump không cho thấy toàn bộ native memory. Nếu RSS tăng nhưng heap occupancy ổn định, xem Native Memory Tracking (NMT), direct buffer pool metrics, thread count và native library.

Trên HotSpot được cấu hình NMT:

~~~bash
java -XX:NativeMemoryTracking=summary -jar service.jar
jcmd <pid> VM.native_memory summary
~~~

NMT cần được bật khi khởi động và có overhead. Không phải mọi native allocation của thư viện bên ngoài đều được NMT phân loại đầy đủ.

## 12. Quy trình sizing và tuning

Một quy trình có thể lặp lại:

1. **Xác định memory limit:** lấy container/cgroup limit và tính ngân sách cho heap, Metaspace, code cache, stacks, direct/native memory.
2. **Đo live set:** lấy heap sau GC ở nhiều thời điểm và nhiều mức tải.
3. **Đo allocation:** ghi allocation rate trung bình, peak theo cửa sổ và kích thước burst.
4. **Ước lượng reclaim delay:** quan sát thời gian giữa các lần thu gom có thể tạo lại đủ vùng nhớ.
5. **Tính headroom:** xét allocation, promotion, evacuation reserve và sai số đo; tránh cộng trùng.
6. **Chọn Xmx ban đầu:** đặt trên live set peak cộng headroom, đồng thời không vượt ngân sách container.
7. **Chọn Xms:** cân nhắc startup footprint, khả năng mở rộng heap và đặc điểm môi trường triển khai.
8. **Chạy peak test:** tái tạo traffic spike, batch, cache warmup và concurrency đại diện.
9. **Đọc GC logs/JFR:** xác nhận có đủ headroom, collector theo kịp và pause/stall nằm trong mục tiêu.
10. **Kiểm tra RSS/container:** bảo đảm non-heap memory và OS headroom vẫn đủ.
11. **Điều chỉnh từng yếu tố:** thay Xmx, GC flags hoặc allocation pattern từng bước và đo lại.
12. **Lưu baseline:** ghi JDK, collector, flags, workload và metrics để có thể so sánh lần sau.

## 13. Ví dụ: traffic spike làm heap thiếu chỗ

Một API có:

- Live set bình thường: 2.4 GiB.
- Live set trong peak: 3.1 GiB do số request đồng thời và cache tăng.
- Allocation nền trong cửa sổ peak: 700 MiB/s.
- Thời gian từ lúc GC bắt đầu tới khi thu hồi đủ vùng nhớ: 1.5 giây.
- Burst bổ sung ngoài mức nền: 500 MiB.

Headroom allocation sơ bộ:

\[
H_{\text{allocation}} \approx 700 \times 1.5 + 500
= 1550\ \text{MiB}
\]

Giả sử cần thêm khoảng trống cho promotion/evacuation và sai số. Heap max phải lớn hơn live set peak 3.1 GiB cộng headroom này và reserve đã xác định. Một Xmx 4 GiB có thể quá sát trong workload đó dù live set bình thường chỉ 2.4 GiB.

Các hướng xử lý:

- Tăng Xmx nếu container còn đủ ngân sách.
- Giảm allocation trong hot path.
- Giới hạn concurrency hoặc payload size để kiểm soát burst.
- Dùng backpressure khi downstream chậm.
- Giảm thời gian giữ object trong queue/cache nếu phù hợp.
- Điều chỉnh collector/reserve dựa trên log, không chỉ tăng heap.

Nếu tăng Xmx mà heap sau GC vẫn tăng qua từng chu kỳ, vấn đề có thể là retention/leak chứ không đơn thuần thiếu headroom.

## 14. Khi nào tăng heap không giải quyết được vấn đề?

Không nên tiếp tục tăng heap nếu:

- Live set tăng đều sau mỗi Full GC.
- Một cache hoặc queue không có giới hạn.
- Request bị giữ bởi future/task không hoàn tất.
- ThreadLocal giữ object sau khi request kết thúc.
- Retry/backlog tăng nhanh hơn khả năng xử lý.
- Object pool giữ quá nhiều buffer không được trả.
- Allocation rate liên tục cao hơn tốc độ thu gom có thể duy trì.

Các hướng sửa có thể là:

- Đặt giới hạn cache, queue, batch size và concurrency.
- Giải phóng reference khi lifecycle kết thúc.
- Sửa leak hoặc vòng đời object.
- Giảm object trung gian và copy không cần thiết.
- Dùng streaming/chunking cho payload lớn.
- Áp dụng backpressure và load shedding.
- Điều chỉnh collector sau khi hiểu live set và allocation.

Heap lớn chỉ kéo dài thời gian trước khi thiếu chỗ nếu nguyên nhân gốc vẫn tiếp tục.

## 15. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| Xmx bằng live set là đủ. | Cần headroom cho allocation, promotion, evacuation và biến động. |
| Heap occupancy cao luôn là memory leak. | Có thể là garbage chưa thu hồi hoặc peak allocation; xem heap sau GC và xu hướng live set. |
| Live set thấp nghĩa là heap nhỏ cũng đủ. | Allocation rate/burst và reclaim delay vẫn có thể cần nhiều headroom. |
| Average allocation rate đủ để sizing. | Burst ngắn có thể vượt xa average; cần đo peak theo cửa sổ. |
| GC concurrent không cần free space dự trữ. | Mutator vẫn cấp phát trong lúc GC làm việc; collector cần headroom. |
| Heap còn free bytes nghĩa là G1 luôn evacuation được. | Evacuation cần region đích phù hợp; humongous allocation còn có yêu cầu vùng liên tiếp. |
| Tăng Xmx luôn sửa Full GC. | Nếu live set tăng hoặc allocation không kiểm soát, tăng heap chỉ trì hoãn vấn đề. |
| Xmx là RSS. | Xmx là giới hạn heap; RSS còn gồm nhiều vùng native và OS pages. |
| Container memory limit có thể đặt bằng Xmx. | Cần ngân sách thêm cho Metaspace, code cache, stacks, direct/native memory và overhead. |
| System.gc() giải phóng ngay object không dùng. | Đây là request/hint; thời điểm và hiệu quả GC không được bảo đảm. |

## 16. Checklist trước khi đặt heap cho production

- Đã đo live set sau GC ở tải bình thường và peak.
- Đã đo allocation rate trung bình và peak theo cửa sổ.
- Đã tái tạo burst dự kiến trong load test.
- Đã ước lượng thời gian tới khi GC thu hồi đủ vùng nhớ.
- Đã tính promotion và evacuation reserve phù hợp collector.
- Đã tránh cộng trùng allocation burst với peak allocation rate.
- Đã kiểm tra old occupancy, promotion rate và survivor behavior nếu dùng generational collector.
- Đã kiểm tra humongous allocation nếu dùng G1 và có object lớn.
- Đã phân biệt heap used, committed, max và RSS.
- Đã tính Metaspace, code cache, thread stack, direct/native memory trong container budget.
- Đã đối chiếu GC logs, JFR và heap dump khi live set tăng.
- Đã kiểm tra backpressure, payload limit, queue/cache limit và concurrency.
- Đã benchmark lại sau mỗi thay đổi và lưu flags/workload/metrics.

## 17. Những điểm cần ghi nhớ

- Heap phải chứa live set và đủ headroom cho allocation trong lúc chờ thu hồi, burst, promotion và yêu cầu riêng của collector.
- Live set là lượng object cần giữ; allocation rate là tốc độ tạo object mới. Hai đại lượng không thay thế cho nhau.
- Ước lượng ban đầu có thể dùng allocation rate nhân với thời gian tới khi thu hồi đủ vùng nhớ, sau đó cộng burst ngoài mức nền và reserve phù hợp.
- Headroom phải được kiểm chứng bằng GC logs và workload; không có một tỷ lệ Xmx cố định đúng cho mọi ứng dụng.
- Generational collector cần xem promotion và old-generation capacity; G1 cần evacuation headroom và có đường xử lý humongous object; collector concurrent cũng cần free space để theo kịp allocation.
- Xmx là giới hạn heap, không phải RSS hoặc toàn bộ ngân sách memory của container.
- Heap sau GC tăng dần gợi ý live set/retention tăng; allocation cao với live set ổn định có thể là garbage churn.
- Nếu burst vượt headroom, xem xét cả giảm allocation, giới hạn concurrency, backpressure và payload sizing thay vì chỉ tăng heap.
- Nếu container OOMKilled trong khi heap chưa đầy, điều tra native/direct memory, Metaspace, code cache, thread stacks và RSS.
- Sizing tốt cần được xác nhận bằng peak test, GC logs, JFR, heap analysis và metrics production.
