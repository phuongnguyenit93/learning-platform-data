# Đối chiếu tiêu hao pin khi đồng bộ và tải ảnh

## 1. Bối cảnh: ứng dụng học tập “hao pin” sau khi thêm đồng bộ và ảnh bài học

Một ứng dụng học tập Android viết bằng **Kotlin và Jetpack Compose** có màn danh sách bài học với thumbnail, màn ghi chú và nhắc đồng bộ. **ViewModel** nhận dữ liệu qua `Flow`, **Room** lưu ghi chú offline, còn **WorkManager** gửi những mutation chưa xác nhận lên backend khi có mạng. Ảnh bài học được tải bất đồng bộ, giải mã và cache.

Sau một bản phát hành, người học phản ánh: “Chỉ mở danh sách bài và ghi chú khoảng 15 phút, máy nóng và hao pin hơn trước”. Nhóm phát triển nhận thấy đồng thời có hai thay đổi:

- Worker đồng bộ được kích hoạt thường hơn khi có thay đổi từ Room.
- UI tải nhiều thumbnail kích thước lớn; người dùng cuộn qua các bài học, rồi quay lại danh sách.

Nhóm định sửa ngay bằng cách “chỉ đồng bộ khi sạc”. Nhưng như vậy có thể làm người học nghĩ ghi chú đã lên server trong khi hàng chờ vẫn tồn tại. Một đề xuất khác là “tắt cache ảnh để giảm bộ nhớ”, nhưng có thể khiến mỗi lần mở màn lại tải ảnh và kích hoạt radio nhiều hơn. **Không thể chọn giải pháp đúng chỉ từ cảm giác máy nóng hoặc mức pin giảm vài phần trăm.**

Bài **“Đối chiếu tiêu hao pin khi đồng bộ và tải ảnh”**, thuộc chương **Đo hiệu năng** của mô-đun **ANDROID_APPLICATION_DEVELOPMENT**, hướng dẫn thiết kế phép đo có đối chứng, chọn chỉ số, đo trên thiết bị và phân tích kết quả trước khi đổi thuật toán đồng bộ hay tải ảnh. Phạm vi mô-đun liên quan trực tiếp: Compose/ViewModel, Room offline-first, WorkManager, kiểm thử thiết bị, đo hiệu năng và phát hành Google Play.

### 1.1. Kết quả học tập

Sau bài, bạn có thể:

1. Phân biệt **power** (mW), **energy** (mWh/J), dung lượng **mAh**, phần trăm pin, CPU time, network bytes và wakeups.
2. Giải thích vì sao hai tác vụ có cùng lượng byte tải nhưng khác số lần đánh thức radio có thể tiêu hao khác nhau.
3. Tạo **ma trận 2×2**: không sync/không tải ảnh; chỉ sync; chỉ ảnh; sync + ảnh.
4. Lấy một baseline theo cùng thời gian, thiết bị, mạng, sáng màn, trạng thái cache và lượng công việc.
5. Sử dụng `adb shell dumpsys batterystats` để lấy số liệu *ước tính* và kiểm tra wake locks/network, không gọi đó là đồng hồ đo năng lượng chính xác.
6. Dùng **Android Studio Power Profiler / Perfetto** với thiết bị hỗ trợ để xem tương quan power rails với từng giai đoạn.
7. Ghi **số mutation đã ACK**, bytes, requests, image cache hits, latency, retries và trạng thái outbox song song với tiêu thụ năng lượng.
8. Trình bày **delta, tỷ lệ thay đổi, trung vị qua nhiều lượt, tương tác giữa hai tính năng**, giới hạn đo lường và độ bất định.
9. Đánh giá tác động WorkManager constraints, batching, backoff, offline recovery và các mức ưu tiên đồng bộ.
10. So sánh cold/warm cache ảnh, kích thước ảnh tải/giải mã, thumbnail hiển thị thực, memory/disk cache và lazy list.
11. Thiết kế test tránh sai lệch do thiết bị nóng, thay đổi mạng, thông báo nền, cắm sạc hay thứ tự chạy A/B.
12. Ra quyết định tối ưu dựa trên **pin và trải nghiệm người dùng**, không hy sinh tính đúng của dữ liệu để lấy biểu đồ thấp hơn.
13. Viết báo cáo đủ tái lập và lập release gate khi có regression pin hoặc dữ liệu.
14. Giải bài thực hành số liệu giả lập có đáp án và so sánh kết quả hai phương án tối ưu.

### 1.2. Các giả định xuyên suốt

Để phân biệt ví dụ với số đo thật, ta dùng dữ liệu **giả lập** của app Sổ tay học tập:

~~~text
Thiết bị thử nghiệm giả định:
  Android phone vật lý, pin khỏe, hỗ trợ tool phù hợp.
  App release-like, cùng version hệ điều hành và cấu hình.
  Kết nối Wi-Fi ổn định trong mỗi lượt thử chính.
  Màn sáng 40% cố định, cùng refresh rate và theme.
  Khoảng đo mỗi lượt: 10 phút.

Workload:
  100 mutation ghi chú đã tạo trước trong Room outbox.
  30 thumbnail ảnh bài học cố định (URL/test assets hợp lệ).
  Người học xem một danh sách và cuộn theo script.
  Backend thử nghiệm có ACK/idempotency contract xác định.

Không sử dụng:
  token tài khoản thật, thông tin ghi chú cá nhân,
  ảnh người dùng thật, hoặc máy của người không đồng ý.
~~~

**Các ca độc lập** trong bài tập cuối phải được xét riêng theo dữ kiện của chính ca đó. Không cộng số liệu từ một lần chạy Wi-Fi với lần chạy mobile 5G như thể mọi điều kiện tương đương.

## 2. Cần đo đại lượng gì để nói về pin?

### 2.1. Power, energy và capacity không phải một thứ

| Đại lượng | Đơn vị | Nghĩa | Ví dụ |
| --- | --- | --- | --- |
| **Công suất tức thời/trung bình** | **mW = mJ/s** | Tốc độ dùng năng lượng ở một thời điểm/giai đoạn | Rail CPU ≈ 600 mW trong một khoảng |
| **Năng lượng tiêu thụ** | **mWh**, **J** | Tổng lượng năng lượng trong khoảng quan sát | 100 mW kéo dài 30 phút ≈ 50 mWh |
| **Điện lượng** | **mAh** | Dung lượng điện tích, không trực tiếp là năng lượng nếu thiếu điện áp | 20 mAh tại ~3,8V ≈ 76 mWh |
| **Mức pin** | **%** | Ước tính state of charge của toàn pin | 70% → 69%; thường quá thô cho task ngắn |
| **CPU time** | ms CPU time | Tài nguyên CPU đã dùng, không phải năng lượng trực tiếp | Decode nhiều ảnh tăng CPU time |
| **Network bytes** | bytes | Tổng lưu lượng app/UID/request đã gửi/nhận | Tải 30 ảnh ≈ 12 MiB |
| **Wakeup/active radio time** | counts, ms | Chi phí đánh thức radio hoặc giữ thiết bị active | 30 requests rải rác có thể tốn hơn batch |
| **Latency** | ms/s | Thời gian đáp ứng người dùng nhận thấy | Thumbnail p95 1,4 giây |
| **Completed work** | mutations ACK / images rendered | Số đơn vị công việc hữu ích | 100/100 note đã đồng bộ |

Cần **tối thiểu hai trục**: *năng lượng hoặc chỉ dấu pin* và *lượng công việc hữu ích*. Một Worker không chạy vì thiếu mạng có thể dùng ít pin, nhưng **0/100 ghi chú được đồng bộ**, nên không thể gọi là tối ưu thành công.

### 2.2. Đổi công suất thành năng lượng đúng đơn vị

Với công suất trung bình \(\bar P\) (mW) trong \(t\) giây:

\[
E_{\mathrm{mWh}}=\frac{\bar P_{\mathrm{mW}}\times t_{\mathrm{s}}}{3600}
\]

Ví dụ giả lập: 420 mW trong 12 phút (720 giây):

\[
E=\frac{420\times720}{3600}=84\ \mathrm{mWh}
\]

Đổi giữa joule và mWh:

\[
1\ \mathrm{Wh}=3600\ \mathrm{J},\qquad
1\ \mathrm{mWh}=3.6\ \mathrm{J}
\]

84 mWh = **302,4 J**. Muốn xấp xỉ mAh tại điện áp giả định \(V=3{,}8\) V:

\[
Q_{\mathrm{mAh}}\approx\frac{E_{\mathrm{mWh}}}{V_{\mathrm{V}}}
=\frac{84}{3.8}\approx22.1\ \mathrm{mAh}
\]

**Không lấy 22,1 mAh làm kết quả đo** nếu điện áp thay đổi theo tải/SOC/nhiệt độ; đây chỉ là chuyển đổi *minh họa* tại điện áp giả định.

### 2.3. Vì sao mức pin % khó dùng cho thử nghiệm ngắn?

- Chỉ báo phần trăm thường **làm tròn**, không thay đổi liên tục theo năng lượng.
- Battery gauge có thuật toán smoothing/recalibration và trễ.
- Màn hình, radio, hệ thống và mọi app khác cùng tiêu thụ năng lượng.
- Pin cũ/mới có capacity và internal resistance khác.
- Khi cắm USB, nguồn điện có thể đến từ USB và làm thay đổi điều kiện sạc/xả.
- Chênh 1% sau một lượt ngắn **không tự chứng minh** tính năng A tốn hơn B.

Có thể dùng % pin cho **quan sát dài hạn** nếu kiểm soát đủ tốt; với so sánh tác vụ ngắn, Power Profiler/ODPM hoặc thiết bị đo điện ngoài thường phù hợp hơn, kèm metrics nghiệp vụ.

### 2.4. “Thời gian CPU” và “số byte” là các chỉ báo phụ, không phải hóa đơn pin

Một phiên tải ảnh có CPU time 500 ms có thể decode bitmap trong RAM nhưng không dùng mạng; phiên khác có CPU time 200 ms nhưng kích hoạt mobile radio kéo dài. **CPU time thấp không luôn bằng năng lượng thấp**, và bytes thấp không bảo đảm radio tail/wakeup thấp. Mỗi phép đo nên ghi rõ **đơn vị, scope (UID/device/task), nguồn và giới hạn**.

### 2.5. Phân biệt energy per task và energy per fixed window

Hai chỉ số trả lời khác nhau:

- **Energy per completed sync mutation** = \(E_\text{incremental}/N_\text{ACK}\) nếu phép đo năng lượng incremental đủ tin cậy và \(N_\text{ACK}>0\).
- **Energy per fixed 10-minute session** = mức tiêu thụ trong thời gian cố định, bao gồm idle/foreground interactions theo kịch bản.

Nếu A hoàn thành 100 mutation trong 20 giây còn B hoàn thành 100 trong 90 giây, hãy đo cả **work completion latency** và **hậu kỳ idle**. So “mWh của A trong 20s” với “mWh của B trong 90s” mà không điều chỉnh baseline/time sẽ lẫn *khác thời lượng* với *khác thiết kế*.

## 3. Vì sao đồng bộ và tải ảnh cùng ảnh hưởng năng lượng?

### 3.1. Đường tiêu thụ khi đồng bộ

~~~mermaid
flowchart LR
    A["Room: 100 pending mutations"] --> B["WorkManager schedule/wake"]
    B --> C["CPU: serialize, encrypt, callbacks"]
    C --> D["Wi-Fi/mobile radio: connect, TLS, requests"]
    D --> E["Server: response/ACK"]
    E --> F["Room: transaction/Flow updates"]
    F --> G["Compose: cập nhật trạng thái"]
~~~

Những nguồn chi phí thường gặp:

1. Đánh thức process/CPU để thực hiện job.
2. Đọc SQLite, JSON serialization và ghi log/tracing.
3. DNS, TCP/TLS setup, HTTP requests/responses, retransmissions.
4. Giữ Wi-Fi hoặc mobile radio ở trạng thái hoạt động, kể cả *tail time* tùy công nghệ mạng.
5. Retry khi timeout hoặc 5xx, nếu không có backoff.
6. Cập nhật Room khiến Flow emit và Compose recompose nếu có state quan sát.
7. Chạy quá nhiều Worker nhỏ thay vì drain những mutation cùng điều kiện.
8. Đưa công việc lên foreground/expedited không đúng nhu cầu, có thể ảnh hưởng quota và tài nguyên.

**Không tự suy** “100 notes = 100 lần radio bật”: HTTP connection reuse, batching, concurrency và network stack ảnh hưởng số lần thực tế. Cần đo requests, connections và radio activity trên thiết bị.

### 3.2. Đường tiêu thụ khi tải ảnh

~~~mermaid
flowchart LR
    U["Compose LazyColumn viewport"] --> I["Image request"]
    I --> Q{"Memory/disk cache hit?"}
    Q -->|"Có"| D["Read/decode/transform/render"]
    Q -->|"Không"| N["HTTP fetch -> storage -> decode"]
    N --> D
    D --> M["CPU/GPU/Memory/GC"]
    M --> V["Hiển thị thumbnail"]
~~~

Ảnh có thể tốn:

- **Network:** byte ảnh và số request, kích hoạt Wi-Fi/mobile radio.
- **CPU:** decode JPG/WebP/AVIF, resize, rotate, transform.
- **RAM/GC:** bitmap full-resolution được giải mã dù chỉ hiển thị thumbnail nhỏ.
- **GPU:** upload texture/draw, animation crossfade và recompositions.
- **Disk:** read/write image cache; cache có giới hạn dung lượng và TTL/version.
- **UI time:** scroll jank nếu tải/biến đổi ảnh gây quá tải.

Một ảnh JPEG chỉ 300 KB trên mạng có thể giải mã thành RGBA bitmap 2000×1500×4 = **12.000.000 bytes ≈ 11,44 MiB** trong bộ nhớ, chưa kể bản sao/metadata/overhead. Đây là **ước tính thô 4 byte/pixel**, không phản ánh mọi pixel formats, decoder và GPU allocations.

### 3.3. Khi đồng bộ và ảnh chạy cùng lúc

Hai tính năng có thể **cạnh tranh CPU, network, disk, memory** và kéo dài thời gian radio/CPU active. Đồng thời, nếu requests trùng thời điểm, chúng cũng có thể **chia sẻ một lần network activation**; tương tác không luôn làm năng lượng tăng theo kiểu cộng. Muốn biết tổng, phải đo **combined case**, không lấy số của hai trường hợp riêng tự cộng rồi gọi là thực đo.

### 3.4. “Ít request hơn” chưa chắc tốt hơn mọi mặt

Thay 100 requests bằng một batch có thể giảm chi phí kết nối/headers, nhưng:

- Batch quá lớn làm timeout, retry toàn batch hoặc memory peak tăng.
- Một mutation lỗi không nên làm mất kết quả của 99 mutation đã ACK.
- Người dùng cần biết dữ liệu local đã lưu và đang chờ sync; không thể trì hoãn vô hạn chỉ để giảm pin.
- Gộp ảnh nguyên gốc lớn vào một download cũng có thể tốn hơn 30 thumbnails đã resize server-side.

**Tối ưu phải đạt cùng công việc và mức trải nghiệm**, không chỉ thay đổi hình thức network traffic.

## 4. Thiết kế thí nghiệm 2×2: tách sync, ảnh và phần tương tác

### 4.1. Bốn ô được định nghĩa rõ

Ký hiệu:

- \(S=0/1\): đồng bộ ghi chú **không chạy / chạy** trong lượt.
- \(I=0/1\): tải ảnh **không chạy / chạy** trong lượt.
- \(E_{SI}\): năng lượng trong **cùng cửa sổ 10 phút**, cùng cấu hình.

| Thử nghiệm | Sync | Tải ảnh | Workload được phép | Mục đích |
| --- | --- | --- | --- | --- |
| **E00 — baseline** | 0 | 0 | App mở màn giả không gọi sync/image network | Năng lượng nền của kịch bản |
| **E10 — sync only** | 1 | 0 | 100 mutations, 0 thumbnail tải | Ước lượng phần sync |
| **E01 — image only** | 0 | 1 | 0 mutation gửi, 30 thumbnails | Ước lượng phần ảnh |
| **E11 — combined** | 1 | 1 | 100 mutations + 30 thumbnails | Thấy tương tác/tổng thực |

**Điểm quan trọng về vô hiệu hóa tính năng:** Test harness phải có **feature gates chỉ trong test/build thử** để ngăn Worker tải ảnh, nhưng không xóa outbox của người dùng và không thay đổi nghiệp vụ production. E00/E01 có thể còn 100 mutation *đang chờ trong Room* nhưng không thực hiện sync ở cửa sổ đo. Sau mỗi lượt, reset dữ liệu test về fixture chuẩn và ghi lại trạng thái outbox.

### 4.2. Tính tác động gia tăng và tương tác

Với bốn số giả định sau (mWh cho mỗi lượt 10 phút):

| Ô | Năng lượng đo giả lập |
| --- | ---: |
| E00 | 18 mWh |
| E10 | 32 mWh |
| E01 | 48 mWh |
| E11 | 69 mWh |

Tác động của sync **khi không tải ảnh**:

\[
\Delta S\mid I{=}0 = E_{10}-E_{00}=32-18=14\ \mathrm{mWh}
\]

Tác động của ảnh **khi không sync**:

\[
\Delta I\mid S{=}0 = E_{01}-E_{00}=48-18=30\ \mathrm{mWh}
\]

Tác động tương tác 2×2:

\[
\Delta_{\mathrm{interaction}}
= E_{11}-E_{10}-E_{01}+E_{00}
=69-32-48+18
=7\ \mathrm{mWh}
\]

Kiểm tra tổng:

\[
E_{11}=18+14+30+7=69\ \mathrm{mWh}
\]

**Diễn giải đúng:** trong fixture này, combined case tiêu thụ **nhiều hơn 7 mWh** so với tổng các phần gia tăng riêng trên nền. Đây là **tương tác quan sát trong phép đo giả định**, chưa chứng minh nguyên nhân chính xác là CPU contention, radio tail hay GC; cần trace và nhiều repetitions.

### 4.3. Interaction có thể âm

Nếu E11 đo được **60 mWh** trong khi E00=18, E10=32 và E01=48 không đổi:

\[
60-32-48+18=-2\ \mathrm{mWh}
\]

Một tương tác âm có thể do kết hợp network wakeups thuận lợi, hoặc chỉ là **nhiễu đo**. Không vội khẳng định “hai feature cộng lại tiết kiệm pin” nếu không kiểm soát nhiệt độ, thứ tự và bản chất công việc. **Số liệu giả lập từng bảng chỉ áp dụng cho chính bảng đó.**

### 4.4. Đừng nhầm 4 ô factorial với so bản cũ và bản mới

Có hai câu hỏi khác nhau:

1. **Attribution:** Trong cùng một bản build, sync và ảnh đóng góp bao nhiêu? → thử nghiệm **2×2**.
2. **Optimization:** Bản A cũ và B mới làm **cùng workload** thì giảm năng lượng bao nhiêu? → **paired A/B** có nhiều lần lặp.

Một build mới có thể giảm E11 nhưng tăng E10: khi người dùng đồng bộ mà không xem ảnh, họ lại bị ảnh hưởng xấu. Với một thay đổi lớn, đo cả 2×2 trước và sau hoặc ít nhất một bộ use cases đại diện.

### 4.5. Chỉ số công việc là điều kiện kiểm tra kết quả

Ở mỗi ô, ghi:

~~~text
E10/E11:
  queuedMutations=100
  ackedMutations=100/100 expected
  duplicateEffects=0
  pendingAfter=0
  retryAttempts=... (nên được ghi)

E01/E11:
  requestedImages=30
  shownImages=30/30 expected
  imageQuality=thumbnail-target (không giảm chất lượng mù)
  memoryCacheHits=...; diskCacheHits=...
  imageP95Latency=...

Mọi ô:
  duration=10min
  device/network/screen settings cố định
  energyEstimate and source
  temperature start/end
  app crashes/ANRs=0
~~~

Nếu E11 chỉ sync **20/100** mutation hoặc hiện **5/30** ảnh, năng lượng thấp hơn **không phải so sánh hợp lệ** cho công việc như nhau. Đánh dấu invalid run hoặc đưa vào phân tích khác (energy vs completion) với giải thích.


## 5. Khóa điều kiện đo trước khi thu thập số liệu

### 5.1. Phân loại yếu tố gây nhiễu

| Nhóm | Cần ghi/cố định | Vì sao có thể làm sai kết luận |
| --- | --- | --- |
| **Thiết bị** | Model, SoC, RAM, pin, tuổi pin | Kết quả một Pixel không đại diện mọi Android |
| **OS** | API level, build/patch, battery saver | Scheduler, mạng và power governor khác |
| **App** | Variant, commit, minify, logging | Debugger/logging có thể tăng CPU/network |
| **Mạng** | Wi-Fi/4G/5G, RSSI, latency, jitter | Modem và retry behavior khác |
| **Sạc** | Có sạc/không, USB debugging | Nguồn USB thay cân bằng điện năng |
| **Màn hình** | Sáng màn, refresh rate, orientation | Display thường dùng nhiều công suất |
| **Nhiệt độ** | Battery/SoC start/end | Throttling đổi duration và power |
| **Cache** | Memory/disk HTTP/image cache; cold/warm | Hit cache giảm traffic |
| **Dữ liệu** | Số mutation, ảnh, payload sizes | Khối lượng khác làm mất khả năng so |
| **Ứng dụng nền** | Auto update, push, downloads, OS jobs | Power rail là cấp thiết bị |
| **Thứ tự** | A/B trước hay sau, cooldown | Nhiệt, SOC và cache có carryover |
| **Tương tác** | Scroll path, tốc độ, foreground time | User gestures khác tiêu hao |
| **Remote** | Server ACK, compression, CDN | Số requests và bytes khác |

**Không cần biến thiết bị thành phòng thí nghiệm hoàn hảo**, nhưng phải ghi yếu tố có thể ảnh hưởng phép đo và không khẳng định quá mức so với dữ liệu.

### 5.2. Cold cache và warm cache là hai bài toán riêng

- **Memory cache:** bitmap đã có trong RAM của image loader.
- **Disk image cache:** bytes hoặc transformed image đã lưu trên disk; vẫn có thể cần decode.
- **HTTP/CDN cache:** response có thể đến từ cache mạng/HTTP.
- **OS page cache:** disk read lần sau nhanh hơn dù app cache được reset.
- **Server variation:** cùng URL có thể phục vụ version ảnh mới hoặc HTTP 304.

Không chỉ gọi `Activity.recreate()` rồi tuyên bố “cold”: một `ImageLoader` singleton có thể vẫn giữ memory cache. Không xóa dữ liệu thật của user để thử; nên dùng **test-only image loader/cache directory** với asset fixtures và hook reset an toàn.

**Cold trial** cần ghi rõ memory cache, disk cache và server/CDN cache đã được xử lý như thế nào. **Warm trial** cần priming có chủ đích, sau đó mới đo.

### 5.3. Lặp và đổi thứ tự thử nghiệm

Nếu chỉ chạy A cũ rồi B mới một lần, B có thể bị nóng hơn hoặc được cache tốt hơn. Một kế hoạch:

~~~text
Warm-up một lượt, không đưa vào thống kê.
Đợi thiết bị về khoảng nhiệt độ định trước.
Block 1: A -> B -> B -> A (ABBA).
Block 2: B -> A -> A -> B (BAAB).
Mỗi trial có cùng workload và 10 phút quan sát.
Thực hiện cooldown và reset cache theo protocol.
Ghi SOC, nhiệt độ, network, bytes, completion.
~~~

Có thể random order theo block hoặc dùng **paired runs**, không bắt buộc một thứ tự duy nhất. Khi đủ ngân sách, lặp nhiều lượt và báo **trung vị, độ phân tán, ngoại lệ**, thay vì “giảm 30%” từ một lần chạy.

**Quan trọng:** nếu A/B dùng chung 30 ảnh, cache của lượt A có thể ảnh hưởng B. Phải reset đúng cache hoặc tách cold/warm cohorts. Điều kiện loại trial phải được định nghĩa **trước**, không loại bỏ chỉ vì kết quả bất lợi.

### 5.4. Không trộn Wi-Fi và mobile network thành một số tổng

Wi-Fi và 4G/5G có radio behavior, coverage và tail khác. Cùng một thuật toán batching có thể hiệu quả ở một mạng nhưng không ở mạng khác. Tách nhóm:

~~~text
Cohort Wi-Fi ổn định:  factorial E00-E11 và paired A/B.
Cohort mobile network: signal và carrier ghi rõ.
Cohort offline -> online: recovery/retry behavior.
Cohort high latency:    timeout/ACK ambiguity.
~~~

Không trộn mWh đo trên Wi-Fi và 5G trong một trung vị rồi gọi đó là “năng lượng đồng bộ” nếu không phân tầng và giải thích.

### 5.5. Work không hoàn thành thì không được gọi là tiết kiệm thành công

Ví dụ run bị constraints chặn:

~~~text
runStatus=INCOMPLETE
ackedMutations=0/100
pendingAfter=100
schedulerReason=NETWORK_OR_BATTERY_CONSTRAINT
energyObservation=... (có phương pháp/độ bất định)
~~~

**Năng lượng thấp là có thật trong khoảng đo**, nhưng sync **không hoàn thành**. Không xếp bản B “tối ưu nhất” mà bỏ qua việc 100 mutation còn chờ. Có thể nghiên cứu riêng *idle-wait power*, nhưng không thay cho *energy per completed sync*.

## 6. Công cụ đo năng lượng: mục tiêu, scope và giới hạn

### 6.1. Bảng lựa chọn nhanh

| Công cụ | Quan sát | Điểm mạnh | Giới hạn |
| --- | --- | --- | --- |
| **Android Studio Power Profiler / ODPM** | Power rails CPU/GPU/WLAN khi thiết bị hỗ trợ | Correlation A/B trên timeline | **Cấp thiết bị**, không phải năng lượng riêng của app |
| **Perfetto System Trace** | Scheduling, CPU, trace markers, power tracks nếu có | Tìm giai đoạn gây tăng tài nguyên | Trace ≠ máy đo điện |
| **`dumpsys batterystats`** | UID estimates, radio, wakelocks, jobs, network | Có trên nhiều Android, xem thời gian dài | Mô hình **ước lượng**, tùy firmware |
| **Battery Historian** | Timeline từ bugreport/batterystats khi tool phù hợp | Xem wakeups/jobs/network | Phụ thuộc version/tool; không phải chuẩn đo điện duy nhất |
| **External power analyzer** | Dòng/áp/năng lượng tại điểm đo đã hiệu chuẩn | Có thể đo vật lý chính xác hơn | Cần lab setup, không mọi đường đều đo được |
| **BatteryManager/dumpsys battery** | SOC, điện áp, trạng thái sạc; có thể current | Ghi điều kiện vận hành | Không đủ chắc để quy mWh cho mỗi request |
| **OkHttp/Room/Coil/Work metrics** | Bytes, attempts, cache hits, latency, ACKs | Giải thích **công việc hữu ích** | **Không đo pin trực tiếp** |
| **Android vitals/Play Console** | Field wake lock metrics và chất lượng | Theo dõi sau release | Không thay phép A/B có đối chứng |

**Kết luận:** nên đối chiếu **năng lượng/rail estimate + trace + công việc đã hoàn thành**. Một hình Battery Settings hoặc vài dòng Logcat không đủ.

### 6.2. Power Profiler và On Device Power Rails Monitor

Android Developers mô tả Power Profiler sử dụng **On Device Power Rails Monitor (ODPM)** trên thiết bị hỗ trợ; tài liệu nêu **Pixel 6 trở lên với Android 10/API 29+**, và danh sách rail **phụ thuộc thiết bị**.

- Rail có thể gồm CPU big/little, GPU, WLAN hoặc các hệ thống khác **khi được expose**.
- Trace marker “SyncStart” hay “ImagesVisible” giúp căn cùng timeline.
- Rail WLAN tăng khi tải 30 ảnh là gợi ý network contribution, **không chứng minh** toàn bộ mWh rail đó do app gây ra.
- Tổng của một vài rail hiển thị **không tự bằng toàn bộ điện năng điện thoại**; có rail thiếu, cơ chế sensor khác hoặc ranh giới chồng lấn.
- App/system services khác tạo noise; ghi và giới hạn hoạt động nền khi thử.

Quy trình ngắn:

1. Chuẩn bị build **profileable/release-like** được phép profiling.
2. Chọn thiết bị có power-rail support.
3. Mở Android Studio **System Trace / Power Profiler** theo version UI.
4. Warm-up, gắn marker start/end.
5. Thu trace E00/E10/E01/E11 trên cùng runner.
6. So rail timeline, CPU scheduling, network và completion.
7. Kết luận **tương quan/tương đối** trong điều kiện đã kiểm soát, không gắn mWh rail vào một app một cách tùy tiện.

Nếu rail không xuất hiện, không kết luận app tiêu thụ 0 mW: dùng batterystats/Perfetto hoặc thiết bị hỗ trợ khác.


### 6.3. Batterystats qua adb — quy trình thực hành

