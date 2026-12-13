# Chọn thời điểm dừng tối ưu và tiêu chí quay lại thiết kế đơn giản hơn

Trong **DATA_ORIENTED_PROGRAMMING**, tối ưu không phải đích đến vô hạn. Việc đổi mô hình object thành cấu trúc theo cột, thêm cache, tách worker, dùng ECS, ghép batch hay thử SIMD chỉ đáng làm nếu **giải quyết được vấn đề thật** và vẫn giữ đúng hợp đồng dữ liệu. Đôi khi một phương án mới chạy kernel nhanh hơn đáng kể nhưng làm tổng thời gian xử lý tăng do chi phí chuyển đổi, khiến bộ nhớ đỉnh vượt ngân sách hoặc làm việc sửa lỗi phức tạp gấp nhiều lần. Khi đó, **quay lại phương án đơn giản** có thể là một quyết định kỹ thuật tốt hơn tiếp tục tối ưu.

**Chọn thời điểm dừng tối ưu và tiêu chí quay lại thiết kế đơn giản hơn** là năng lực quyết định dựa trên **bằng chứng về lợi ích, rủi ro, tổng chi phí và tính đúng**. Không phải “ngừng cố gắng” hoặc “luôn dùng code ngắn nhất”, mà là biết khi nào cải thiện tiếp không tạo giá trị đủ lớn, khi nào một giả thuyết đã bị bác bỏ và cách rút lại một thiết kế phức tạp mà không làm hỏng dữ liệu.

Bài thuộc chương **Chuyển đổi thiết kế** của module **DATA_ORIENTED_PROGRAMMING**, nơi ta cân nhắc giữa hợp đồng dữ liệu dễ hiểu, ít trạng thái biến đổi và hiệu năng từ bố trí bộ nhớ, tính cục bộ, ECS, xử lý theo lô hay SIMD. Chúng ta sẽ xây **quy tắc dừng**, **quy tắc quay lui**, ví dụ Java 17 về hai đường tính tương đương, phép tính điểm hòa vốn, kế hoạch triển khai cuốn chiếu và một phiếu quyết định có thể dùng lại trong dự án.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **đạt mục tiêu**, **hiệu quả giảm dần**, **chưa đủ bằng chứng** và **hồi quy phải quay lui**.
- Đặt trước ngân sách **độ trễ, throughput, CPU, bộ nhớ, độ đúng, chi phí vận hành và công sức bảo trì**.
- Tách **kernel-only**, **chi phí chuyển đổi dữ liệu**, **end-to-end latency** và **vòng đời snapshot** khi đánh giá thiết kế.
- Dùng quy tắc Amdahl và mô hình amortization để biết một tối ưu có thể tác động đến toàn hệ thống tới đâu.
- Đọc phân bố kết quả benchmark, xét độ biến thiên và một **ngưỡng cải thiện tối thiểu có ý nghĩa**, tránh tối ưu theo con số đẹp nhất.
- Xác định khi nào nên giữ mô hình đơn giản thay vì chuyển toàn hệ thống sang SoA, ECS, buffer pool, cache phức tạp hay SIMD.
- Viết và kiểm chứng hai đường xử lý Java 17 có cùng dữ liệu logic, cùng phép tổng hợp và chính sách tràn số.
- Thiết kế **shadow comparison, feature flag, canary, rollback** với nguồn dữ liệu/revision nhất quán và không nhân đôi side effect.
- Nhận diện thay đổi có thể rollback bằng cấu hình và thay đổi **không thể rollback chỉ bằng cách đổi code**, như schema hoặc dữ liệu đã được viết theo hợp đồng mới.
- Lập một decision record nêu **tiêu chí dừng và điều kiện quay về phương án cũ trước khi triển khai**.

## 2. Dừng tối ưu không có nghĩa là ngừng đo

Một hệ thống có thể đang đáp ứng SLO và có chi phí hợp lý. Thêm một lớp cache phân tán để giảm thêm vài mili giây trung bình có thể làm xuất hiện lỗi stale data, nhu cầu invalidation, thêm tài nguyên và một đường rollback khó hơn. Nếu lợi ích chưa đủ lớn, giữ đường xử lý cũ là một lựa chọn **có lý do**.

Ngược lại, cũng không nên lấy “đang đủ nhanh” làm lý do bỏ qua các dấu hiệu nguy hiểm: p99 vượt ngưỡng, bộ nhớ tăng không giới hạn, một shard quá nóng, hoặc hợp đồng dữ liệu có thể bị sai trong retry. **Đúng và an toàn** là điều kiện nền; “đủ nhanh” chỉ có ý nghĩa khi các điều kiện đó đã đạt.

| Tình trạng | Quyết định có thể phù hợp | Lý do |
| --- | --- | --- |
| Đạt SLO với headroom và chi phí hợp lý | **Dừng vòng tối ưu hiện tại**, duy trì giám sát | Lợi ích biên chưa đủ so với công sức/rủi ro |
| Chưa đạt SLO, đã tìm đúng nút thắt | Tiếp tục thí nghiệm có kiểm soát | Có vấn đề thực và giả thuyết khả thi |
| Kernel nhanh hơn nhưng end-to-end không đổi | Dừng hoặc đổi trọng tâm sang nút thắt khác | Tối ưu hiện tại không giải quyết kết quả mục tiêu |
| Chênh lệch nhỏ hơn nhiễu đo | Không công bố “thắng”; bổ sung mẫu hoặc giữ baseline | Chưa đủ bằng chứng |
| Candidate sai dữ liệu hoặc phá quyền sở hữu | **Không triển khai / quay lui** | Tính đúng là ngưỡng cứng |
| Candidate vượt ngân sách bộ nhớ hoặc p99 | Quay lui, giảm phạm vi hoặc thiết kế lại | Vi phạm ràng buộc vận hành |
| Chi phí bảo trì/khả năng phục hồi vượt lợi ích | Ưu tiên phương án đơn giản có hợp đồng rõ | Tổng chi phí sở hữu cao |

**Dừng một thí nghiệm khác với dừng theo dõi hệ thống.** Quyết định chỉ đúng trong phạm vi tải, dữ liệu, JDK, máy chủ và yêu cầu hiện tại. Khi workload hoặc SLO đổi, cần đánh giá lại.

## 3. Bốn cổng trước mọi quyết định tối ưu

Một quyết định có thể được đưa qua **bốn cổng**:

```mermaid
flowchart TD
    A["Đề xuất thay đổi"] --> B{"Cổng 1: Cùng hợp đồng tính đúng?"}
    B -->|"Không"| R1["Dừng / sửa trước"]
    B -->|"Có"| C{"Cổng 2: Đáp ứng giới hạn SLO và tài nguyên?"}
    C -->|"Không"| R2["Không phát hành / rollback"]
    C -->|"Có"| D{"Cổng 3: Cải thiện vượt nhiễu và đủ ý nghĩa?"}
    D -->|"Không"| R3["Giữ baseline, điều tra hoặc dừng"]
    D -->|"Có"| E{"Cổng 4: Lợi ích lớn hơn chi phí và rủi ro?"}
    E -->|"Không"| R4["Chọn thiết kế đơn giản hơn"]
    E -->|"Có"| F["Thử canary có rollback"]
```

### Cổng 1 — Tính đúng là bất biến

Hai phương án phải tuân theo cùng hợp đồng về ID, thứ tự, `null`/missing, đơn vị số, overflow, dedup, thời gian và tác động ghi. Không được gọi việc bỏ qua validation hoặc thay `long` bằng `float` là tối ưu tương đương nếu điều đó làm sai kết quả.

### Cổng 2 — SLO và an toàn là ràng buộc

Mức p95 tốt hơn không bù cho p99 vượt ngưỡng nghiêm trọng, OOM, mất sự kiện hoặc tăng lỗi. Có những mục tiêu là **điều kiện bắt buộc**, không đem ra trung bình với các mục tiêu khác.

### Cổng 3 — Bằng chứng đo lường

Cải thiện phải được quan sát trên workload đúng, với nhiều lần đo, độ phân tán, cấu hình và giới hạn kết luận. “Nhanh hơn 3% trong một lần chạy” có thể chỉ là CPU frequency, GC hoặc cache.

### Cổng 4 — Tổng giá trị

Một phương án tăng throughput 8% nhưng thêm một dịch vụ, hai cache, một quy trình backfill và nhiều giờ on-call có thể **không đáng** nếu hệ thống đã đạt SLO. Cổng này đánh giá cả độ khó sửa lỗi và chi phí cơ hội của nhóm.

