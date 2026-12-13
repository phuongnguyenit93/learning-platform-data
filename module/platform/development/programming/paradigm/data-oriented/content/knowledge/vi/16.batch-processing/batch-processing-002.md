# Chọn kích thước lô theo bộ nhớ, độ trễ và chi phí gọi

Một dịch vụ học tập nhận các sự kiện tiến độ từ hàng nghìn học viên. Nếu ghi **từng sự kiện một** xuống database, mỗi lần gọi phải trả một khoản chi phí cố định: chuẩn bị câu lệnh, gửi request, nhận phản hồi hoặc đồng bộ với thiết bị lưu trữ. Nếu gom **quá nhiều sự kiện** trước khi gọi, số lần gọi giảm nhưng sự kiện đầu tiên trong lô phải chờ lâu hơn; lô cũng chiếm nhiều RAM, có thể vượt cache hoặc làm tăng độ trễ khi có lỗi.

Trong **Data Oriented Programming (DOP)**, xử lý theo lô (*batch processing*) là cách tổ chức công việc để áp dụng cùng một phép biến đổi lên những phần tử dữ liệu được biểu diễn rõ ràng. **Kích thước lô** không đơn giản là một hằng số “càng lớn càng nhanh”. Nó là quyết định cân bằng giữa:

- **Chi phí cố định mỗi lần gọi** (*fixed per-call overhead*).
- **Bộ nhớ và tập làm việc** của lô (*working set*).
- **Thời gian chờ gom đủ lô** (*fill/wait latency*).
- **Thời gian xử lý, độ trễ hàng đợi và giới hạn của hệ nhận**.
- **Tính đúng đắn**, thứ tự, khả năng retry và ràng buộc giao dịch.

Bài thuộc chương **Xử lý theo lô**, trong module **DATA_ORIENTED_PROGRAMMING**. Chúng ta sẽ xây mô hình chi phí, tính các giới hạn, triển khai một bộ gom lô Java 17 có hai ngưỡng kích thước/số byte và một ngưỡng thời gian, rồi học cách đo trên workload thật. Các nguyên tắc cũng áp dụng cho database bulk insert, hệ thống ghi log, truyền network, xử lý mảng SoA, ECS và SIMD.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao xử lý nhiều phần tử trong một lần gọi có thể giảm overhead.
2. Phân biệt **kích thước lô theo số phần tử**, **theo byte**, **theo thời gian** và **số lô đang xử lý đồng thời**.
3. Xây mô hình định lượng đơn giản cho chi phí gọi, throughput và thời gian chờ gom lô.
4. Tính **giới hạn kích thước lô theo ngân sách bộ nhớ** và số lô in-flight.
5. Giải thích sự đánh đổi giữa throughput trung bình và độ trễ P95/P99.
6. Thiết kế cơ chế flush theo số lượng, byte, thời gian, cùng backpressure khi downstream chậm.
7. Viết Java 17 minh họa bộ gom lô có giới hạn và kiểm tra kết quả phát lô.
8. Nhận diện tác động của locality, SoA, ECS, SIMD, GC, retry, ordering và giao dịch.
9. Đề xuất quy trình benchmark và chọn kích thước lô phù hợp với SLA thực tế.

## 2. Batch processing thực sự là gì?

Giả sử có 10.000 sự kiện cần lưu:

**Xử lý từng phần tử:**

```text
event 1   -> call -> response
event 2   -> call -> response
...
event 10000 -> call -> response

Số lần gọi: 10.000
```

**Xử lý theo lô 100 sự kiện:**

```text
events 1..100   -> batch call -> response
events 101..200 -> batch call -> response
...
events 9901..10000 -> batch call -> response

Số lần gọi: 100
```

Nếu mỗi call có overhead không phụ thuộc số sự kiện, số call ít hơn có thể giúp tiết kiệm đáng kể. Nhưng cách gọi theo lô chỉ có lợi khi **API đích thực sự hỗ trợ xử lý theo lô** và phần việc cố định có thể được chia sẻ. Một vòng Java gom 100 phần tử rồi vẫn gọi database 100 lần bên trong chưa chắc giảm được overhead network.

### 2.1. Ba vị trí có thể batching

| Nơi batching | Ví dụ | Khoản chi phí có thể giảm |
| --- | --- | --- |
| Phía ứng dụng | Quét mảng primitive 256 phần tử một lượt | Điều phối vòng, tạo công việc, truy cập dữ liệu |
| Ranh giới API/I/O | Gửi 200 sự kiện trong một request | Request/response, network round trip, setup |
| Phía lưu trữ | Bulk insert hoặc write batch | Chi phí giao dịch/chuẩn bị, tối ưu ghi |

Không nên đồng nhất chúng. Batch ở tầng ứng dụng không đảm bảo backend sẽ xử lý bằng một thao tác nguyên tử, và batch ở backend không đảm bảo JVM tự vector hóa.

### 2.2. Kích thước lô là “bao nhiêu”?

Có nhiều đại lượng:

- **Item count:** tối đa 100 record/lô.
- **Payload bytes:** tối đa 2 MiB nội dung/lô.
- **Max wait:** phần tử đầu tiên không chờ gom quá 50 ms trước khi được đề nghị flush.
- **In-flight batches:** tối đa 4 lô đã chuyển cho downstream nhưng chưa hoàn tất.
- **In-flight items/bytes:** lượng dữ liệu đang bị giữ đồng thời bên ngoài bộ gom.

Một lô 100 bản ghi 100 byte rất khác một lô 100 bản ghi 5 MiB. Vì vậy chính sách “100 record/lô” thường cần kèm **giới hạn byte**.

## 3. Chi phí cố định và chi phí theo phần tử

Dùng mô hình đơn giản:

\[
T_{\text{batch}}(B) = F + Bc
\]

Trong đó:

- \(B\): số phần tử trong một lô.
- \(F\): chi phí cố định của **một lần gọi**.
- \(c\): chi phí xử lý trung bình **một phần tử** trong mô hình tuyến tính.

Nếu không có queueing hay tranh chấp, chi phí trung bình trên một phần tử:

\[
T_{\text{item}}(B)=\frac{F}{B}+c
\]

Khi \(B\) tăng, phần \(F/B\) nhỏ đi. Đó là nguyên nhân cơ bản làm batching có thể tăng throughput.

### 3.1. Ví dụ số

Giả sử một lời gọi tốn **0,8 ms cố định** và xử lý mỗi sự kiện tốn **0,04 ms**. Đây chỉ là con số giả định để luyện cách tính.

| Batch size \(B\) | Tổng thời gian 1 batch | Chi phí trung bình/item |
| ---: | ---: | ---: |
| 1 | 0,84 ms | 0,840 ms |
| 4 | 0,96 ms | 0,240 ms |
| 16 | 1,44 ms | 0,090 ms |
| 64 | 3,36 ms | 0,0525 ms |
| 256 | 11,04 ms | 0,043125 ms |

Quan sát:

- Từ 1 lên 16 phần tử: tiết kiệm overhead rất nhiều.
- Từ 64 lên 256: chi phí/item vẫn giảm, nhưng lợi ích biên nhỏ hơn.
- **Tổng thời gian một lô** tăng khi lô lớn; sự kiện bên trong có thể chờ xử lý lâu hơn.
- Bảng chưa tính chờ gom, hàng đợi, lỗi, giới hạn payload, cache hoặc GC.

### 3.2. Throughput lý tưởng của một worker

Nếu worker xử lý tuần tự và luôn có đủ dữ liệu:

\[
\mu(B)=\frac{B}{F+Bc}
\]

Đơn vị là item trên đơn vị thời gian của \(F\) và \(c\). Với số đo mili-giây:

\[
\mu_{\mathrm{items/s}}(B)
=\frac{1000B}{F_{\mathrm{ms}}+Bc_{\mathrm{ms}}}
\]

