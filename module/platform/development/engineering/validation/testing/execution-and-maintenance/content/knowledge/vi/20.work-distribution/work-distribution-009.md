# Đánh giá tổng thời gian, thời gian chờ và chi phí chạy phân tán

Chạy test trên nhiều worker có thể rút ngắn thời gian phản hồi của CI/CD, nhưng số worker tăng không đồng nghĩa thời gian và chi phí luôn giảm. Một suite có thể hoàn thành nhanh hơn nhưng tốn nhiều worker-minute hơn; worker có thể nhàn rỗi vì shard mất cân bằng; hoặc toàn bộ pipeline bị chậm bởi queue, khởi tạo môi trường, database dùng chung và một test dài không thể chia nhỏ.

Để đánh giá một phương án phân phối công việc, cần đo riêng **tổng thời gian đầu-cuối**, **thời gian chờ**, **thời gian thực thi hữu ích**, **mức sử dụng worker** và **chi phí tài nguyên**. Các chỉ số này trả lời những câu hỏi khác nhau: người phát triển phải đợi bao lâu, tài nguyên đã làm việc bao lâu, phần nào đang nằm trên đường găng và mỗi lần chạy test tiêu tốn bao nhiêu.

## 1. Mô hình một đợt kiểm thử phân tán

Trong một đợt test phân tán, bộ điều phối nhận danh sách test hoặc job, chia chúng thành các nhóm công việc, đưa vào queue và phân cho worker. Mỗi worker chuẩn bị môi trường, chạy phần việc được giao, thu thập kết quả rồi gửi về bộ điều phối.

Một đợt chạy thường gồm các giai đoạn:

1. **Queue:** chờ slot CI, worker hoặc tài nguyên cần thiết.
2. **Provision:** cấp máy/runner/container, tải image và khởi tạo process.
3. **Setup:** checkout source, cài dependency, chuẩn bị database, fixture và test environment.
4. **Execution:** chạy test, gọi service, chờ I/O và thực hiện assertion.
5. **Collection:** thu report, log, trace, screenshot và artifact.
6. **Teardown:** dừng browser, giải phóng container, xóa fixture và thu hồi worker.
7. **Aggregation:** chờ các shard cần thiết kết thúc và tổng hợp kết quả.

Không phải pipeline nào cũng có đủ các giai đoạn riêng biệt. Một số bước có thể chạy song song hoặc được cache. Khi đo, hãy thống nhất điểm bắt đầu và kết thúc để so sánh các lần chạy công bằng.

```mermaid
flowchart TD
    A[Nhận test suite] --> B[Đưa job vào queue]
    B --> C[Cấp worker và môi trường]
    C --> D[Chia test thành shard]
    D --> E1[Worker 1]
    D --> E2[Worker 2]
    D --> E3[Worker N]
    E1 --> F[Thu report và artifact]
    E2 --> F
    E3 --> F
    F --> G[Tổng hợp kết quả]
    G --> H[Giải phóng tài nguyên]
```

Phân phối công việc có thể diễn ra trước khi worker được cấp, hoặc bộ điều phối có thể tạo worker trước rồi gửi task động vào queue. Kiến trúc cụ thể quyết định thời gian setup có được chồng lấp với execution hay không.

## 2. Phân biệt các loại thời gian

Không nên dùng một con số duration duy nhất để kết luận hiệu quả. Một pipeline mất 12 phút có thể gồm 4 phút chờ runner, 2 phút setup và 6 phút chạy test. Một pipeline khác mất 10 phút nhưng sử dụng gấp đôi tài nguyên. Hai pipeline có trải nghiệm và chi phí khác nhau.

| Chỉ số | Định nghĩa | Trả lời câu hỏi |
|---|---|---|
| Wall-clock time | Thời gian thực tế từ mốc bắt đầu đến mốc kết thúc | Người dùng đợi bao lâu? |
| Queue wait | Thời gian job chờ trước khi được cấp worker/slot | Có thiếu năng lực runner không? |
| Provision time | Thời gian cấp và khởi tạo worker | Tạo môi trường mất bao lâu? |
| Setup time | Checkout, cài dependency, seed data và chuẩn bị fixture | Phần chuẩn bị chiếm bao nhiêu? |
| Execution time | Khoảng thời gian worker thực hiện test | Test và thao tác liên quan mất bao lâu? |
| Internal wait | Thời gian chờ network, database, service, lock, polling hoặc backoff | Test bị chặn ở đâu? |
| Collection/teardown | Thu thập artifact và giải phóng tài nguyên | Kết thúc một run tốn thêm bao lâu? |
| CPU time | Tổng thời gian CPU thực sự được dùng | Khối lượng tính toán là bao nhiêu? |
| Worker-minutes | Tổng thời gian worker được cấp, cộng trên tất cả worker | Tài nguyên đã được giữ bao lâu? |