## 4. Bắt đầu bằng một baseline đơn giản có thể tin cậy

Trước khi thử SoA hay ECS, hãy giữ một phiên bản thực thi:

- **Đọc được** và dễ kiểm chứng bằng unit tests.
- Có đầu vào/đầu ra được định nghĩa rõ, ít trạng thái ẩn.
- Không phụ thuộc vào mảng hoặc bộ đệm đang bị consumer khác sửa.
- Phân biệt kết quả tính toán với side effect như ghi database, publish event.
- Có thể chạy làm **oracle** hoặc một phần đường fallback.
- Có số đo baseline dưới cùng workload với candidate.

Ví dụ một dịch vụ nhận sự kiện học tập rồi tính tổng thời lượng theo khóa học. Phiên bản đơn giản duyệt danh sách `StudyEvent`, lấy `courseCode` và `durationMs`, cập nhật accumulator. Phiên bản thử nghiệm tạo hai cột nguyên thủy rồi thực hiện phép cộng tương tự. Baseline không cần được tối ưu đến mức tuyệt đối mới có ích: nó cần **đúng, quan sát được và có chi phí chấp nhận được**.

### Những điều cần khóa trong hợp đồng

| Hạng mục | Ví dụ | Nếu không khóa |
| --- | --- | --- |
| Khóa nhóm | `courseCode` trong miền `[0, C)` | Hai khóa khác nhau có thể bị nhập nhầm |
| Đơn vị | `durationMs` nguyên không âm | Một bên dùng giây, một bên dùng mili giây |
| Count | Mỗi event hợp lệ được đếm một lần | Retry/dedup có thể thay đổi kết quả |
| Overflow | `Math.addExact` ném lỗi nếu vượt `long` | Nhánh khác có thể âm thầm wrap |
| Sắp xếp | Kết quả so theo `courseCode`, không theo thứ tự `Map` | Output khác hình thức dù cùng giá trị |
| Input snapshot | Hai biến thể đọc cùng revision | Chênh lệch do nguồn thay đổi |
| Hành vi lỗi | Cùng chính sách từ chối/ghi nhận lỗi | Một bên ít làm việc hơn vì bỏ qua lỗi |
| Side effect | Chỉ một nhánh ghi summary thật | Shadow mode có thể cộng đôi |

## 5. Thế nào là “đủ tốt” và ngân sách tối ưu?

Thay vì nói “càng nhanh càng tốt”, chọn những ngưỡng phù hợp hệ thống. Ví dụ **chỉ mang tính minh họa, không phải số đo production**:

| Thước đo | Ngưỡng chấp nhận minh họa | Cách kiểm |
| --- | --- | --- |
| p95 thời gian hoàn tất batch | Không quá `150 ms` ở tải đã định | Load test có đo tới commit |
| p99 | Không quá `300 ms` | Đủ mẫu ở tải cao; theo dõi queue |
| Throughput | Ít nhất `20.000 rows/s` | Chỉ đếm hàng xử lý/commit thành công |
| Peak RSS | Không vượt `2 GiB` mỗi instance | Đo runtime/container theo cửa sổ tải |
| Lỗi/độ đúng | Không sai tổng, không thiếu/trùng sự kiện | Golden/differential/replay tests |
| Tài nguyên | CPU và I/O trong ngân sách dịch vụ | Metrics trong điều kiện đại diện |
| Rủi ro triển khai | Có rollback và alert định nghĩa trước | Game day/canary |
| Công sức cải tiến | Một vòng thí nghiệm có giới hạn đã thống nhất | Quyết định ưu tiên của nhóm |

**Headroom** quan trọng: vừa đủ dưới ngưỡng ở tải trung bình nhưng vượt ngay khi tăng tải 20% chưa chắc đã là “đủ tốt”. Nên đặt ngân sách cho **phân bố tải dự kiến** và khả năng tăng trưởng, cùng chiến lược cảnh báo trước khi cạn tài nguyên.

Ngân sách tối ưu có thể gồm số giờ/tuần được dành cho profiling và thử nghiệm. Khi một hướng đã vượt giới hạn đó mà chưa có bằng chứng lợi ích, cần **quyết định tiếp tục hay dừng**, thay vì mặc định đào sâu mãi.

## 6. Tín hiệu lợi ích biên đang giảm

Khi đo lặp qua các phiên bản:

```text
Baseline → bỏ copy thừa → giảm cấp phát rõ
         → gom batch hợp lý → giảm overhead
         → viết SIMD tùy biến → chênh nhỏ và dao động
         → thêm cache mới → không đổi end-to-end
```

Hai bước đầu có thể giúp đáng kể; những bước sau có thể bị giới hạn bởi I/O, memory bandwidth hoặc một giai đoạn khác. Đây là hiện tượng **hiệu quả giảm dần**, nhưng phải xác minh bằng dữ liệu thay vì nhìn sơ đồ rồi kết luận.

Các dấu hiệu thường gặp:

1. Tối ưu tiếp theo chỉ ảnh hưởng một thành phần chiếm tỷ lệ nhỏ trong tổng thời gian.
2. Kết quả tăng/giảm giữa các fork hoặc dataset; không có lợi ích ổn định.
3. Giảm CPU ở kernel nhưng p95/p99 end-to-end không cải thiện.
4. Tiết kiệm thời gian nhỏ hơn chi phí tạo projection hoặc đồng bộ.
5. Bộ nhớ đỉnh, số file tạm hoặc số queue tăng theo mức khó quản lý.
6. Độ phức tạp triển khai và thời gian khôi phục sau sự cố tăng nhanh.
7. Đường mới vẫn cần giữ đường cũ, làm hai hệ thống cùng tồn tại lâu dài.

Khi những dấu hiệu này xuất hiện, cần kiểm tra lại **giả thuyết và mục tiêu**. Có thể nên chuyển sang tối ưu bottleneck khác, dừng, hoặc đơn giản hóa candidate.

## 7. Quy tắc Amdahl: biết giới hạn cải thiện của toàn hệ thống

Giả sử một đoạn kernel chiếm tỷ lệ `p` của thời gian end-to-end ban đầu. Nếu tăng tốc riêng đoạn đó lên `s` lần, công thức lý tưởng:

```text
TotalSpeedup = 1 / ((1 - p) + p / s)
```

Ví dụ **chỉ là tính toán minh họa**:

- Parse, I/O, queue và serialize chiếm `80%` thời gian.
- Kernel số học chiếm `20%`, tức `p = 0,2`.
- Tối ưu kernel nhanh **4 lần**, tức `s = 4`.

```text
TotalSpeedup = 1 / (0,8 + 0,2 / 4)
             = 1 / 0,85 ≈ 1,176
```

Tổng request chỉ nhanh khoảng `1,18×` trong mô hình lý tưởng, chứ không phải `4×`. Nếu phải thêm bước materialize SoA, kết quả thực còn có thể kém hơn.

**Giới hạn của công thức:** nó giả định tỷ lệ các pha còn lại không đổi, không có overhead mới, tải và concurrency tương đương. Với nhiều thread, memory bandwidth, thay GC hoặc biến đổi dữ liệu, phải đo toàn hệ thống để kiểm chứng.

### Khi nào Amdahl giúp quyết định dừng?

Nếu kernel mục tiêu chỉ chiếm `2%` tổng thời gian, ngay cả khi làm kernel nhanh đến mức lý tưởng `s → ∞`, speedup tối đa khoảng `1 / 0,98 ≈ 1,0204`, tức chỉ giảm khoảng `2%` tổng thời gian. Nếu đội ngũ cần cải thiện p99 30%, đầu tư vài tuần tối ưu đoạn 2% có thể không phù hợp.

**Nên profile trước** để chọn đoạn đáng tối ưu, thay vì dựa vào hình dạng source code hoặc độ nổi tiếng của một kỹ thuật.

## 8. Điểm hòa vốn của chuyển đổi dữ liệu

Tối ưu hướng dữ liệu thường phải trả chi phí **xây một biểu diễn mới**.

Giả sử:

- `B_A`: chi phí chuẩn bị nguồn A đang có.
- `B_B`: chi phí xây nguồn B, gồm copy/chuyển layout.
- `C_A`: thời gian một lượt tính trên A.
- `C_B`: thời gian một lượt tính trên B.
- `K`: số lượt dùng cùng snapshot trước khi hủy/refresh.

```text
T_A(K) = B_A + K × C_A
T_B(K) = B_B + K × C_B
```

Nếu `C_B < C_A` và `B_B > B_A`, điều kiện B có lợi:

```text
K > (B_B - B_A) / (C_A - C_B)
```