Những lệnh sau chỉ là **hướng dẫn** cho máy có Android SDK và thiết bị debug được; **không chạy** trong STEP 4:

~~~powershell
# Xác định đúng thiết bị thử.
adb devices

# Reset thống kê battery của hệ điều hành trước một run.
# LƯU Ý: reset SỐ LIỆU, không reset dung lượng pin thật.
adb shell dumpsys batterystats --reset

# Chạy workload trong cửa sổ 10 phút theo script đã định.
# Ngắt nguồn sạc khi mục tiêu là battery discharge,
# tùy theo thiết kế thử nghiệm và yêu cầu an toàn.

# Ghi báo cáo thống kê sau run.
adb shell dumpsys batterystats > batterystats_E11.txt

# Xem thống kê theo package (thường là "since charged").
adb shell dumpsys batterystats --charged com.example.study

# Dạng checkin dành cho máy phân tích tự động.
adb shell dumpsys batterystats --checkin > checkin_E11.csv
~~~

**Không tự suy** `--charged` ở mọi ROM nghĩa là “chính xác từ lúc reset ở dòng 2”. Hãy xem header/time range và UID attribution thực trong output. Nếu app có nhiều processes/shared UID, việc quy năng lượng càng phức tạp. Batterystats cung cấp **ước lượng theo mô hình** chứ không phải direct reading của điện năng Worker.

Nếu muốn đọc timeline bằng Battery Historian trên môi trường được hỗ trợ:

~~~powershell
# LƯU Ý: bugreport có thể chứa thông tin nhạy cảm.
adb bugreport battery_E11.zip
~~~

Lưu bugreport trong môi trường được kiểm soát; nó có thể chứa app package, mạng, timestamps, log và metadata riêng tư. **Không upload bugreport lên công cụ công cộng** khi chưa có chấp thuận và chính sách phù hợp. Battery Historian là công cụ *hỗ trợ diễn giải*, không bắt buộc nếu Perfetto/batterystats đã đủ.

### 6.4. Ngắt USB và đo power rail là hai điều kiện khác nhau

Trong phép thử trực tiếp xả pin:

- Thường cần **rút khỏi nguồn sạc** để battery discharge có nghĩa.
- Android Studio profiling và `adb` nhiều lúc cần kết nối điều khiển.
- Có thể chuẩn bị thao tác ADB trước/sau khi rút, dùng kết nối wireless khi phù hợp, hoặc đo bằng thiết bị external power analyzer.
- External setup đôi khi phải đổi nguồn cấp/battery fixture, nên phải ghi rõ điểm đo, độ hiệu chuẩn và cấu hình.

**Không trộn** một giá trị % pin khi rút USB với power rail trace khi máy cắm USB rồi nói đây là hai phép đo vật lý tương đương. Power Profiler có thể dùng cho **chẩn đoán tương quan**, còn discharge/external measurement cho **xác nhận năng lượng**.

### 6.5. BatteryManager có quy được mWh cho một request không?

Không chính xác. `BatteryManager` có các thuộc tính điện áp/dòng/dung lượng trên một số thiết bị, nhưng:

- Chất lượng, tần số cập nhật và chiều dấu dòng có thể khác nhau.
- Một số giá trị trả về báo không hỗ trợ.
- Dòng tại một thời điểm có thể thay đổi nhanh hoặc được làm mượt.
- Đọc hai mẫu rồi tính dòng × thời gian không cho một phép attribution tin cậy ở cấp request.

Nên dùng nó để **ghi điều kiện chạy**; đừng gọi kết quả đó là “số mWh của `NotesSyncWorker`”.

## 7. Protocol thu thập có thể tái lập trên một thiết bị

### 7.1. Checklist trước trial

~~~text
Run ID:             E11-iteration-03
Build:              release-like commit 8a1b2c (giả lập)
Device:             physical Android phone, API/build recorded
Battery:            khoảng 70%, not charging nếu discharge
Temperature:        trong khoảng start được khai báo trước
Screen:             brightness 40%, same refresh rate/rotation
Network:            Wi-Fi test, signal/latency recorded
Room:               100 pending mutation, same payload sizes
Images:             30 fixed thumbnails, cache=cold
Backend:            stable ACK, no unplanned random errors
Background activity:no app update/downloads trong run
Duration:           exactly 10 min, same scripted scroll
Metrics:            energy estimate/source, bytes, requests,
                    retries, ACK 100/100, images 30/30
~~~

Không tự tắt network bằng flight mode trong ca cần mạng. Nếu nghiên cứu “Battery Saver ON”, nó là cohort riêng, không tắt mặc định chỉ để lấy số đẹp.

### 7.2. Warm-up và cooldown

- Có một lượt warm-up không đưa vào báo cáo, trừ khi **cold start** là mục tiêu.
- Đợi nhiệt độ về **khoảng khởi đầu định trước**, không bỏ run chỉ vì kết quả xấu.
- Cold image run reset cache **chính thử nghiệm**; warm run priming cùng 30 assets trước capture.
- WorkManager phải được dọn **công việc thử cũ một cách an toàn** và Room reseed fixture, tránh Worker từ trial trước chạy chen vào.
- Nếu thiết bị quá nóng/có cảnh báo, ưu tiên an toàn và ghi run invalid; không cố đo bằng cách ép quá tải máy.

### 7.3. Các điểm đánh dấu nghiệp vụ

~~~mermaid
sequenceDiagram
    participant Test as Test Harness
    participant DB as Room Outbox
    participant WM as WorkManager
    participant API as Test Server
    participant UI as Compose Images
    participant M as Trace/Metrics

    Test->>M: runStart (monotonic)
    Test->>DB: Seed 100 mutations
    Test->>WM: Trigger allowed sync
    WM->>M: syncAttemptBegin
    WM->>API: Send stable mutation IDs
    API-->>WM: ACK/retry
    WM->>DB: Commit ACKs
    WM->>M: syncWorkEnd + ack count
    Test->>UI: Scroll through 30 thumbnails
    UI->>M: image result/cache source
    Test->>M: runEnd + work completeness
~~~

Trong **E11**, sync và ảnh chạy chồng lên nhau theo script được định nghĩa; cần lưu timestamps để biết mức overlap. Ở E10 và E01, một nhánh bị disable bởi **test-only feature gate**, không xóa dữ liệu người dùng.

### 7.4. Dùng monotonic time cho duration

- `SystemClock.elapsedRealtimeNanos()` phù hợp đo elapsed time trên thiết bị, kể cả qua một số giai đoạn sleep.
- `System.currentTimeMillis()` có thể nhảy khi NTP/timezone/clock đổi; dùng cho human-readable timestamps, không dùng tính duration chuẩn.
- Server timestamp không tự đồng bộ với client, nên không lấy `serverEnd-clientStart` làm latency.
- `android.os.Trace.beginSection/endSection` là **thread-local synchronous** sections: **không giữ section mở qua suspend** và rồi end ở thread khác. Dùng trace markers tại synchronous phases hoặc async trace đúng API khi muốn theo một suspend operation.

### 7.5. Ghi cả run thất bại và nguyên nhân invalid

~~~text
network=Wi-Fi
httpAttempts=140   (đã retry)
serverAckedMutations=85/100
imagesRendered=30/30
pendingOutbox=15
workerEnd=RetryLater
energyObservation=... (method & uncertainty included)
trialValidity=INCOMPLETE_NOT_COMPARABLE_FOR_100_ACK
~~~

Đây là ca hữu ích để tìm **chi phí retry và lỗi phục hồi**, nhưng không được đưa vào median của *energy per completed 100 sync mutations*. Không tùy tiện loại các run có kết quả bất lợi nếu chúng **đáp ứng protocol**; tiêu chí loại phải dựa trên điều kiện ngoại lai hoặc thiếu completion/quality có khai báo rõ.


## 8. Gắn mốc Kotlin để nối trace với công việc hữu ích

### 8.1. Một recorder tối thiểu cho test build

App đo cần biết *sự kiện nào* xảy ra để lý giải trace. Mã dưới là **instrumentation minh họa**, không phải energy meter:

~~~kotlin
import android.os.SystemClock
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.atomic.AtomicInteger

data class RunCounters(
    val syncAttempts: Int,
    val uniqueMutationAcks: Int,
    val imageSuccessCallbacks: Int,
    val uniqueRenderedImages: Int,
    val startElapsedNanos: Long,
    val finishElapsedNanos: Long
) {
    val durationMs: Double
        get() =
            (finishElapsedNanos - startElapsedNanos) / 1_000_000.0
}

class ExperimentRecorder {
    private val start = SystemClock.elapsedRealtimeNanos()
    private val attempts = AtomicInteger(0)
    private val callbacks = AtomicInteger(0)

    // Chỉ IDs giả của test, không log ra analytics.
    private val ackedIds =
        ConcurrentHashMap.newKeySet<String>()
    private val renderedIds =
        ConcurrentHashMap.newKeySet<String>()

    fun onHttpAttempt() {
        attempts.incrementAndGet()
    }

    fun onAckCommitted(mutationId: String) {
        // Gọi SAU ACK match và Room commit thành công.
        ackedIds.add(mutationId)
    }

    fun onImageRendered(imageId: String) {
        // onSuccess có thể gọi nhiều lần trong một session.
        callbacks.incrementAndGet()
        renderedIds.add(imageId)
    }

    fun snapshot(): RunCounters = RunCounters(
        syncAttempts = attempts.get(),
        uniqueMutationAcks = ackedIds.size,
        imageSuccessCallbacks = callbacks.get(),
        uniqueRenderedImages = renderedIds.size,
        startElapsedNanos = start,
        finishElapsedNanos =
            SystemClock.elapsedRealtimeNanos()
    )
}
~~~

**Phân biệt số liệu:**

- `syncAttempts` đếm điểm instrumented; một gọi repository có thể tạo nhiều wire requests do HTTP retries/redirects.
- `uniqueMutationAcks` đếm mutation **đã được ACK đúng và Room commit**, không phải mọi HTTP 200.
- `imageSuccessCallbacks` có thể nhiều hơn unique images khi LazyList/Compose tái tạo/callback phát lại.
- `uniqueRenderedImages` đếm ID asset thử đã báo success; không chứng minh ảnh thực sự nằm trong viewport khi callback xảy ra.
- `durationMs` tính từ lúc tạo recorder đến snapshot, **không** tự là thời lượng Worker chạy hay sync latency.

### 8.2. Đo elapsed time một sync attempt

~~~kotlin
import android.os.SystemClock
import kotlinx.coroutines.CancellationException

suspend fun <T> measureAttempt(
    recorder: ExperimentRecorder,
    request: suspend () -> T,
    recordDurationMs: (Double) -> Unit
): T {
    val started = SystemClock.elapsedRealtimeNanos()
    recorder.onHttpAttempt()

    return try {
        request()
    } catch (cancelled: CancellationException) {
        throw cancelled
    } finally {
        val elapsedMs =
            (SystemClock.elapsedRealtimeNanos() - started) /
                1_000_000.0
        recordDurationMs(elapsedMs)
    }
}
~~~

**Giới hạn:** `onHttpAttempt()` ở wrapper là số **calls của wrapper**. Nếu cần đếm wire-level HTTP attempts và bytes, instrument ở HTTP client/server và ghi rõ có retry/redirect/network compression. Không log payload note, URL có token hoặc account identity.

### 8.3. Một log có ý nghĩa để nối trace

~~~text
runId=E11-03
phase=sync_and_images
attempts=106
ackedUnique=100
outboxRemaining=0
syncElapsedMs=41200
imageRequested=30
imageSuccessUnique=30
imageCacheMemory=12
imageCacheDisk=9
imageNetwork=9
imageP95Ms=970
energyObservation=69mWh
energySource=EXAMPLE_ODPM_ESTIMATE
deviceScope=DEVICE_NOT_PER_APP
~~~

Đây là **output giả lập**, không phải log thật. Trường `energySource` và `deviceScope` tránh việc người đọc hiểu sai một power rail của thiết bị thành số đo chính xác theo ứng dụng. Trên production, không đẩy mutation IDs hay thông tin nhận dạng vào analytics.

### 8.4. Gắn trace sections quanh mã synchronous

~~~kotlin
import android.os.Trace

fun serializeMutation(
    mutation: NoteMutationEntity
): ByteArray {
    Trace.beginSection("note_serialize")
    return try {
        // Serializer của app; không phải Android API.
        serializeToUtf8Json(mutation)
    } finally {
        Trace.endSection()
    }
}
~~~

`serializeToUtf8Json` là hàm ứng dụng chưa triển khai trong snippet. **Không** giữ `Trace.beginSection` mở qua một `suspend` rồi gọi `endSection` trên thread khác: synchronous trace sections mang tính **thread-local**. Muốn trace toàn operation HTTP/Worker qua suspension, dùng **async trace API** phù hợp hoặc sự kiện bắt đầu/kết thúc bằng monotonic timestamps.

Instrumentation quá dày cũng tiêu tốn tài nguyên. Dùng test/profileable build và đối chiếu với run ít instrumentation hơn khi cần kết luận năng lượng.


## 9. Bảo toàn tính đúng khi tối ưu WorkManager đồng bộ

### 9.1. Lưu cục bộ khác server ACK

~~~mermaid
sequenceDiagram
    actor User as Người học
    participant UI as Compose/ViewModel
    participant DB as Room
    participant W as WorkManager
    participant S as HTTPS Server

    User->>UI: Bấm Lưu
    UI->>DB: Transaction note + outbox
    DB-->>UI: Local commit thành công
    UI-->>User: Đã lưu trên thiết bị / Chờ đồng bộ
    W->>DB: Đọc mutation pending
    W->>S: Gửi mutationId ổn định
    S-->>W: ACK mutationId + revision
    W->>DB: CAS ACK, xóa đúng mutation
    DB-->>UI: Flow cập nhật state
    UI-->>User: Đã đồng bộ
~~~

Không tối ưu bằng cách **xóa outbox trước ACK** hoặc chỉ nhìn `WorkInfo.SUCCEEDED` để báo “Đã đồng bộ”. Khi mạng chậm hoặc server đã commit nhưng ACK mất, retry phải giữ **cùng mutationId/payload**; backend phải có idempotency contract để không áp dụng lặp.

### 9.2. Sync cần thiết và prefetch ảnh có thể dùng constraints khác

Ví dụ WorkManager **để so sánh policies**, chưa tự enqueue bất kỳ job nào:

~~~kotlin
import androidx.work.Constraints
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder

fun notesSyncRequest() =
    OneTimeWorkRequestBuilder<NotesSyncWorker>()
        .setConstraints(
            Constraints.Builder()
                // Ghi chú cần được gửi khi có mạng.
                .setRequiredNetworkType(NetworkType.CONNECTED)
                .build()
        )
        .build()