Wall-clock time là thời gian trên đường thực tế của pipeline. CPU time hoặc tổng worker-minutes có thể lớn hơn wall-clock time vì nhiều worker hoạt động đồng thời.

### 2.1. Công thức tổng thời gian đầu-cuối

Với một pipeline chạy tuần tự theo các giai đoạn:

```text
T_end_to_end =
    T_queue
  + T_provision
  + T_setup
  + T_execution
  + T_collection
  + T_teardown
```

Đây là cách phân rã để lập ngân sách thời gian. Trong hệ thống thực, các giai đoạn có thể chồng lấp. Khi đó không thể cộng duration của mọi worker để ra wall-clock time; phải đo từ timestamp của pipeline và từng giai đoạn, rồi xác định khoảng nào nằm trên đường găng.

Ví dụ, 4 worker cùng setup trong 2 phút thì wall-clock setup có thể chỉ là 2 phút, nhưng tổng tài nguyên setup là 8 worker-minute. Nếu worker setup song song với bước chuẩn bị khác, wall-clock của toàn pipeline còn phụ thuộc vào bước hoàn thành cuối cùng.

### 2.2. Thời gian chờ ở nhiều tầng

Thời gian chờ không chỉ là queue trước khi chạy:

- **Queue wait:** job chờ slot vì giới hạn concurrency hoặc runner đang bận.
- **Provision wait:** chờ máy ảo, container, browser node hoặc database sẵn sàng.
- **Dependency wait:** chờ service, API, database connection hoặc lock.
- **Synchronization wait:** worker chờ barrier, shard khác hoặc bước phụ thuộc.
- **Polling wait:** test chờ trạng thái bất đồng bộ đạt điều kiện.
- **Retry backoff:** ứng dụng hoặc test chờ trước lần thử tiếp theo.
- **Resource contention:** worker chậm do CPU, RAM, disk, network hoặc connection pool bị tranh chấp.
- **Tail wait:** pipeline đã có phần lớn shard hoàn tất nhưng phải chờ shard cuối cùng.

Phân biệt queue wait bên ngoài với internal wait trong test rất quan trọng. Tăng số worker có thể giảm queue wait nhưng làm database contention tăng; khi đó execution time và internal wait lại dài hơn.

## 3. Đo thời gian bằng timestamp và trace

Mỗi job và worker cần ghi timestamp cho các mốc quan trọng. Nên dùng clock đồng bộ hoặc timestamp do nền tảng CI cấp để so sánh sự kiện giữa máy. Trong cùng một process, monotonic clock phù hợp để đo elapsed duration vì không bị ảnh hưởng khi đồng hồ hệ thống được điều chỉnh.

Một bộ mốc tối thiểu:

| Mốc | Ý nghĩa |
|---|---|
| queued_at | Job được đưa vào queue |
| worker_assigned_at | Bộ điều phối gán worker |
| worker_ready_at | Worker sẵn sàng nhận việc |
| setup_started_at / setup_finished_at | Thời gian chuẩn bị |
| test_started_at / test_finished_at | Thời gian thực thi test |
| artifact_upload_started_at / artifact_upload_finished_at | Thời gian thu artifact |
| worker_released_at | Tài nguyên được giải phóng |
| pipeline_finished_at | Pipeline kết thúc và tổng hợp xong |

Từ các mốc này, có thể tính:

```text
queue_wait = worker_assigned_at - queued_at
provision_time = worker_ready_at - worker_assigned_at
setup_time = setup_finished_at - setup_started_at
execution_time = test_finished_at - test_started_at
collection_time = artifact_upload_finished_at - artifact_upload_started_at
worker_lifetime = worker_released_at - worker_assigned_at
```

Trong thực tế, mỗi nền tảng có thể định nghĩa mốc "worker ready" khác nhau. Ghi rõ semantics của metric để tránh so sánh queue time của một runner với provision time của runner khác.

### 3.1. Không cộng các thời gian song song một cách sai lệch

Giả sử ba worker chạy đồng thời:

| Worker | Bắt đầu | Kết thúc | Duration |
|---|---:|---:|---:|
| W1 | 0 phút | 8 phút | 8 phút |
| W2 | 0 phút | 6 phút | 6 phút |
| W3 | 0 phút | 10 phút | 10 phút |

Tổng worker execution là 24 worker-minute, nhưng wall-clock execution là 10 phút vì pipeline chờ worker cuối cùng. Nếu cộng duration của ba worker rồi báo "suite mất 24 phút", kết luận sẽ sai đối với thời gian người dùng chờ.

Ngược lại, nếu chỉ báo 10 phút, nhóm không nhìn thấy lượng tài nguyên đã dùng. Cần giữ cả wall-clock và tổng worker-minutes.

### 3.2. Đo thời gian chờ trong test

Với test API hoặc UI, nên tách thời gian gọi request, thời gian server xử lý và thời gian client chờ. Ví dụ một test polling job trong 20 giây có thể chỉ tiêu thụ vài trăm mili giây CPU nhưng vẫn giữ worker và test slot trong 20 giây.