**Ví dụ tính toán, không phải kết quả đo:** chuyển từ object sang SoA thêm `30 ms` cho mỗi snapshot, kernel A `8 ms`, B `3 ms`. Điều kiện có lợi là `K > 30/(8-3) = 6`. Ở `K = 6`, hai phía hòa vốn trong mô hình; phải dùng **ít nhất 7 lần** mới có thời gian tổng tốt hơn.

Nếu mỗi request luôn tạo lại projection và chỉ tính **một lượt** (`K=1`), B có thể thua dù kernel nhanh hơn rõ. Ngược lại, nếu một batch tồn tại lâu và được nhiều system duyệt, `K` lớn có thể bù chi phí chuyển đổi.

### Đừng quên những chi phí không nằm trong công thức đơn giản

| Chi phí | Ví dụ | Rủi ro khi bỏ qua |
| --- | --- | --- |
| Peak memory | Giữ đồng thời AoS và SoA | OOM dù thời gian chạy thấp |
| GC/retention | Projection, dictionary, cache | Heap tăng qua nhiều batch |
| Version/invalidation | Dữ liệu nguồn đổi sau khi tạo projection | Trả kết quả stale |
| Tài nguyên I/O | Backfill, ghi bản sao, shuffle | Vượt ngân sách disk/network |
| Đồng bộ và ownership | Buffer transfer, read/write barrier | Data race hoặc snapshot bị sửa |
| Bảo trì và vận hành | Hai code path, debug, migration | Thời gian sửa lỗi lớn |

Một điểm hòa vốn về thời gian CPU **không tự là điểm hòa vốn về tổng chi phí**.

## 9. Chi phí độ phức tạp là một phần của thiết kế

Không thể đo mọi rủi ro bằng mili giây. Một ứng viên tối ưu thường thêm:

- Kiểu trạng thái, branch, bảng ánh xạ hoặc quy tắc version mới.
- Nhiều bất biến phải giữ: cùng số hàng, cùng dictionary, quyền sở hữu buffer.
- Trường hợp lỗi phức tạp hơn: retry, hủy task, timeout, backpressure, restore snapshot.
- Kỹ thuật khó quan sát hơn, như SIMD lane, archetype migration hay COW buffer.
- Chỗ đồng bộ/concurrency có thể tạo data race, lock hoặc false sharing.
- Phụ thuộc mới vào JDK/CPU/compiler/format lưu trữ.
- Công việc QA, CI, canary, on-call, runbook và rollback.

**Độ phức tạp không phải một con số duy nhất**, nhưng có thể dùng chỉ báo: số đường xử lý tương đương phải duy trì, số trường hợp migration, độ dài thời gian phát hiện/khắc phục sự cố, số loại dữ liệu trung gian, số API công khai và số người thực sự hiểu pipeline.

Một câu hỏi thực dụng: **nếu người trực sự cố đêm nay chỉ có 20 phút, họ có thể xác định dữ liệu nào đã commit và khôi phục trạng thái an toàn không?** Nếu không, lợi ích hiệu năng phải thực sự lớn và có kế hoạch vận hành tương xứng mới đáng nhận thêm rủi ro.

## 10. Đặt ngưỡng cải thiện tối thiểu trước khi nhìn kết quả

Giả sử nhóm quyết định: “Chỉ thay đường đọc hiện tại nếu candidate giảm ít nhất `10%` p95 ở tải mục tiêu, không làm tăng p99 quá ngân sách, không tăng peak RSS quá `5%`, và mọi kiểm thử dữ liệu đạt.” Các con số này **chỉ minh họa cách đặt ngưỡng**, không phải giá trị nên áp cho mọi hệ thống.

Ngưỡng nên:

1. **Liên quan giá trị thực:** giảm 1% p95 có ý nghĩa gì với SLO và chi phí?
2. **Được thỏa thuận trước** khi xem số đo để hạn chế chọn ngưỡng theo kết quả mong muốn.
3. **Có đủ mẫu:** có thể phân biệt cải thiện khỏi dao động JIT, GC, OS scheduling, cache và nhiệt.
4. **Có guardrails:** độ đúng, error rate, p99, peak memory và CPU không được vượt ràng buộc cứng.
5. **Có phạm vi workload:** tại `N`, tỷ lệ khóa nóng, số worker và phân bố input nào?

Nếu candidate đạt chênh lệch `+2%` trong điều kiện phép đo dao động `±5%`, không nên tuyên bố thành công. Khi SLO đã đạt và nhu cầu tối ưu thấp, có thể **giữ thiết kế đơn giản** mà không tiếp tục chạy benchmark vô hạn.

## 11. Đọc benchmark: không chọn lần chạy đẹp nhất

Với Java/JVM, JIT warm-up, GC, CPU frequency và cache state có thể tác động mạnh. Một thí nghiệm công bằng cần:

- Cùng **JDK build, CPU, GC, heap, thread count** và điều kiện tải.
- Cùng **input logic, seed, kích thước và phân bố**, không cho A xử lý ít dòng hơn B.
- Cùng phạm vi thời gian: kernel-only với kernel-only, hoặc end-to-end với end-to-end.
- Dùng nhiều lần đo và **fork độc lập**; JMH phù hợp cho microbenchmark Java.
- Không để compiler loại bỏ công việc: trả/consume output có thể kiểm chứng.
- Ghi cả độ biến thiên và môi trường, không chỉ lấy giá trị tốt nhất.
- Kiểm tra tính đúng **trước** vòng đo thay vì trộn oracle nặng vào một phía.

### Ba tình huống cần phân biệt

| Kết quả | Diễn giải phù hợp |
| --- | --- |
| B nhanh hơn ổn định, vượt ngưỡng ý nghĩa và không phá guardrail | Có cơ sở thử canary |
| Chênh nhỏ, dấu đảo qua các fork | **Chưa đủ bằng chứng**; cần cải thiện thiết kế phép đo hoặc giữ baseline |
| B thắng kernel nhưng thua end-to-end vì conversion/GC | **Không chọn B** cho đường xử lý hiện tại, dù microbenchmark đẹp |

Với tail latency, phải đo dưới **tải đại diện** và tránh đo sai do queue hoặc load generator chỉ phát thêm request khi server phản hồi (*coordinated omission*). `p99` rất dễ nhiễu nếu không đủ mẫu; đừng dùng vài chục request làm kết luận phần trăm tới hai chữ số.

## 12. Quy tắc dừng bằng quyết định có thể kiểm chứng

Một tập quy tắc rõ ràng trước thí nghiệm:

```text
STOP_SUCCESS:
    Đạt SLO/tính đúng/tài nguyên + đủ headroom;
    lợi ích dự kiến từ thay đổi tiếp < ngưỡng ý nghĩa.

STOP_NO_EVIDENCE:
    Sau các lượt đo đã định, chưa thấy cải thiện đáng tin;
    giả thuyết không đủ bằng chứng hoặc không đáng đo tiếp.

STOP_WRONG_TARGET:
    Tối ưu kernel không tác động tới end-to-end hoặc bottleneck đã đổi.

ROLLBACK_CORRECTNESS:
    Sai kết quả, thay hợp đồng, mất dữ liệu, race, lỗi idempotency.

ROLLBACK_GUARDRAIL:
    Vi phạm p99/error rate/peak memory/cost hoặc tăng sự cố vận hành.

REASSESS:
    Tải, schema, JDK, phần cứng hoặc yêu cầu thay đổi đáng kể.
```

Quy tắc này không phải một thuật toán tự động áp dụng cho mọi sản phẩm. Nhóm cần xác định **ai có quyền quyết định**, phạm vi áp dụng, ngưỡng và bằng chứng cần lưu. Điểm cốt lõi: **không tự ý dịch chuyển cột mốc sau khi candidate không đạt kỳ vọng**.

## 13. Khi nào nên quay lại thiết kế đơn giản hơn?

“Quay lại” là một quyết định tích cực khi candidate làm hệ thống **khó vận hành hơn** mà không đem lại đủ giá trị.

