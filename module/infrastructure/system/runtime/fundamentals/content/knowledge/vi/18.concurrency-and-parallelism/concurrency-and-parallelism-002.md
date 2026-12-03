# Song song theo dữ liệu, theo tác vụ và theo giai đoạn xử lý

Một chương trình có thể tăng khả năng xử lý bằng cách chia công việc để nhiều đơn vị thực thi cùng tiến triển. Nhưng “chia công việc” có nhiều cách. Có khi chương trình thực hiện **cùng một phép xử lý trên nhiều phần dữ liệu**; có khi nó chạy **nhiều tác vụ khác nhau** cùng lúc; có khi nó chia một quy trình thành **nhiều giai đoạn**, để mỗi giai đoạn xử lý một đầu vào khác nhau trong khi các giai đoạn khác vẫn hoạt động.

Ba cách tổ chức đó thường được gọi là **song song theo dữ liệu** (*data parallelism*), **song song theo tác vụ** (*task parallelism*) và **song song theo giai đoạn xử lý** (*pipeline parallelism*). Chúng mô tả cách phân rã công việc ở mức logic. Runtime có thể ánh xạ chúng lên thread, worker, task, CPU core, vector unit, GPU hoặc các máy khác nhau tùy môi trường.

Trong module **RUNTIME_FUNDAMENTALS**, nội dung này nói về runtime của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. Các mô hình dưới đây không gắn với cú pháp hay thư viện riêng của một ngôn ngữ; điều quan trọng là cách chia việc, quan hệ phụ thuộc, phân phối tài nguyên, đồng bộ và thu thập kết quả.

## 1. Đồng thời và song song trong bối cảnh phân rã công việc

### 1.1. Đồng thời không nhất thiết là chạy cùng một thời điểm

**Concurrency** mô tả việc nhiều công việc có thể tiến triển trong cùng một khoảng thời gian. Runtime có thể luân phiên giữa chúng trên một lõi CPU, hoặc chạy chúng thật sự đồng thời trên nhiều lõi.

**Parallelism** nói đến việc nhiều phần công việc thực sự được thực thi cùng lúc trên các đơn vị xử lý khác nhau. Một chương trình có thể có concurrency mà không có parallel execution; ngược lại, parallelism thường đòi hỏi có nhiều công việc độc lập đủ điều kiện chạy.

~~~text
Một lõi CPU:
  A ── chạy ──┐       ┌── chạy tiếp
              └─ B ───┘
  A và B luân phiên tiến triển (concurrency).

Hai lõi CPU:
  Core 0: A ───────────────
  Core 1: B ───────────────
  A và B chạy cùng thời điểm (parallelism).
~~~

Phân rã theo dữ liệu, tác vụ hay pipeline tạo ra những cơ hội song song khác nhau. Runtime vẫn cần kiểm tra giới hạn phần cứng, số worker, dependency và khả năng chia sẻ tài nguyên trước khi thực sự chạy song song.

### 1.2. Ba câu hỏi để nhận diện mô hình

Khi xem một công việc, hãy hỏi:

1. **Dữ liệu có thể chia thành nhiều phần độc lập để áp dụng cùng một thao tác không?** Nếu có, data parallelism có thể phù hợp.
2. **Có những hoạt động khác nhau nào có thể tiến triển độc lập?** Nếu có, task parallelism có thể phù hợp.
3. **Quy trình có các bước nối tiếp, trong đó nhiều đầu vào có thể ở các bước khác nhau cùng lúc không?** Nếu có, pipeline parallelism có thể phù hợp.

Ba mô hình không loại trừ nhau. Một pipeline có thể dùng data parallelism bên trong một giai đoạn, còn mỗi giai đoạn lại chứa nhiều task khác nhau.

## 2. Song song theo dữ liệu (data parallelism)

### 2.1. Ý tưởng cốt lõi

Data parallelism chia một tập dữ liệu thành nhiều phần, rồi thực hiện **cùng một phép toán hoặc cùng một quy tắc xử lý** trên các phần đó. Mỗi đơn vị thực thi nhận một partition hoặc một nhóm phần tử.

~~~text
Tập dữ liệu đầu vào
       │
       ▼
 Chia thành các partition
   ┌───┼────┬────┐
   ▼   ▼    ▼    ▼
  D1  D2   D3   D4
   │   │    │    │
   ▼   ▼    ▼    ▼
 Cùng phép xử lý F
   │   │    │    │
   ▼   ▼    ▼    ▼
  R1  R2   R3   R4
   └───┴────┴────┘
       │
       ▼
 Ghép hoặc tổng hợp kết quả
~~~

Ví dụ:

- Áp dụng cùng bộ lọc lên từng vùng của một ảnh.
- Tính tổng hoặc thống kê trên các đoạn của một mảng lớn.
- Mã hóa từng khối dữ liệu theo cùng quy tắc.
- Kiểm tra từng bản ghi trong một tập dữ liệu.
- Biến đổi từng phần tử của một tập vector.

Điểm chung là công việc trên từng phần dữ liệu có cấu trúc tương tự nhau.

### 2.2. Chia dữ liệu thành partition

Một tập dữ liệu có thể được chia theo:

- **Khoảng chỉ số:** mỗi worker nhận một đoạn liên tiếp của mảng.
- **Khối không gian:** ảnh hoặc ma trận được chia thành tile.
- **Nhóm bản ghi:** mỗi worker nhận một batch bản ghi.
- **Phân vùng theo khóa:** dữ liệu được chia theo hash hoặc phạm vi khóa.
- **Phân vùng theo đối tượng:** mỗi worker nhận một nhóm đối tượng độc lập.

Chất lượng phân hoạch ảnh hưởng trực tiếp đến hiệu quả. Nếu các partition có khối lượng gần nhau và chi phí xử lý tương tự, worker có thể hoàn tất gần cùng thời điểm. Nếu một partition nặng hơn nhiều, các worker khác có thể rảnh trong khi một worker vẫn đang chạy.

### 2.3. Granularity: kích thước phần việc

**Granularity** là mức độ lớn/nhỏ của từng đơn vị công việc. Với data parallelism, granularity có thể là một phần tử, một nhóm phần tử, một tile hoặc một batch.

| Granularity | Ưu điểm | Đánh đổi |
|---|---|---|
| Rất nhỏ | Dễ cân bằng tải; phân phối linh hoạt | Overhead lập lịch, đồng bộ và quản lý task tăng |
| Trung bình | Cân bằng giữa chi phí điều phối và khả năng phân phối | Cần chọn kích thước phù hợp workload |
| Rất lớn | Ít task, overhead thấp, locality có thể tốt | Dễ mất cân bằng nếu một partition lâu hơn các partition khác |

Không có kích thước partition tối ưu cho mọi chương trình. Cần cân nhắc chi phí mỗi phần tử, số worker, cache, băng thông bộ nhớ và khả năng biến động của dữ liệu.

### 2.4. Data parallelism không có nghĩa dữ liệu phải giống nhau

Các phần dữ liệu có thể có giá trị khác nhau; điều giống nhau là **quy tắc xử lý**. Ví dụ, cùng một hàm kiểm tra điều kiện được áp dụng lên nhiều bản ghi, nhưng mỗi bản ghi có nội dung riêng.

Nếu mỗi phần tử cần một nhánh xử lý rất khác nhau, tải giữa các worker có thể mất cân bằng. Khi đó cần chia partition phù hợp, dùng work queue động hoặc kết hợp với task parallelism.

### 2.5. SIMD và SIMT

Data parallelism ở mức thuật toán có thể được thực hiện bằng nhiều thread độc lập, hoặc bằng phần cứng thực hiện một lệnh trên nhiều phần tử:

- **SIMD (Single Instruction, Multiple Data):** một lệnh vector áp dụng cùng phép toán lên nhiều lane dữ liệu.
- **SIMT (Single Instruction, Multiple Threads):** mô hình thường dùng để mô tả cách nhiều thread phần cứng thực hiện chương trình theo nhóm trên bộ xử lý song song như GPU.

Hai thuật ngữ này mô tả cách tổ chức thực thi ở mức phần cứng; chúng không đồng nghĩa với toàn bộ khái niệm data parallelism. Data parallelism có thể chạy bằng nhiều worker thông thường mà không dùng SIMD/GPU.

### 2.6. Ví dụ: xử lý ảnh theo tile

Giả sử một ảnh lớn được chia thành bốn vùng. Mỗi worker áp dụng cùng bộ lọc lên một tile:

~~~text
Ảnh đầu vào
┌─────────────┬─────────────┐
│ Tile 0      │ Tile 1      │
├─────────────┼─────────────┤
│ Tile 2      │ Tile 3      │
└─────────────┴─────────────┘

Worker 0: lọc Tile 0
Worker 1: lọc Tile 1
Worker 2: lọc Tile 2
Worker 3: lọc Tile 3

Ghép các tile đã xử lý thành ảnh đầu ra.
~~~

Ví dụ này phù hợp nếu bộ lọc chỉ cần dữ liệu trong tile hoặc có vùng halo được cung cấp đủ cho các điểm biên. Nếu mỗi tile cần pixel lân cận ở tile khác, phải xử lý biên hoặc trao đổi dữ liệu giữa partition.

## 3. Song song theo tác vụ (task parallelism)

### 3.1. Ý tưởng cốt lõi

Task parallelism chia công việc thành **những tác vụ khác nhau**, có thể thực hiện các hoạt động khác nhau hoặc xử lý các phần khác nhau của quy trình. Các tác vụ có thể chạy đồng thời nếu dependency và tài nguyên cho phép.

Ví dụ trong một dịch vụ:

- Một task đọc dữ liệu từ nguồn.
- Một task xử lý yêu cầu người dùng.
- Một task ghi log hoặc lưu kết quả.
- Một task cập nhật cache.

Các task không nhất thiết thực hiện cùng một phép toán trên các partition đồng nhất.

~~~text
              Công việc tổng thể
                     │
          ┌──────────┼──────────┐
          ▼          ▼          ▼
       Task A      Task B      Task C
       Đọc dữ liệu  Tính toán   Ghi log
          │          │          │
          └──────────┴──────────┘
                     │
             Kết hợp khi cần
~~~

### 3.2. Dependency giữa các task

Không phải task nào cũng có thể chạy ngay. Một task có thể phụ thuộc vào kết quả của task khác:

~~~text
          Task A: đọc cấu hình
                  │
             ┌────┴────┐
             ▼         ▼
       Task B: tải    Task C: chuẩn
       dữ liệu        bị bộ lọc
             │         │
             └────┬────┘
                  ▼
          Task D: xử lý kết quả
~~~