Ghi thêm:

- Thời điểm bắt đầu chờ và điều kiện cần đạt.
- Số lần polling và khoảng cách giữa các lần.
- Response/status của từng lần hoặc các lần đại diện.
- Timeout/deadline và thời gian còn lại.
- Retry count, backoff và nguyên nhân retry.

Không xem polling hoặc backoff là thời gian miễn phí. Nó có thể không dùng nhiều CPU nhưng vẫn giữ worker, browser, container, connection hoặc quota dịch vụ.

## 4. Đánh giá thời gian hoàn thành của một nhóm worker

Khi các task độc lập được chia cho nhiều worker, thời gian hoàn thành của nhóm là thời điểm worker cuối cùng kết thúc. Đại lượng này thường được gọi là **makespan**.

Nếu worker i nhận tập task S_i, makespan là:

```text
T_makespan = max_i(sum(duration(task) for task in S_i))
```

Công thức trên giả định mỗi worker xử lý task tuần tự, task không bị preempt và chưa tính setup/queue riêng. Với task có dependency, cần tính thêm đường găng của đồ thị công việc.

### 4.1. Cận dưới của makespan

Với W worker giống nhau, tổng khối lượng công việc P và task dài nhất L:

```text
T_makespan >= max(P / W, L)
```

P / W là thời gian lý tưởng nếu chia đều hoàn hảo. L là cận dưới do một task không thể hoàn tất nhanh hơn thời lượng của chính nó nếu không chia nhỏ được.

Nếu có dependency giữa các task, thời gian của critical path cũng là một cận dưới. Thêm worker không giúp rút ngắn một chuỗi công việc bắt buộc chạy nối tiếp.

### 4.2. Ví dụ chia test cho 4 worker

Giả sử suite có 10 test với thời gian lịch sử như sau:

| Test | Thời gian |
|---|---:|
| A | 30 phút |
| B | 25 phút |
| C | 20 phút |
| D | 15 phút |
| E | 10 phút |
| F | 10 phút |
| G | 8 phút |
| H | 7 phút |
| I | 5 phút |
| J | 5 phút |
| **Tổng** | **135 phút** |

Chia gần cân bằng theo thời lượng:

| Worker | Các test được giao | Tổng thời gian |
|---|---|---:|
| W1 | A + H | 37 phút |
| W2 | B + G | 33 phút |
| W3 | C + E + I | 35 phút |
| W4 | D + F + J | 30 phút |

Makespan là 37 phút, do W1 hoàn tất cuối. Cận dưới lý tưởng là max(135 / 4, 30) = 33,75 phút. Phân phối này khá cân bằng và mức sử dụng worker trong khoảng chạy 37 phút là:

```text
utilization = total_work / (worker_count * makespan)
            = 135 / (4 * 37)
            = 91.2%
```

Tổng worker-minutes là 148. Có 13 worker-minute không được dùng cho test trong khoảng makespan, chủ yếu do các worker kết thúc sớm hơn W1. Thời gian này chưa bao gồm setup, queue và teardown.

## 5. Static sharding và dynamic scheduling

Có hai cách phân phối phổ biến:

**Static sharding** chia trước danh sách test thành các shard cố định. Mỗi worker nhận một shard và chạy hết phần việc đó. Cách này đơn giản, dễ tái lập và thuận tiện khi cần chạy lại một shard. Tuy nhiên, nếu thời lượng test thay đổi hoặc số lượng test mỗi shard cân bằng theo số lượng thay vì thời gian, worker có thể kết thúc lệch nhau.

**Dynamic scheduling** đưa task vào một queue chung. Worker rảnh sẽ lấy task tiếp theo. Cách này thường cân bằng tốt hơn khi thời lượng task không đồng đều, nhưng cần cơ chế claim task, ghi nhận trạng thái và xử lý worker chết. Nếu task quá nhỏ, chi phí điều phối và khởi tạo có thể lớn hơn lợi ích.

| Tiêu chí | Static sharding | Dynamic scheduling |
|---|---|---|
| Cách giao việc | Phân nhóm trước khi chạy | Worker lấy việc khi sẵn sàng |
| Cân bằng thời lượng | Phụ thuộc thuật toán chia shard | Tự cân bằng theo task còn trong queue |
| Tính tái lập | Dễ giữ mapping shard ổn định | Cần log thứ tự claim và worker |
| Chi phí điều phối | Thấp | Cao hơn |
| Worker chết giữa chừng | Thường phải chạy lại shard | Có thể đưa task chưa hoàn tất về queue nếu an toàn |
| Phù hợp | Suite ổn định, thời lượng tương đối đều | Suite có thời lượng lệch hoặc thay đổi nhiều |

### 5.1. Chia theo thời lượng thay vì số lượng test