| Tín hiệu | Tại sao đáng quay lui | Điều kiện kiểm tra |
| --- | --- | --- |
| End-to-end không cải thiện | Kernel nhanh nhưng overhead mới lớn | Cùng workload và cùng điểm bắt/kết thúc đồng hồ |
| Tạo projection chỉ dùng một lượt | Cost convert không được amortize | Số lần dùng thực `K` thấp hơn hòa vốn |
| Tăng mạnh peak memory/GC | Giữ hai layout, cache/dictionary quá lớn | Đo RSS, live set, allocation và retention |
| Trả dữ liệu stale | Projection/cache thiếu revision hoặc invalidation | Truy vấn cùng sourceRevision/ruleVersion |
| Lỗi aliasing/ownership | Buffer dùng lại trước khi reader kết thúc | Kiểm thử reuse/cancel/concurrency |
| Thêm quá nhiều branch theo schema | Dễ hiểu nhầm hợp đồng/rollback | Kiểm thử reader–writer matrix |
| ECS structural changes quá đắt | Thêm/xóa component liên tục hơn system quét | Profiling đúng workload |
| SIMD phụ thuộc platform và ít hiệu quả | Tail/mask, branch và dtype không phù hợp | Đo trên CPU mục tiêu, kiểm tra đúng |
| Sharding gây hot key/operational overhead | Shuffle, coordination lấn át tính toán | Đo skew, partial merge và I/O |
| Lỗi production khó tìm hơn nhiều | Hai đường tính/kho trạng thái khó tái hiện | Incident review, MTTR, runbook |

**Đơn giản hơn không bắt buộc là “trở lại OOP hoàn toàn”.** Có thể giữ dữ liệu bất biến và API rõ, nhưng bỏ cache thứ cấp; giữ SoA cho một kernel nóng, nhưng không ép mọi domain object thành cột; giữ batch, nhưng bỏ worker pool phức tạp khi không có lợi.

## 14. Thang lựa chọn từ đơn giản tới phức tạp

Khi cùng một vấn đề có nhiều cách giải, nên chọn cấp thấp nhất đáp ứng yêu cầu:

| Mức | Thiết kế | Nên ưu tiên khi |
| --- | --- | --- |
| **0** | Giữ baseline; thêm test/metric | Chưa có bottleneck hoặc SLO đã đạt |
| **1** | Tách hàm thuần, loại copy/lookup dư | Có chi phí hiển nhiên và thay đổi nhỏ |
| **2** | Projection trường nóng, mảng nguyên thủy | Nhiều phép quét cùng dữ liệu, locality có ý nghĩa |
| **3** | Batch và partial aggregation | Giảm overhead gọi/ghi/shuffle, có backpressure |
| **4** | Dictionary, layout theo cột nhiều lớp | Khóa/giá trị có phân bố tốt và dùng lặp |
| **5** | ECS archetype/chunk hoặc pipeline vector hóa | Các system thường duyệt cùng component, có kernel số nóng |
| **6** | SIMD thủ công, parallel/shard phức tạp | Nút thắt đã chứng minh, đủ test, vận hành và khả năng rollback |

Thứ tự này là **gợi ý tăng độ phức tạp**, không phải lộ trình bắt buộc. Một hệ thống xử lý dữ liệu lớn có thể cần ngay external sort/sharding; một ứng dụng game ECS có thể dùng archetype từ đầu. Bước chọn phụ thuộc workload, không phụ thuộc danh hiệu công nghệ.

### Không tối ưu bằng cách xóa bảo đảm dữ liệu

Bất kỳ mức nào cũng phải giữ:

- **Tính đúng** theo schema, đơn vị và độ chính xác.
- **Định danh** qua partition/sort/swap-remove.
- **Tính nhất quán** giữa các cột và snapshot.
- **Quyền sở hữu và thời điểm công bố** của buffer.
- **Khả năng phục hồi** sau retry, dừng giữa chừng, schema migration.

Một phương án nhanh bằng cách bỏ validation, nhận trùng event hoặc sửa snapshot của consumer **không nằm cùng tập giải pháp hợp lệ** để đem so tốc độ.

## 15. Ví dụ Java 17: baseline đơn giản và projection theo cột

Ta mô phỏng một dịch vụ tổng hợp thời lượng học theo mã khóa học. Hai đường:

- **`direct`:** duyệt danh sách `StudyEvent` có kiểu rõ, cộng `count` và `durationMs` theo khóa.
- **`column`:** tạo một projection `int[] courseCodes` và `long[] durationMs` từ **chính cùng danh sách**, rồi cộng với cùng quy tắc.

Bài toán này thích hợp để kiểm tra lúc nào **giữ baseline**: nếu chỉ quét một lần, chi phí tạo hai mảng có thể không đáng; nếu cùng snapshot được quét nhiều lần, projection có thể hữu ích. Đây là **giả thuyết**, không phải kết luận tốc độ.

### Hợp đồng demo

1. `courseCode` là số nguyên trong miền `[0, 64)`, dùng làm chỉ số của bảng tổng.
2. `durationMs` là `long` không âm; tổng và count dùng `Math.addExact` để báo tràn.
3. Mỗi dòng trong demo được tính **đúng một lần**. Dedup theo `eventId` là trách nhiệm của bước chuẩn hóa ở phía trước nếu nghiệp vụ cần.
4. Hai biến thể không sửa danh sách nguồn hay giá trị event; projection không lộ raw arrays cho consumer bên ngoài.
5. Source và projection phải cùng một **revision**. Bản demo dùng danh sách bất biến, không mô phỏng cập nhật đồng thời.
6. Phép kiểm chứng so **từng bucket count/sum**, không chỉ so một checksum có thể che lỗi hoán đổi khóa.

### Mã nguồn tự chứa