Task B và C có thể chạy đồng thời sau khi A hoàn tất. Task D chỉ có thể chạy khi cả B và C đã cung cấp kết quả cần thiết.

Quan hệ này thường được mô tả bằng **task graph** hoặc DAG (directed acyclic graph). Mỗi node là một task; cạnh biểu thị dependency. Scheduler chỉ chọn các task đã sẵn sàng, tức mọi dependency bắt buộc đã hoàn tất.

### 3.3. Fork-join

Một mô hình task parallel phổ biến là **fork-join**:

1. Một công việc cha chia thành nhiều task con (fork).
2. Các task con được thực hiện độc lập nếu có thể.
3. Công việc cha chờ hoặc đồng bộ khi các task con hoàn tất (join).
4. Kết quả được tổng hợp để tiếp tục.

~~~text
             Parent task
                  │
                fork
          ┌───────┼───────┐
          ▼       ▼       ▼
        Task A  Task B  Task C
          │       │       │
          └───────┼───────┘
                  │
                 join
                  │
                  ▼
             Parent tiếp tục
~~~

Fork-join phù hợp với công việc có thể chia thành các nhánh rồi cần tổng hợp. Nếu một task con chậm hơn nhiều, parent phải chờ nhánh chậm nhất.

### 3.4. Task graph và đường găng

Trong task graph, **critical path** (đường găng) là chuỗi dependency có tổng thời gian xử lý lớn nhất từ đầu đến cuối. Dù có rất nhiều worker, chương trình không thể hoàn thành nhanh hơn giới hạn do đường găng áp đặt nếu không thay đổi cấu trúc phụ thuộc.

Ví dụ:

~~~text
             A (2 ms)
            /        \
       B (8 ms)      C (3 ms)
            \        /
             D (2 ms)
~~~

Nếu B và C chạy song song, thời gian lý tưởng theo dependency xấp xỉ 2 + max(8, 3) + 2 = 12 ms, chưa tính overhead. Thêm worker không làm nhánh B ngắn đi nếu B là một task tuần tự không thể chia tiếp.

### 3.5. Ví dụ: xử lý một yêu cầu dịch vụ

Một yêu cầu tạo báo cáo có thể tạo các task:

- Xác thực quyền.
- Đọc dữ liệu nguồn.
- Tải thông tin phụ trợ.
- Tính toán báo cáo.
- Lưu kết quả và gửi thông báo.

Đọc dữ liệu và tải thông tin phụ trợ có thể chạy đồng thời sau khi xác thực thành công. Tính toán phải chờ cả hai kết quả. Gửi thông báo có thể phụ thuộc việc lưu kết quả đã thành công.

Task parallelism giúp tận dụng thời gian chờ và các tài nguyên độc lập. Nhưng nó cần quy tắc xử lý khi một nhánh thất bại, bị timeout hoặc bị hủy.

## 4. Song song theo giai đoạn xử lý (pipeline parallelism)

### 4.1. Ý tưởng cốt lõi

Pipeline chia quy trình thành các **giai đoạn (stage)** có thứ tự. Mỗi giai đoạn thực hiện một phần công việc và chuyển đầu ra cho giai đoạn tiếp theo. Khi pipeline đã được lấp đầy, nhiều đầu vào khác nhau có thể được xử lý đồng thời ở các stage khác nhau.

Ví dụ một quy trình xử lý dữ liệu:

1. Nhận đầu vào.
2. Giải mã.
3. Biến đổi.
4. Ghi kết quả.

~~~text
Input 1 ─► [Nhận] ─► [Giải mã] ─► [Biến đổi] ─► [Ghi]
Input 2          └─► [Nhận] ─► [Giải mã] ─► [Biến đổi] ─► [Ghi]
Input 3                    └─► [Nhận] ─► [Giải mã] ─► [Biến đổi] ─► [Ghi]
~~~

Sơ đồ cho thấy khi stage đầu xử lý Input 3, các stage sau có thể đang xử lý Input 2 và Input 1. Các đầu vào khác nhau tiến triển qua các giai đoạn cùng lúc.

### 4.2. Pipeline khác với task parallelism thế nào?

Pipeline cũng gồm nhiều tác vụ, nhưng chúng được tổ chức thành các **giai đoạn có thứ tự lặp lại**. Mỗi stage thường nhận dữ liệu từ stage trước và tạo dữ liệu cho stage sau. Task parallelism tổng quát hơn: các task có thể không thuộc cùng một chuỗi xử lý và không nhất thiết có cấu trúc stage lặp.

Ví dụ:

- Task parallelism: tải ảnh, truy vấn quyền truy cập và đọc cấu hình cùng lúc.
- Pipeline parallelism: nhận từng ảnh, giải mã, lọc rồi lưu; nhiều ảnh có thể đồng thời ở các giai đoạn khác nhau.

Một pipeline có thể được mô hình hóa như task graph, nhưng điểm nhấn là dòng dữ liệu qua các stage và khả năng chồng lấp xử lý giữa nhiều item.

### 4.3. Stage, queue và worker

Một pipeline thực tế thường có queue giữa các stage. Queue tách tốc độ thực thi và cho phép một stage tạm thời chạy nhanh hơn stage kế tiếp:

~~~text
Input
  │
  ▼
Stage A ──► Queue A-B ──► Stage B
                              │
                              ▼
                         Queue B-C
                              │
                              ▼
                           Stage C