Đây là **năng lực phục vụ lý tưởng của mô hình**, không phải throughput chắc chắn của hệ thống thật. Nếu database nghẽn, network giới hạn payload hoặc xuất hiện lock contention, chi phí \(c\) không còn ổn định.

### 3.3. Khi mô hình tuyến tính không còn đúng

Với \(B\) lớn, một mô hình thực tế hơn có thể là:

\[
T_{\text{batch}}(B)=F+Bc+P_{\text{memory}}(B)
+P_{\text{contention}}(B)+P_{\text{other}}(B)
\]

Các khoản phạt có thể tăng do:

- Working set không còn phù hợp với cache.
- Tạo object trung gian, copy buffer và garbage collection.
- Server phải parse/validate payload lớn hoặc giữ transaction lâu.
- Một lô quá lớn chặn những request khác.
- Thời gian retry sau lỗi cao hơn.
- Backend tự chia nhỏ lô, khiến overhead cố định xuất hiện lại.

**Không suy rằng chi phí mỗi item luôn giảm khi tăng \(B\).** Cần đo đường cong thực nghiệm.

## 4. Độ trễ của batching gồm nhiều thành phần

Độ trễ end-to-end của một sự kiện có thể được hình dung:

\[
L_{\text{end-to-end}}=
L_{\text{wait-for-batch}}+
L_{\text{queue}}+
L_{\text{service}}+
L_{\text{downstream}}
\]

Đây là mô hình phân rã khái niệm; các bước có thể chồng lấn trong pipeline không đồng bộ. Điều quan trọng là **giảm thời gian service/item chưa chắc giảm độ trễ một sự kiện** nếu phải chờ gom lô lâu.

### 4.1. Chờ gom lô khi đầu vào đều đặn

Giả sử sự kiện đến đều với tốc độ \(\lambda\) sự kiện/giây, cứ \(1/\lambda\) giây có một sự kiện. Một bộ gom flush ngay khi có đủ \(B\) phần tử, không có timeout.

Sự kiện đầu phải chờ khoảng:

\[
W_{\text{first}}=\frac{B-1}{\lambda}
\]

Sự kiện cuối gần như không phải chờ gom. Thời gian chờ trung bình khi các sự kiện đều đặn:

\[
\overline{W}_{\text{fill}}\approx
\frac{B-1}{2\lambda}
\]

Các công thức này mô tả **dòng đến đều và flush theo số lượng**, không phải dự đoán đúng độ trễ P99 cho một dòng sự kiện ngẫu nhiên, bursty hoặc có những khoảng lặng dài.

### 4.2. Ví dụ 200 sự kiện/giây

Dòng đến đều cứ 5 ms có một sự kiện.

| B | Sự kiện đầu chờ gần đúng | Chờ trung bình trước flush |
| ---: | ---: | ---: |
| 1 | 0 ms | 0 ms |
| 4 | 15 ms | 7,5 ms |
| 16 | 75 ms | 37,5 ms |
| 64 | 315 ms | 157,5 ms |
| 128 | 635 ms | 317,5 ms |

Nếu SLA end-to-end là **120 ms**, batch size 64 có thể không phù hợp với dòng đến đều 200/s **nếu chỉ flush theo số lượng**. Dù chi phí gọi trên mỗi item thấp, sự kiện đầu đã chờ 315 ms chỉ để gom lô.

### 4.3. Arrival rate không phải hằng số

Thực tế có lúc 2.000 sự kiện/giây, có lúc chỉ 2 sự kiện/giây. Nếu chỉ flush khi đủ 100 sự kiện, một lô lúc tải thấp có thể giữ sự kiện rất lâu.

**Giải pháp phổ biến:** dùng **ngưỡng thời gian** bên cạnh giới hạn số lượng/byte. Không đợi bằng mọi giá để đạt batch size lý tưởng.

## 5. Flush theo ba điều kiện: count, bytes và max wait

Một chính sách điển hình:

```text
Flush khi xảy ra điều kiện đầu tiên trong:

  bufferedItems >= maxItems
  bufferedBytes >= maxBytes
  oldestItemAge >= maxWait

Ngoài ra:
  flush trước khi thêm nếu item mới sẽ vượt maxBytes.
  flush khi đóng nguồn hoặc kết thúc một phiên xử lý.
```

Ba điều kiện giải quyết các bài toán khác nhau:

| Điều kiện | Mục tiêu |
| --- | --- |
| `maxItems` | Giới hạn số record; giảm overhead mà không tích lũy vô hạn |
| `maxBytes` | Giới hạn payload/working set, tránh một số record lớn gây quá tải |
| `maxWait` | Giới hạn thời gian chờ gom ở tải thấp |
| `flush on close` | Không làm mất tail batch khi nguồn dừng |
| `backpressure` | Ngăn queue/in-flight tiếp tục phình khi downstream chậm |

### 5.1. Timeout không phải SLA end-to-end

Nếu `maxWait=80 ms`, điều đó chỉ giới hạn **thời gian trước khi bắt đầu flush** trong điều kiện timer được kích hoạt đúng hạn. Sau đó còn:

- Lịch chạy timer có thể chậm.
- Queue chờ worker.
- Truyền network và xử lý downstream.
- Retry nếu có lỗi.
- Khả năng một lô lớn đang được xử lý và chặn lô mới.

Vì vậy cần dành ngân sách cho toàn bộ đường đi:

```text
SLA end-to-end:          120 ms
Ngân sách chờ gom:        40 ms
Ngân sách queue:          20 ms
Ngân sách xử lý:          40 ms
Dự phòng biến động:       20 ms
```

Các số chỉ là minh họa. Nếu downstream có P99 service time 90 ms, không thể “cứ đặt timeout 100 ms” rồi mong P99 end-to-end dưới 120 ms.

### 5.2. Ước lượng batch size từ tốc độ đến

Với tốc độ đến tương đối ổn định \(\lambda\) và max wait \(\tau\) giây, số sự kiện có thể tới trong thời gian chờ xấp xỉ:

\[
B_{\text{time}}\approx 1+\lambda\tau
\]

Với 200 sự kiện/s và \(\tau=0{,}08\) s:

```text
1 + 200 * 0,08 = khoảng 17 sự kiện
```

Đây là **ước lượng mức đầy lô**, không phải cam kết. Trên thực tế, timer, burst, jitter và cách tính thời điểm đến khiến lô có thể nhỏ hoặc lớn hơn.

Nếu `maxItems=256` nhưng timeout thường cắt ở 17 item, lô thực tế sẽ gần 17 hơn là 256 trong chế độ tải đó. Đó có thể là hành vi **đúng theo mục tiêu độ trễ**, không phải batching bị lỗi.

## 6. Bộ nhớ là ràng buộc cứng

Một lô chiếm bộ nhớ cho nhiều thành phần:

- Dữ liệu đầu vào/payload.
- Tham chiếu và metadata của collection.
- Buffer giải mã, serialize hoặc copy tạm.
- Kết quả trung gian và đầu ra.
- Index/phép nhóm, state tổng hợp.
- Dữ liệu của các lô đang chờ hoặc đang xử lý đồng thời.

Vì vậy **`maxBytes` của payload không nhất thiết bằng mức RAM mà một lô chiếm**.

### 6.1. Ước lượng giới hạn theo byte

Giả sử:

- \(M\): ngân sách RAM dành cho toàn pipeline batching.
- \(M_0\): phần cố định dành cho runtime, queue và các cấu trúc khác.
- \(m\): số byte trung bình *thực sự bị giữ* cho một item, gồm overhead cần thiết.
- \(I\): số lô in-flight tối đa, cùng kích thước \(B\).
- \(M_{\text{temp}}\): buffer tạm/đầu ra phát sinh trong các lần xử lý đồng thời.