Lưu vào `StopOptimizationDemo.java`, sử dụng JDK 17:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public final class StopOptimizationDemo {
    private static final int COURSE_COUNT = 64;

    record StudyEvent(String eventId, int courseCode, long durationMs) {
        StudyEvent {
            if (eventId == null || eventId.isBlank()) {
                throw new IllegalArgumentException("eventId không hợp lệ");
            }
            if (courseCode < 0 || courseCode >= COURSE_COUNT) {
                throw new IllegalArgumentException("courseCode ngoài miền");
            }
            if (durationMs < 0L) {
                throw new IllegalArgumentException("durationMs âm");
            }
        }
    }

    // Kết quả nội bộ; mảng không được xuất như snapshot immutable.
    private static final class Totals {
        final long[] counts;
        final long[] durationSums;

        Totals(int courseCount) {
            this.counts = new long[courseCount];
            this.durationSums = new long[courseCount];
        }

        void add(int courseCode, long durationMs) {
            counts[courseCode] =
                Math.addExact(counts[courseCode], 1L);
            durationSums[courseCode] =
                Math.addExact(durationSums[courseCode], durationMs);
        }
    }

    private static final class Columns {
        private final int[] courseCodes;
        private final long[] durationMs;
        final long sourceRevision;

        private Columns(
            int[] courseCodes, long[] durationMs, long sourceRevision
        ) {
            if (courseCodes.length != durationMs.length) {
                throw new IllegalArgumentException("Lệch cột");
            }
            this.courseCodes = courseCodes;
            this.durationMs = durationMs;
            this.sourceRevision = sourceRevision;
        }
    }

    static Totals direct(List<StudyEvent> events) {
        Totals totals = new Totals(COURSE_COUNT);
        for (StudyEvent event : events) {
            totals.add(event.courseCode(), event.durationMs());
        }
        return totals;
    }

    static Columns project(List<StudyEvent> events, long revision) {
        if (revision < 0L) {
            throw new IllegalArgumentException("revision ngoài miền");
        }
        int[] codes = new int[events.size()];
        long[] durations = new long[events.size()];
        for (int i = 0; i < events.size(); i++) {
            StudyEvent event = events.get(i);
            codes[i] = event.courseCode();
            durations[i] = event.durationMs();
        }
        return new Columns(codes, durations, revision);
    }

    static Totals fromColumns(Columns columns, long expectedRevision) {
        if (columns.sourceRevision != expectedRevision) {
            throw new IllegalArgumentException(
                "Projection không cùng sourceRevision"
            );
        }
        Totals totals = new Totals(COURSE_COUNT);
        for (int i = 0; i < columns.courseCodes.length; i++) {
            totals.add(columns.courseCodes[i], columns.durationMs[i]);
        }
        return totals;
    }

    static void requireEquivalent(Totals a, Totals b) {
        if (!Arrays.equals(a.counts, b.counts) ||
            !Arrays.equals(a.durationSums, b.durationSums)) {
            throw new AssertionError("Kết quả hai layout khác nhau");
        }
    }

    static List<StudyEvent> sampleData(int size) {
        List<StudyEvent> builder = new ArrayList<>(size);
        for (int i = 0; i < size; i++) {
            builder.add(new StudyEvent(
                "EV-" + i,
                (i * 17 + i / 11) % COURSE_COUNT,
                (i * 31L) % 10_001L
            ));
        }
        return List.copyOf(builder);
    }

    public static void main(String[] args) {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                "Cách dùng: direct|column queries"
            );
        }
        String mode = args[0];
        int queries = Integer.parseInt(args[1]);
        if (!(mode.equals("direct") || mode.equals("column")) ||
            queries < 1 || queries > 100) {
            throw new IllegalArgumentException("mode/queries sai miền");
        }

        final long revision = 42L; // Metadata giả lập của snapshot.
        List<StudyEvent> source = sampleData(100_000);

        // Đây là bước correctness check, không phải benchmark.
        Totals baseline = direct(source);
        Columns projection = project(source, revision);
        requireEquivalent(
            baseline, fromColumns(projection, revision)
        );

        // Lặp để minh họa quyết định K; KHÔNG dùng đồng hồ này
        // để công bố speedup vì có setup/validation và warm-up.
        long observedRows = 0L;
        for (int i = 0; i < queries; i++) {
            Totals result = mode.equals("direct")
                ? direct(source)
                : fromColumns(projection, revision);
            for (long count : result.counts) {
                observedRows = Math.addExact(observedRows, count);
            }
        }
        long expectedRows = (long) source.size() * queries;
        if (observedRows != expectedRows) {
            throw new AssertionError("Mất hoặc đếm thừa hàng");
        }

        System.out.printf(
            "mode=%s queries=%d revision=%d rows=%d correct=true%n",
            mode, queries, revision, observedRows
        );
    }
}
```

Lệnh tự biên dịch và chạy:

```text
javac StopOptimizationDemo.java
java StopOptimizationDemo direct 1
java StopOptimizationDemo column 1
java StopOptimizationDemo direct 20
java StopOptimizationDemo column 20
```

Đây là **ví dụ học tập**, không phải benchmark đã được thực thi trong quá trình viết bài. Dòng `correct=true` chỉ xác nhận các phép kiểm tra trong chương trình demo, không bảo đảm đúng với mọi dữ liệu sản phẩm hay chứng minh phương án nào nhanh hơn.

## 16. Đọc code: tại sao vẫn có thể chọn `direct`?

Hai đường tính dùng **cùng source logic** và cùng phép:

```text
counts[courseCode] += 1
durationSums[courseCode] += durationMs
```

Và cùng dùng `Math.addExact`, nên nếu vượt `long`, cả hai đều nhận cùng chính sách lỗi. Điều khác biệt là `column` cần một lượt copy từ nguồn sang mảng. Bản demo cố ý **không** bỏ bước đọc các object ở đường chuẩn bị.

| Tính chất | `direct` | `column` |
| --- | --- | --- |
| Input phục vụ kernel | `List<StudyEvent>` | Hai mảng nguyên thủy |
| Dữ liệu logic | Cùng snapshot | Copy từ snapshot đó |
| Chi phí chuẩn bị thêm | Không | Một lượt projection, giữ hai mảng |
| Phép tổng hợp | Quét tất cả event | Quét tất cả hàng |
| Accumulator | Hai `long[]` | Hai `long[]` |
| Quy tắc tràn | `Math.addExact` | `Math.addExact` |
| Số lần dùng tối ưu | Có thể tốt khi ít lượt | Có thể tốt khi nhiều lượt |
| Rủi ro thêm | Ít dạng dữ liệu trung gian | Revision, memory, invalidation |

Những gì demo **chưa giải quyết**:

- `sourceRevision=42` là giá trị mô phỏng; production phải lấy từ snapshot nguồn có thẩm quyền và quản lý race giữa việc lấy revision với đọc dữ liệu.
- Mảng nội bộ trong `Totals` và `Columns` vẫn mutable; `Totals` chỉ dùng trong phạm vi chương trình demo. Nếu công bố kết quả cho nhiều consumer, cần trả **immutable snapshot** hoặc defensive copies.
- Demo đếm mọi dòng; không tự phát hiện cùng `eventId` được gửi lại. Hợp đồng dedup thuộc một lớp trước hai đường tính.
- Không có schema mixed-version hoặc backpressure; cần validate/upcast dữ liệu và giới hạn batch trước khi sử dụng ở quy mô lớn.
- Code giữ sẵn `projection` trong cả mode direct để làm correctness check; **không dùng nó để so end-to-end** nếu một phương án production không cần tạo projection.

**Kết luận hợp lệ:** hai đường tương đương trên dataset minh họa và đặt ra thí nghiệm `K` bao nhiêu để projection có ích. **Không hợp lệ:** chỉ nhìn số dòng Java hoặc tỉ lệ chạy trong terminal rồi kết luận SoA nhanh hơn trong mọi hệ thống.

## 17. Thiết kế benchmark công bằng cho ví dụ

Để đo ở mức đáng tin, nên có ba phép thử **riêng biệt**:

| Phép thử | `direct` đo gì? | `column` đo gì? |
| --- | --- | --- |
| **Kernel-only** | `direct(source)` | `fromColumns(projection, revision)` đã chuẩn bị |
| **Preparation-only** | Không có projection, ghi nhận 0 hoặc chi phí chuẩn bị tương đương theo hợp đồng | `project(source, revision)` |
| **End-to-end theo K** | Cùng input + `K` lượt `direct` + kết quả | Cùng input + tạo projection + `K` lượt từ cột + kết quả |

**Không** so end-to-end của `direct` với kernel-only của `column`. Và đừng cho một nhánh sử dụng tập nguồn ít hàng hơn, một nhánh bỏ bước kiểm tra tràn hoặc một nhánh dùng `int` thay `long`.

### Khuyến nghị về phương pháp

- Dùng JMH cho kernel Java, có `@Warmup`, `@Measurement`, `@Fork` và đầu ra được consume; phép thử K cần được định nghĩa rõ để không bị dead-code elimination.
- Sinh cùng dataset có seed/giá trị xác định **trước** vùng đo, kiểm tra equivalence ngoài vùng tính thời gian.
- Thử `N` nhỏ, vừa, lớn; `K=1,2,5,10,50`; tỷ lệ khóa nóng và số khóa phân biệt khác nhau.
- Theo dõi allocation/op, GC, CPU, peak heap/RSS và thời gian tạo projection, không chỉ `ns/op`.
- Xem sự ổn định giữa các fork, độ phân tán và ảnh hưởng cache/working set.
- Đo thêm end-to-end trong dịch vụ thật với parse, validate, queue, I/O, commit và request latency.

### Một bảng kết quả để điền sau khi đo

```text
CPU/JDK/GC/heap: _______________________________________
Dataset: N=____, courses=____, hotKeyRatio=____, revision=____
Mode: kernel-only / preparation-only / end-to-end
K (số lần tính trên cùng snapshot): _____________________
Warm-up/forks/measurement: _____________________________
Correctness: PASS/FAIL; source unchanged: PASS/FAIL

direct    time/op=[chưa đo]  alloc/op=[chưa đo]  peakRSS=[chưa đo]
column    time/op=[chưa đo]  alloc/op=[chưa đo]  peakRSS=[chưa đo]
build     time/op=[chưa đo]  alloc/op=[chưa đo]
end-to-end p95/p99=[chưa đo]  throughput=[chưa đo]

Kết luận: chưa đủ số liệu để chọn đường nhanh hơn.
```

Không điền những con số chưa chạy vào bảng. Số đo kernel ở một CPU/JDK không đủ để quyết định cấu hình cho mọi server hoặc mọi dữ liệu.

## 18. Quy tắc quay lui bằng feature flag: không làm sai nghiệp vụ

Một đường fallback thường được bật bằng **cấu hình**:

```text
CONFIG:
  useColumnProjection = false  # Mặc định đường đơn giản

ON REQUEST:
  canonicalSnapshot = readValidatedSource()
  if useColumnProjection:
      projection = loadOrBuildProjection(canonicalSnapshot)
      result = aggregateProjection(projection)
  else:
      result = aggregateDirect(canonicalSnapshot)
  return result