Nếu một shard có 20 test nhỏ và shard khác có 5 test lớn, chia đều số lượng không tạo ra makespan cân bằng. Dùng thời lượng lịch sử theo test hoặc class để ước lượng khối lượng.

Một heuristic đơn giản là **Longest Processing Time first (LPT)**:

1. Sắp xếp task theo duration ước lượng giảm dần.
2. Gán task tiếp theo cho worker đang có tổng thời lượng dự kiến thấp nhất.
3. Cập nhật tổng duration của worker.
4. Tiếp tục cho đến khi hết task.

LPT thường tạo phân phối tốt hơn chia vòng tròn hoặc chia theo số lượng, nhưng duration lịch sử chỉ là ước lượng. Test phụ thuộc môi trường, cache, network hoặc dữ liệu có thể thay đổi thời gian giữa các lần chạy.

### 5.2. Chọn kích thước task

Task quá lớn làm giảm khả năng cân bằng: một test class dài 25 phút có thể giữ worker đến cuối. Task quá nhỏ lại tăng chi phí scheduling, setup fixture, tạo browser context và upload artifact.

Chọn đơn vị chia phù hợp:

- Theo test method nếu setup nhẹ và test độc lập.
- Theo test class nếu class chia sẻ fixture hoặc setup đắt.
- Theo package/module nếu cần cô lập môi trường.
- Theo job/stage nếu có dependency hoặc resource profile riêng.

Không chia nhỏ test bằng cách phá vỡ tính cô lập hoặc chia sẻ mutable fixture không an toàn. Thời gian setup và teardown của mỗi task phải được tính vào quyết định kích thước.

## 6. Dependency và critical path

Không phải mọi công việc đều có thể chạy song song. Một số bước phải hoàn thành trước bước khác:

- Build artifact phải xong trước integration test.
- Database migration phải xong trước test truy cập schema mới.
- Test environment phải sẵn sàng trước khi khởi chạy test.
- Kết quả các shard phải được tổng hợp trước khi tạo báo cáo release.

Mô hình hóa dependency thành directed acyclic graph (DAG). **Critical path** là chuỗi task có tổng thời lượng lớn nhất trong các đường đi phụ thuộc. Thời gian hoàn thành tối thiểu không thể nhỏ hơn độ dài critical path.

```mermaid
flowchart LR
    A[Build 4m] --> B[Deploy test env 5m]
    B --> C[Integration shard 1 12m]
    B --> D[Integration shard 2 8m]
    B --> E[Integration shard 3 10m]
    C --> F[Aggregate 2m]
    D --> F
    E --> F
    F --> G[Release gate 1m]
```

Trong sơ đồ, ba shard chạy song song sau khi environment sẵn sàng. Shard 1 dài nhất nên là phần execution trên critical path. Tăng worker cho shard 2 hoặc 3 không làm pipeline nhanh hơn nếu shard 1 vẫn mất 12 phút. Muốn giảm makespan, cần tối ưu phần nằm trên critical path hoặc chia nhỏ task dài nếu có thể.

## 7. Queue wait và năng lực của runner pool

Queue wait tăng khi số job đến nhanh hơn khả năng xử lý của runner pool, khi concurrency limit thấp hoặc khi một loại runner khan hiếm. Thêm worker cho một job đang chạy không nhất thiết giải quyết được queue wait của các job khác nếu pool đã hết capacity.

Theo dõi:

- Số job đang chờ và số worker đang bận.
- Queue wait p50, p90, p95 và p99.
- Tỷ lệ worker theo loại CPU/RAM/OS.
- Thời gian worker ở trạng thái provisioning.
- Tỷ lệ job bị giữ vì concurrency limit, quota hoặc lock.
- Số job bị hủy hoặc hết hạn trong queue.

Nếu queue wait cao nhưng worker utilization thấp, có thể có vấn đề scheduling, worker label không khớp hoặc tài nguyên cần thiết không được cấp. Nếu queue wait cao và utilization gần 100%, pool có thể thiếu năng lực hoặc nhu cầu tăng đột biến.

### 7.1. Định luật Little như một công cụ suy luận

Trong một hệ thống ổn định, định luật Little liên hệ số lượng công việc trung bình trong hệ thống L, throughput trung bình λ và thời gian trung bình W:

```text
L = λ * W
```

Ví dụ, nếu runner pool nhận trung bình 6 job mỗi phút và mỗi job ở trong hệ thống trung bình 2 phút, số job trung bình đang chạy hoặc chờ là khoảng 12. Cần xác định rõ phạm vi đo: nếu W chỉ tính queue wait thì L phải là số job đang ở queue; nếu W tính cả queue và execution thì L là số job trong toàn hệ thống.

Định luật Little áp dụng cho hệ thống ổn định trong khoảng quan sát phù hợp. Không dùng một khoảng thời gian có đợt tăng tải mạnh hoặc hệ thống chưa ổn định để suy ra capacity dài hạn mà không nêu giới hạn.