Một giới hạn đơn giản:

\[
I\,B\,m+M_0+M_{\text{temp}}\le M
\]

Suy ra:

\[
B\le \left\lfloor
\frac{M-M_0-M_{\text{temp}}}{I\,m}
\right\rfloor
\]

Đây chỉ là upper bound trong một mô hình đồng nhất. Nếu item lớn nhỏ khác nhau, số byte cần được theo dõi **trên dữ liệu thực**, không dùng một giá trị trung bình làm giới hạn an toàn duy nhất.

### 6.2. Ví dụ ngân sách

Giả sử phần ngân sách dành riêng cho payload cùng các buffer gắn trực tiếp với item là **16 MiB**; có tối đa **4 lô in-flight**; mức giữ bộ nhớ đã ước lượng là **2 KiB/item**.

```text
16 MiB = 16 * 1024 * 1024 byte
2 KiB  = 2 * 1024 byte

B <= 16 MiB / (4 * 2 KiB)
B <= 2048 item/lô
```

Số 2048 là **trần lý thuyết từ ngân sách giả định**, không phải lựa chọn khuyến nghị. Vẫn phải xét giới hạn API, SLA, thời gian chờ, kích thước cache và độ lệch của payload. Nếu có nhiều queue và bản sao tạm, ngân sách thực có thể cho phép ít hơn.

### 6.3. Không dùng trung bình để bảo vệ bộ nhớ

Một nguồn có 99% item nhỏ 100 byte và 1% item 10 MiB. Trung bình có thể đánh lừa: một batch 100 item có thể chứa nhiều item rất lớn cùng lúc.

Nên có:

- `maxItems` và `maxBytes` cùng lúc.
- Giới hạn **kích thước một item**; item vượt giới hạn cần chính sách reject hoặc chuyển sang đường xử lý riêng.
- Giới hạn queue/in-flight theo **byte**, không chỉ count.
- Theo dõi payload P95/P99, đỉnh cấp phát và số buffer sống.
- Backpressure hoặc spill to disk nếu thiết kế cho phép; không tự động mở rộng heap vô hạn.

## 7. Cache locality: có một “điểm ngọt” khác ngoài RAM

Một batch có thể vừa heap nhưng vượt vùng cache có ích cho kernel.

Ví dụ xử lý SoA:

```text
xs[]    : double[B]
ys[]    : double[B]
vxs[]   : double[B]
vys[]   : double[B]
```

Nếu một kernel đọc/ghi bốn cột `double`, chỉ tính giá trị nguyên thủy đã có khoảng:

\[
W_{\text{raw}}=4\times8\times B=32B\ \text{byte}
\]

Với \(B=4096\), phần tử của bốn cột chiếm khoảng 128 KiB. Nhưng số byte thực sự liên quan tới cache còn phụ thuộc mảng đầu ra, metadata, căn chỉnh, cache line, những dữ liệu khác, nhiều luồng và cách thực thi. Đây **không phải** công thức chính xác cho cache miss.

### 7.1. Batch size và tile size không nhất thiết bằng nhau

Một API có thể nhận **10.000 record/lần** để giảm overhead network, nhưng CPU bên trong xử lý chúng theo **tile 128 hoặc 256 phần tử** để giữ working set nhỏ:

```text
Network batch: 10.000 events
      |
      +--> tile 0..127   -> kernel
      +--> tile 128..255 -> kernel
      +--> ...
```

Đừng dùng một biến `batchSize` duy nhất cho mọi tầng nếu chúng có mục tiêu khác nhau:

- **Transport batch:** giảm số call.
- **Storage batch:** tối ưu transaction/write.
- **Compute tile:** tối ưu cache, vectorization và lịch xử lý.
- **UI refresh batch:** giới hạn độ trễ người dùng nhìn thấy.

Một transport batch lớn có thể cùng tồn tại với compute tiles nhỏ.

## 8. Số lô in-flight và hàng đợi

Nếu một worker xử lý chậm hơn tốc độ đến, dữ liệu sẽ tích lũy.

Ký hiệu:

- \(\lambda\): tốc độ sự kiện đến (item/s).
- \(\mu\): tốc độ phục vụ bền vững của pipeline (item/s).

Khi \(\lambda > \mu\) liên tục, hàng đợi có xu hướng tăng theo thời gian **bất kể batch size đang là bao nhiêu**, trừ khi hệ có cơ chế hạn chế/từ chối đầu vào hoặc bổ sung năng lực xử lý.

### 8.1. Vì sao tăng batch size không chữa được mọi overload?

Tăng \(B\) có thể giảm overhead gọi và tăng \(\mu\) đến một mức nào đó. Nhưng:

- Downstream có thể đang bị giới hạn I/O hoặc lock.
- Số worker song song quá lớn có thể làm database tranh chấp.
- Lô quá lớn có thể tăng thời gian giữ transaction.
- Bộ nhớ cho queue và các lô chờ vẫn tăng nếu producer không bị giới hạn.

**Backpressure** là chính sách quan trọng: khi downstream không tiếp nhận kịp, producer phải chờ, giảm tốc, hoặc hệ phải áp dụng quy tắc từ chối/spill được công bố. **Không giữ queue vô hạn** chỉ để đảm bảo mọi request sẽ được xử lý ngay.

### 8.2. Các loại giới hạn khác nhau

```text
maxItemsPerBatch = 200
maxBytesPerBatch = 2 MiB
maxInFlight      = 4 batches
maxQueuedBytes   = 16 MiB
maxWait          = 40 ms
```

Giới hạn thứ nhất và thứ hai bảo vệ một batch. `maxInFlight` và `maxQueuedBytes` bảo vệ **tổng pipeline**. `maxWait` bảo vệ một phần độ trễ trước flush.

Hệ xử lý đồng thời cần thêm quy tắc thứ tự/ordering và an toàn dữ liệu; các ngưỡng không tự làm thread-safe.

## 9. Chính sách chọn batch size theo nhu cầu

Một phương án thiết thực thường là **ba ngưỡng phối hợp**:

```text
B_count = max item count từ benchmark
B_bytes = max bytes từ API và memory budget
T_wait  = max thời gian chờ gom

Flush khi đạt count, bytes hoặc timeout;
Flush trước khi append item làm vượt byte budget.
```

### 9.1. Chọn giới hạn theo thứ tự nào?

1. **Bắt đầu bằng hợp đồng:** API đích cho phép bao nhiêu byte/item? SLA P99 end-to-end bao nhiêu?
2. **Đặt giới hạn cứng:** max item size, max batch bytes, số lô in-flight, queue capacity.
3. **Ước lượng ngân sách latency:** chừa thời gian cho queue, service, downstream, retry.
4. **Đo fixed overhead \(F\)** và chi phí theo item trên các batch size ứng viên.
5. **Chọn dải batch** đạt throughput mục tiêu mà không vi phạm độ trễ và bộ nhớ.
6. **Bổ sung maxWait** để tail batch không bị giữ ở tải thấp.
7. **Đo lại toàn pipeline** khi có burst, lỗi, nhiều consumer và GC.

Không cần ngay lập tức chọn một con số “toàn cục tối ưu”. Có thể chọn vài ứng viên như 8, 16, 32, 64, 128, 256 rồi thu hẹp bằng benchmark.

### 9.2. Bảng quyết định