fun optionalThumbnailPrefetchRequest() =
    OneTimeWorkRequestBuilder<ThumbnailPrefetchWorker>()
        .setConstraints(
            Constraints.Builder()
                // Prefetch không khẩn có thể chờ unmetered.
                .setRequiredNetworkType(NetworkType.UNMETERED)
                .setRequiresBatteryNotLow(true)
                .build()
        )
        .build()
~~~

`NotesSyncWorker` và `ThumbnailPrefetchWorker` là lớp do ứng dụng tự implement; snippet chỉ tạo `WorkRequest`. User đang xem màn học có thể tải thumbnail **on demand** qua image loader, không cần enqueue một Worker cho mỗi ảnh.

**Trade-off:**

- `CONNECTED` giúp mutation được gửi khi mạng có sẵn, nhưng có thể dùng cellular/metered.
- `UNMETERED` phù hợp bulk prefetch **có thể hoãn**, không mặc nhiên dành cho save ghi chú.
- `requiresBatteryNotLow` giảm công việc không khẩn lúc pin thấp, nhưng **không chứng minh năng lượng tổng thấp hơn**; job có thể chỉ dời thời điểm.
- `requiresCharging` chỉ dành cho công việc bulk được phép chờ, **không nên áp dụng bừa cho dữ liệu cần sớm đồng bộ**.
- Constraints, Doze, App Standby có thể hoãn, dừng hoặc retry; `PeriodicWorkRequest` **không hứa chạy đúng giờ**.

### 9.3. Một worker drain outbox thay vì một worker cho mỗi note

Một chiến lược:

~~~text
Room commit mutation
  -> Schedule một lần kiểm tra outbox
  -> Worker load pending snapshot
  -> Gửi batch có mutation IDs ổn định
  -> ACK/commit từng mutation hợp lệ
  -> Dừng khi hết hoặc đạt batch limit
  -> Reconcile nếu còn work
~~~

**Cẩn thận unique work:**

- `KEEP` tránh enqueue trùng, nhưng nếu Worker đã **query queue rỗng** rồi user save mới khi Worker còn RUNNING, enqueue mới có thể bị bỏ (*lost wake-up*).
- `APPEND_OR_REPLACE` có thể xếp thêm một lần kiểm tra, tránh một dạng lost wake-up nhưng dễ tạo chain dài nếu gọi liên tục.
- `REPLACE` có thể cancel Worker cũ nhưng **không hoàn tác** HTTP request đã tới server.
- Hãy chọn policy theo protocol **reconciliation/drain/claim** đã test; unique work không bảo đảm exactly-once HTTP.

Về pin, đo **work starts, total runtime, retries, radio activity** và đặt cạnh **số ACK thực sự**, thay vì chỉ đếm WorkRequests enqueue.

### 9.4. Batching có thể tiết kiệm nhưng có ngưỡng

~~~text
Variant A:
  100 mutation -> 100 HTTP requests rải trong 10 phút.

Variant B:
  100 mutation -> 5 batches (20 mutation/request),
  giữ identity của từng mutation,
  ACK rõ theo từng mutation,
  retry partial failure an toàn.
~~~

Lợi ích có thể đến từ ít connections/headers/wakeups; chi phí có thể tăng ở buffer, JSON serialization và việc phải retry cả batch nếu thiết kế API chưa hỗ trợ partial acknowledgements. Không gọi Variant B tốt hơn trước khi có measurement và server contract.

**Kiểm thử bắt buộc:** server commit rồi ACK timeout, một item 409, retry chỉ những mutation chưa ACK, user logout giữa batch, và revision mới xuất hiện trong khi ACK cũ về. Tiết kiệm pin không cho phép **xóa mutation chưa được xác nhận**.

### 9.5. Retry backoff trên mạng yếu

- Với transient errors, dùng **backoff được giới hạn hợp lý** theo WorkManager; nếu có yêu cầu jitter, triển khai đúng policy thay vì retry bão.
- Với 401 login expired, xử lý auth/refresh hoặc chờ login; không retry nóng.
- Với 409/412 version conflict, cần resolve chứ không retry vô hạn cùng precondition cũ.
- Với timeout sau server commit, dùng cùng ID/payload để backend dedupe.
- Với cancellation, giữ mutation trong Room cho lần đồng bộ hợp lệ tiếp theo.
- Đo **requests per unique ACK**, không nhầm 100 lần gửi với 100 mutation đã thành công.

**Giảm request nhưng làm mất ghi chú hoặc trì hoãn vô hạn không phải một tối ưu hợp lệ.**


## 10. Tải ảnh bằng Coil 3 và Compose: cache không chỉ để tăng tốc

### 10.1. Tải đúng những thumbnail đang cần

Ví dụ dựa trên **Coil 3** (khác package của Coil 2), dùng `LazyColumn` để hạn chế số items được compose/render:

~~~kotlin
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.unit.dp
import coil3.compose.AsyncImage

data class ThumbnailItem(
    val id: String,
    val title: String,
    val thumbnailUrl: String
)

@Composable
fun CourseThumbnailList(
    thumbnails: List<ThumbnailItem>,
    recorder: ExperimentRecorder
) {
    LazyColumn {
        items(
            items = thumbnails,
            key = { item -> item.id }
        ) { item ->
            AsyncImage(
                model = item.thumbnailUrl,
                contentDescription =
                    "Ảnh bài học: " + item.title,
                modifier = Modifier.size(96.dp),
                contentScale = ContentScale.Crop,
                onSuccess = { state ->
                    recorder.onImageRendered(item.id)
                    // Có thể xem thêm:
                    // state.result.dataSource (Coil 3)
                }
            )
        }
    }
}
~~~

**Lưu ý:**

- `AsyncImage` dùng kích thước layout/constraints để giải quyết kích thước yêu cầu phù hợp hơn so với tải ảnh nguyên gốc một cách vô ý; còn kích thước decode thực phải được xác minh qua kết quả/trace.
- `LazyColumn` giúp chỉ tạo những phần UI cần thiết trong viewport/buffer, không hứa mặc định sẽ chỉ tạo đúng 30 network requests trong mọi kiểu cuộn.
- `key=item.id` ổn định giúp giảm lỗi state/identity khi danh sách đổi; nó **không tự chứng minh năng lượng giảm**.
- `onSuccess` có thể được gọi lại khi item/painter tạo lại, nên `recorder` dùng tập hợp IDs để đếm **unique assets thành công**, không đếm callbacks là số ảnh khác nhau.
- `contentDescription` cần có giá trị khi ảnh mang thông tin; ảnh thuần trang trí có thể dùng `null`. Test battery không được làm hỏng accessibility.
- Code giả định đã có dependency Coil 3 Compose và **network fetcher module phù hợp**. Không gọi URL thật trong test benchmark; dùng endpoint test/CDN fixture.
- Thử với **same 30 images và cùng quality/visual size** trước khi nói biến thể mới tiết kiệm.

### 10.2. Dùng chung ImageLoader để cache phát huy tác dụng

Theo tài liệu Coil, một `ImageLoader` quản lý image requests, decoding, memory/disk caches và networking. Mỗi ImageLoader có cache riêng; tạo loader mới liên tục có thể bỏ phí cache và làm tăng network/decode work.

~~~text
Tốt:
  Một ImageLoader được cấu hình cho app/session,
  dùng lại trên các màn hình theo policy.

Có rủi ro:
  Tạo ImageLoader mới cho mỗi item/recomposition.
  Tạo request URL thay đổi cache key mỗi lần render.
  Không phân biệt image versions và user/account scope.
  Không giới hạn kích thước cache.
~~~

Nếu app có dữ liệu ảnh nhạy cảm gắn tài khoản, **shared cache cần chính sách access, invalidation và logout**; không vì tiết kiệm pin mà để ảnh account A hiển thị cho account B. Với ảnh public theo khóa học, yêu cầu khác với ảnh tài liệu cá nhân.

### 10.3. Cache hit được quan sát ở đâu?

Coil 3 cung cấp `SuccessResult.dataSource` để phân biệt nguồn:

- `DataSource.MEMORY_CACHE` — trả kết quả từ memory cache.
- `DataSource.DISK` — nguồn dựa trên disk (có thể là file hoặc disk cache tùy request), **không mặc nhiên mọi DISK đều là network disk-cache hit**.
- `DataSource.NETWORK` — image fetch qua network.
- `DataSource.MEMORY` — data source có sẵn trong RAM như Bitmap/ByteBuffer, khác memory cache shortcut.

Mã minh họa xử lý nhãn nguồn:

~~~kotlin
import coil3.decode.DataSource

fun classifyImageSource(source: DataSource): String =
    when (source) {
        DataSource.MEMORY_CACHE -> "MEMORY_CACHE"
        DataSource.DISK -> "DISK_SOURCE"
        DataSource.NETWORK -> "NETWORK_SOURCE"
        DataSource.MEMORY -> "IN_MEMORY_SOURCE"
    }
~~~

Có thể thêm callback:

~~~kotlin
// Trong AsyncImage onSuccess:
onSuccess = { state ->
    recorder.onImageRendered(item.id)
    val sourceLabel = classifyImageSource(
        state.result.dataSource
    )
    testImageMetrics.recordSource(item.id, sourceLabel)
}
~~~

`testImageMetrics` là **dependency do test harness cung cấp**, không phải API Coil. Nếu muốn đếm **actual downloaded bytes**, dùng HTTP client/server/TrafficStats scope thích hợp; một `NETWORK_SOURCE` không cho biết response size và modem radio energy.

### 10.4. Mã hóa/giải mã và kích thước ảnh tác động mạnh

Ví dụ:

~~~text
Ảnh gốc:       2000 × 1500 pixels RGBA giả định.
Bitmap decoded: 2000 × 1500 × 4 bytes
               = 12.000.000 bytes ≈ 11,44 MiB.

Thumbnail hiển thị: 96dp × 96dp.
Nếu device density=3:
  target layout ~288 × 288 physical pixels,
  RGBA target estimate ≈ 0,32 MiB.
~~~

**Tính toán target:** \(288\times288\times4=331{,}776\) bytes ≈ **0,316 MiB**. Đó là ví dụ về **upper/lower comparison của buffer** trong một mô hình RGBA 4 bytes/pixel, không phải cam kết Coil luôn allocate đúng kích thước/format đó. Bitmap có thể được sampled khác, hardware allocation, GPU texture hoặc crop pipeline còn overhead.

Với một list 30 ảnh:

- 30 full-res buffers nếu đều tồn tại đồng thời có thể ~**343 MiB** (30×11,44 MiB).
- 30 target buffers giả định có thể ~**9,5 MiB** (30×0,316 MiB).

Nhưng **Coil không mặc nhiên giữ cả 30 full-res buffers**, các cache có giới hạn và viewport chỉ hiển thị một phần. Mục tiêu test là **đo peak memory, GC, decode CPU và bytes**, không lấy tích số giả định làm số liệu thật.

### 10.5. Hạn chế tải ảnh lặp khi cuộn

Các thay đổi thường đáng thử:

1. **Thumbnail URL/server variant** đúng kích thước hiển thị để giảm bytes qua mạng.
2. Dùng `AsyncImage` với constraints rõ, tránh ép `Size.ORIGINAL` cho thumbnail.
3. Dùng ImageLoader dùng chung với memory/disk cache có giới hạn.
4. Dùng stable URL/cache key và versioning đúng khi nội dung thay đổi.
5. Giới hạn prefetch vừa đủ cho lộ trình scroll, không preload cả khóa học một cách mù quáng.
6. Có placeholder hợp lý trong khi ảnh chưa đến; đừng giữ UI thread để decode.
7. Không tự thêm animation/crossfade cho hàng trăm item nếu không có lợi ích UX.
8. Dùng network/cache headers đúng contract, không cache mãi ảnh có yêu cầu quyền/expiration.

**Kiểm tra sau tối ưu:** số ảnh hiển thị đúng, chất lượng hình, cache source distribution, network bytes, decode time, GC pauses và p95 latency. Một cache-hit rate cao nhưng người dùng thấy ảnh cũ/stale hoặc ảnh account khác vẫn là lỗi.

### 10.6. Cold vs warm là hai cohort không thể trộn

| Metric | Cold cache (giả lập) | Warm cache (giả lập) |
| --- | ---: | ---: |
| Requested IDs | 30 | 30 |
| Unique images success | 30 | 30 |
| Network source count | 30 | 0 |
| Memory cache | 0 | 24 |
| Disk source | 0 | 6 |
| Độ trễ p95 | 1.400 ms | 140 ms |

Đây là **số thử giả lập**, không phải kết quả của Coil thật. Nếu một bản tối ưu được đánh giá chỉ bằng warm cache trong khi baseline ở cold cache, kết luận “giảm 90% năng lượng tải ảnh” là vô nghĩa. Cần so **cold với cold**, **warm với warm**, và cân nhắc tỷ lệ cold/warm trong người dùng thực.

## 11. Những thay đổi tối ưu thường gặp và trade-off

### 11.1. Bảng giả thuyết trước khi viết code

| Vấn đề nghi ngờ | Thay đổi ứng viên | Metrics để kiểm tra | Rủi ro cần giữ |
| --- | --- | --- | --- |
| Mỗi note tạo một Worker | Drain nhiều mutation cùng một job | Work starts, runtime, ACK count, mWh | Lost wake-up/outbox bị bỏ |
| Nhiều requests nhỏ rải rác | Batch hợp lý và connection reuse | Radio bursts, bytes, p95 sync | Retry partial batch, server 409 |
| Retry quá nhanh khi 503 | Backoff theo transient error | Attempts/ACK, idle power, latency | Không sync vô hạn |
| Prefetch ảnh quá mức | Chỉ tải vùng sắp hiển thị | Images requested/rendered, bytes, power | Scroll tới ảnh mới bị chờ |
| Bitmap decode full resolution | Request/serve thumb phù hợp | Peak memory, GC, CPU rail, p95 | Ảnh mờ/chất lượng thấp |
| ImageLoader tạo nhiều lần | Dùng loader shared, bounded caches | Cache hits, network bytes, GC | Stale/account leakage |
| Không cache ảnh | Cấu hình disk/memory hợp lý | Warm traffic, memory/power | Retention/quyền riêng tư |
| Tải ảnh khi không cần | Dừng/cancel request theo lifecycle | Wasted fetches, work completes | Placeholder vĩnh viễn |
| Nhiều work trong pin yếu | Defer **nonurgent** prefetch | Background starts, lag, battery | User chờ sync/nội dung cần thiết |
| Log ảnh/network quá chi tiết | Giảm tracing payload | CPU/disk/IO, log size | Mất khả năng điều tra cần thiết |

### 11.2. Giảm năng lượng nhưng tăng latency không phải chiến thắng mặc định