~~~

Mỗi stage có thể có một worker hoặc một nhóm worker. Queue có thể giới hạn dung lượng để tránh stage sản xuất dữ liệu quá nhanh làm bộ nhớ tăng vô hạn.

### 4.4. Throughput và latency

Hai chỉ số quan trọng của pipeline:

- **Latency:** thời gian một item đi từ đầu pipeline đến khi hoàn tất.
- **Throughput:** số item hoàn tất trong một đơn vị thời gian.

Khi pipeline đã được lấp đầy, throughput thường bị giới hạn bởi stage chậm nhất hoặc tài nguyên dùng chung bị nghẽn. Nếu các stage chạy tuần tự trên cùng một worker, pipeline không tự tạo song song; cần có khả năng thực thi chồng lấp trên nhiều worker hoặc phần cứng phù hợp.

Ví dụ, ba stage có thời gian xử lý lần lượt 2 ms, 5 ms và 3 ms:

| Chỉ số | Ước lượng lý tưởng |
|---|---:|
| Latency một item đi qua cả ba stage | 2 + 5 + 3 = 10 ms |
| Chu kỳ hoàn tất khi pipeline đầy | Khoảng 5 ms/item |
| Throughput tối đa theo stage chậm nhất | Khoảng 1 item / 5 ms |

Ước lượng này giả định các stage có thể chạy song song độc lập, không tranh chấp tài nguyên đáng kể và không có overhead truyền queue. Thời gian thực tế có thể lớn hơn.

### 4.5. Cân bằng stage

Nếu một stage chậm hơn nhiều, queue trước stage đó có thể tăng và các stage khác có thể rảnh. Các cách xử lý:

- Tối ưu thuật toán của stage chậm.
- Tăng số worker cho stage đó nếu công việc trong stage có thể chia song song.
- Chia stage thành các bước nhỏ hơn.
- Giới hạn tốc độ stage đầu vào.
- Đưa một phần xử lý sang phần cứng hoặc dịch vụ khác nếu phù hợp.

Tăng worker cho stage không thể vượt qua giới hạn của tài nguyên chung. Ví dụ, nhiều worker cùng đọc một thiết bị có băng thông cố định có thể chỉ làm tăng tranh chấp.

### 4.6. Backpressure giữa các stage

Nếu Stage A tạo item nhanh hơn Stage B xử lý, queue A-B sẽ tăng. **Backpressure** truyền tín hiệu ngược để Stage A giảm tốc, tạm dừng hoặc từ chối nhận thêm dữ liệu.

Backpressure giúp giới hạn bộ nhớ và giữ độ trễ trong phạm vi kiểm soát. Một pipeline không có giới hạn queue có thể tích lũy nhiều item chờ, làm tăng memory footprint và khiến dữ liệu cũ mất giá trị trước khi được xử lý.

## 5. So sánh ba mô hình

| Tiêu chí | Data parallelism | Task parallelism | Pipeline parallelism |
|---|---|---|---|
| Cách chia | Chia dữ liệu thành partition | Chia thành các task khác nhau | Chia quy trình thành stage |
| Công việc của mỗi đơn vị | Thường cùng phép xử lý | Có thể khác nhau | Mỗi stage có trách nhiệm riêng |
| Quan hệ chính | Các partition thường độc lập hoặc ít phụ thuộc | Dependency giữa task | Thứ tự stage và luồng dữ liệu |
| Cơ chế kết quả | Ghép hoặc reduce kết quả partition | Join hoặc chờ dependency | Đầu ra stage này thành đầu vào stage sau |
| Điểm nghẽn thường gặp | Mất cân bằng partition, băng thông bộ nhớ | Critical path, task quá nhỏ hoặc dependency | Stage chậm nhất, queue giữa stage |
| Ví dụ | Lọc các tile ảnh | Đọc dữ liệu và tải cấu hình song song | Giải mã, xử lý, ghi nhiều bản tin |

### 5.1. Cách nhận diện nhanh

- Nếu có một phép xử lý lặp lại trên nhiều phần dữ liệu, nghĩ đến data parallelism.
- Nếu có nhiều hoạt động khác nhau có thể thực hiện độc lập, nghĩ đến task parallelism.
- Nếu dữ liệu đi qua các bước xử lý nối tiếp và nhiều item có thể ở các bước khác nhau, nghĩ đến pipeline parallelism.

### 5.2. Chúng có thể kết hợp

Một pipeline video có thể có:

- Stage giải mã xử lý nhiều frame theo data parallelism.
- Stage phân tích chạy nhiều tác vụ khác nhau theo task parallelism.
- Các stage nhận, giải mã, phân tích và ghi chạy chồng lấp theo pipeline parallelism.

Vì vậy, nên xem ba mô hình là các góc nhìn phân rã công việc, không phải ba loại runtime tách biệt.

## 6. Dependency, đồng bộ và tính đúng đắn

### 6.1. Chỉ chạy song song khi dependency cho phép

Hai phần việc chỉ có thể chạy song song an toàn nếu không có dependency chưa được thỏa mãn hoặc có cơ chế đồng bộ bảo vệ dependency đó.

Các loại dependency thường gặp:

- **Data dependency:** task sau cần dữ liệu do task trước tạo.
- **Control dependency:** việc chạy một nhánh phụ thuộc kết quả điều kiện.
- **Resource dependency:** nhiều task cần cùng khóa, thiết bị hoặc giới hạn kết nối.
- **Ordering dependency:** các thao tác phải xảy ra theo thứ tự nghiệp vụ.