```

Đây là **sơ đồ khái niệm**, không phải code xử lý sản xuất đầy đủ. Điều kiện để việc tắt flag thực sự an toàn:

1. Hai nhánh dùng **cùng hợp đồng** và cùng nguồn chân lý.
2. Khi chuyển flag, các request đang chạy vẫn dùng **một snapshot nhất quán**; không thay buffer giữa chừng.
3. Projection có `sourceRevision` và `projectionVersion` để tránh đọc cache sai.
4. Đường `direct` vẫn được kiểm thử định kỳ trong suốt thời gian có thể rollback.
5. Cấu hình được phát hành và theo dõi: ai đổi, khi nào, áp dụng cho phiên bản nào.
6. Không để cả hai nhánh **cùng ghi side effect** vì một phép thử lỗi.

**Feature flag chỉ an toàn cho thay đổi còn tương thích ở lớp dữ liệu.** Nếu schema lưu trữ đã được đổi không thể đọc bởi code cũ, tắt flag không tự giải quyết được việc đọc bản ghi mới.

## 19. Shadow mode: đối chiếu không nhân đôi side effect

Trước canary, có thể chạy candidate ở chế độ **shadow**:

```mermaid
flowchart LR
    A["Validated source revision R"] --> B["Baseline (chỉ baseline được commit)"]
    A --> C["Candidate (shadow)"]
    B --> D["Golden result / comparator"]
    C --> D
    D --> E{"Cùng dữ liệu logic?"}
    E -->|"Không"| F["Giữ baseline, tìm lỗi"]
    E -->|"Có"| G["Đủ điều kiện thử canary"]
```

Phép so cần:

- Cùng `sourceRevision`, `schemaVersion`/upcaster và `ruleVersion` nếu có.
- Cùng dedup, timezone, rounding, overflow và nhóm khóa.
- Cùng thứ tự logic hoặc phép so không phụ thuộc thứ tự khi output là map/set.
- Không cho shadow gửi email, trừ tiền, publish event nghiệp vụ hoặc cộng lần hai vào DB.
- Dùng sampling phù hợp nếu shadow làm tăng tài nguyên; nếu chỉ so một tập con phải nói rõ phạm vi kiểm thử.
- Ghi lỗi đối chiếu theo loại, không log nguyên dữ liệu cá nhân trái chính sách.

Shadow mode kiểm chứng **tính tương đương**, không tự chứng minh hiệu năng candidate trong điều kiện một nhánh độc lập. Chạy cả hai cùng lúc còn thay CPU/memory tải hệ thống, nên dùng một phép đo **canary có kiểm soát** cho kết luận về latency và tài nguyên.

## 20. Canary: điều kiện bật, dừng và khôi phục

Một kế hoạch triển khai ví dụ:

| Pha | Tỷ lệ candidate minh họa | Điều kiện đi tiếp hoặc dừng |
| --- | --- | --- |
| Kiểm thử offline | 0% traffic thật | Golden, property, replay và benchmark đạt |
| Shadow | Chỉ tính/so, không commit | Không sai kết quả, hiểu chênh lệch |
| Canary nhỏ | 1–5% traffic được định tuyến rõ | Guardrail lỗi, p99, memory, CPU không xấu |
| Mở rộng từng bậc | 10%, 25%, 50% | Đủ thời gian quan sát với workload đại diện |
| Toàn phần | 100% | Có đường fallback còn hoạt động |
| Dọn đường cũ | Sau retention/rollback window | Không còn consumer hoặc backup phụ thuộc |

Các tỷ lệ là **ví dụ triển khai**, không phải quy tắc bất biến. Một batch job có thể canary theo partition/revision, không có “phần trăm request” truyền thống. Với một giao dịch không có side effect đảo ngược, phải canary trên dữ liệu/đích cách ly trước khi cân nhắc phạm vi thật.

### Trigger rollback phải đo được

- **Ngay lập tức:** có sai số liệu, mismatch về ID/đơn vị/dedup, lỗi cập nhật, lộ dữ liệu hoặc vi phạm ownership.
- **Theo ngưỡng vận hành:** error rate, p99, queue depth, peak RSS, GC pause, độ trễ commit hoặc số lần retry vượt ràng buộc được phê duyệt.
- **Theo chi phí:** tăng CPU/storage/network vượt ngân sách mà không đạt mục tiêu.
- **Theo độ ổn định:** không có bằng chứng chắc chắn khi hết khoảng quan sát hoặc số lần thử đã định.

Đặt trước **cửa sổ đánh giá, mẫu tối thiểu và cách xử lý tín hiệu nhiễu**; không tự cắt một đoạn dữ liệu đẹp để tuyên bố chiến thắng. Nếu guardrail tính đúng bị vi phạm, không cần chờ đủ mẫu thống kê mới ngừng rollout.

## 21. Rollback code khác rollback dữ liệu

Hãy phân biệt hai kiểu thay đổi:

**Thay đổi đường đọc/tính thuần:** giữ cùng schema, cùng nguồn và chỉ tạo projection tạm. Có thể tắt flag để trở lại cách tính đơn giản, miễn đường cũ vẫn được duy trì và kết quả chưa gây side effect không thể sửa.

**Thay đổi trạng thái bền vững:** writer mới bắt đầu ghi dữ liệu theo schema v2, thay key ID, chuyển đơn vị, di chuyển partition hoặc sửa nguồn chân lý. Triển khai lại code cũ **không** bảo đảm nó đọc được dữ liệu mới.

Ví dụ:

```text
Ngày 1: Reader mới hiểu schema v1/v2.
Ngày 2: Writer chuyển sang ghi v2, dữ liệu v2 được commit.
Ngày 3: Rollback app về bản chỉ hiểu v1.
→ Bản app cũ không giải mã được các sự kiện v2 đã ghi.
```

### Quy tắc cho migration bền vững

1. **Expand reader trước writer:** các consumer còn hoạt động phải hiểu schema mới.
2. **Giữ bản gốc và provenance** cho dữ liệu lịch sử cần replay/audit.
3. **Không downgrade mất dữ liệu** nếu v2 có trường hoặc độ chính xác v1 không biểu diễn được.
4. **Checkpoint/idempotency:** rollback hoặc retry không tạo trùng sự kiện/tổng.
5. **Nguồn/cutover nhất quán:** nguồn nào được đọc sau rollback, theo revision và watermark nào?
6. **Rollback candidate có thể đọc dữ liệu đã viết:** kiểm thử trong môi trường mô phỏng có bản ghi mới.

Nếu một migration **không thể đảo ngược** theo hợp đồng, hãy công bố như vậy, chuẩn bị phương án khôi phục từ backup/snapshot hoặc kế hoạch **roll-forward**. Không viết “rollback bằng cách tắt feature flag” khi thực tế chưa có đường an toàn.

## 22. Rút bớt lớp tối ưu mà giữ giá trị đã chứng minh

Đơn giản hóa không đòi hỏi xóa hết công sức đã làm. Có thể chọn từng phần:

```text
Thiết kế đang có:
  Event objects
    → projection columns
    → cache projection
    → batch scheduler
    → 8 worker
    → SIMD kernel
    → materialized summary

Sau đo:
  Event objects
    → projection columns (khi nhiều lượt quét)
    → 2 worker với partial riêng
    → summary snapshot