Một bản mới có thể tiết kiệm bằng cách chờ hàng phút trước khi tải ảnh. Nếu ảnh xuất hiện chậm tới mức user bấm vào bài không có hình, hoặc ghi chú không lên server trước khi người dùng đổi thiết bị, sản phẩm có thể thất bại.

Nên đặt **acceptance criteria trước test**, ví dụ:

~~~text
For this hypothetical product:
  100/100 mutations ACK within 60s when network is healthy.
  30/30 images rendered within test session.
  Image p95 ≤ 1.500 ms on fixed Wi-Fi cohort.
  Duplicate remote effects = 0.
  Pending outbox after successful run = 0.
  No crashes, no ANRs, no account data cross-over.
  Energy improvement must exceed measurement noise.
~~~

Các ngưỡng này là **giả định để học**, không phải Android API requirement hay SLO mặc định của mọi ứng dụng. Có thể chọn khác dựa trên nhu cầu người học, phân phối thiết bị và network thực tế.

### 11.3. Khi nào chọn chiến lược chờ sạc?

- **Phù hợp:** tải trước vài trăm MB tài liệu tùy chọn qua đêm, không ảnh hưởng màn người dùng đang xem.
- **Không phù hợp mặc định:** mutation ghi chú vừa được người học lưu, cần sớm có trên thiết bị khác.
- **Cần review:** upload ảnh lớn người dùng vừa chủ động chọn, có UI progress và hợp đồng lưu trạng thái đúng.

**Điều quan trọng:** cần tách “đã lưu offline vào Room” khỏi “đã gửi lên server”. Không được tuyên bố đã đồng bộ chỉ vì Worker được enqueued với constraint RequiresCharging.

### 11.4. Giảm bytes nhưng làm server/CDN mất lợi ích cache

Một ảnh WebP/AVIF có thể nhỏ hơn JPEG trong một ví dụ, nhưng encode/decode CPU support, device hardware acceleration và visual quality khác. Không tự chọn một format chỉ dựa trên byte size; đo **network bytes + decode cost + quality/compatibility**.

Tương tự, chia ảnh thành hàng trăm tiles hoặc proxy qua backend riêng có thể giảm một phần payload nhưng tăng requests, TLS setup và cache complexity. Thí nghiệm thực trên target devices mới trả lời được.

### 11.5. Giảm wake lock không có nghĩa xóa mọi công việc nền

WorkManager thường sử dụng JobScheduler/OS orchestration và xử lý wake locks theo contract. App không nên giữ manual partial wake lock lâu để ép sync nhanh. Android vitals có metric **excessive partial wake locks**: kiểm tra Play Console để phát hiện lạm dụng sau release, nhưng không chuyển một metric field lớn về một con số mWh chính xác cho từng ảnh.

**Nguyên tắc:** không thêm `WAKE_LOCK`, foreground service hoặc expedited work chỉ để né giới hạn background trong bài benchmark. Nếu một use case thật cần hoạt động cấp bách, chọn đúng Android API, quyền/loại service và policy, rồi đo lại.

## 12. Phân tích số liệu A/B có nhiều lần lặp

### 12.1. So cùng công việc ở fixed 10-minute window

Một ví dụ giả lập **độc lập** với bảng 2×2 ở mục 4:

| Lượt thử | Bản A cũ (mWh) | Bản B mới (mWh) | Điều kiện |
| --- | ---: | ---: | --- |
| 1 | 67 | 52 | 100 ACK, 30 ảnh |
| 2 | 69 | 54 | 100 ACK, 30 ảnh |
| 3 | 68 | 51 | 100 ACK, 30 ảnh |
| 4 | 71 | 55 | 100 ACK, 30 ảnh |
| 5 | 70 | 53 | 100 ACK, 30 ảnh |

Trung vị:

\[
\operatorname{median}(A)=69\ \mathrm{mWh},\qquad
\operatorname{median}(B)=53\ \mathrm{mWh}
\]

Chênh lệch trung vị:

\[
69-53=16\ \mathrm{mWh}
\]

Mức giảm tương đối so với bản A:

\[
\frac{69-53}{69}\times100\%\approx23.19\%
\]

**Diễn giải đúng:** trong bộ dữ liệu giả định này, B dùng ít hơn **16 mWh/trial** theo so sánh trung vị (khoảng **23,2%**) **khi workload đã đạt 100 ACK và 30 ảnh như nhau**. Điều đó không chứng minh độ giảm tương tự trên mọi thiết bị, mạng, pin và phiên bản Android.

### 12.2. Paired differences và sự bất định

Tính chênh lệch theo **cặp cùng điều kiện**:

~~~text
Run 1: A-B = 67-52 = 15 mWh
Run 2: A-B = 69-54 = 15 mWh
Run 3: A-B = 68-51 = 17 mWh
Run 4: A-B = 71-55 = 16 mWh
Run 5: A-B = 70-53 = 17 mWh

Median paired improvement = 16 mWh.
Range paired differences = 15–17 mWh.
~~~

Lưu ý median(A)−median(B) **không luôn bằng** median(A−B) cho các bộ dữ liệu khác; ở đây chúng cùng bằng 16 do dữ liệu đã chọn. Một run bị thermal throttling hoặc network spike có thể tạo outlier; phải điều tra theo **protocol invalid-run đã khai báo**, không tùy tiện xóa.

Khi có đủ mẫu, có thể báo khoảng tin cậy (ví dụ bootstrap theo **paired blocks**) và độ phân tán. Với chỉ 5 cặp giả định, **không tự tuyên bố** ý nghĩa thống kê hay chính xác 23,19% trên production. Chênh nhỏ so với độ nhiễu thiết bị cần thêm runs.

### 12.3. Energy saved không đủ nếu quality/latency regress

Ba variant ở **một phép thử riêng**:

| Variant | Energy mWh | ACK/100 | Images/30 | Sync complete | Image p95 | Remote duplicate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **A baseline** | 69 | 100 | 30 | 45 giây | 1.100 ms | 0 |
| **B aggressive defer** | 53 | 100 | 30 | 95 giây | 2.100 ms | 0 |
| **C balanced cache/batch** | 57 | 100 | 30 | 50 giây | 1.000 ms | 0 |

Với acceptance giả định ở mục 11.2 (**sync ≤60 giây, image p95 ≤1.500 ms**):

- **B** giảm nhiều mWh nhất nhưng **FAIL** cả sync latency và image p95.
- **C** giảm \(69-57=12\) mWh, tương ứng khoảng \(12/69\times100\%=17.39\%\), **PASS** hai ngưỡng cùng completeness.
- **A** là baseline, PASS điều kiện nhưng không có tối ưu.
- Chọn **C** trong tình huống này nếu số đo đáng tin và không có regression khác.

Tối ưu hiệu năng là một bài toán **đa mục tiêu**, không phải đơn thuần chọn energy nhỏ nhất.

### 12.4. Năng lượng nền và cost per unit

Một cách quy đổi trong **trường hợp chỉ sync**:

~~~text
E00 (baseline, 10 min) = 18 mWh.
E10 (sync 100 notes, 10 min) = 32 mWh.
Incremental sync energy estimate = 14 mWh.
Completed mutations = 100.

Incremental estimate per ACK = 14/100 = 0.14 mWh/ACK.
~~~

Đây là **ước tính gia tăng theo giả định** rằng E00 là baseline phù hợp và không có interaction trong ca chỉ sync; không đồng nghĩa mỗi note riêng thực sự tốn đúng 0,14 mWh. Một batch có fixed setup cost, nên cost per item có thể giảm khi số items tăng. **Không chia energy cho 0 ACK.**

Đối với combined E11, không tự lấy `(E11-E00)/100` rồi gọi đó là chi phí một note khi 30 ảnh cũng được tải. Phải dùng 2×2 hoặc một thiết kế attribution rõ.

### 12.5. Không gọi giá trị trace tương quan là quan hệ nhân quả ngay

Nếu WLAN rail tăng lúc Coil load ảnh, đó là **sự tương quan thời gian** đáng chú ý. Để củng cố giả thuyết ảnh gây tăng tiêu thụ:

1. Làm E01 image-only với **cùng 30 ảnh**, E00 không tải ảnh.
2. So WLAN power timeline trong cùng điều kiện.
3. Đối chiếu số network requests/bytes và cache sources.
4. Lặp và đổi thứ tự.
5. Thử thay đúng một biến (server-side thumbnails hoặc cache) và đo lại.
6. Kiểm tra quality/latency không bị đổi ngoài ý muốn.

Nếu power rail vẫn tăng trong E00, có thể có system update/process nền; trace một mình không quy nguyên nhân cho app.


## 13. Ma trận kiểm thử và tiêu chí chọn regression

### 13.1. Phân tầng kiểm thử theo tác hại

| Priority | Risk | Điều cần xác minh | Loại test |
| --- | --- | --- | --- |
| **P0** | Note mất vì batching/ACK sai | 100/100 mutation giữ identity, ACK; 0 duplicate effect | Room + backend integration |
| **P0** | User đổi account khi Worker chạy | Không gửi/hiển thị dữ liệu account A dưới B | Auth/Repository/Worker tests |
| **P0** | Ảnh private bị cache qua account | A logout, B không thấy asset private của A | Cache identity + UI/device |
| **P1** | Network requests/wakeups tăng mạnh | Same work; attempts/ACK, radio bursts, mWh thay đổi | Power A/B + network trace |
| **P1** | Decode ảnh full-res gây OOM/jank | Peak memory, GC, p95 image render, scroll | Memory profiler + Macrobenchmark |
| **P1** | Prefetch cạn pin hoặc chạy quá lâu | Background starts, bytes, retries, constraints | WorkManager integration + long-run |
| **P1** | Tối ưu giảm pin nhưng chậm quá SLA | Sync deadline/image p95/completion | Paired A/B + device |
| **P2** | Một API/OEM tăng radio tail | Thiết bị/mạng matrix representative | Nightly/device matrix |
| **P2** | Dark/light hoặc refresh rate khác | Công suất display/UI jank thay đổi | Exploratory trace |
| **P2** | Vi sai toolchain measurement | Runner/app build/instrumentation overhead | Baseline reproduction |

**P0 lỗi dữ liệu/quyền không thể được miễn vì biến thể mới tiết kiệm 30% mWh.** Tương tự, một Wakelock metric xấu trong Android vitals có thể cần được ưu tiên dù thử nghiệm pin lab chưa tái tạo.

### 13.2. Bộ test IDs minh họa

| ID | Given → When | Oracle | Layer |
| --- | --- | --- | --- |
| **BAT-01** | E00 baseline trong 10 phút | Cùng screen/network/time, không sync/image | Power trace |
| **BAT-02** | E10 100 pending notes → sync | 100 ACK, no duplicates, mWh/attempts | Room/Worker/Power |
| **BAT-03** | E01 30 cold thumbs → scroll | 30 successes, cache source/bytes/mWh | Coil/Power |
| **BAT-04** | E11 kết hợp → run | Interaction delta so E00/E10/E01 | Power/metrics |
| **BAT-05** | Warm 30 thumbs | Network source giảm, image quality giữ | Coil/MockWebServer |
| **BAT-06** | A old vs B optimized paired | Median/mWh, same work, p95 giữ | Power A/B |
| **BAT-07** | Server 503, retry/backoff | Attempts bounded, pending giữ, eventual ACK | Worker + server fake |
| **BAT-08** | Server commit, ACK timeout | Same mutationId, one remote effect | Backend/Room |
| **BAT-09** | Pin thấp, optional prefetch | Prefetch được defer đúng, không xóa queue | WorkManager test |
| **BAT-10** | Pin thấp, sync note cần thiết | Không bị policy prefetch làm chặn sync | WorkManager policy |
| **BAT-11** | Process chết giữa sync | Room outbox tồn tại, reconcile chính xác | File Room + WorkManager |
| **BAT-12** | Chuyển account trong lúc ảnh loading | Không rò private image cache | ImageLoader/Session/UI |
| **BAT-13** | Bị throttle nóng | Run được đánh dấu/đối chiếu đúng | Experiment harness |
| **BAT-14** | Không có Power Rails trên thiết bị | Fallback measurement, không kết luận 0mWh | Tool availability |
| **BAT-15** | Cùng data trên cellular vs Wi-Fi | Báo cohort riêng, không trộn | Device network |
| **BAT-16** | Image list cuộn nhanh qua 100 items | Bounded fetch/decode, no jank/OOM | UI+Perfetto |
| **BAT-17** | Two workers cùng gửi một ID | 1 server effect, outbox không hỏng | Backend/concurrency |
| **BAT-18** | User bấm Save rồi tắt app | Có local commit và eventual sync when allowed | Room/device |
| **BAT-19** | Coil cache capacity thấp | Cache eviction không phá image/account correctness | Coil integration |
| **BAT-20** | Battery Saver/Doze | Deferred job đúng OS, không gắn cứng giờ | Device exploratory |

### 13.3. Ba lớp test cần chạy song hành

**Kotlin/unit integration nhanh:**

- WorkManager constraints và scheduler policy được tạo đúng.
- Room/outbox idempotency và retry không mất mutation.
- Coil image loader dùng cache identity đúng.
- Fake backend trả ACK/collision/version conflict được xử lý.
- Metrics recorder không đếm callbacks thành unique successes.

**Device measurement có đối chứng:**

- Power Profiler/Perfetto/batterystats với cùng baseline.
- Controlled scroll + network + caches + startup heat.
- Repetitions, metric units và completed work.
- A/B paired/trial ordering; run invalidity reason.

**Field production/Android vitals:**

- Excessive partial wake lock trends, crashes/ANRs và app quality.
- Segmentation theo model, Android/API, network khi có.
- Không dùng dữ liệu riêng tư để debug.
- Định nghĩa alert/release review khi số liệu sau release xấu.

Các tầng bổ sung cho nhau: **unit tests chứng minh tính đúng**, **device trials ước lượng chi phí**, **field metrics kiểm tra thực tế**. Không thay tầng này bằng tầng kia.

### 13.4. Điều kiện lỗi đo khiến trial không hợp lệ

Một run cần bị đánh dấu **invalid cho mục tiêu energy per completed workload** khi:

- Backend không ACK đủ 100 mutation trong định nghĩa trial.
- Chỉ tải 17/30 ảnh vì API trả 404 khác giữa A/B.
- Thiết bị đổi từ Wi-Fi sang cellular không theo cohort.
- Màn tự tắt/đổi brightness khác giữa runs.
- App khác bắt đầu cập nhật lớn không thuộc protocol.
- So cold cache của A với warm cache của B khi mục tiêu là same-cache A/B.
- Power Profiler không có rail cần phân tích nhưng người đo gán mWh=0.
- Thiếu trace start/end hoặc không biết method/units.