Nếu bỏ qua dependency, kết quả có thể sai dù mọi task đều hoàn tất.

### 6.2. Read-after-write và write conflicts

Giả sử hai task cùng cập nhật một biến tổng:

~~~text
Task A: total = total + partial_A
Task B: total = total + partial_B
~~~

Nếu thao tác đọc-cộng-ghi không nguyên tử và không được đồng bộ, hai task có thể ghi đè kết quả của nhau. Đây là data race hoặc lost update tùy memory model và cách triển khai.

Các cách xử lý:

- Dùng biến tổng cục bộ riêng cho mỗi partition rồi reduce.
- Dùng atomic operation nếu phép cập nhật phù hợp.
- Dùng lock bảo vệ vùng cập nhật.
- Phân chia ownership để mỗi vùng dữ liệu chỉ có một writer.

### 6.3. Barrier và join

Data parallelism thường cần một điểm tổng hợp khi tất cả partition đã hoàn tất. Task parallelism có thể dùng join hoặc dependency counter. Pipeline thường dùng queue và thông điệp giữa stage thay vì chờ tất cả item kết thúc mới chuyển bước.

Barrier dễ hiểu nhưng có thể làm worker nhanh phải chờ worker chậm. Queue giữa stage có thể giảm chờ toàn cục nhưng cần quản lý buffering và backpressure.

## 7. Tổng hợp kết quả: reduce và deterministic output

### 7.1. Map và reduce

Một mô hình thường gặp của data parallelism là:

- **Map:** áp dụng phép biến đổi lên từng phần dữ liệu.
- **Reduce:** kết hợp kết quả của các phần thành kết quả chung.

~~~text
Dữ liệu ──► Chia partition
               │
        ┌──────┼──────┐
        ▼      ▼      ▼
      Map A  Map B  Map C
        │      │      │
        ▼      ▼      ▼
       R-A    R-B    R-C
        └──────┼──────┘
               ▼
             Reduce
               │
               ▼
          Kết quả chung
~~~

Ví dụ tính tổng: mỗi worker tính tổng cục bộ của partition, sau đó kết hợp các tổng cục bộ. Cách này giảm việc nhiều worker cùng cập nhật một biến tổng dùng chung.

### 7.2. Thứ tự reduce có thể ảnh hưởng kết quả

Với phép cộng số nguyên trong phạm vi không tràn, thứ tự nhóm thường không làm thay đổi kết quả. Nhưng với số thực, phép cộng không có tính kết hợp tuyệt đối do sai số làm tròn:

\[
(a+b)+c \neq a+(b+c)
\]

Vì vậy, kết quả reduce song song có thể khác một chút so với phép tính tuần tự hoặc thay đổi theo cách chia partition và thứ tự tổng hợp.

Nếu cần kết quả tái lập, có thể:

- Dùng thứ tự reduce cố định.
- Dùng thuật toán tổng hợp có kiểm soát sai số.
- Chọn kiểu số hoặc biểu diễn phù hợp yêu cầu chính xác.
- Xác định rõ sai số cho phép thay vì đòi kết quả bit-for-bit khi mô hình không bảo đảm.

### 7.3. Pipeline và thứ tự đầu ra

Trong pipeline, item vào trước có thể đi qua stage chậm hơn item vào sau. Do đó, kết quả có thể hoàn tất không theo thứ tự đầu vào.

Nếu thứ tự đầu ra quan trọng, hệ thống có thể gắn sequence number và dùng reorder buffer để phát kết quả theo thứ tự. Buffer này cần giới hạn dung lượng vì một item đầu vào bị chậm có thể khiến nhiều kết quả sau phải chờ.

## 8. Granularity và overhead điều phối

### 8.1. Task quá nhỏ

Nếu mỗi task chỉ thực hiện vài phép toán nhưng runtime phải tạo task, đưa vào queue, chuyển worker và thu kết quả, overhead có thể lớn hơn công việc thực tế.

Biện pháp:

- Gom nhiều phần tử vào một batch.
- Dùng vòng lặp vector hóa bên trong partition.
- Tái sử dụng worker và cấu trúc task.
- Chỉ tạo task cho đơn vị có đủ công việc.

### 8.2. Task quá lớn

Task quá lớn có thể làm mất cân bằng tải và giảm khả năng phản hồi. Nếu một worker nhận một partition lớn trong khi worker khác đã rảnh, tài nguyên không được tận dụng tốt.

Biện pháp:

- Chia nhỏ partition.
- Dùng queue động hoặc work stealing.
- Ước lượng chi phí công việc và chia theo trọng lượng thay vì chỉ theo số lượng phần tử.
- Dùng chunking: chia thành các lô vừa phải để worker lấy dần.

### 8.3. Chi phí context switch và communication

Song song có thể tăng:

- Context switch hoặc task switch.
- Trao đổi dữ liệu giữa worker.
- Sao chép buffer hoặc serialization.
- Đồng bộ và tranh chấp khóa.
- Chi phí tạo task, queue và lưu trạng thái.
- Cache miss và di chuyển dữ liệu giữa NUMA node hoặc thiết bị.

Do đó, không nên giả định tăng số worker luôn làm chương trình nhanh hơn. Cần đo phần việc hữu ích so với chi phí điều phối và trao đổi.