| Tình huống | Điều chỉnh đáng thử | Không được bỏ qua |
| --- | --- | --- |
| Overhead một call rất lớn | Tăng `maxItems` nếu còn ngân sách | SLA chờ gom và max bytes |
| Tải thấp, tail batch chờ lâu | Giảm `maxWait` | Nhiều lô nhỏ hơn |
| Payload biến thiên mạnh | Dùng byte cap và per-item cap | RAM thực và serialization |
| GC cao do copy batch | Tái sử dụng buffer/giảm bản sao có kiểm soát | Ownership, không để reader giữ buffer tái sử dụng |
| Queue tăng liên tục | Backpressure, thêm năng lực xử lý | Chỉ tăng B có thể không đủ |
| P99 tăng khi B lớn | Giảm B/maxWait, quan sát queue | Service time và retry |
| Kernel mất locality | Chia lô thành compute tiles | Không nhất thiết giảm transport batch |
| Nhiều entity cùng loại | Nhóm theo processing key | Chi phí nhóm, thứ tự nghiệp vụ |

## 10. Java 17: bộ gom lô có giới hạn count/bytes/time

Ví dụ sau được thiết kế để minh họa **hợp đồng flush** một cách có thể chạy và kiểm tra xác định. Nó có:

- `BatchPolicy(maxItems, maxBytes, maxWaitNanos)`.
- `Batcher<T>` chung cho nhiều kiểu item.
- `ToLongFunction<T>` ước lượng byte mỗi item.
- `Consumer<List<T>>` nhận batch đã hoàn thành.
- `LongSupplier` cung cấp thời gian đơn điệu để **test bằng đồng hồ giả**.
- Flush khi đạt số item, byte, timeout hoặc đóng nguồn.
- Giữ pending batch nếu sink ném exception; caller quyết định retry theo hợp đồng.

**Phạm vi:** bộ gom này **đơn luồng**, sink xử lý **đồng bộ** và caller phải gọi `tick()` để phát hiện timeout khi không có item mới. Đây **không phải** implementation mạng bất đồng bộ hay cơ chế exactly-once.

Lưu thành `BatchSizingDemo.java`; chạy trên Java 17 trở lên.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import java.util.function.Consumer;
import java.util.function.LongSupplier;
import java.util.function.ToLongFunction;

public final class BatchSizingDemo {
    private BatchSizingDemo() {}

    public record Event(long id, int payloadBytes) {
        public Event {
            if (id <= 0 || payloadBytes <= 0) {
                throw new IllegalArgumentException(
                        "ID và payloadBytes phải dương"
                );
            }
        }
    }

    public record BatchPolicy(
            int maxItems, long maxBytes, long maxWaitNanos
    ) {
        public BatchPolicy {
            if (maxItems <= 0 || maxBytes <= 0
                    || maxWaitNanos <= 0) {
                throw new IllegalArgumentException(
                        "Các giới hạn phải dương"
                );
            }
        }
    }

    public static final class Batcher<T> {
        private final BatchPolicy policy;
        private final ToLongFunction<T> estimateBytes;
        private final Consumer<List<T>> sink;
        private final LongSupplier clock;

        private final List<T> pending = new ArrayList<>();
        private long pendingBytes;
        private long firstPendingAtNanos;

        public Batcher(
                BatchPolicy policy,
                ToLongFunction<T> estimateBytes,
                Consumer<List<T>> sink,
                LongSupplier clock
        ) {
            this.policy = Objects.requireNonNull(
                    policy, "policy"
            );
            this.estimateBytes = Objects.requireNonNull(
                    estimateBytes, "estimateBytes"
            );
            this.sink = Objects.requireNonNull(sink, "sink");
            this.clock = Objects.requireNonNull(clock, "clock");
        }

        public void add(T item) {
            Objects.requireNonNull(item, "item");
            long itemBytes = estimateBytes.applyAsLong(item);

            if (itemBytes <= 0
                    || itemBytes > policy.maxBytes()) {
                throw new IllegalArgumentException(
                        "Item vượt giới hạn byte của lô"
                );
            }

            long now = clock.getAsLong();
            flushExpired(now);

            // Flush trước khi item mới làm vượt byte cap.
            if (!pending.isEmpty()
                    && itemBytes > policy.maxBytes()
                            - pendingBytes) {
                flush();
            }

            if (pending.isEmpty()) {
                firstPendingAtNanos = now;
            }

            pending.add(item);
            // Không overflow: itemBytes <= maxBytes - pendingBytes.
            pendingBytes += itemBytes;

            if (pending.size() >= policy.maxItems()
                    || pendingBytes >= policy.maxBytes()) {
                flush();
            }
        }

        // Caller/timer phải gọi dù không có item mới.
        public void tick() {
            flushExpired(clock.getAsLong());
        }

        private void flushExpired(long now) {
            if (!pending.isEmpty()
                    && now - firstPendingAtNanos
                            >= policy.maxWaitNanos()) {
                flush();
            }
        }

        public void flush() {
            if (pending.isEmpty()) return;

            // Copy cấu trúc list; item được tham chiếu.
            List<T> batch = List.copyOf(pending);

            // Nếu sink ném exception, pending chưa bị xóa.
            sink.accept(batch);

            pending.clear();
            pendingBytes = 0L;
        }

        public void close() {
            flush();
        }

        public int pendingItems() {
            return pending.size();
        }

        public long pendingBytes() {
            return pendingBytes;
        }
    }