Không vứt bỏ số liệu invalid: giữ record kèm reason để phát hiện **reliability issues**. Nhưng không cộng chúng vào thống kê vốn yêu cầu cùng work.

## 14. Chẩn đoán sự cố từ metrics

| Triệu chứng | Khả năng nguyên nhân | Kiểm tra đúng trước khi sửa |
| --- | --- | --- |
| Energy tăng, attempts/ACK tăng | Retry storm/network timeouts | HTTP responses, backoff, idempotency |
| Energy tăng, attempts không đổi | CPU serialize/decode, thermal, screen | CPU/GPU rails/Perfetto, same brightness |
| WLAN rail tăng, ảnh NETWORK_SOURCE nhiều | Cache miss hoặc URL đổi liên tục | Coil cache keys, shared loader, network logs |
| Cache hit cao, ảnh vẫn giật | Decode/transform/GC hoặc layout | CPU trace, memory/bitmap allocations |
| Thử nghiệm mới ít pin nhưng ACK=0 | Worker bị defer bởi constraints | WorkInfo, pending Room, SLA |
| Một Worker sống lâu dù queue trống | Polling vòng lặp, long wakelock | Work trace, backoff, exit conditions |
| 100 mutation tạo 100 jobs | Scheduler không batching | WorkManager enqueue logic |
| Batching giảm request nhưng tăng p95 | Batch quá lớn hoặc server slow | Batch size, ACK partial, queue times |
| % pin giảm khác nhưng mWh rails không đổi | Battery gauge/noise/charging | SOC method, sample size, physical setup |
| Phép A/B thay đổi theo thứ tự chạy | Thermal/cache carryover | ABBA/randomization, cooldown |
| A nhanh hơn B nhưng energy per 10min cao | Higher power for shorter task, idle effects | Time-aligned energy + completion |
| Cold image case tăng network bytes | Cache test reset sai hoặc URL assets khác | Cache state/asset URLs |
| DISK source được đếm như “zero energy” | Disk decode/IO vẫn có chi phí | CPU/disk trace, decode metrics |
| Image size 96dp nhưng bitmap lớn | Server trả full-res hoặc loader request original | ImageRequest size/decoded dimensions |
| Logout rồi ảnh private cũ hiện lại | Cache key/account scoping sai | Cache invalidation, privacy policy |
| Bugreport có token/user content | Instrumentation/logging quá chi tiết | Redaction, artifact access, retention |
| E11 khác E10+E01−E00 | Tương tác hoặc nhiễu | Repetition, overlap trace, factorial |
| Android Studio không hiện Power Rails | Device/OS không hỗ trợ ODPM | Check hardware, dùng fallback |
| CPU trace thiếu dữ liệu Worker | Bắt trace sai thời điểm, work deferred | Trace timestamps, WorkInfo, scheduling |
| Power Profiler tăng do app khác | Device-level attribution bị nhiễu | Background activity, E00 control |
| Nhiều job 401 trong lúc logout | Session sync sai | Auth policy, Worker account guard |

### 14.1. Thứ tự điều tra ít tốn chi phí

1. **Kiểm tra công việc có hoàn thành không** (100 ACK, 30 images).
2. **Kiểm tra điều kiện thử**: cache, Wi-Fi, sạc, màn, nhiệt.
3. **Kiểm tra metrics phụ**: HTTP attempts/bytes, Coil data sources, Worker starts.
4. **Đặt events lên power rail/CPU trace** để thấy khu vực có thể gây chi phí.
5. **Thay đúng một biến** và chạy paired A/B với lặp lại.
6. **Kiểm tra quality/latency/data correctness** sau tối ưu.
7. **Nêu độ bất định và scope** trước khi đưa lên release report.

Đừng “giảm tất cả work, tắt cache, bỏ hình” chỉ vì Energy chart tăng: những thay đổi này có thể **phá mục đích ứng dụng**.

## 15. Từ measurement sang quyết định phát hành

### 15.1. Một report đủ thông tin

~~~text
Title: Battery A/B - Notes sync + 30 course thumbnails
Builds: A=old commit, B=optimized commit (release-like)
Device: physical phone X, Android/API Y, test runner Z
Network: fixed Wi-Fi test, signal/latency documented
Display: brightness 40%, refresh 60Hz, orientation portrait
Cache: cold (separate warm series exists)
Workload: 100 mutations, 30 images, 10-min window
Order: ABBA/BAAB blocks with cooldown
Energy source: ODPM rails + batterystats approximate UID
Limitations: device-level rails, non-exhaustive system noise
Outcomes: ACK count, remote duplicates, images shown, p95
Result: medians, paired differences, spread
Decision: PASS/FAIL vs predeclared energy+UX+data gates
Evidence: trace IDs, sanitized logs, commit, config
Residual risk: mobile data / OEM matrix to be checked
Owner: Mobile performance + QA
~~~

Nếu báo cáo chỉ ghi **“pin cải thiện 23%”** mà không có source, workload, completed work, sample count và UX constraints, nó không đủ để dùng làm quyết định release.

### 15.2. Mẫu release gate

~~~text
IF remote duplicate effects > 0:
    BLOCK RELEASE (data integrity).
ELSE IF pending after supposedly successful sync > 0:
    INVESTIGATE / BLOCK according to sync contract.
ELSE IF private images leak across account:
    BLOCK RELEASE (privacy).
ELSE IF energy comparison invalid (incomplete or confounded):
    DO NOT CLAIM POWER IMPROVEMENT; rerun valid trial.
ELSE IF image p95 or sync latency breaches user SLO:
    REJECT OPTIMIZATION or revise with product sign-off.
ELSE:
    Review repeated A/B measurement and field risks.
    Consider release with staged monitoring.
~~~

Không biến “Worker trì hoãn” thành “tối ưu pin” bằng cách bỏ khỏi yêu cầu đồng bộ. Một thay đổi tiết kiệm mWh nhưng gây dữ liệu lệch giữa thiết bị có thể có hậu quả lớn hơn chi phí năng lượng.

### 15.3. Field monitoring sau release

Android vitals trên Google Play cung cấp metric **excessive partial wake locks** cho ứng dụng đủ điều kiện; cơ chế đánh giá đã ảnh hưởng chất lượng phân phối từ 2026. Kiểm tra nguồn chính thức theo kỳ vì ngưỡng/vùng hiển thị có thể cập nhật.

Các tín hiệu khác quan trọng cho ứng dụng học tập:

- ANR/crash rates và thiết bị có vấn đề.
- Outbox backlog lớn hoặc tuổi mutation pending tăng.
- Mức thất bại HTTP/retries khi mạng yếu.
- Image load errors và thời gian chờ ở một nhóm thiết bị.
- Jank trong màn danh sách ảnh.
- Điều kiện pin thấp, battery saver, mạng metered.
- Lạm dụng wakelock/long-running background work khi có.

Không thu thập nội dung ghi chú, token, ảnh cá nhân hoặc định danh nhạy cảm chỉ để giải thích vài điểm mWh. Dùng metrics **đã ẩn danh/phân tổ** và retention phù hợp; nếu có crash/trace artifacts, giới hạn chia sẻ.

### 15.4. Bảo vệ người dùng khi tối ưu

- Không làm đồng bộ ghi chú trở nên **không đáng tin** để tiết kiệm pin.
- Không bật network trên mobile data khi user đã chọn “Wi-Fi only” cho **tải tài liệu lớn**, trừ chính sách sản phẩm được công bố.
- Không xóa cache ảnh private sai cách hoặc dùng cache public cho nội dung cần quyền.
- Không dùng foreground service/WAKE_LOCK không đúng nhu cầu để “giúp benchmark nhanh”.
- Không tăng battery drain qua telemetry mới gắn vào test.
- Không tin một lần battery % giảm là sự thật nhân quả.

**Tiết kiệm pin có giá trị khi người dùng vẫn nhận đủ thông tin đúng, sớm và an toàn.**


## 16. Bài thực hành tổng hợp: đối chiếu pin khi sync và tải ảnh

### Dữ kiện chung

App giả lập **Sổ tay khóa học Android** sử dụng:

~~~text
Jetpack Compose: hiển thị danh sách bài và 30 thumbnails.
ViewModel/Flow: render tiến độ từ Room.
Room: 100 mutations pending trước lúc test.
WorkManager: gửi mutations lên HTTPS backend thử nghiệm.
Backend: idempotency, ACK từng mutation khi thành công.
Image loader: Coil 3, shared ImageLoader trong app test.

Thiết bị:
  Physical Android phone trong một lab giả định.
  Màn 40%, cùng refresh, Wi-Fi ổn định nếu không ghi khác.
  Mỗi lượt đo cố định 10 phút.
  Năng lượng trong đề là mWh giả lập đã đo/ước lượng
  theo cùng công cụ và điều kiện; không phải kết quả thực.

Điều kiện hợp lệ:
  100/100 mutation ACK, 0 duplicate remote effects,
  30/30 thumbnails hiển thị,
  không lỗi privacy/account, không crash/ANR.
  Các SLO định trước trong tình huống D:
    sync complete ≤60 giây, image p95 ≤1.500 ms.
~~~

**Các phần A–H là những bài độc lập**, trừ những timeline được mô tả trong một phần. Không cộng năng lượng của A với factorial B hoặc dùng số ACK từ tình huống F để thay điều kiện của C/D.

### Phần A — đổi đơn vị đo năng lượng

Một power rail trong một phép đo giả định có công suất trung bình **540 mW** trong **8 phút**, điện áp giả định **3,6 V**.

1. Tính năng lượng theo **mWh**.
2. Đổi kết quả sang **joule (J)**.
3. Nếu dùng điện áp giả định không đổi, tính điện lượng tương đương theo **mAh** (làm tròn hai chữ số thập phân).
4. Có được nói đây là **năng lượng app tiêu thụ thực** nếu rail được lấy từ ODPM không?
5. Nếu pin báo từ 70% xuống 69% trong 8 phút, có thể suy ra chính xác bao nhiêu mWh mất đi không? Vì sao?

### Phần B — phân tích ma trận 2×2

Bốn lượt có cùng thiết bị, cửa sổ đo 10 phút, workload chuẩn:

| Ô | Sync | Tải ảnh | Energy (mWh) |
| --- | --- | --- | ---: |
| **B00** | Không | Không | 18 |
| **B10** | Có, 100 ACK | Không | 32 |
| **B01** | Không | Có, 30 ảnh | 48 |
| **B11** | Có, 100 ACK | Có, 30 ảnh | 69 |

Yêu cầu:

1. Tính \(\Delta S\mid I=0\), \(\Delta I\mid S=0\).
2. Tính **interaction** \(E_{11}-E_{10}-E_{01}+E_{00}\).
3. Nếu chỉ lấy \(\Delta S+\Delta I\) rồi cộng baseline, dự đoán E11 bao nhiêu? Sai khác với E11 đo?
4. Tính **incremental energy** của B11 so với B00.
5. Từ interaction dương, có được kết luận **chắc chắn** nguyên nhân là radio tail không?
6. **Ca độc lập B-alt:** giữ B00=18, B10=32, B01=48 nhưng B11=60. Tính interaction; tại sao không tự kết luận đã có “tiết kiệm do chạy cùng lúc” nếu chưa lặp và xem trace?

### Phần C — phép A/B năm cặp

Bản A cũ và B mới được chạy như cặp trên cùng workload **100 ACK + 30 ảnh/10 phút**:

| Pair | A mWh | B mWh |
| --- | ---: | ---: |
| C1 | 67 | 52 |
| C2 | 69 | 54 |
| C3 | 68 | 51 |
| C4 | 71 | 55 |
| C5 | 70 | 53 |

Yêu cầu:

1. Tính median A và median B.
2. Tính hiệu median, phần trăm giảm so A (làm tròn một chữ số thập phân).
3. Tính mỗi **paired difference** và median của chúng.
4. Hai cách “median(A)-median(B)” và “median(A−B)” có luôn bằng nhau không?
5. Nếu một lượt B chạy với warm cache trong khi A cold, dữ liệu paired đó có còn hợp lệ để tuyên bố cải thiện hiệu quả ảnh ở cùng điều kiện không?
6. Bộ năm cặp giả lập có đủ cho một tuyên bố “bản B luôn tiết kiệm 23,2% trên mọi model Android” không?

### Phần D — tiết kiệm pin nhưng vẫn phải đạt SLO

Mỗi variant là một thiết kế **độc lập** trên workload đã hoàn thành đủ:

| Variant | Energy | ACK/100 | Images/30 | Sync time | Image p95 | Duplicate remote effects |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **D-A baseline** | 69 mWh | 100 | 30 | 45 s | 1.100 ms | 0 |
| **D-B aggressive defer** | 53 mWh | 100 | 30 | 95 s | 2.100 ms | 0 |
| **D-C balanced cache/batch** | 57 mWh | 100 | 30 | 50 s | 1.000 ms | 0 |

SLO trong đề: sync ≤60 s, p95 ảnh ≤1.500 ms, đủ 100 ACK và 30 ảnh, không duplicate.

1. Variant nào đạt **đầy đủ** SLO?
2. B giảm bao nhiêu mWh so A; tương ứng bao nhiêu phần trăm? Có được chọn B ngay vì energy thấp nhất không?
3. C giảm bao nhiêu mWh/% so A?
4. Nếu D-C có `remoteDuplicateEffects=1` trong một lần thử độc lập, release decision đổi thế nào?
5. Nếu app chỉ gửi 20/100 mutation trong một bản tối ưu, năng lượng thấp có thể được tính là energy cost “cho 100 ACK” không?

### Phần E — kích thước ảnh và cache

Giả định:

~~~text
30 images, mỗi response cold = 350 KiB (không tính headers).
Mỗi ảnh gốc giải mã theo mô hình 2000x1500x4 bytes.
Thumbnail target theo density=3: 96dp -> 288px mỗi cạnh.
Mỗi thumbnail RGBA target estimate = 288x288x4 bytes.

Cold run:
  NETWORK=30, MEMORY_CACHE=0, DISK=0.
Warm run:
  NETWORK=0, MEMORY_CACHE=24, DISK=6.
Tất cả 30/30 ảnh thành công ở cả hai run.
~~~

Yêu cầu:

1. Tính payload **cold network** theo KiB và MiB, làm tròn hai chữ số thập phân.
2. Trong warm run, số network-source có bằng 0 không? Có đồng nghĩa tổng energy của ảnh bằng 0 không?
3. Tính bộ nhớ lý thuyết cho **một** full-res bitmap, đổi sang MiB.
4. Tính bộ nhớ lý thuyết cho **một** thumbnail buffer, đổi sang MiB.
5. Nếu **giả sử tất cả 30 buffers cùng tồn tại**, tổng full-res và tổng thumbnail (MiB) là bao nhiêu? Tại sao không coi đó là số đo Coil thật?
6. Những rủi ro nào xuất hiện nếu tắt memory/disk cache để “tiết kiệm RAM”?
7. Nếu cùng URL chứa ảnh private cho account khác, cần thêm yêu cầu correctness/privacy gì?