## 8. Worker utilization và hiệu quả song song

**Worker utilization** cho biết tỷ lệ thời gian worker được cấp mà worker thực hiện công việc được tính là hữu ích. Cần định nghĩa "hữu ích" nhất quán: test process đang chạy nhưng bị block chờ database có thể được tính là busy time, song không phải CPU time.

Một công thức đơn giản:

```text
U = useful_worker_time / allocated_worker_time

allocated_worker_time = worker_count * wall_clock_window
```

Với các worker có thời gian cấp khác nhau, cộng duration được cấp của từng worker thay vì lấy số worker cố định nhân wall-clock.

Utilization thấp có thể do:

- Shard không cân bằng.
- Queue task rỗng vì task trước quá dài.
- Barrier chờ worker khác.
- Setup hoặc teardown lặp trên từng worker.
- Worker bị thiếu task do batch size quá lớn.
- Dependency chậm khiến worker giữ slot nhưng không tiến triển.
- Worker được cấp quá sớm trước khi task sẵn sàng.

Utilization cao không tự động có nghĩa hệ thống hiệu quả. Worker có thể bận retry liên tục, polling quá dày hoặc xử lý lại cùng dữ liệu. Cần kết hợp throughput, first-attempt pass rate, thời gian chờ và kết quả nghiệp vụ.

### 8.1. Speedup và parallel efficiency

Speedup so sánh thời gian chạy tuần tự với thời gian chạy song song:

```text
Speedup(W) = T_serial / T_parallel(W)

Parallel efficiency(W) = Speedup(W) / W
```

Nếu một suite mất 135 phút với một worker và 37 phút với 4 worker:

```text
Speedup(4) = 135 / 37 = 3.65
Efficiency(4) = 3.65 / 4 = 91.2%
```

Đây là hiệu quả thời gian trong ví dụ đơn giản, chưa tính khác biệt loại máy và setup. Khi số worker tăng, efficiency thường giảm do setup, scheduling, contention, synchronization và phần việc không thể song song.

### 8.2. Amdahl's Law

Nếu tỷ lệ p của công việc có thể song song và phần còn lại phải tuần tự, speedup lý tưởng với W worker bị giới hạn bởi:

```text
Speedup(W) = 1 / ((1 - p) + p / W)
```

Ví dụ, nếu 80% thời gian có thể song song (p = 0.8), 20% còn lại phải tuần tự, speedup tối đa khi số worker tiến tới rất lớn là 5 lần. Thêm worker vượt một ngưỡng sẽ mang lại lợi ích nhỏ nếu chưa giảm được phần tuần tự.

Trong CI, phần tuần tự có thể là build, migration, deploy environment, một test dài không thể chia, tổng hợp report hoặc release gate. Tối ưu các bước này thường có giá trị hơn việc tăng worker vô hạn.

## 9. Đo chi phí chạy phân tán

Chi phí không chỉ là thời gian wall-clock. Một run nhanh hơn có thể giữ nhiều worker hơn, dùng máy lớn hơn hoặc tạo nhiều môi trường phụ trợ hơn.

Mô hình chi phí tổng quát:

```text
Total cost =
    compute cost
  + storage/artifact cost
  + network/data transfer cost
  + orchestration cost
  + shared service/database cost
  + license or capacity cost
```

Với worker i có đơn giá r_i theo phút và thời gian được cấp b_i:

```text
Compute cost = sum(r_i * b_i)
```

Nếu worker cùng loại và đơn giá r:

```text
Compute cost = r * total_worker_minutes
```

Nền tảng có thể làm tròn thời gian billing theo phút, tính phí tối thiểu mỗi job hoặc áp dụng quota thay vì đơn giá tuyến tính. Khi đó dùng số liệu billing thực tế thay vì chỉ ước lượng từ duration.

### 9.1. Những thành phần chi phí thường bị bỏ sót

- Worker được provision nhưng đang chờ queue hoặc dependency.
- Container/image pull, cache miss và cài dependency lặp.
- Browser farm, database, message broker và service environment dùng chung.
- Snapshot, log, trace, video và screenshot lưu quá lâu.
- Upload/download artifact giữa region hoặc network boundary.
- License tính theo worker, concurrent session hoặc test node.
- Retry làm chạy lại test hoặc job đã tiêu tốn tài nguyên.
- Worker không được teardown sau failure và tiếp tục bị tính phí.

Phân biệt **chi phí được cấp phát** với **chi phí hữu ích**. Một worker có thể dùng ít CPU nhưng vẫn được billing trong toàn bộ thời gian giữ máy.

### 9.2. Cost per run và cost per successful result

Hai chỉ số hữu ích:

```text
Cost per run = total run cost / number of completed runs

Cost per successful run =
    total run cost / number of successful runs
```