    public static void main(String[] args) {
        AtomicLong nowNanos = new AtomicLong(0L);
        BatchPolicy policy = new BatchPolicy(
                3,
                10L,
                TimeUnit.MILLISECONDS.toNanos(100)
        );

        List<List<Event>> sent = new ArrayList<>();

        Batcher<Event> batcher = new Batcher<>(
                policy,
                Event::payloadBytes,
                sent::add,
                nowNanos::get
        );

        batcher.add(new Event(101, 4));
        batcher.add(new Event(102, 3));
        batcher.add(new Event(103, 2));
        // Đủ 3 items => flush [101,102,103].

        batcher.add(new Event(104, 5));
        batcher.add(new Event(105, 6));
        // 5 + 6 > 10 bytes => flush [104], giữ [105].

        nowNanos.addAndGet(
                TimeUnit.MILLISECONDS.toNanos(101)
        );
        batcher.tick(); // Flush [105] vì timeout.
        batcher.close(); // Không còn dữ liệu nên không gửi thêm.

        List<Integer> sizes = sent.stream()
                .map(List::size)
                .toList();

        if (!sizes.equals(List.of(3, 1, 1))) {
            throw new AssertionError("Sai cách chia lô: " + sizes);
        }

        int totalItems = sent.stream()
                .mapToInt(List::size)
                .sum();

        if (totalItems != 5 || batcher.pendingItems() != 0) {
            throw new AssertionError("Mất hoặc tồn item");
        }

        System.out.println("Kích thước từng lô: " + sizes);
        System.out.println("Tổng item: " + totalItems);
    }
}
```

Đầu ra mong đợi:

```text
Kích thước từng lô: [3, 1, 1]
Tổng item: 5
```

### 10.1. Đọc luồng sự kiện của ví dụ

| Sự kiện | Trạng thái | Lý do flush |
| --- | --- | --- |
| 101 (4 byte) | Pending 1 item/4 byte | Chưa đạt ngưỡng |
| 102 (3 byte) | Pending 2 item/7 byte | Chưa đạt ngưỡng |
| 103 (2 byte) | Pending 3 item/9 byte | Đủ `maxItems=3` |
| 104 (5 byte) | Pending 1 item/5 byte | Chưa đạt ngưỡng |
| 105 (6 byte) | Flush 104, giữ 105 | Nếu thêm sẽ vượt `maxBytes=10` |
| `tick()` sau 101 ms | Flush 105 | Quá `maxWait=100 ms` |

**Điểm quan trọng:** batch cuối không được bỏ quên khi nguồn dừng. `close()` gửi phần còn lại; nó không tạo một batch rỗng.

### 10.2. Giới hạn mô hình byte

`Event.payloadBytes()` là **ước lượng payload** do application khai báo, không đo số byte heap thực sự của object. Mỗi `Event` còn có header object và các tham chiếu trong `ArrayList`, còn `List.copyOf` có thể tạo vùng lưu mới cho các tham chiếu.

Trong sản phẩm, `estimateBytes` phải phản ánh **những buffer thực sự bị giữ**, gồm serialization, decoder, output và những bản sao. Nếu đối tượng payload mutable thay đổi kích thước sau khi được thêm, ước lượng có thể lỗi thời.

### 10.3. Tại sao dùng `maxBytes - pendingBytes`?

Khi kiểm tra:

```java
itemBytes > policy.maxBytes() - pendingBytes
```

ta tránh phép cộng `pendingBytes + itemBytes` có khả năng overflow kiểu `long` khi các giá trị bất thường rất lớn. Bất biến là `0 <= pendingBytes <= maxBytes` và item hợp lệ có `0 < itemBytes <= maxBytes`; do đó phép trừ không âm.

### 10.4. Timeout cần một cơ chế kích hoạt

`tick()` được gọi bằng đồng hồ giả để test. Nếu không có item mới và caller **không gọi `tick()`**, batch sẽ nằm chờ mãi dù `maxWait` đã qua. Trong một ứng dụng thật, phải có scheduler hoặc event loop kích hoạt timeout với độ chính xác phù hợp.

Một sink đồng bộ cũng có thể chặn quá lâu, khiến timer không chạy đúng hạn nếu dùng cùng một luồng. Khi đó cần thiết kế hệ xử lý riêng cho timer/producer/consumer với đồng bộ và backpressure phù hợp.

### 10.5. Sink lỗi, retry và trùng lặp

Trong `flush()`:

```java
sink.accept(batch);
pending.clear();
```

Nếu sink ném exception, pending vẫn còn để caller có thể retry. Nhưng backend **có thể đã nhận/xử lý một phần batch trước khi ném lỗi**. Gửi lại nguyên batch có thể tạo dữ liệu trùng nếu không có:

- ID idempotency cho từng event hoặc từng batch.
- Transaction hay write semantics ở phía nhận.
- Cơ chế xác nhận những phần tử đã được commit.
- Chính sách dead-letter cho item không thể xử lý.
- Quy tắc retry có backoff và giới hạn.

**`List.copyOf` chỉ bảo vệ danh sách khỏi sửa qua API; không deep-copy item mutable.** Ví dụ dùng record `Event` chỉ chứa giá trị primitive để batch ổn định. Nếu item chứa mảng byte mutable, cần quyền sở hữu hoặc defensive copy để tránh payload đổi trong lúc gửi.

## 11. Khi dùng bất đồng bộ, phải giới hạn hàng đợi

Ví dụ trên gọi sink đồng bộ: nếu sink chậm, producer bị chặn ngay tại `flush()`. Đây là một dạng backpressure đơn giản nhưng không phù hợp mọi hệ.

Một thiết kế bất đồng bộ có thể gồm:

```text
Producer
   |
   v
Batcher với maxItems/maxBytes/maxWait
   |
   v
Bounded queue (maxQueuedBytes)
   |
   v
Worker pool (maxInFlight)
   |
   v
Database/network sink
```

Phải giới hạn **tổng RAM đang bị giữ**:

```text
MemoryLive ≈ memory pending
           + memory queued
           + memory in-flight
           + temporary send/parse buffers
```

Nếu queue đầy, lựa chọn rõ ràng:

- Block hoặc giảm tốc producer.
- Từ chối request với thông báo có thể retry.
- Ghi tạm xuống disk nếu có thiết kế khôi phục.
- Drop chỉ khi nghiệp vụ cho phép và có thống kê mất dữ liệu.

**Đừng lặng lẽ drop sự kiện tiến độ học tập quan trọng** vì queue đầy. Bài toán correctness và khả năng khôi phục quan trọng ngang hiệu năng.

### 11.1. Độ trễ hàng đợi có thể lớn hơn thời gian service

Batch lớn có thể giảm số call, nhưng một worker xử lý lô 10.000 item mất 200 ms sẽ chặn những lô nhỏ chờ phía sau. Trong hệ có thứ tự bắt buộc, batching quá lớn gây **head-of-line blocking**.

Có thể dùng batch vừa, chia theo partition key hoặc nhiều worker, nhưng phải cân nhắc:

- Đúng thứ tự theo từng học viên/course.
- Tính kết hợp và thứ tự của phép reduce.
- Transaction boundary.
- Tranh chấp write lock trên database.
- Kiểm soát in-flight và sử dụng RAM.

## 12. Quan hệ giữa batching, latency và throughput

**Throughput** là lượng item xử lý được trong một khoảng thời gian. **Latency** là thời gian một item mất từ lúc vào đến khi được xác nhận. Hai đại lượng có liên quan nhưng không thể thay thế cho nhau.

Ví dụ với tải đầu vào thấp:

```text
Mỗi giây chỉ có 2 event
maxItems = 100
không có timeout
```

Khi đó bộ gom cần gần 50 giây để đạt đủ 100 event trong dòng đến đều, nếu không có flush khác. Hệ có thể rất hiệu quả về overhead/call khi đủ lô nhưng vô dụng cho một dashboard đòi cập nhật trong 1 giây.

Ở tải cao:

```text
Mỗi giây có 20.000 event
maxItems = 100
```

Lô có thể đầy sau khoảng vài mili-giây; cùng `maxItems` có hành vi latency hoàn toàn khác.

**Không chọn batch size mà bỏ qua tốc độ đến, biến động tải và phân vị độ trễ.**

### 12.1. P99 khác trung bình

Một phương án có thể giảm thời gian trung bình nhưng tăng độ trễ P99 do:

- Lô rất lớn thỉnh thoảng bị GC.
- Một số payload bất thường làm server parse lâu.
- Retry cả lô khi có một item lỗi.
- Queue tràn trong giờ cao điểm.
- Timer flush bị chậm dưới contention.

Khi SLA ràng buộc P99, cần xem phân phối latency end-to-end, không chỉ throughput và average batch size.

## 13. Xử lý theo nhóm và ranh giới nghiệp vụ

Một batch có thể gồm các item **không được phép trộn**:

- Sự kiện của các tenant khác nhau cần phân quyền riêng.
- Lệnh ghi vào hai database/partition có transaction boundary khác nhau.
- Các thao tác bắt buộc giữ thứ tự cho cùng học viên.
- Lệnh có ưu tiên hoặc thời hạn khác nhau.
- Dữ liệu có kích thước rất khác nhau, khiến item lớn gây chậm cả lô.

Có thể phân lô theo:

```text
partitionKey = tenantId hoặc courseId hoặc learnerId
```

Nhưng chọn key phải xuất phát từ hợp đồng:

- **Ordering:** cùng một key có cần xử lý tuần tự không?
- **Isolation:** các tenant có được gộp trong một request không?
- **Fairness:** một tenant bận có được chiếm toàn bộ queue không?
- **Load balance:** một partition quá nóng có thể trở thành bottleneck.

Batching không cho phép tự ý đảo các lệnh có phụ thuộc. Ví dụ ghi danh rồi hủy ghi danh có thể cho kết quả khác nếu đảo thứ tự.

## 14. Partial failure: một item lỗi trong lô

Giả sử batch gồm 100 sự kiện; 99 sự kiện hợp lệ, một sự kiện vi phạm schema.

Các API có hành vi khác nhau:

| Semantics | Hành vi | Cần chuẩn bị |
| --- | --- | --- |
| All-or-nothing | Cả batch rollback nếu một item lỗi | Transaction và kiểm tra trước |
| Partial success | API trả kết quả riêng cho từng item | Retry đúng subset, giữ mapping |
| Best-effort | Một số item được chấp nhận, không có bảo đảm mạnh | Hợp đồng rõ và cơ chế đối soát |
| At-least-once delivery | Một item có thể được gửi lại | Idempotency/dedup |
| Exactly-once effect | Không tạo tác động trùng theo hợp đồng | Transaction/idempotency bên nhận; không chỉ batcher |

### 14.1. Một batch nguyên tử không suy ra từ việc gửi một request

Một HTTP request có 100 item **không tự tạo transaction database**. Nếu server ghi 40 item rồi trả lỗi, caller phải hiểu liệu có thể retry mà không nhân đôi 40 item đó.

Nếu hệ thống cần “một sự kiện tiến độ chỉ được tính một lần”, định danh sự kiện và kiểm tra idempotency ở **điểm commit** thường quan trọng hơn batch size.

### 14.2. Batch size lớn tăng vùng ảnh hưởng khi lỗi

Retry một lô 10.000 item có thể tốn nhiều bộ nhớ, CPU và network hơn retry lô 100 item. Ngược lại, lô rất nhỏ tạo nhiều call. Vì thế **tỷ lệ lỗi và độ hạt retry** cũng là biến chọn kích thước lô.

## 15. Chọn kích thước lô trong xử lý SoA và SIMD

Giả sử mô phỏng có các cột:

```text
xs[], ys[], vxs[], vys[]
```

Một lượt cập nhật:

```java
for (int i = 0; i < count; i++) {
    xs[i] += vxs[i] * dt;
    ys[i] += vys[i] * dt;
}
```

Cách bố trí mảng liên tiếp có thể thuận lợi cho cache và vectorization, nhưng số lượng item trong **batch I/O** không nhất thiết bằng **tile** CPU.

### 15.1. Chia tile trong một batch lớn

```java
int tileSize = 256;