### Phần F — WorkManager constraints và idempotency

Bốn đề xuất độc lập:

1. **F1:** Một Worker cho mỗi note, 100 notes → 100 Worker starts; trong 100 unique mutations, retry làm 127 HTTP attempts, server cuối cùng ACK 100, no duplicate effects.
2. **F2:** Worker drain outbox theo batch, 100 notes → 5 HTTP requests chứa 20 mutations/request; server ACK đủ 100 và dedupe mọi retry đúng ID.
3. **F3:** Đổi mọi sync note sang `UNMETERED + RequiresCharging`; sau 10 phút trên 5G không sạc thì không request nào chạy, Room còn 100 pending.
4. **F4:** Prefetch 300 ảnh tùy chọn chỉ chạy khi mạng `UNMETERED` và pin không thấp; người dùng vẫn xem được thumbnails on demand khi mở màn.

Yêu cầu:

1. Đâu là outcome hợp lệ của F1, và nên đo thêm gì để so với F2?
2. Vì sao F2 có thể tốt hơn nhưng không được khẳng định tiết kiệm pin **trước khi đo**?
3. F3 có được coi là “năng lượng sync 0 mWh cho 100 notes” không?
4. F4 phù hợp use case nào? Nó có gây ảnh hưởng tới UX chính không nếu user đang tải một ảnh hiện trên màn?
5. Nếu server commit F2 rồi ACK bị mất, những keys/payload nào phải ổn định khi retry?
6. Với `ExistingWorkPolicy.KEEP` và race lost wake-up, cần thêm test/đường recovery gì?

### Phần G — tìm lỗi trong báo cáo pin

Một báo cáo thử nghiệm chỉ ghi:

~~~text
"Version B tiết kiệm 40% pin."
Device: Android phone.
Proof: 5G run cũ pin tụt 2%, Wi-Fi run mới tụt 1%.
Duration: A=15 phút, B=10 phút.
Caches: A cold, B warm.
Sync: A 100/100 ACK, B 40/100 ACK.
No trace, no baseline, no repetitions.
~~~

Yêu cầu:

1. Liệt kê **ít nhất tám** lý do kết luận không đủ tin cậy.
2. Sửa protocol để có thể đo A và B tương đương.
3. Chọn tối thiểu ba công cụ/metrics để tìm nguyên nhân pin tăng.
4. Nếu không có ODPM rails trên device thử, có được kết luận app dùng 0 mWh không?
5. Report phải bảo vệ những thông tin riêng tư nào khi log test/thu bugreport?

### Phần H — tự lập kế hoạch regression

Viết **12 test cases** theo mẫu:

~~~text
Test ID:
Risk hypothesis:
Given (device/network/cache/workload):
When (trigger / experiment variant):
Then (energy + completed work + quality):
Metric source & unit:
Invalid run criteria:
Layer (unit/Room/Worker/device/backend):
Priority:
~~~

Bắt buộc có: baseline E00, sync-only, image-only, combined, cold/warm cache, Worker batching, lost ACK retry, hot device/cooldown, mobile vs Wi-Fi, low-battery prefetch, account-switch image privacy, và năng lượng thấp nhưng SLO fail.

**Không viết chỉ “đo pin rồi so sánh”**: phải có điều kiện đối chiếu và oracle dữ liệu. Nếu đề xuất ảnh/pin cần measurement tool không có trên máy thử, nói rõ **fallback và giới hạn**.


## 17. Lời giải và tự đối chiếu

### Đáp án A — đơn vị mW, mWh, J và mAh

**A1.** 8 phút = 480 giây:

\[
E=\frac{540\times480}{3600}=72\ \mathrm{mWh}
\]

**A2.** Vì 1 mWh = 3,6 J:

\[
72\times3.6=259.2\ \mathrm{J}
\]

**A3.** Với **điện áp giả định không đổi** 3,6V:

\[
Q\approx\frac{72}{3.6}=20.00\ \mathrm{mAh}
\]

**A4.** Không. Nếu 540 mW là một **power rail ODPM**, đó là giá trị ở **cấp thiết bị/subsystem** trong khoảng, không phải năng lượng app được phân bổ trực tiếp. Phải có E00 baseline/trace/biến thể A-B và vẫn nêu attribution limit.

**A5.** Không. Chênh 1% battery gauge không cho số mWh chính xác vì capacity, điện áp, smoothing, system loads và điều kiện sạc/xả. Cũng không chứng minh 72 mWh riêng của một app.

### Đáp án B — factorial 2×2

**B1.**

\[
\Delta S=32-18=14\ \mathrm{mWh}
\]

\[
\Delta I=48-18=30\ \mathrm{mWh}
\]

**B2.**

\[
\Delta_\mathrm{interaction}
=69-32-48+18=+7\ \mathrm{mWh}
\]

**B3.** Nếu giả định interaction=0, dự đoán:

\[
18+14+30=62\ \mathrm{mWh}
\]

E11 thực theo fixture = **69 mWh**, cao hơn **7 mWh**.

**B4.** Incremental combined so baseline E00:

\[
69-18=51\ \mathrm{mWh}
\]

Chênh 51 mWh **bao gồm** tác động sync, ảnh và interaction, không phải riêng phần sync.

**B5.** Không. Interaction dương có thể đến từ cạnh tranh CPU/disk/radio hoặc **nhiễu do thiết bị/OS/cache**. Cần trace, runs lặp lại, work completion, và thí nghiệm thay từng biến để tìm cơ chế.

**B6.** **Ca B-alt độc lập:**

\[
60-32-48+18=-2\ \mathrm{mWh}
\]

Không lấy kết quả này cộng vào bảng E11=69. Interaction âm **gợi ý** kết hợp có thể chia sẻ chi phí hoặc nhiễu đo; chưa chứng minh quan hệ nhân quả hay hiệu quả thật.

### Đáp án C — paired A/B

**C1.** Dãy A sau sắp xếp: 67, 68, 69, 70, 71 → median **69 mWh**. B: 51, 52, 53, 54, 55 → median **53 mWh**.

**C2.** Hiệu median là **16 mWh**; tỷ lệ giảm theo A:

\[
\frac{16}{69}\times100\%\approx23.2\%
\]

**C3.** Paired differences theo thứ tự: **15, 15, 17, 16, 17 mWh**. Sau sắp xếp: 15, 15, 16, 17, 17 → median **16 mWh**.

**C4.** **Không luôn bằng.** Với dữ liệu khác, median(A)-median(B) và median(A-B) có thể lệch; ở fixture này cùng bằng 16.

**C5.** **Không.** A cold/B warm là hai mức cache khác nhau; một phần tiết kiệm có thể là carryover, không phải code B tốt hơn. Muốn đo optimization, ghép **cold/cold** và **warm/warm** hoặc chủ đích định nghĩa phân phối traffic thực rồi báo cách trọng số.

**C6.** **Không.** Chỉ năm cặp giả lập trên một thiết bị/cohort không đại diện mọi Android, mạng, SOC hoặc battery health. Cần nêu spread, limitations, nhiều lần thử và khi có đủ dữ liệu thì confidence interval, device matrix.

### Đáp án D — energy và SLO

**D1.** D-A **PASS** các SLO; D-C **PASS**. D-B **FAIL** vì sync 95s >60s và image p95 2100ms >1500ms.

**D2.** B giảm:

\[
69-53=16\ \mathrm{mWh},\quad
\frac{16}{69}\times100\%\approx23.2\%
\]

Không chọn B ngay: công việc cuối cùng có hoàn thành nhưng **quá chậm theo SLO**.

**D3.** C giảm:

\[
69-57=12\ \mathrm{mWh},\quad
\frac{12}{69}\times100\%\approx17.4\%
\]

C là ứng viên phù hợp **trong fixture** vì giảm năng lượng và vẫn đạt 100 ACK, 30 images, latency, không duplicate.

**D4.** Nếu một thử nghiệm D-C có **1 duplicate remote effect**, đây là lỗi **P0 data integrity** cần chặn release và điều tra idempotency/retry, dù mWh vẫn tốt.

**D5.** **Không.** Chỉ ACK 20/100 không thể được ghi là tiêu hao cho **100 ACK**; thử nghiệm invalid cho workload goal, hoặc báo riêng energy/completion ratio với 20 ACK và pending=80 nhưng không so như cùng công việc.

### Đáp án E — payload, decoded size và cache

**E1.** 30×350 KiB = **10.500 KiB**. Đổi sang MiB:

\[
\frac{10500}{1024}=10.25390625\ \mathrm{MiB}
\approx10.25\ \mathrm{MiB}
\]

Không bao gồm HTTP/TLS headers, retries, image metadata khác, nên không bằng raw mobile radio bytes thật.

**E2.** Warm fixture có `NETWORK=0`, nhưng memory/disk read, decode, render/GPU/CPU và màn hình vẫn dùng năng lượng. Do đó **không** suy “warm image energy = 0”.

**E3.** Full-res RGBA giả định:

\[
2000\times1500\times4=12{,}000{,}000\ \mathrm{bytes}
\]

\[
\frac{12{,}000{,}000}{1{,}048{,}576}
\approx11.44\ \mathrm{MiB}
\]

**E4.** Thumbnail buffer:

\[
288\times288\times4=331{,}776\ \mathrm{bytes}
\]

\[
331{,}776/1{,}048{,}576
\approx0.3164\ \mathrm{MiB}
\approx0.32\ \mathrm{MiB}
\]

**E5.** 30 buffers cùng tồn tại giả định:

- Full-res: \(30\times12{,}000{,}000/1{,}048{,}576\approx\)**343,32 MiB**.
- Thumbnails: \(30\times331{,}776/1{,}048{,}576\approx\)**9,49 MiB**.

Đây là **mô hình** buffer nếu 30 images sống đồng thời. Trong thực tế Coil có resize, sampling, cache limit, GC, hardware bitmaps, GPU textures và viewport; phải **đo allocations/peak memory**.

**E6.** Tắt cache có thể tăng network requests/bytes khi user cuộn lại, tăng decode work, latency và radio wakes; RAM giảm nhưng disk/network/pin có thể tăng. Cần A/B cold và warm với quality giống nhau.

**E7.** Với ảnh private, cache phải có **account/access scope**, invalidation/clear lúc logout, cache key/versioning đúng và policy retention. Không để account B thấy ảnh của account A chỉ vì shared loader có cache hit.

### Đáp án F — scheduling, batching và duplicate effects

**F1.** Hợp lệ theo đề nếu **100 unique ACK và 0 duplicate remote effects**. Chỉ số số lần gọi HTTP trên một ACK:

\[
127/100=1.27\ \mathrm{attempts/ACK}
\]

Để so với F2, đo **mWh cùng workload/time**, bytes, radio bursts, WorkManager starts, request latency, percentiles, retries, server effect count và cuối cùng Room outbox.

**F2.** 5 requests có thể giảm radio/HTTP headers/wakeup, nhưng batch lớn có thể tăng CPU serialize, memory, latency và retry partial failures. Cần đo thực và xác minh **100 ACK khác nhau**, 0 duplicate effects.

**F3.** Không. F3 **chưa sync** vì constraints không thỏa, 100 mutation vẫn chờ. Có thể report energy của **thời gian chờ** nhưng không được ghi “0 mWh cho 100 ACK”; mẫu số ACK=0.

**F4.** Hợp lý với **prefetch không khẩn, dung lượng lớn, được cho phép trì hoãn**, không với thumbnail người dùng đang chờ trên màn. On-demand foreground image requests cần tiếp tục hoạt động khi phù hợp policy/mạng.

**F5.** Mỗi mutation trong batch phải giữ **same account/note/mutationId/revision/bodySnapshot** khi retry. Backend cần atomic idempotency/result theo từng mutation hoặc batch contract rõ để tránh double apply, và ACK nào được xác nhận mới xóa outbox tương ứng.

**F6.** Test race “Worker query queue rỗng → user save → enqueue KEEP bị bỏ vì worker còn running → worker exit”. Cần **reconciliation trigger, drain ownership/generation protocol hoặc APPEND_OR_REPLACE** được test cùng policy coalescing để bảo đảm queue được xử lý cuối cùng.

### Đáp án G — phản biện kết luận “40% tiết kiệm pin”

**G1.** Ít nhất tám vấn đề (ở đây có mười hai):

1. **Mạng khác**: 5G vs Wi-Fi.
2. **Thời gian khác**: 15 vs 10 phút.
3. **Cache khác**: cold vs warm.
4. **Work không tương đương**: 100 ACK vs 40 ACK.
5. **Mức pin % quá thô** cho thử nghiệm ngắn.
6. **Không cùng thiết bị/model/build** được xác nhận cụ thể.
7. **Không biết screen brightness/refresh rate/orientation**.
8. **Không đo temperature/SOC/charging**.
9. **Không có baseline E00**.
10. **Không lặp/run ordering**; có thể carryover.
11. **Không có trace/network metrics** để hiểu cơ chế.
12. **Không báo source/uncertainty** và 0 duplicate effects.

**G2.** Dùng cùng device, build release-like, 10 phút, cùng Wi-Fi/brightness/cache cohort/100 ACK/30 ảnh; warm-up, ABBA/BAAB runs, cooldown, reset test data đúng, log metadata, validation completion trước so mWh.

**G3.** Ví dụ: **Power Profiler/Perfetto** (device rail/timeline); **batterystats** (UID estimates/wakelock/network); **OkHttp/Coil/Room/Work metrics** (requests, bytes, cache source, ACK/pending, p95). Khi có lab setup có thể dùng external power analyzer. Ít nhất một nguồn đo energy + một nguồn công việc cần có.

**G4.** **Không.** ODPM unavailable nghĩa **thiếu phép đo theo rail**, không phải energy=0. Dùng fallback có giới hạn và báo unsupported.

**G5.** Không đưa token, request body ghi chú thật, user/account ID, ảnh riêng tư, URL có credential, thông tin mạng cá nhân vào test artifacts/bugreports không được quản lý. Dùng fake data, redact, access control và retention.

### Đáp án H — 12 test cases mẫu