```

Mọi bước bỏ bớt phải có **đối chứng đầu ra**. Ví dụ, giảm số worker có thể giảm lock/GC nhưng thay thời gian hoàn tất; bỏ cache có thể tăng read I/O; bỏ SIMD có thể tăng CPU ở một số workload. Thay **một yếu tố mỗi vòng** để biết nguyên nhân và giữ khả năng quay lại.

Một chiến lược:

1. Liệt kê các lớp trạng thái/queue/cache/dictionary đang có.
2. Gắn mỗi lớp với **lợi ích đo được** và **khả năng bắt buộc**.
3. Chọn một lớp có lợi ích nhỏ, chi phí cao, rollback đơn giản.
4. Xây candidate bỏ lớp đó; so output, resource và SLO.
5. Canary; nếu đạt, xóa code/metric/tài nguyên không cần nữa theo kế hoạch.

Nếu không thể nêu lý do tồn tại của một cache, chỉ có lý do “hồi đó benchmark thấy nhanh”, hãy đo lại trên workload hiện tại.

## 23. Khi data-oriented design thực sự đáng giữ

Không phải lúc nào quay về đơn giản cũng là đúng. Những dấu hiệu rõ ràng để **tiếp tục giữ tối ưu**:

- Đường nóng chiếm tỷ lệ lớn end-to-end, và candidate giảm được cả end-to-end latency hoặc chi phí tài nguyên đáng kể.
- Cùng dữ liệu được dùng lặp nhiều lần, chi phí SoA/projection được amortize.
- Có hợp đồng rõ cho data ownership, đồng bộ, schema, snapshot, retry và rollback.
- Bài toán đòi hỏi quét hàng triệu phần tử số nguyên liên tục, kiểm thử SIMD scalar/vector tương đương trên CPU mục tiêu.
- ECS archetype phục vụ nhiều system cùng tập component trong khi structural changes tương đối ít.
- Partial aggregation/batch giảm I/O/shuffle thực và có giới hạn bộ nhớ/backpressure.
- Phương án đơn giản **không đáp ứng SLO hoặc giới hạn tài nguyên** dù đã tối ưu những chi phí dễ giảm.

Giữ một tối ưu vì nó **chứng minh được giá trị** tốt hơn giữ vì đã đầu tư nhiều công sức trước đó. **Sunk cost** không làm tăng lợi ích tương lai.

## 24. Những trường hợp tối ưu đặc thù cần tiêu chí riêng

### 24.1. SoA và cột nguyên thủy

**Dừng hoặc quay về AoS/record đơn giản** khi: workload thường đọc hầu hết field của từng object, chi phí materialization lớn hơn lợi ích kernel, hoặc dictionary/version/invalidation tạo chi phí cao. **Giữ SoA** khi các system quét ít cột nhiều lần và dữ liệu có cùng row alignment ổn định.

Phải luôn kiểm tra row index, khóa logic, null mask và quyền sở hữu. `LongBuffer`/mảng primitive liên tiếp không tự giải quyết schema và concurrency.

### 24.2. ECS/sparse set/archetype

**Dừng mở rộng ECS** khi: thêm/xóa component rất thường xuyên, nhiều system chỉ xử lý rất ít entity, hoặc chi phí di chuyển archetype và quản lý handle vượt lợi ích truy cập. **Giữ ECS** khi nhiều system có query ổn định và quét component theo lô, với profile chứng minh locality có ích.

Quay lui cần giữ ánh xạ entity ID/generation; không được dùng dense row index cũ làm định danh sau swap-remove.

### 24.3. SIMD/vectorization

**Dừng thử SIMD** nếu: kernel không đáng kể, dữ liệu nhiều branch/mask, tail overhead lớn, runtime đã auto-vectorize tốt, hoặc sai số/overflow không thể chấp nhận. **Giữ** nếu vector path đạt đúng hợp đồng và tăng thông lượng rõ trên phần cứng mục tiêu.

Không đổi `long` chính xác sang `float` chỉ để được nhiều lane hơn. Cần kiểm tra `N=0,1,W-1,W,W+1`, khi `W` là độ rộng vector của một đường thực thi cụ thể.

### 24.4. Batch, partition và worker song song

**Giảm batch/concurrency** nếu p99 tăng do chờ gom batch, queue hoặc GC; **giảm shard/partition phức tạp** nếu metadata/file nhỏ và skew lấn át lợi ích. Nhưng phải giữ đúng thứ tự, backpressure, checkpoint và idempotency. Một worker cho kết quả đúng chậm còn hơn tám worker cộng đôi giao dịch.

### 24.5. Cache, pooling và snapshot

**Bỏ cache** khi hit rate thấp, invalidation khó, memory retention tăng hoặc workload truy vấn thay đổi. **Bỏ pooling** khi GC xử lý allocation tạm tốt và nguy cơ trả buffer quá sớm vượt lợi ích. Giữ chúng khi số liệu cho thấy cải thiện đáng kể và ownership được enforce/kiểm thử.

## 25. Quy trình quyết định ở cấp đội nhóm

Một kỹ sư có thể thực hiện nhiều phép đo, nhưng quyết định thiết kế cần có người chịu trách nhiệm và các ràng buộc chung:

| Vai trò | Trách nhiệm |
| --- | --- |
| Người đề xuất | Viết giả thuyết, baseline, dataset và phép đo |
| Người phụ trách hợp đồng dữ liệu | Xác nhận schema, null, đơn vị, ID, retry, ownership |
| Người vận hành | Xác nhận SLO, resource budget, alert và rollback |
| Người review | Tìm biến gây nhiễu, sai lệch phép đo, rủi ro khó bảo trì |
| Người quyết định | Chọn giữ, thử tiếp, dừng hoặc rollback theo tiêu chí đã công bố |

Không cần mọi nhóm có đúng những chức danh này, nhưng **những trách nhiệm đó phải có người đảm nhận**.

### Ba thời điểm cần ra quyết định

1. **Trước khi viết candidate:** có vấn đề thực, giả thuyết đo được và ngân sách?
2. **Sau benchmark/shadow:** lợi ích có vượt ngưỡng, tính đúng và bộ nhớ có đạt?
3. **Sau canary:** hệ thống thật có tốt hơn, dễ vận hành, đáp ứng SLO và có đường rollback?

Nếu mọi lần kiểm tra đều chỉ trả “thử tiếp xem sao” mà không có tiêu chí dừng, đó là dấu hiệu một chương trình tối ưu **không có giới hạn quyết định**.

## 26. Mẫu decision record: giữ, dừng hay quay lui

Một phiếu có thể dùng trong code review hoặc buổi đánh giá:

```text
Tác vụ: _______________________________________________
Người quyết định / ngày: _______________________________
Quy mô N, số lần dùng K, phân bố dữ liệu: ________________
Nguồn chân lý & snapshot/schema/ruleVersion: ____________

Baseline: _____________________________________________
Candidate: ____________________________________________
Biến duy nhất muốn kiểm tra: ____________________________
Hợp đồng tương đương (ID, đơn vị, null, retry...): _______
Golden + differential + property tests: PASS / FAIL

SLO/guardrails: ________________________________________
Ngưỡng cải thiện tối thiểu có ý nghĩa: __________________
Ngân sách thời gian/công sức cho vòng thí nghiệm: ________
JDK/CPU/GC/threads/benchmark config: ____________________
Kernel-only + preparation + end-to-end: [chưa đo]
Độ phân tán / số fork / số mẫu: [chưa đo]
Peak RSS/GC/allocation / p95/p99: [chưa đo]
Độ phức tạp mới (đường code, cache, state, ops): _________

Quyết định:
  [ ] Giữ baseline
  [ ] Tiếp tục một thí nghiệm đã xác định
  [ ] Dừng tối ưu (đạt mục tiêu)
  [ ] Canary candidate
  [ ] Rollback / đơn giản hóa