Cost per successful run giúp thấy tác động của flaky test, retry và job failure. Một cấu hình có cost per run thấp nhưng tỷ lệ thành công thấp có thể đắt hơn khi tính trên một kết quả CI đáng tin cậy.

Khi so sánh, cần dùng cùng định nghĩa "successful". Không tính một run pass sau retry là tương đương pass ở attempt đầu nếu tổ chức đang theo dõi flaky rate.

## 10. Ví dụ đánh đổi giữa thời gian và chi phí

Giả sử suite có 135 phút công việc tuần tự. Worker cùng loại có đơn giá giả định 0,04 đơn vị tiền cho mỗi worker-minute. Bảng sau là số liệu minh họa, chưa tính queue, setup, storage hoặc phí tối thiểu:

| Cấu hình | Wall-clock | Worker-minutes | Chi phí compute | Speedup so với 1 worker |
|---|---:|---:|---:|---:|
| 1 worker | 135 phút | 135 | 5,40 | 1,00x |
| 4 worker | 37 phút | 148 | 5,92 | 3,65x |
| 8 worker | 31 phút | 248 | 9,92 | 4,35x |

Với 4 worker, thời gian giảm khoảng 72,6% so với tuần tự và chi phí compute tăng khoảng 9,6%. Với 8 worker, thời gian chỉ giảm thêm 6 phút so với 4 worker, nhưng worker-minutes tăng 100 phút. Task dài nhất 30 phút giới hạn lợi ích; nếu không chia được task đó, 8 worker không thể đưa execution xuống thấp hơn 30 phút trong mô hình này.

Đây không phải khuyến nghị chọn một số worker cố định. Kết quả thật phụ thuộc vào đơn giá, loại máy, setup, queue, contention và khả năng chia nhỏ test. Hãy đo trên workload đại diện trước khi quyết định.

## 11. Resource contention làm thời gian và chi phí tăng

Khi tăng concurrency, các worker có thể tranh chấp tài nguyên dùng chung:

- Database connection pool, CPU, I/O và lock.
- API rate limit hoặc quota của sandbox.
- Message broker partition/consumer capacity.
- Browser node, GPU hoặc display server.
- Filesystem, thư mục download và port cố định.
- Shared test account, fixture hoặc dữ liệu có thể thay đổi.

Hệ quả là từng test chạy chậm hơn, timeout tăng và retry nhiều hơn. Một cấu hình 8 worker có thể có tổng worker-minutes cao hơn nhưng throughput không tăng tương ứng.

Theo dõi các chỉ số theo mức concurrency:

| Tài nguyên | Chỉ số |
|---|---|
| CPU | Utilization, throttling, load average |
| Memory | Working set, peak memory, OOM/restart |
| Disk | IOPS, queue depth, throughput, cache hit |
| Network | Latency, throughput, retransmission |
| Database | Active connections, lock wait, query latency, pool saturation |
| API/service | Request rate, 429/5xx, p95/p99 latency |
| Browser | Số session, startup time, crash và memory |
| Test data | Conflict, duplicate, cleanup time và lock contention |

Nếu tăng worker khiến p95 execution time của test tăng mạnh, hãy xác định bottleneck trước khi tiếp tục tăng concurrency.

## 12. Đo p50, p95 và p99 thay vì chỉ nhìn trung bình

Thời gian trung bình có thể che giấu một số ít test rất chậm. Trong pipeline phân tán, các test ở đuôi phân phối thường quyết định makespan vì pipeline phải chờ worker cuối cùng.

- **p50:** một nửa quan sát hoàn tất trong thời gian này hoặc thấp hơn.
- **p95:** 95% quan sát hoàn tất trong thời gian này hoặc thấp hơn.
- **p99:** 99% quan sát hoàn tất trong thời gian này hoặc thấp hơn.

Nên theo dõi:

- Queue wait p50/p95/p99 theo runner pool.
- Setup/provision duration theo loại worker.
- Test duration p50/p95/p99 theo test ID.
- Shard completion time và tail wait.
- Artifact upload duration.
- End-to-end pipeline duration.

Không lấy p95 của từng giai đoạn rồi cộng lại để tuyên bố đó là p95 end-to-end. Phân vị của tổng phụ thuộc tương quan giữa các giai đoạn; hãy tính phân vị trực tiếp từ các run hoàn chỉnh.

## 13. Tối ưu phân phối công việc

Tối ưu nên bắt đầu từ dữ liệu quan sát được:

1. Đo baseline một worker hoặc cấu hình hiện tại.
2. Phân rã wall-clock thành queue, provision, setup, execution, collection và teardown.
3. Xác định critical path và task dài nhất.
4. Xem phân bố duration để tìm shard mất cân bằng.
5. Tăng concurrency từng bước và ghi wall-clock, worker-minutes, utilization, error rate.
6. Kiểm tra contention và tỷ lệ retry sau mỗi lần tăng.
7. Chọn cấu hình đạt mục tiêu thời gian với chi phí chấp nhận được.