| ID | Giả thuyết & Given/When | Then: năng lượng + tính đúng | Source / Layer |
| --- | --- | --- | --- |
| **H01** | E00 app idle cùng màn/10 phút | Baseline; không ACK/ảnh download | Power + activity trace/device |
| **H02** | E10 có 100 pending, images disabled | 100 ACK, 0 duplicate; mWh/attempts | Room/Worker + Power |
| **H03** | E01 có 30 cold thumbs | 30 unique successes, network bytes/source | Coil/HTTP + Power |
| **H04** | E11 cùng 100 notes +30 images | Năng lượng combined; interaction so ba ô kia | Device factorial |
| **H05** | Warm 30 thumbs primed | 30 successes; cache source distribution, p95 | Coil/MockWebServer |
| **H06** | A 100 small sync jobs vs B batching | Cùng 100 ACK; compare work starts/mWh, idempotency | Worker/backend/device |
| **H07** | Server commit nhưng ACK timeout → retry | Same mutationId; 1 remote effect; pending giữ tới ACK | Fake server/Room |
| **H08** | Trial nóng hơn khoảng start hợp lệ | Gắn invalid reason/cooldown; không bóp số | Harness/Power |
| **H09** | Wi-Fi run và cellular run khác cohorts | Không trộn medians, report separate | Device/network |
| **H10** | Battery low, optional prefetch queued | Prefetch deferred; sync ghi chú không bị chặn bừa | WorkManager constraints |
| **H11** | User A logout khi ảnh private loading; B login | Không lộ ảnh cache A; privacy gate | ImageLoader/session/UI |
| **H12** | Biến thể mới giảm mWh nhưng p95 > SLO | Report energy gain **và** SLO fail, reject | A/B power + UI metrics |

**Mỗi test** phải ghi: device/build/network/cache/window, trigger, energy source/unit, completion counts, latency/quality, invalid-run rule và priority. Không được tuyên bố một metric pass khi nguồn measurement không hỗ trợ hoặc when images/ACK chưa đủ.


## 18. Checklist nghiệm thu phép đo và quyết định tối ưu

### 18.1. Trước khi chạy một experiment

- [ ] Đã định nghĩa **câu hỏi đo**: năng lượng của sync, ảnh, combined interaction hay so bản A/B?
- [ ] Đã phân biệt **power (mW)**, **energy (mWh/J)**, điện lượng **mAh**, battery **%** và CPU time.
- [ ] Mọi bảng có đơn vị và measurement scope (device/rail/UID/app/test event).
- [ ] Có E00 baseline hoặc một đối chứng hợp lệ cho câu hỏi.
- [ ] Có workload định lượng: 100 pending mutation, 30 thumbnail test, cùng thời gian quan sát.
- [ ] Có điều kiện **work completion**: ACK hợp lệ, không duplicate, ảnh render đủ.
- [ ] Cùng thiết bị, OS, build/config, brightness, refresh, mạng hoặc chia cohort riêng.
- [ ] Cùng cache state và cùng asset/payload fixtures.
- [ ] Có kế hoạch warm-up, cooldown, randomized/counterbalanced ordering và repeats.
- [ ] Có tiêu chí invalid-run định trước, không loại vì kết quả không ưa.
- [ ] Có người sở hữu trial plan, tools, quyền truy cập và data retention.
- [ ] Không cắm sạc rồi gọi battery discharge là năng lượng đo từ pin.
- [ ] Test-only feature gates không xóa outbox hoặc dữ liệu thật của user.
- [ ] Log/trace không chứa credential hoặc nội dung học tập riêng tư.

### 18.2. Khi đo bằng công cụ

- [ ] Xác nhận ODPM/Power Rails có được thiết bị expose thật không.
- [ ] Nếu thiếu rail, ghi **UNSUPPORTED**, không ghi 0 mWh.
- [ ] Không suy rằng rail power là năng lượng duy nhất của app.
- [ ] Biết khoảng thời gian của `batterystats --charged` và reset; không trộn hai scope.
- [ ] `adb shell dumpsys batterystats --reset` chỉ reset statistics, không làm pin đầy.
- [ ] Có trace markers/run IDs để nối sync/image/network với Power Profiler.
- [ ] Dùng clock monotonic cho duration; không suy latency từ clocks client/server chưa đồng bộ.
- [ ] Không giữ synchronous Trace section qua coroutine suspension.
- [ ] Ghi WorkManager starts, retries, pending outbox và completion.
- [ ] Ghi Coil image source/cache distribution, network bytes, p95 latency và image success count.
- [ ] Có chính sách bảo vệ bugreport, traces, screenshots và tài khoản test.
- [ ] Thử nghiệm kéo dài hoặc nóng máy phải tuân yêu cầu an toàn thiết bị.
- [ ] Nếu có external power meter, đã mô tả cách đo, điểm cấp nguồn và hiệu chuẩn.

### 18.3. Khi điều chỉnh sync hoặc ảnh

- [ ] Batching giữ mutation identity và backend idempotency.
- [ ] ACK xóa đúng mutation trong Room, không mất phiên bản user sửa mới.
- [ ] Retry đúng 401/409/503/timeout, không tạo storm hoặc ghi trùng.
- [ ] WorkManager constraints đúng tính khẩn: note sync khác optional prefetch.
- [ ] WorkManager unique work và reconciliation tránh lost wake-up.
- [ ] Mỗi Worker/job không bị để chạy vô hạn khi queue rỗng.
- [ ] Các ảnh hiện trên màn vẫn được ưu tiên đúng trải nghiệm.
- [ ] Dùng chung ImageLoader và cache size/TTL/account scope hợp lý.
- [ ] Ảnh thumbnail được xử lý theo kích thước phù hợp; không vô tình decode full-res.
- [ ] Không tắt cache chỉ để giảm RAM rồi tăng network/pin không kiểm soát.
- [ ] User logout không rò ảnh/ghi chú của account cũ.
- [ ] Không dùng manual wakelock/foreground service sai chính sách để né giới hạn nền.
- [ ] Có kiểm thử khi không có mạng, pin thấp, retries và process death.

### 18.4. Khi quyết định một tối ưu “đạt”

- [ ] A và B chạy **cùng công việc và chất lượng**; invalid runs tách riêng.
- [ ] Có median/paired differences, độ phân tán và số lần thử.
- [ ] Có năng lượng giảm vượt noise/uncertainty thực tế.
- [ ] Có p95 image latency, sync completion time và UX SLO đi kèm.
- [ ] Không có data-loss/duplicate-effects/auth-scope regression.
- [ ] Nếu năng lượng giảm nhưng task deferred, báo cả tuổi outbox/backlog.
- [ ] Không cộng riêng E10+E01 để thay số đo E11 nếu interaction tồn tại.
- [ ] Không so cold A với warm B như cùng điều kiện.
- [ ] Không chuyển thẳng kết quả của một thiết bị Wi-Fi sang mọi OEM/cellular user.
- [ ] Có regression suite BAT-01..BAT-20 phù hợp phần code sửa.
- [ ] Có kế hoạch field monitoring (wake locks, jank, ANR, backlog) sau release.
- [ ] Không công bố phần trăm “tiết kiệm pin” chỉ từ hai điểm battery-level %.

### 18.5. Mẫu ngắn cho quyết định PR

~~~text
Change:
  Batch notes sync + bounded thumbnail cache.

Hypothesis:
  Fewer work starts/network wakeups and less redundant decode.

Evidence:
  2×2 experiment, paired A/B runs; same device/work.
  Median A=69 mWh, B=53 mWh (illustrative only).
  100/100 ACK, 30/30 images, 0 remote duplicates.
  Image p95 and sync time measured against predeclared SLO.

Known limitations:
  ODPM rails are device-level.
  Five pairs are small, Wi-Fi cohort only.
  No mobile-data/OEM generalization yet.

Decision:
  Accept only if SLO, privacy and data integrity pass.
  Otherwise revise and remeasure.

Owner:
  Android performance QA + module engineer.
~~~

**Ghi rõ số liệu trong ví dụ là giả lập.** Kết quả của bài STEP 4 không chứng nhận một Android app có thật đã giảm pin.

## 19. Tổng kết và nguồn tham khảo

### 19.1. Cây quyết định cuối bài

~~~mermaid
flowchart TD
    A["Đồng bộ + ảnh có vẻ gây hao pin"] --> B["Xác định workload + completed work"]
    B --> C["Khóa thiết bị/mạng/cache/màn/nhiệt"]
    C --> D["E00/E10/E01/E11 hoặc paired A/B"]
    D --> E["Thu power rails/batterystats + app metrics"]
    E --> F{"Run có hợp lệ và đủ công việc?"}
    F -->|"Không"| G["Đánh dấu invalid hoặc reliability incident"]
    F -->|"Có"| H["Tính delta, interaction, median/spread"]
    H --> I["Perfetto/trace xác định cost drivers"]
    I --> J["Thử đúng một tối ưu sync/image"]
    J --> K["Đo lại cùng điều kiện"]
    K --> L{"Đạt SLO + correctness + privacy?"}
    L -->|"Không"| M["Bác bỏ/sửa tối ưu"]
    L -->|"Có"| N["Review uncertainty & release monitoring"]
~~~

### 19.2. Mười hai nguyên tắc cần nhớ

1. **Pin hao không chỉ do network bytes.** Radio wake/tail, CPU decode, GPU render, disk/cache, screen và scheduler đều đóng góp.
2. **mW là tốc độ tiêu thụ; mWh/J là năng lượng.** mAh cần voltage để xấp xỉ energy và battery % không đủ cho short-run attribution.
3. **Power Profiler/ODPM đo ở cấp thiết bị.** Tương quan với events của app không phải đo chính xác mWh của mỗi Worker.
4. **Batterystats là estimation theo hệ thống/UID.** Kiểm tra phạm vi thời gian và ROM; không gọi nó là thiết bị đo điện chính xác.
5. **Thiết kế factorial E00/E10/E01/E11** để thấy sync, ảnh và interaction; không lấy tổng đơn giản thay combined measurement.
6. **Paired A/B và lặp lại** để giảm noise của nhiệt độ, cache, mạng, pin và thứ tự trial.
7. **Chỉ so cùng công việc hữu ích:** 100/100 ACK và 30/30 ảnh, không tính job bị hoãn thành “tiết kiệm”.
8. **WorkManager constraints không thay business correctness.** Sync ghi chú và optional image prefetch có yêu cầu latency khác.
9. **Batch/retry phải idempotent.** Giảm requests không được gây duplicate remote effects hoặc làm mất outbox.
10. **Coil cache và downsampling có thể giảm network/decode work** nhưng phải đo cold/warm, peak memory, latency và bảo vệ account scope.
11. **Energy thấp nhất chưa chắc là phương án tốt nhất** nếu image p95 hoặc sync SLO bị vi phạm.
12. **Release phải tổng hợp điện năng, data correctness, UX, privacy và field metrics**, không chỉ một con số battery-level %.

### 19.3. Nguồn chính thức và tài liệu đọc thêm

1. [Android Developers — Power Profiler](https://developer.android.com/studio/profile/power-profiler) — ODPM, rails, điều kiện thiết bị và hạn chế attribution theo app.
2. [Android Developers — Profile battery usage with Batterystats and Battery Historian](https://developer.android.com/topic/performance/power/setup-battery-historian) — quy trình reset, bugreport và timeline.
3. [Android Developers — dumpsys](https://developer.android.com/tools/dumpsys) — `batterystats` theo UID, `--charged` và `--checkin`.
4. [Android Developers — Perfetto](https://developer.android.com/tools/perfetto) — thu trace hệ thống qua ADB.
5. [Android Developers — Overview of system tracing](https://developer.android.com/topic/performance/tracing) — trace scheduling, CPU and system performance.
6. [Android Developers — Optimize battery use for task scheduling APIs](https://developer.android.com/develop/background-work/background-tasks/optimize-battery) — constraints/batching, WorkManager.
7. [Android Developers — Define work requests](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work) — `CONNECTED`, `UNMETERED`, `BatteryNotLow`, retry.
8. [Android Developers — Background work restrictions](https://developer.android.com/develop/background-work/background-tasks/bg-work-restrictions) — Doze/standby/restricted apps, WorkManager.
9. [Android Developers — Optimize network access](https://developer.android.com/develop/connectivity/network-ops/network-access-optimization) — radio state/wakeups/tail time.
10. [Android Developers — Minimize the effect of regular updates](https://developer.android.com/develop/connectivity/minimize-effect-regular-updates) — combine periodic network requests.
11. [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first) — Room as source of truth và sync.
12. [Android Developers — Android vitals](https://developer.android.com/google/play/vitals) — field quality metrics, wake locks và Play Console.
13. [Android Developers — Excessive partial wake locks](https://developer.android.com/google/play/vitals/excessive-wakelock) — cách xác định metrics/threshold theo chính sách hiện hành.
14. [Android Developers — App architecture](https://developer.android.com/topic/architecture) — UI/data layers, ViewModel và repository.
15. [Coil 3 — Compose](https://coil-kt.github.io/coil/compose/) — `AsyncImage` cho Compose.
16. [Coil 3 — Image Loaders](https://coil-kt.github.io/coil/image_loaders/) — ImageLoader, memory/disk caches, singleton/reuse.
17. [Coil 3 API — Image DataSource](https://coil-kt.github.io/coil/api/coil-core/coil3.decode/-data-source/index.html) — MEMORY_CACHE/DISK/NETWORK/MEMORY.
18. [Coil 3 API — AsyncImage](https://coil-kt.github.io/coil/api/coil-compose-core/coil3.compose/-async-image.html) — callbacks, image result, content description.
19. [Android Developers — Macrobenchmark overview](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview) — đo latency/frame jank.
20. [Android Developers — Android testing](https://developer.android.com/training/testing) — unit, instrumentation và device testing.

### 19.4. Ghi chú kỹ thuật và phạm vi công việc

- Các tên `NotesSyncWorker`, `ThumbnailPrefetchWorker`, `NoteMutationEntity`, `serializeToUtf8Json`, `testImageMetrics` biểu diễn **components của ứng dụng ví dụ**, không phải classes sẵn có của Android; snippets chưa ghép thành project build-ready.
- Cần versions tương thích của AndroidX WorkManager, Room, Compose, Coil 3, Android Studio, Kotlin/AGP và network fetcher module của Coil; kiểm tra docs phù hợp phiên bản khi triển khai.
- Số 18/32/48/69 mWh, các run A/B, 540 mW, image payload và ngưỡng SLO hoàn toàn **giả lập để học và tự tính**; không quảng cáo là kết quả thực nghiệm đo pin.
- Hướng dẫn ADB trong bài **chưa được chạy**, không có thiết bị nào được đo hoặc bugreport nào được tạo trong lần soạn này.
- Bài thuộc **STEP 4**: chỉ ghi đúng Markdown được giao, và **chỉ sau full Markdown readback PASS** mới cập nhật field `status` của YAML. **Chưa chạy Gradle, kiểm thử thiết bị, đo pin thật hay Content QA chuyên môn của STEP 6.**