Lý do và giới hạn kết luận: _____________________________
Feature flag / checkpoint / rollback path: ______________
Trigger xem xét lại (tải/SLO/schema/JDK): ________________
```

Phiếu này giúp **ghi lại cả kết quả âm tính**. Một thí nghiệm không tìm được lợi ích vẫn có giá trị nếu cho biết điều kiện thử, biến gây nhiễu và lý do đội nhóm không tiếp tục đầu tư.

## 27. Những sai lầm thường gặp

1. **Tối ưu không có mục tiêu:** “càng nhanh càng tốt” mà không biết SLO, tải và ngân sách.
2. **Chỉ nhìn mean CPU hoặc microbenchmark:** bỏ qua p99, queue, GC và end-to-end.
3. **Dừng vì đã mệt thay vì vì đủ bằng chứng:** bỏ sót memory leak hoặc dữ liệu sai.
4. **Tiếp tục vì đã viết nhiều code:** mắc lỗi sunk-cost, không đánh giá lợi ích tương lai.
5. **Thay ngưỡng cải thiện sau khi biết kết quả:** dễ lựa chọn số liệu thuận ý.
6. **Dùng lượt benchmark đẹp nhất:** bỏ qua độ phân tán và điều kiện máy chạy.
7. **So hai input khác nhau:** phân bố khóa, N, seed, schema hoặc revision không giống.
8. **So kernel-only của một nhánh với end-to-end của nhánh còn lại.**
9. **Bỏ qua conversion cost:** SoA nhanh ở kernel nhưng tổng có thể chậm hơn.
10. **Bỏ qua memory budget:** giữ AoS + SoA + cache khiến peak RSS vượt giới hạn.
11. **Đổi số học khi tối ưu:** sử dụng `float`/SIMD làm mất tính đúng của số nguyên lớn.
12. **Bỏ validation/dedup để chạy nhanh:** hai phương án không còn tương đương.
13. **Gọi một feature flag là rollback đầy đủ khi writer đã ghi schema mới.**
14. **Shadow mode có side effect kép:** hai nhánh cùng commit hoặc publish.
15. **So baseline và candidate từ hai sourceRevision khác nhau.**
16. **Giữ projection mà không invalidation:** consumer đọc kết quả cũ tưởng mới.
17. **Pool buffer không có lease/ownership:** snapshot được quan sát đổi sau khi publish.
18. **Thêm worker nhưng không kiểm tra lock, false sharing, skew và retry.**
19. **Coi ECS/SIMD là chuẩn kiến trúc bắt buộc:** workload có thể không phù hợp.
20. **Không đo phương án đơn giản sau khi giảm độ phức tạp:** không biết đã mất lợi ích nào.
21. **Không giữ đường cũ đủ lâu để rollback:** chỉ phát hiện lỗi khi không còn fallback.
22. **Tắt đường cũ nhưng còn backup/consumer cần schema cũ:** phá replay và khôi phục.
23. **Chỉ so throughput mà bỏ qua latency chờ gom batch hoặc p99.**
24. **Không có owner cho trigger rollback:** thấy bất thường nhưng không ai dừng rollout.
25. **Đánh đồng “chưa đủ bằng chứng” với “hai phương án chắc chắn bằng nhau”.**
26. **Cố đo mãi dù mục tiêu đã đạt và giá trị biên quá thấp:** lãng phí thời gian cho bottleneck không quan trọng.
27. **Tối ưu hóa code nhưng tăng rủi ro vận hành:** không tính thời gian debug, on-call và MTTR.
28. **Không đánh giá lại khi workload hoặc JDK đổi:** quyết định cũ có thể hết hiệu lực.

## 28. Bài tập vận dụng

Một hệ thống xử lý **50 triệu sự kiện/ngày** đang có baseline Java 17 dùng record `StudyEvent` và `Map` tổng hợp theo `courseId`. Sau khi đo, nhóm đề xuất:

- Chuyển sang SoA để quét `durationMs` liên tiếp.
- Tạo cache projection cho mỗi `sourceRevision`.
- Thay map nhóm bằng dictionary `int[]` và accumulator theo chỉ số.
- Chia batch cho nhiều worker rồi merge partial.
- Thử SIMD để tăng tốc kernel tính thời lượng.

Mục tiêu của nhóm: giữ đúng kết quả và giảm p95 trong giờ cao điểm mà không vượt ngân sách RSS/p99 hoặc làm rollback khó. Có một số sự kiện đến muộn, nguồn ghi theo schema v1/v2, các consumer không được triển khai đồng thời.

### Phần A — Xác định ngưỡng dừng

1. Lập **SLO và guardrails**: p95, p99, throughput, peak RSS, error rate, tính đúng, số event không được mất/trùng. Đặt ngưỡng cải thiện tối thiểu có ý nghĩa và ghi rõ đây là **giả định cần chủ hệ thống phê duyệt**.
2. Viết ba điều kiện `STOP_SUCCESS`, `STOP_NO_EVIDENCE`, `ROLLBACK_CORRECTNESS` bằng dữ liệu có thể đo. Quyết định nào cần phản ứng ngay, quyết định nào cần đủ mẫu?
3. Giả sử kernel chỉ chiếm 12% end-to-end. Tính tốc độ toàn hệ thống tối đa theo Amdahl nếu kernel lý tưởng nhanh vô hạn. Giải thích vì sao không thể kỳ vọng giảm 50% p95 chỉ từ tối ưu kernel.
4. Giả sử SoA build mất 40 ms, kernel direct 9 ms, kernel SoA 4 ms. Tính `K` nhỏ nhất để SoA tốt hơn trong mô hình đơn giản. Chỉ ra thêm hai khoản chi phí thực tế chưa nằm trong công thức.

### Phần B — Kiểm chứng thiết kế thay thế

5. Thực hành `StopOptimizationDemo.java`. Tự bổ sung test với input rỗng, một khóa, nhiều khóa, thời lượng 0, tổng `long` vượt miền và sự kiện trùng. Giải thích chính sách dedup ngoài hàm aggregate.
6. Thiết kế JMH so `direct` và `fromColumns` trên **cùng nguồn logic**. Viết kế hoạch đo riêng projection cost, kernel cost và end-to-end cho `K=1,5,20,50`.
7. Lập ma trận đầu vào có 64 khóa cân bằng và một hot key chiếm 80%; giải thích kết luận có thể đổi theo phân bố dù cùng `N`.
8. Tạo property test rằng **mọi bucket count và sum** của hai đường giống nhau, nguồn không bị sửa và projection thuộc đúng `sourceRevision`.
9. Thiết kế bộ kiểm tra của dictionary `courseCode ↔ courseId`: version, ID bền vững, invalidation, nhiều batch có mapping khác nhau và khi chuyển source schema v1/v2.

### Phần C — Khi nào quay về đơn giản?

10. Giả sử phép đo cho thấy SoA kernel nhanh hơn 25% nhưng end-to-end chỉ 1% và RSS tăng 15%. Trong các ngưỡng đã đặt, chọn giữ baseline hay candidate; nêu bằng chứng và rủi ro.
11. Giả sử tăng từ 2 lên 8 worker cải thiện throughput nhưng tăng p99 do queue và một hot key. Đề xuất thí nghiệm giảm concurrency hoặc local combining mà không cùng lúc đổi layout.
12. Một cache projection có hit rate thấp, phải rebuild mỗi lần nhận late event. Thiết kế phương án bỏ cache trong khi vẫn giữ nguồn chân lý và tính đúng của dashboard.
13. Nếu SIMD nhanh hơn trên một CPU nhưng khác kết quả do float rounding/tail, liệu có được phát hành không? Xác định tiêu chí tính đúng và phương án scalar fallback.
14. Thiết kế shadow mode đối chiếu theo `(sourceRevision, ruleVersion)`, bảo đảm chỉ baseline ghi summary thật. Ghi trường hợp không được phép so trực tiếp vì nguồn khác revision.

### Phần D — Triển khai, rollback và quyết định

15. Viết kế hoạch canary theo partition/traffic với guardrails, người chịu trách nhiệm, cửa sổ quan sát và trigger dừng ngay.
16. Một producer đã ghi schema v2, nhưng rollback binary chỉ đọc schema v1. Hãy mô tả vì sao tắt feature flag không đủ và đề xuất reader tương thích, backup hoặc roll-forward an toàn.
17. Viết decision record từ mục 26 cho ba lựa chọn: giữ baseline, chỉ giữ SoA projection, hoặc dùng SoA + cache + 8 worker + SIMD. Không bịa kết quả đo; ghi `[chưa đo]` khi thiếu.
18. Sau khi đã đáp ứng SLO với headroom, nhóm muốn đầu tư thêm một tháng để giảm 2% thời gian tính. Hãy phân tích giá trị biên, chi phí cơ hội, rủi ro vận hành và điều kiện cụ thể mới khiến việc tiếp tục hợp lý.

### Bảng tự đánh giá cuối bài

| Câu hỏi | Nếu chưa trả lời được |
| --- | --- |
| Có định nghĩa **đúng/sai** và cùng nguồn dữ liệu cho hai đường chưa? | Quay về kiểm thử hợp đồng |
| Đã biết **kernel chiếm bao nhiêu** trong end-to-end chưa? | Profile và đo từng pha |
| Đã tính **chi phí chuyển đổi và số lần dùng lại** chưa? | Chưa thể chọn SoA chỉ từ kernel |
| Chênh lệch có **vượt nhiễu và đủ giá trị** chưa? | Không tuyên bố candidate thắng |
| Có giữ được **ID, schema, revision, null, overflow, ownership** không? | Candidate chưa hợp lệ |
| Có trigger **rollback thực hiện được** không? | Không canary production |
| Đã tính **chi phí bảo trì và cơ hội** chưa? | Chưa có quyết định toàn diện |
| Khi SLO/workload thay đổi, có tiêu chí **mở lại quyết định** không? | Thiết kế thiếu khả năng thích ứng |

**Tự kiểm tra:** một benchmark SoA nhanh hơn vòng object **không tự chứng minh cần giữ SoA** nếu chi phí tạo cột và giữ snapshot lớn hơn tiết kiệm. Tương tự, “đã đạt p95” chưa đủ nếu p99, memory hoặc tính đúng không đạt. Và một nút “rollback” trong giao diện chỉ có ý nghĩa khi dữ liệu đã được ghi vẫn đọc được, hoặc tồn tại một quy trình khôi phục được kiểm chứng.

**Ghi nhớ:** tối ưu hướng dữ liệu là **một chuỗi quyết định có kiểm soát**, không phải cuộc đua tăng độ phức tạp. Hãy đặt trước **SLO, guardrails, ngưỡng cải thiện có ý nghĩa và ngân sách công sức**; so cùng hợp đồng, cùng dữ liệu, đo cả conversion, kernel và end-to-end, rồi xem độ biến thiên và tổng chi phí. **Dừng khi mục tiêu đã đạt hoặc lợi ích biên không còn đáng giá; quay về thiết kế đơn giản hơn khi candidate gây hồi quy, sai hợp đồng, khó vận hành hoặc không hoàn vốn**. Giữ đường rollback thực sự an toàn và tiếp tục giám sát để đánh giá lại khi workload thay đổi.