### 13.1. Cải thiện cân bằng shard

- Dùng lịch sử duration theo test hoặc class.
- Dùng LPT để gán task dài trước.
- Cân nhắc dynamic queue khi duration biến động lớn.
- Tách riêng test cần môi trường đặc biệt để tránh giữ slot chung.
- Cập nhật ước lượng sau mỗi run thay vì dùng duration cũ vô thời hạn.
- Tránh chia test có setup đắt thành nhiều task quá nhỏ.

### 13.2. Giảm thời gian setup

- Cache dependency theo lockfile và runtime version.
- Dùng image runner đã chuẩn bị dependency phổ biến.
- Khởi tạo service một lần cho nhóm test nếu tính cô lập vẫn được bảo đảm.
- Tạo fixture theo namespace và dọn dẹp có kiểm soát.
- Chỉ upload artifact cần thiết; giữ trace/video theo chính sách.
- Khởi động worker gần thời điểm task sẵn sàng để giảm thời gian nhàn rỗi.

Cache cần có key dựa trên dependency, OS, runtime và cấu hình có ảnh hưởng. Cache stale có thể tạo test failure khó tái hiện; cần có cách invalidate và fallback.

### 13.3. Giảm thời gian chờ dependency

- Dùng service sandbox hoặc stub khi mục tiêu không phải kiểm tra dependency thật.
- Tạo database riêng hoặc schema riêng cho worker khi phù hợp.
- Tránh dùng chung test account có trạng thái mutable.
- Dùng connection pool phù hợp với số worker.
- Chờ trạng thái theo event hoặc polling có backoff thay vì poll dày.
- Đặt timeout theo từng dependency và deadline tổng.

Không stub dependency trong test cần xác minh tích hợp thật. Chọn mức cô lập theo mục tiêu test và giữ một tập integration test đại diện.

## 14. Ví dụ lập báo cáo cho một run

Một báo cáo tốt giúp trả lời: pipeline mất bao lâu, vì sao mất thời gian, tài nguyên tiêu tốn bao nhiêu và kết quả có đáng tin không.

Ví dụ bảng tổng hợp:

| Chỉ số | Giá trị minh họa |
|---|---:|
| End-to-end wall-clock | 46 phút |
| Queue wait | 4 phút |
| Provision + setup | 5 phút |
| Execution makespan | 32 phút |
| Collection + aggregation + teardown | 5 phút |
| Worker count | 4 |
| Allocated worker-minutes | 160 |
| Useful worker-minutes | 132 |
| Worker utilization | 82,5% |
| Test rerun | 3 |
| Fail-then-pass | 1 |
| Total compute cost | 6,40 đơn vị tiền |

Các con số được chọn để minh họa cách báo cáo; khi thu thập thực tế, cần xác nhận giai đoạn có chồng lấp hay không. Nếu 4 phút queue diễn ra trước khi worker được cấp, nó không nằm trong worker-minutes. Nếu worker đã được cấp trong lúc chờ dependency, khoảng đó có thể vẫn bị tính vào allocated worker-minutes.

Một kết luận hữu ích sẽ chỉ ra phần chi phối. Ví dụ: "Queue chiếm 4 phút; execution makespan 32 phút; W1 có 9 phút idle do shard mất cân bằng; database lock wait tăng khi chạy 4 worker." Kết luận này giúp chọn hành động cụ thể hơn câu "pipeline chậm".

## 15. Chọn số worker theo mục tiêu

Không có một số worker tối ưu cho mọi workload. Cần xác định mục tiêu ưu tiên:

| Mục tiêu | Cách chọn cấu hình |
|---|---|
| Phản hồi pull request nhanh | Tăng worker đến khi critical path, queue hoặc contention trở thành giới hạn |
| Tối thiểu chi phí | Chọn concurrency có cost per successful run thấp và thời gian trong SLA |
| Kiểm thử nightly nhiều dữ liệu | Ưu tiên throughput, nhưng giữ quota và retry budget |
| Test phụ thuộc database lớn | Giới hạn worker theo connection/lock capacity |
| Test UI/browser nặng | Giới hạn theo RAM, browser session và display capacity |
| Release gate | Ưu tiên độ tin cậy, artifact đầy đủ và first-attempt result |

Có thể đặt ngưỡng vận hành như:

- End-to-end p95 không vượt SLA.
- Queue wait p95 dưới một giới hạn.
- Worker utilization nằm trong dải mục tiêu.
- Error/timeout và fail-then-pass không tăng theo concurrency.
- Cost per successful run không vượt ngân sách.

Ngưỡng phải được chọn theo dữ liệu thực tế và mục tiêu sản phẩm. Không tối ưu utilization lên 100% bằng mọi giá: một pool không có headroom có thể khiến queue wait tăng mạnh khi tải đột biến.

## 16. Sai sót thường gặp và cách phòng tránh