## 9. Cân bằng tải và lập lịch

### 9.1. Static partitioning

Runtime hoặc ứng dụng chia công việc trước khi bắt đầu. Mỗi worker nhận một phần cố định.

Ưu điểm:

- Chi phí điều phối thấp.
- Dễ dự đoán vùng dữ liệu mỗi worker sở hữu.
- Có thể cải thiện locality.

Hạn chế:

- Khó cân bằng nếu chi phí từng phần khác nhau.
- Worker hoàn tất sớm có thể rảnh trong khi worker khác còn bận.

### 9.2. Dynamic scheduling

Worker lấy phần việc tiếp theo từ queue khi hoàn tất phần trước. Cách này thích nghi tốt hơn khi thời gian xử lý mỗi partition biến động.

Hạn chế là có thêm chi phí queue, đồng bộ và phân phối. Nếu task quá nhỏ, chi phí này có thể đáng kể.

### 9.3. Work stealing

Worker rảnh lấy task từ queue của worker khác. Cơ chế này thường hữu ích với task graph hoặc workload có nhánh không đồng đều.

Work stealing giúp tận dụng worker rảnh nhưng không xóa bỏ dependency, không bảo đảm mọi task có thể chạy đồng thời và không miễn phí về locality.

### 9.4. Cân bằng theo stage trong pipeline

Pipeline cần quan sát queue depth và tốc độ xử lý từng stage. Nếu một stage liên tục chậm hơn, có thể tăng worker hoặc phân chia stage đó thành nhiều worker. Nhưng cần kiểm tra tài nguyên dùng chung như đĩa, mạng, bộ nhớ và GPU.

## 10. Giới hạn tăng tốc và khả năng mở rộng

### 10.1. Amdahl's Law

Nếu một phần chương trình bắt buộc chạy tuần tự, phần đó giới hạn tốc độ tăng khi thêm worker.

Gọi:

- \(S\) là tỷ lệ công việc tuần tự.
- \(1-S\) là tỷ lệ có thể song song.
- \(N\) là số đơn vị xử lý.

Speedup lý tưởng theo Amdahl:

\[
\operatorname{Speedup}(N)
= \frac{1}{S+\frac{1-S}{N}}
\]

Ví dụ, nếu 20% công việc tuần tự và 80% có thể song song, khi số worker tiến đến rất lớn, speedup tối đa theo mô hình là:

\[
\frac{1}{0.2}=5
\]

Trong thực tế, overhead, tranh chấp tài nguyên và mất cân bằng có thể làm speedup thấp hơn.

### 10.2. Gustafson's Law

Với workload tăng theo số đơn vị xử lý, người dùng có thể giải quyết bài toán lớn hơn trong khoảng thời gian tương tự. Một dạng mô hình scaled speedup của Gustafson là:

\[
\operatorname{ScaledSpeedup}(N)
= N-S(N-1)
\]

Mô hình này dùng tỷ lệ tuần tự S trong thời gian chạy song song và giả định phần song song có thể mở rộng theo quy mô bài toán. Nó bổ sung góc nhìn cho Amdahl, nhưng không loại bỏ giới hạn bộ nhớ, băng thông hoặc dependency.

### 10.3. Những giới hạn khác

- **Memory bandwidth:** nhiều worker cùng đọc/ghi có thể bão hòa băng thông RAM.
- **I/O bandwidth:** pipeline có thể bị giới hạn bởi đĩa hoặc mạng.
- **Synchronization:** lock và barrier làm worker chờ nhau.
- **Communication:** trao đổi dữ liệu giữa partition hoặc node có thể tốn thời gian.
- **Load imbalance:** công việc phân bố không đều.
- **Critical path:** dependency tuần tự giới hạn thời gian hoàn thành.
- **Resource contention:** CPU, cache, GPU, connection pool hoặc thiết bị bị tranh chấp.

## 11. Chọn mô hình phù hợp

| Đặc điểm workload | Mô hình thường phù hợp | Cần chú ý |
|---|---|---|
| Cùng phép toán trên nhiều phần tử độc lập | Data parallelism | Partition, locality, reduce, memory bandwidth |
| Nhiều hoạt động khác nhau có thể chạy độc lập | Task parallelism | Dependency graph, critical path, task granularity |
| Nhiều item đi qua cùng chuỗi bước xử lý | Pipeline parallelism | Stage balance, queue, backpressure, ordering |
| Một stage có nhiều item độc lập | Pipeline + data parallelism | Chia worker trong stage và giới hạn tài nguyên |
| Một quy trình có nhiều nhánh rồi hội tụ | Task parallelism/fork-join | Join, lỗi nhánh và đồng bộ kết quả |
| Công việc không đều, khó chia tĩnh | Dynamic task scheduling | Queue overhead và work stealing |

### 11.1. Các câu hỏi ra quyết định

1. Có thể chia dữ liệu mà không cần trao đổi thường xuyên không?
2. Có nhiều hoạt động độc lập hay chỉ một phép toán lặp lại?
3. Quy trình có stage rõ ràng và nhiều item chạy chồng lấp không?
4. Kết quả có cần đúng thứ tự đầu vào không?
5. Có trạng thái dùng chung hoặc tài nguyên độc quyền không?
6. Chi phí mỗi task có đủ lớn để bù overhead điều phối không?
7. Điểm nghẽn là CPU, memory bandwidth, I/O hay dependency?
8. Có thể giảm công việc hoặc thay đổi thuật toán trước khi thêm worker không?