for (int start = 0; start < count; start += tileSize) {
    int end = Math.min(start + tileSize, count);

    for (int i = start; i < end; i++) {
        xs[i] += vxs[i] * dt;
        ys[i] += vys[i] * dt;
    }
}
```

Việc chia tile này không tự làm nhanh hơn vòng lặp đơn: một số compiler/CPU có thể xử lý vòng tuyến tính rất tốt. Lợi ích đáng thử xuất hiện khi mỗi tile cho phép tái sử dụng nhiều dữ liệu, kết hợp nhiều kernel, hoặc giữ working set vừa cache.

Nếu `count` hoặc `tileSize` gần giới hạn `int`, biểu thức `start + tileSize` có thể overflow. Trong hệ sản xuất cần giới hạn chiều dài mảng/giá trị cấu hình hoặc dùng phép tính an toàn; ví dụ trên giả định `count` là kích thước mảng thực tế trong giới hạn Java và `tileSize=256`.

### 15.2. ECS archetype và chunk

Trong **Entity–Component–System (ECS)**, một system có thể quét các entity cùng archetype theo chunk. Kích thước chunk chịu ảnh hưởng:

- Số component cần đọc/ghi.
- Mức độ phân mảnh dữ liệu và cache.
- Chi phí scheduling mỗi chunk.
- Số entity chuyển archetype mỗi frame.
- Sự phân phối công việc cho nhiều worker.

Chunk rất nhỏ tăng scheduling overhead; chunk quá lớn có thể làm mất cân bằng và tăng working set. **Chọn theo phép đo**, không ép một chunk size cho mọi archetype.

### 15.3. SIMD không miễn phí

SIMD xử lý nhiều giá trị cùng kiểu bằng lệnh phần cứng phù hợp. Nhưng JVM/JIT, tính phụ thuộc dữ liệu, kiểm tra biên, nhánh điều kiện và ngữ nghĩa floating-point có thể ảnh hưởng khả năng vectorization. Không khẳng định một vòng Java sẽ tự được SIMD hóa chỉ vì nó dùng mảng primitive hoặc batch size là bội số của 8.

## 16. Thiết kế batch có thể thay đổi độ chính xác số học

Nếu xử lý batch gồm một phép reduce:

```java
double total = 0.0;
for (double value : values) {
    total += value;
}
```

Tách thành nhiều nhóm rồi cộng tổng nhóm có thể thay đổi **thứ tự cộng**. Với floating-point, phép cộng không có tính kết hợp tuyệt đối theo số học máy, nên kết quả có thể khác đôi chút.

Các biện pháp tùy hợp đồng:

- Giữ thứ tự cộng xác định nếu yêu cầu reproducibility.
- Dùng thuật toán cộng bù hoặc chiến lược giảm sai số phù hợp.
- Quy định tolerance khi so kết quả số thực.
- Dùng số nguyên/decimal được kiểm soát cho đại lượng cần chính xác tuyệt đối.
- Kiểm tra overflow nếu cộng số nguyên lớn, ví dụ `Math.addExact` khi cần phát hiện tràn.

**Đừng thay đổi số lượng batch/chunk mà mặc định mọi phép reduce sẽ cho kết quả bitwise giống nhau.**

## 17. Điều chỉnh batch size theo tải

Trong một số hệ, batch size cố định không hoạt động tốt khi tải thay đổi mạnh.

Một cơ chế điều chỉnh có thể quan sát:

- `observedArrivalRate`: tốc độ đến gần đây.
- `avgBatchFill`: số item/lô thực tế.
- `p95/p99EndToEndLatency`.
- `queueDepth`, `queuedBytes`, `inFlight`.
- `sinkServiceTime`, timeout/error rate.
- `heapUsed`, GC pause hoặc working set.

Dựa trên đó, thay đổi **trong giới hạn cứng**:

```text
Nếu queue nhẹ, latency dư ngân sách, call overhead cao:
    có thể thử tăng maxItems.

Nếu P99 vượt mục tiêu, batch wait cao hoặc item kích thước lớn:
    giảm maxWait/maxItems hoặc chia xử lý.

Nếu queue tăng vì sink nghẽn:
    kích hoạt backpressure, không chỉ tăng maxItems.

Luôn giữ maxBytes và maxInFlight trong giới hạn.
```

### 17.1. Tránh dao động cấu hình

Nếu bộ điều chỉnh tăng batch size ngay khi latency thấp rồi giảm đột ngột khi latency tăng, hệ có thể liên tục dao động. Có thể dùng:

- Cửa sổ đo đủ dài.
- Hysteresis (ngưỡng tăng/giảm khác nhau).
- Thay đổi từng bước nhỏ.
- Giới hạn min/max.
- Dừng tự điều chỉnh khi dữ liệu đo không đủ.
- Thử nghiệm A/B hoặc canary trước khi áp dụng diện rộng.

Batch-size autotuning là một bài toán **điều khiển hệ thống**; không nhất thiết hữu ích hơn một cấu hình tĩnh đã đo tốt khi workload ổn định.

## 18. Benchmark: đo cả gom lô và phục vụ lô

Một benchmark chỉ chạy:

```text
for each item in prebuiltBatch:
    process(item)