| Sai sót | Hệ quả | Cách phòng tránh |
|---|---|---|
| Chỉ đo wall-clock | Không biết tài nguyên đã dùng bao nhiêu | Đo thêm worker-minutes và cost |
| Cộng duration của mọi worker thành wall-clock | Đánh giá sai thời gian người dùng chờ | Dùng makespan và timestamp đầu-cuối |
| Chia shard theo số lượng test | Worker có thời lượng lệch lớn | Chia theo duration lịch sử |
| Tăng worker mà không đo contention | Test chậm hơn, timeout và retry tăng | Tăng concurrency từng bước, theo dõi dependency |
| Bỏ qua queue wait | Nhầm thiếu worker với test chậm | Tách queue và execution |
| Bỏ qua thời gian setup/teardown | Ước lượng speedup quá cao | Tính toàn bộ lifecycle của worker |
| Chỉ nhìn duration trung bình | Không thấy tail shard | Theo dõi p95/p99 và makespan |
| Xem worker idle là hoàn toàn lãng phí | Có thể bỏ qua barrier hoặc critical path | Phân loại idle do skew, dependency hay scheduling |
| Chỉ tối ưu chi phí compute | Bỏ qua database, storage, license và retry | Tính tổng chi phí run |
| Dùng cache không có revision | Kết quả không tái lập | Pin cache key và có invalidation |
| Cho tất cả test dùng chung dữ liệu | Conflict, lock và side effect trùng | Namespace và fixture theo worker/run |
| Coi pass sau rerun là pass sạch | Che flaky và regression | Giữ first-attempt result và attempt history |

## 17. Quy trình đánh giá một phương án phân tán

1. **Xác định workload.** Ghi danh sách test/job, dependency, duration và resource profile.
2. **Đo baseline.** Thu wall-clock, queue, setup, execution, collection, worker-minutes và cost.
3. **Mô hình hóa dependency.** Xác định task độc lập, DAG và critical path.
4. **Chọn chiến lược phân phối.** Static shard, LPT hoặc dynamic queue theo đặc điểm workload.
5. **Chọn mức concurrency thử nghiệm.** Bắt đầu từ cấu hình hiện tại rồi tăng từng nấc.
6. **Thu thập số liệu theo worker.** Start/end, idle, busy, wait reason, resource utilization và test result.
7. **Tính hiệu quả.** Makespan, speedup, efficiency, utilization, worker-minutes và cost per successful run.
8. **Kiểm tra chất lượng.** First-attempt pass, retry, duplicate data, flaky rate và artifact completeness.
9. **Xác định bottleneck.** Queue, task dài, setup, dependency contention hay aggregation.
10. **Chọn cấu hình.** Cân bằng SLA, độ tin cậy và ngân sách; lưu lại cấu hình cùng metric để so sánh lần sau.

## 18. Checklist đo thời gian chờ và chi phí

**Thời gian và trace**

- [ ] Có timestamp cho queue, provision, setup, execution, collection và teardown.
- [ ] Đã định nghĩa rõ mốc bắt đầu/kết thúc của wall-clock.
- [ ] Queue wait được tách khỏi internal wait trong test.
- [ ] Có test duration và shard completion time theo worker.
- [ ] Có p50/p95/p99 cho queue, test và pipeline.
- [ ] Có dữ liệu để xác định critical path và tail worker.

**Phân phối và sử dụng worker**

- [ ] Shard được cân bằng theo thời lượng ước lượng.
- [ ] Đã chọn static hoặc dynamic scheduling phù hợp.
- [ ] Có worker busy time, idle time và wait reason.
- [ ] Có utilization, speedup và parallel efficiency.
- [ ] Đã theo dõi CPU, RAM, disk, network, database và browser capacity.
- [ ] Test data và fixture được cô lập giữa worker.

**Chi phí và độ tin cậy**

- [ ] Có tổng worker-minutes theo loại tài nguyên.
- [ ] Cost tính cả setup, idle allocation, artifact, network và shared services khi có thể.
- [ ] Đã đo cost per run và cost per successful run.
- [ ] Retry và job failure được tính vào chi phí.
- [ ] First-attempt failure và fail-then-pass được giữ riêng.
- [ ] Cấu hình concurrency được chọn theo SLA và ngân sách có số liệu hỗ trợ.

Đánh giá chạy phân tán cần nhìn đồng thời thời gian người dùng chờ, tổng tài nguyên đã giữ và chất lượng kết quả. Wall-clock cho biết pipeline kết thúc khi nào; makespan và critical path cho biết phần việc nào quyết định thời gian; queue/internal wait chỉ ra nơi bị chặn; worker-minutes và cost cho biết mức tiêu hao tài nguyên. Khi đo các phần này riêng rẽ, nhóm có thể chọn cách chia shard và số worker dựa trên dữ liệu, cải thiện thời gian phản hồi mà vẫn kiểm soát chi phí và khả năng tái lập.