## 12. Ví dụ tổng hợp: xử lý video

Một hệ thống xử lý video có thể gồm:

~~~text
Nguồn video
    │
    ▼
Stage 1: Nhận frame
    │
    ▼
Queue frame
    │
    ▼
Stage 2: Giải mã frame
    │
    ▼
Stage 3: Phân tích frame
    │
    ▼
Stage 4: Mã hóa / ghi kết quả
~~~

### 12.1. Pipeline parallelism

Các stage nhận, giải mã, phân tích và mã hóa có thể xử lý những frame khác nhau cùng lúc. Khi frame 10 đang được phân tích, frame 11 có thể được giải mã và frame 12 có thể đang được nhận.

### 12.2. Data parallelism bên trong stage

Một frame lớn có thể được chia thành tile để nhiều worker cùng áp dụng phép biến đổi hoặc phân tích trên các vùng độc lập. Sau đó kết quả tile được ghép lại.

### 12.3. Task parallelism bên trong một frame

Một số bước phân tích khác nhau có thể chạy đồng thời trên cùng frame, ví dụ phát hiện chuyển động và nhận diện vùng quan tâm, nếu chúng không có dependency chưa được thỏa mãn.

### 12.4. Kết hợp và quản lý kết quả

Hệ thống cần:

- Gắn frame ID hoặc sequence number.
- Giới hạn queue giữa stage để kiểm soát bộ nhớ.
- Xác định frame nào có thể bỏ khi trễ và frame nào bắt buộc xử lý.
- Đồng bộ khi nhiều nhánh cùng tạo kết quả cho một frame.
- Theo dõi stage nào là bottleneck.
- Hủy hoặc dọn dữ liệu frame khi pipeline dừng hoặc gặp lỗi.

Ví dụ cho thấy ba mô hình có thể cùng xuất hiện trong một runtime. Chúng bổ sung nhau theo từng tầng của bài toán.

## 13. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xem xét |
|---|---|---|
| Chia partition quá nhỏ | Overhead task/queue lớn | Tăng batch hoặc chunk size |
| Chia partition quá lớn | Mất cân bằng, worker rảnh chờ | Chia nhỏ hoặc dùng dynamic scheduling |
| Nhiều worker ghi cùng biến tổng | Lost update hoặc data race | Local reduction, atomic hoặc lock |
| Bỏ qua dependency giữa task | Đọc dữ liệu chưa sẵn sàng hoặc kết quả sai | Task graph và dependency rõ ràng |
| Một stage chậm hơn nhiều | Queue trước stage tăng, throughput bị giới hạn | Tối ưu hoặc tăng worker ở bottleneck |
| Queue pipeline không giới hạn | Bộ nhớ và latency tăng liên tục | Bounded queue và backpressure |
| Chỉ đo CPU utilization | Bỏ sót I/O, lock hoặc critical path | Đo queue wait, stage time và resource usage |
| Giả định kết quả luôn đúng thứ tự | Kết quả đến sai thứ tự nghiệp vụ | Sequence number và reorder buffer |
| Reduce số thực theo thứ tự thay đổi | Kết quả lệch do làm tròn | Thứ tự reduce cố định hoặc thuật toán phù hợp |
| Tăng worker vô hạn | Tranh chấp CPU, cache, RAM và I/O | Giới hạn concurrency theo tài nguyên |

## 14. Quan sát và đo hiệu quả song song

Các chỉ số hữu ích:

| Chỉ số | Ý nghĩa |
|---|---|
| Worker utilization | Mức thời gian worker thực sự làm việc |
| Throughput | Số item hoặc task hoàn tất trong một đơn vị thời gian |
| End-to-end latency | Thời gian từ đầu vào đến kết quả |
| Queue depth | Số việc đang chờ giữa các stage hoặc worker |
| Queue wait time | Thời gian công việc chờ được xử lý |
| Stage duration | Thời gian từng stage thực hiện |
| Load imbalance | Chênh lệch thời gian hoặc số việc giữa worker |
| Synchronization wait | Thời gian chờ lock, barrier hoặc join |
| Communication cost | Thời gian trao đổi hoặc sao chép dữ liệu |
| Speedup | Tỷ lệ thời gian tuần tự so với thời gian song song |
| Efficiency | Speedup chia cho số đơn vị xử lý |

Speedup và efficiency cần được đo với cùng quy mô bài toán nếu muốn so sánh trực tiếp. Nếu số worker tăng nhưng throughput không tăng, cần tìm bottleneck thay vì tiếp tục tăng concurrency.

### 14.1. Phân biệt throughput và latency

Pipeline có thể tăng throughput bằng cách cho nhiều item ở các stage khác nhau cùng tiến triển, nhưng latency của một item vẫn gần tổng thời gian các stage cộng overhead. Vì thế, throughput cao hơn không nhất thiết làm một yêu cầu riêng lẻ hoàn tất nhanh hơn.

Task parallelism có thể giảm latency nếu các nhánh độc lập chạy cùng lúc; data parallelism có thể giảm thời gian xử lý một tập dữ liệu lớn nếu chi phí chia và tổng hợp không quá cao.

## 15. Nguyên tắc thiết kế