```

**không đo** chi phí tạo batch, cấp phát/copy, chờ gom, network, backend hoặc queue.

Để chọn batch size, ít nhất cần hai lớp phép đo.

### 18.1. Microbenchmark kernel/serializer

Đo với các kích thước ứng viên:

- Chi phí serialize \(B\) item.
- Chi phí xử lý CPU của \(B\) item.
- Số byte và object được cấp phát.
- Cache misses/CPU cycles nếu có công cụ.
- Ảnh hưởng của SoA, tile và vectorization nếu phù hợp.

Trên Java, **JMH** hữu ích để kiểm soát warmup, lặp đo và tối ưu JIT. Đầu ra phải được tiêu thụ; không đo một lần bằng `System.nanoTime` rồi suy kết luận phổ quát.

### 18.2. Macrobenchmark end-to-end

Đo với producer, queue, timer, worker và sink gần môi trường thực:

| Tham số | Giá trị ví dụ |
| --- | --- |
| Batch sizes | 1, 8, 16, 32, 64, 128, 256 |
| Arrival rate | 50, 200, 2.000, 20.000 item/s |
| Payload size | 128 B, 2 KiB, phân bố lệch |
| Max wait | 10, 40, 80 ms |
| Concurrency | 1, 2, 4, 8 in-flight |
| Tỷ lệ lỗi | 0%, 0,1%, 1% |
| Workload | Đều, bursty, có khoảng lặng |

Các con số là ứng viên thí nghiệm, không phải khuyến nghị cấu hình chung. Không cần thử toàn bộ tích Descartes nếu quá tốn; chọn những kịch bản đại diện rồi mở rộng nơi thấy điểm chuyển hiệu năng.

### 18.3. Metrics bắt buộc quan sát

| Metric | Vì sao quan trọng |
| --- | --- |
| Throughput item/s | Hệ xử lý được bao nhiêu công việc hữu ích |
| Calls/s | Xác định batching có thực sự giảm call |
| Batch-size distribution | Timeout/byte cap có làm lô nhỏ không |
| End-to-end P50/P95/P99 | SLA người dùng |
| Fill-wait distribution | Phân biệt thời gian chờ gom và service |
| Queue dwell/depth/bytes | Phát hiện overload |
| Sink latency P95/P99 | Xác định downstream có tăng chi phí khi B lớn |
| Heap peak/allocations/GC | Kiểm chứng giới hạn bộ nhớ |
| Errors/retries/duplicates | Đánh đổi correctness và failure amplification |
| In-flight/worker utilization | Xem concurrency và bottleneck |

Nếu tăng B làm calls/s giảm nhưng P99 từ 80 ms lên 900 ms, phương án có thể **không đạt mục tiêu sản phẩm** dù throughput tăng.

## 19. Quy trình chọn cấu hình theo từng bước

Một quyết định có thể ghi lại theo 7 bước:

**Bước 1 — Ghi hợp đồng.** Dữ liệu có cần thứ tự theo key không? Batch có cần atomic? API có giới hạn request size? SLA latency ở phân vị nào?

**Bước 2 — Đo baseline không batching.** Calls/s, latency, throughput, CPU, memory, lỗi.

**Bước 3 — Ước lượng fixed overhead.** Chạy các batch nhỏ để xác định mức chi phí cố định tương đối; tránh gán một \(F\) bất biến khi backend đã saturation.

**Bước 4 — Áp các giới hạn cứng.** Theo payload byte, item max, in-flight và ngân sách heap; không chọn B lớn hơn khả năng phục vụ.

**Bước 5 — Chọn `maxWait` từ latency budget.** Giữ lại ngân sách queue, service, downstream và jitter. Kiểm chứng với tải thấp.

**Bước 6 — Đo dải `maxItems`.** So throughput cùng P99 và memory peak trên nhiều loại workload.

**Bước 7 — Kiểm tra sai hỏng và vận hành.** Retry, idempotency, partial failure, backpressure, shutdown, burst và khả năng rollback.

Sau đó chọn cấu hình **đạt tất cả ràng buộc** và có chi phí thấp, thay vì cấu hình có throughput cao nhất trong một microbenchmark.

## 20. Ví dụ quyết định hoàn chỉnh

Một hệ ghi sự kiện học tập có các giả định:

```text
Arrival trung bình:         200 item/s
Arrival giờ cao điểm:     2.000 item/s
Payload mỗi item:          khoảng 2 KiB (có biến động)
Fixed call overhead:       0,8 ms
CPU/item:                  0,04 ms
SLA end-to-end P99:       120 ms
Budget chờ gom mục tiêu:   40 ms
Max in-flight:              4 lô
```

Cách tiếp cận:

1. Đặt **giới hạn byte** đủ thấp để không vượt ngân sách RAM và giới hạn API đích, không chỉ dựa vào payload trung bình.
2. Vì đầu vào bình thường 200/s, trong 40 ms thường chỉ có khoảng **9 sự kiện** gồm sự kiện đầu. Vì vậy batch 64 hay 256 item có thể **không bao giờ đầy** ở tải bình thường trước timeout.
3. Ở giờ cao điểm 2.000/s, 40 ms có thể chứa khoảng **81 sự kiện** nếu dòng đến khá đều.
4. Thử `maxItems` 16/32/64, `maxWait=40 ms` và một `maxBytes` độc lập với count; đo phân phối batch thực.
5. Kiểm tra P99 bao gồm queue và service; nếu cao, tìm nguyên nhân thay vì chỉ giảm B ngẫu nhiên.
6. Giới hạn queue/in-flight; kiểm tra hành vi khi sink chậm hoặc trả partial failure.
7. Nếu compute kernel cần tile nhỏ, tách **tile size** khỏi **số item/request**.

**Không đủ dữ liệu để khẳng định “64 là tối ưu”.** Phải biết phân phối payload thực, service-time của backend, biến động tải, chính sách retry và memory peak.

## 21. Những sai lầm thường gặp

**Sai lầm 1 — Chọn batch size chỉ theo throughput.** Bỏ qua độ trễ chờ gom và P99 end-to-end.

**Sai lầm 2 — Chỉ giới hạn count, không giới hạn byte.** Một vài item lớn có thể làm lô chiếm quá nhiều RAM hoặc vượt max request size.

**Sai lầm 3 — Chỉ flush khi đủ lô.** Ở tải thấp, tail batch có thể đợi rất lâu hoặc vô hạn.

**Sai lầm 4 — Cho rằng timeout chính là SLA.** Queue, xử lý downstream và scheduler delay chưa được tính.

**Sai lầm 5 — Nhầm max batch bytes với heap consumption.** Bản sao, metadata, in-flight và output cũng chiếm RAM.

**Sai lầm 6 — Cứ tăng B khi queue dài.** Nếu sink nghẽn thật, phải dùng backpressure hoặc thêm năng lực xử lý, không tích lũy vô hạn.

**Sai lầm 7 — Đo chỉ vòng CPU đã có batch sẵn.** Không tính chi phí serialize, network, queue và backend.

**Sai lầm 8 — Giả định một API batch thực hiện giao dịch nguyên tử.** Hành vi partial failure do API đích quyết định.

**Sai lầm 9 — Retry toàn batch mà không idempotency.** Có thể xử lý lại phần đã commit.

**Sai lầm 10 — Dùng một kích thước cho network batch và CPU tile.** Hai tầng có ngân sách tối ưu khác nhau.

**Sai lầm 11 — Dùng trung bình latency thay P99.** Một số item có thể chờ rất lâu dù trung bình đẹp.

**Sai lầm 12 — Không test shutdown/flush tail.** Sự kiện cuối bị bỏ lại trong pending khi chương trình đóng.

**Sai lầm 13 — Cho rằng `List.copyOf` deep-copy nội dung.** Item mutable có thể bị sửa sau khi batch đã được gửi cho sink.

**Sai lầm 14 — Quên thứ tự và isolation.** Gom lô từ các tenant hoặc command phụ thuộc có thể vi phạm hợp đồng nghiệp vụ.

**Sai lầm 15 — Cho rằng Java SoA và batch lớn chắc chắn được SIMD.** Compiler/JIT và phần cứng phải được xác minh.

## 22. Bài tập thực hành

### 22.1. Bài tập 1 — Tính fixed cost theo B

Một service có \(F=1{,}2\) ms/call và \(c=0{,}06\) ms/item.

1. Tính \(T_{\text{batch}}\) và \(T_{\text{item}}\) cho \(B=1,8,32,128\).
2. So sánh mức giảm chi phí/item từ 1 lên 8 và từ 32 lên 128.
3. Tại sao bảng này chưa quyết định được kích thước tối ưu?
4. Điều gì sẽ xảy ra nếu \(c\) tăng khi payload vượt cache hoặc backend nghẽn?

**Gợi ý:** áp dụng \(T_{\text{batch}}=F+Bc\), \(T_{\text{item}}=F/B+c\). Lợi ích biên giảm theo B, trong khi latency và bộ nhớ có thể tăng.

### 22.2. Bài tập 2 — Chờ gom ở tải thấp

Dòng đến đều 100 item/s, flush khi đủ \(B=32\), không có timeout.

1. Sự kiện đầu phải chờ gần bao lâu?
2. Chờ trung bình trước flush gần bao lâu?
3. Nếu SLA cho phần chờ gom là 50 ms, có nên giữ chính sách chỉ đếm item?
4. Nếu thêm `maxWait=40 ms`, kích thước lô thường gần bao nhiêu ở tải đó?

**Gợi ý:** một item mỗi 10 ms, nên chờ đầu gần 310 ms và trung bình gần 155 ms; maxWait 40 ms thường cắt lô quanh 5 item với dòng đến đều và timer đúng hạn.

### 22.3. Bài tập 3 — Giới hạn bộ nhớ

Có 32 MiB dùng cho dữ liệu lô và các buffer trực tiếp liên quan, 8 in-flight, mỗi item giữ trung bình 4 KiB. Bỏ qua chi phí cố định để tính **upper bound**.

1. Tối đa bao nhiêu item/lô theo mô hình?
2. Nếu phải dành thêm 8 MiB cho temporary buffers, giới hạn mới là bao nhiêu?
3. Vì sao hai kết quả không phải cấu hình an toàn cuối cùng?
4. Nếu 1% item lớn 1 MiB, chính sách cần thêm giới hạn nào?

**Gợi ý:** \(32\text{ MiB}/(8\times4\text{ KiB})=1024\) item; với 8 MiB dự phòng còn 24 MiB, upper bound là 768 item. Cần thêm byte cap và phân bố payload thực.

### 22.4. Bài tập 4 — Mô phỏng bằng Java 17

Sửa `BatchSizingDemo`:

1. Đặt `maxItems=4`, `maxBytes=12`, `maxWait=50 ms`.
2. Thêm các event có payload 3, 3, 3, 3, 10 và 2 byte.
3. Ghi lại các lần flush do count/bytes.
4. Cho đồng hồ tăng 51 ms, gọi `tick()` và kiểm tra tail batch.
5. Chạy thêm trường hợp chỉ một event rồi `close()`.
6. Kiểm tra tổng ID trước/sau bằng nhau, không trùng và không mất.

**Gợi ý:** phân biệt flush vì vừa **đạt byte cap** với flush **trước khi item mới làm vượt byte cap**.

### 22.5. Bài tập 5 — Sink lỗi một phần

Một batch có IDs `[101, 102, 103, 104]`. Backend đã commit 101 và 102 nhưng trả lỗi sau đó.

Hãy đề xuất:

- ID idempotency và nơi lưu trạng thái commit.
- Cách retry nếu backend trả được danh sách ID thành công.
- Cách retry nếu backend chỉ trả lỗi chung.
- Vì sao batcher giữ `pending` không đủ để có exactly-once effect.
- Nên đo error/retry và time-to-recovery nào.

### 22.6. Bài tập 6 — P99 và backpressure

Hệ nhận 4.000 item/s; sink chỉ xử lý bền vững 3.000 item/s.

1. Sau một phút, số item tích lũy xấp xỉ bao nhiêu nếu không giới hạn?
2. Vì sao chỉ tăng batch size không bảo đảm khắc phục được?
3. Nêu chính sách `maxQueuedBytes` và hành vi producer khi đầy.
4. Nếu một tenant gửi 80% tải, làm sao tránh ảnh hưởng quá mức đến tenant khác?
5. Cần theo dõi những metric nào để biết hệ phục hồi?

**Gợi ý:** chênh 1.000 item/s dẫn đến khoảng 60.000 item tích lũy sau 60 giây, nếu các tốc độ ổn định và chưa tính retry.

### 22.7. Bài tập 7 — Batch và compute tile

Một endpoint nhận tối đa 5.000 record/request; kernel SoA dùng 6 mảng `double` và phải duyệt nhiều lần từng khối.

1. Phân biệt giới hạn transport batch với tile size CPU.
2. Ước tính dữ liệu nguyên thủy của 128 và 1.024 entity trong 6 cột.
3. Vì sao không thể suy cache hit chỉ từ kích thước raw?
4. Chọn vài tile size để benchmark và giải thích cần đo gì.
5. Khi JIT không vector hóa, có nên mặc định tăng batch size không?

**Gợi ý:** \(6\times8\times128=6144\) byte giá trị nguyên thủy, và với 1024 là 49.152 byte. Những con số này chưa tính các cột khác, output và cache interference.

## 23. Câu hỏi tự kiểm tra

1. Fixed per-call cost khác per-item cost thế nào?
2. Vì sao \(F/B\) giảm khi B tăng nhưng thời gian của một batch lại tăng?
3. Kích thước theo số item khác kích thước theo byte ra sao?
4. Tại sao không nên chỉ flush khi đủ item?
5. Vì sao `maxWait` không bảo đảm latency P99 end-to-end?
6. Với arrival rate thấp, một lô lớn có tác động gì đến sự kiện đầu?
7. Công thức ngân sách bộ nhớ cần tính số lô in-flight ra sao?
8. Vì sao item size trung bình không đủ làm hard limit?
9. Batch size API và tile size CPU khác nhau ở mục đích gì?
10. Khi queue tăng vì sink chậm, backpressure cần hoạt động thế nào?
11. Batch request có mặc nhiên all-or-nothing không?
12. Vì sao retry toàn batch cần idempotency?
13. Trong `BatchSizingDemo`, khi nào `tick()` phải được gọi?
14. `List.copyOf` có deep-copy item mutable không?
15. Khi tính tổng số thực theo nhiều batch, kết quả có luôn bitwise giống nhau không?
16. ECS chunk size có cùng ý nghĩa với network batch size không?
17. Muốn tối ưu P99, nên đo những phân đoạn latency nào?
18. Khi thay đổi batch size tự động, vì sao cần hysteresis và giới hạn cứng?
19. Có thể chọn “batch size tối ưu” từ công thức tuyến tính mà không đo không?
20. Bộ số liệu nào sẽ khiến bạn giảm batch size dù throughput trung bình đang tăng?

## 24. Tổng kết

**Kích thước lô phải được chọn đồng thời theo ba trục chính: chi phí gọi, bộ nhớ và độ trễ.** Lô lớn có thể giảm overhead cố định trên mỗi item, nhưng tăng thời gian chờ gom, lượng dữ liệu đang giữ và rủi ro một lô chặn các request khác hoặc phải retry trên phạm vi lớn.

Trong **Data Oriented Programming**, hãy tách những ranh giới có mục tiêu khác nhau: **transport batch** để giảm call, **storage batch** theo transaction, **compute tile** để tối ưu locality, cache và cơ hội SIMD. Một cấu hình thực tế thường cần cùng lúc giới hạn **số item, số byte, thời gian chờ và số lô in-flight**, đi kèm backpressure và chính sách xử lý lỗi rõ ràng.

Để chọn một giá trị phù hợp, hãy bắt đầu bằng hợp đồng nghiệp vụ và SLA, ước lượng ngân sách, thử một dải kích thước, rồi đo **throughput, latency P95/P99, thời gian chờ gom, bộ nhớ, GC và độ trễ downstream trên toàn pipeline**. Giữ quyền sở hữu dữ liệu rõ ràng, tránh mutation chia sẻ không kiểm soát và không đánh đổi correctness lấy vài phần trăm throughput. **Batch tốt nhất là batch đáp ứng các giới hạn của hệ thống với tổng chi phí đo được hợp lý**, không phải batch có nhiều item nhất.