1. **Phân rã theo cấu trúc thật của công việc.** Chọn data, task hoặc pipeline theo dữ liệu, hoạt động và stage hiện có.
2. **Lập dependency trước khi chạy song song.** Không thực hiện một bước khi đầu vào hoặc tài nguyên bắt buộc chưa sẵn sàng.
3. **Chọn granularity phù hợp.** Tránh task quá nhỏ và partition quá lớn.
4. **Giảm chia sẻ trạng thái có thể thay đổi.** Ưu tiên ownership theo partition, dữ liệu bất biến hoặc kết quả cục bộ rồi tổng hợp.
5. **Giữ queue có giới hạn.** Dùng backpressure để kiểm soát tốc độ và bộ nhớ.
6. **Cân bằng tải ở đúng tầng.** Data partition, task queue và pipeline stage có cách cân bằng khác nhau.
7. **Xác định thứ tự kết quả.** Dùng ID và reorder nếu nghiệp vụ yêu cầu thứ tự.
8. **Thiết kế lỗi và cancellation.** Một nhánh thất bại cần quy tắc dừng, thử lại hoặc trả kết quả một phần.
9. **Đo bottleneck trước khi tăng worker.** Phân biệt giới hạn CPU, memory bandwidth, I/O, synchronization và critical path.
10. **Đánh giá tính tái lập.** Nếu kết quả số học hoặc thứ tự đầu ra cần ổn định, xác định quy tắc reduce và phát kết quả rõ ràng.

## 16. Câu hỏi tự kiểm tra

**Câu 1.** Data parallelism chia công việc theo cách nào?

**Trả lời:** Chia tập dữ liệu thành nhiều phần và áp dụng cùng một phép xử lý lên các phần đó, sau đó có thể ghép hoặc tổng hợp kết quả.

**Câu 2.** Task parallelism khác data parallelism thế nào?

**Trả lời:** Task parallelism chia thành các hoạt động hoặc task khác nhau có thể tiến triển độc lập; data parallelism áp dụng cùng quy tắc xử lý lên nhiều partition dữ liệu.

**Câu 3.** Pipeline parallelism tạo song song bằng cách nào?

**Trả lời:** Chia quy trình thành các stage nối tiếp, cho phép nhiều đầu vào khác nhau được xử lý đồng thời ở các stage khác nhau.

**Câu 4.** Vì sao task graph cần biểu diễn dependency?

**Trả lời:** Scheduler chỉ nên chạy task khi các đầu vào và điều kiện bắt buộc đã sẵn sàng; thiếu dependency có thể tạo kết quả sai.

**Câu 5.** Critical path giới hạn điều gì?

**Trả lời:** Nó đặt giới hạn cho thời gian hoàn thành do chuỗi dependency dài nhất; thêm worker không rút ngắn một nhánh tuần tự không thể chia nhỏ.

**Câu 6.** Trong pipeline, stage chậm nhất ảnh hưởng throughput thế nào?

**Trả lời:** Khi pipeline đầy, stage chậm nhất thường giới hạn tốc độ toàn pipeline, trừ khi tài nguyên dùng chung tạo bottleneck khác.

**Câu 7.** Vì sao queue giữa các stage cần giới hạn?

**Trả lời:** Để tránh stage sản xuất nhanh hơn tích lũy vô hạn item chờ, làm bộ nhớ và độ trễ tăng; backpressure giúp điều chỉnh tốc độ.

**Câu 8.** Map-reduce giúp giảm loại tranh chấp nào?

**Trả lời:** Mỗi partition có thể tính kết quả cục bộ rồi reduce, giảm việc nhiều worker cùng cập nhật một biến tổng dùng chung.

**Câu 9.** Vì sao kết quả reduce số thực có thể khác khi chạy song song?

**Trả lời:** Phép toán dấu phẩy động có sai số làm tròn và phép cộng không kết hợp tuyệt đối; thứ tự nhóm/tổng hợp có thể làm kết quả thay đổi.

**Câu 10.** Pipeline throughput cao có nghĩa latency của từng item thấp không?

**Trả lời:** Không nhất thiết. Pipeline tăng số item hoàn tất theo thời gian nhờ chồng lấp stage; latency một item vẫn phụ thuộc tổng thời gian đi qua các stage và hàng đợi.

## 17. Tóm lược tư duy

**Data parallelism** chia dữ liệu thành partition và áp dụng cùng một phép xử lý lên mỗi phần. **Task parallelism** chia công việc thành các hoạt động khác nhau, có thể chạy đồng thời khi dependency cho phép. **Pipeline parallelism** chia quy trình thành các stage nối tiếp để nhiều đầu vào được xử lý chồng lấp ở các giai đoạn khác nhau.

Ba mô hình có thể kết hợp trong cùng một chương trình. Hiệu quả phụ thuộc granularity, dependency, critical path, cân bằng tải, locality, băng thông, đồng bộ và chi phí điều phối. Pipeline thường nhắm đến throughput; data parallelism có thể tăng tốc xử lý tập dữ liệu; task parallelism có thể rút ngắn thời gian khi các nhánh độc lập chạy đồng thời.

Muốn chọn đúng mô hình, hãy nhìn vào cấu trúc công việc trước, sau đó xác định dữ liệu và tài nguyên được chia sẻ, điểm cần đồng bộ, cách tổng hợp kết quả và cách xử lý khi một phần thất bại. Đây là cách runtime của chương trình và phần mềm nói chung khai thác song song mà vẫn giữ được tính đúng đắn.
