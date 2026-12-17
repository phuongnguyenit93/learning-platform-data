# So sánh search algorithm theo thời gian, bộ nhớ và chất lượng nghiệm

## 1. Vì sao phải so sánh thuật toán tìm kiếm trên nhiều tiêu chí?

Một bài toán tìm đường có thể được giải bằng Breadth-First Search (BFS), Uniform-Cost Search (UCS), Greedy Best-First Search hoặc A*. Trên một bản đồ nhỏ, cả bốn thuật toán có thể tìm được đường đi rất nhanh. Khi số trạng thái tăng lên, sự khác biệt trở nên rõ rệt: một thuật toán có thể mở rộng hàng triệu trạng thái, thuật toán khác dùng ít bộ nhớ hơn nhưng trả về đường đi dài hơn, hoặc không tìm thấy nghiệm trong giới hạn thời gian.

Nếu chỉ báo thời gian chạy, ta có thể chọn một thuật toán rất nhanh nhưng trả về nghiệm kém. Nếu chỉ báo chi phí nghiệm, ta có thể bỏ qua việc thuật toán cần quá nhiều bộ nhớ để chạy trong production. Nếu chỉ báo số nút mở rộng, ta chưa biết chi phí thực tế trên phần cứng và implementation đang dùng.

Một so sánh có ý nghĩa cần xem đồng thời:

- **Thời gian:** mất bao lâu để tìm nghiệm đầu tiên, hoàn tất tìm kiếm hoặc chứng minh tối ưu.
- **Bộ nhớ:** cần bao nhiêu bộ nhớ đỉnh, kích thước frontier và số trạng thái được lưu.
- **Chất lượng nghiệm:** nghiệm có hợp lệ không, chi phí bao nhiêu, có tối ưu không và cách nghiệm gần tối ưu đến mức nào.
- **Độ tin cậy:** thuật toán tìm được nghiệm trên bao nhiêu bài toán trong ngân sách đã định, có ổn định qua nhiều lần chạy không.

Bài học này trình bày cách thiết kế benchmark công bằng, đo các tiêu chí trên, hiểu trade-off giữa thuật toán và báo cáo kết quả có thể tái lập.

Trong module **AI_MACHINE_LEARNING**, người học chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình; phân tích sai số và khả năng khái quát hóa. So sánh thuật toán tìm kiếm là một phần của năng lực thực nghiệm: xác định đúng mục tiêu, đo lường đúng chi phí và không kết luận chỉ từ một trường hợp thuận lợi.

Sau bài học, người học có thể:

1. Phân biệt thời gian, bộ nhớ và chất lượng nghiệm.
2. Chọn metric phù hợp với bài toán tìm kiếm.
3. Phân biệt completeness, optimality và feasibility.
4. Tính solution cost, optimality gap và success rate.
5. Giải thích các yếu tố ảnh hưởng đến runtime và memory.
6. So sánh BFS, DFS, UCS, Greedy, A*, IDA* và Beam Search.
7. Thiết kế bộ benchmark có các instance đại diện và cùng ngân sách.
8. Đo thời gian, bộ nhớ đỉnh, số trạng thái sinh và số trạng thái mở rộng.
9. Xử lý timeout, không có nghiệm và các lần chạy thất bại.
10. Đánh giá thuật toán ngẫu nhiên bằng nhiều seed.
11. Tóm tắt kết quả bằng median, percentile, confidence interval và Pareto frontier.
12. Viết báo cáo thực nghiệm có đủ thông tin để người khác tái lập.

## 2. Xác định bài toán và đơn vị so sánh

Trước khi đo thuật toán, cần xác định rõ bài toán tìm kiếm.

Một bài toán tìm kiếm thường có:

- **State:** trạng thái của hệ thống.
- **Initial state:** trạng thái bắt đầu.
- **Actions/operators:** hành động có thể thực hiện.
- **Transition model:** trạng thái kế tiếp sau hành động.
- **Goal test:** điều kiện xác định đã đạt mục tiêu.
- **Path cost:** chi phí tích lũy của chuỗi hành động.

Đơn vị so sánh phải là cùng một instance với cùng:
- Initial state.
- Goal condition.
- Transition model.
- Edge/action costs.
- Constraints.
- Điều kiện dừng.
- Resource budget.

Nếu hai thuật toán giải hai phiên bản khác nhau của bài toán, kết quả không thể so sánh trực tiếp.

### 2.1. Instance và benchmark suite

Một benchmark suite nên có nhiều instance thay vì chỉ một bài toán. Các instance có thể khác nhau về:
- Kích thước không gian trạng thái.
- Branching factor.
- Độ sâu nghiệm.
- Mật độ cạnh hoặc chướng ngại vật.
- Phân phối trọng số cạnh.
- Số nghiệm có thể có.
- Mức độ thông tin của heuristic.
- Mức độ khó và cấu trúc của bài toán.

Nên có instance dễ, trung bình và khó. Nếu chỉ benchmark các trường hợp nhỏ, kết luận có thể không còn đúng khi scale tăng.

### 2.2. Đơn vị độc lập

Một bản đồ có thể có hàng nghìn điểm xuất phát và đích, nhưng các cặp đó có thể dùng chung cấu trúc và phụ thuộc nhau. Khi tính thống kê, cần ghi rõ đơn vị độc lập là:
- Một graph/map.
- Một cặp start-goal.
- Một puzzle instance.
- Một seed sinh dữ liệu.
- Một episode hoặc một lần chạy.

Không coi mọi query trên cùng một graph là các mẫu độc lập nếu chúng chia sẻ phần lớn cấu trúc.

## 3. Ba nhóm metric chính

### 3.1. Runtime metrics

Đo thời gian:
- Time to first solution.
- Total search time.
- Time to prove optimality.
- Time per expanded node.
- Throughput nếu phục vụ nhiều query.

### 3.2. Memory metrics

Đo:
- Peak memory usage.
- Peak frontier size.
- Số trạng thái trong explored/closed set.
- Số entry trong priority queue.
- Số parent pointers hoặc backpointers.
- Memory khi lưu heuristic/cache.

### 3.3. Solution-quality metrics

Đo:
- Tỷ lệ tìm được nghiệm hợp lệ.
- Path cost hoặc objective value.
- Optimality gap.
- Solution length/depth.
- Constraint violations.
- Success rate trong time/memory budget.

Các nhóm metric bổ sung cho nhau. Một thuật toán nhanh nhưng thường timeout, hoặc một thuật toán tối ưu nhưng vượt memory limit, có thể không phù hợp với hệ thống thật.

## 4. Đo thời gian chạy

### 4.1. Wall-clock time

Wall-clock time là thời gian thực tế từ lúc bắt đầu đến khi thuật toán kết thúc, thường đo bằng đồng hồ monotonic.

**T = t_end − t_start**

Đây là metric gần với trải nghiệm vận hành vì bao gồm:
- Thực thi thuật toán.
- Chi phí quản lý cấu trúc dữ liệu.
- Allocation.
- Cache effects.
- Scheduling và các tác động của hệ điều hành.

Tuy nhiên, wall-clock time có thể biến động do máy đang chạy tác vụ khác, nhiệt độ CPU, memory pressure và cache.

### 4.2. CPU time

CPU time đo thời gian CPU thực sự dành cho tiến trình hoặc thread. Nó hữu ích khi phân tích compute cost, nhưng có thể khác wall-clock time nếu tiến trình chờ I/O, bị scheduler tạm dừng hoặc dùng nhiều thread.

Báo cáo nên ghi rõ đang dùng wall-clock hay CPU time. Không trộn hai đại lượng trong cùng một bảng.

### 4.3. Time to first solution và time to optimality

Với thuật toán anytime hoặc thuật toán có thể tiếp tục cải thiện nghiệm, cần tách:

- **Time to first solution:** thời điểm tìm được nghiệm hợp lệ đầu tiên.
- **Time to best solution:** thời điểm đạt nghiệm tốt nhất trong ngân sách.
- **Time to prove optimality:** thời điểm có đủ bằng chứng rằng nghiệm là tối ưu.

Một thuật toán có thể tìm nghiệm đầu tiên rất nhanh nhưng cần thêm thời gian dài để chứng minh tối ưu. Nếu ứng dụng chỉ cần một nghiệm tốt trong 100 ms, thời gian chứng minh tối ưu có thể không phải tiêu chí chính.

### 4.4. Đo lặp lại

Không nên kết luận từ một lần đo. Có thể chạy nhiều lần và báo:
- Median.
- Mean và standard deviation nếu phân phối phù hợp.
- Interquartile range (IQR).
- p90 hoặc p95.
- Minimum/maximum như thông tin bổ sung.

Runtime thường lệch phải và có outlier. Median và percentile thường mô tả tốt hơn một giá trị trung bình đơn lẻ.

### 4.5. Warm-up và cache

Một số runtime hoặc thư viện có chi phí khởi động, JIT compilation, cache initialization hoặc lazy loading. Cần xác định:
- Có tính thời gian khởi tạo model/graph không?
- Có tính đọc dữ liệu không?
- Có warm-up trước khi đo không?
- Cache có được giữ giữa các lần chạy không?

Cùng một protocol phải áp dụng cho mọi thuật toán. Nếu tính preprocessing cho thuật toán A nhưng loại khỏi thuật toán B, so sánh bị lệch.

## 5. Đo bộ nhớ

### 5.1. Peak memory

Peak memory là lượng bộ nhớ lớn nhất tiến trình sử dụng trong lần chạy. Đây là chỉ số quan trọng vì thuật toán có thể vượt giới hạn RAM trước khi hoàn tất.

Nên phân biệt:
- Memory của cấu trúc tìm kiếm.
- Memory của graph/input đã nạp sẵn.
- Memory của runtime/interpreter.
- Memory của cache hoặc preprocessing.
- Memory của log và telemetry.

Khi so sánh, phải nêu rõ đo tổng tiến trình hay chỉ phần allocation của thuật toán.

### 5.2. Frontier size

Frontier (open list) chứa các trạng thái đã sinh nhưng chưa được mở rộng. Peak frontier size là số entry lớn nhất trong cấu trúc này.

Frontier size là proxy hữu ích cho bộ nhớ, nhưng không đồng nhất với bytes:
- Mỗi entry có thể chứa object khác kích thước.
- Priority queue có thể có entry cũ/stale.
- Một state có thể chiếm nhiều memory.
- Parent pointers và visited set có thể lớn hơn frontier.

### 5.3. Explored/closed set

Một số thuật toán lưu các trạng thái đã mở rộng để tránh lặp. Memory có thể tăng theo số trạng thái duy nhất đã khám phá.

Cần ghi rõ implementation có:
- Visited set.
- Closed set.
- Best-cost dictionary.
- Parent map.
- Duplicate detection.
- Reopen state khi tìm thấy đường tốt hơn.

Hai implementation cùng tên thuật toán có thể dùng memory khác nhau do chính sách lưu trạng thái khác nhau.

### 5.4. Peak RSS và Python allocations

- **Peak RSS:** gần với bộ nhớ vật lý tiến trình đã chiếm, thường hữu ích cho deployment.
- **tracemalloc peak:** đo allocation Python được theo dõi; không bao gồm mọi native allocation hoặc memory ngoài Python allocator.
- **Frontier peak:** số entry lớn nhất trong open list.

Nên báo rõ công cụ và phạm vi đo. Nếu dùng Python, tracemalloc phù hợp cho minh họa allocation nhưng không nên xem là thay thế hoàn toàn peak RSS.

### 5.5. Đo memory có thể làm thay đổi runtime

Instrumentation có overhead. Để so sánh chính xác:
- Đo runtime trong lượt riêng.
- Đo memory trong lượt riêng.
- Dùng cùng process isolation và input.
- Không bật profiler cho một thuật toán nhưng không bật cho thuật toán khác.

## 6. Đo chất lượng nghiệm

### 6.1. Feasibility

Trước khi so sánh cost, phải kiểm tra nghiệm có hợp lệ:
- Bắt đầu đúng initial state.
- Kết thúc tại goal.
- Mọi action hợp lệ.
- Không vi phạm constraint.
- Tổng cost được tính lại từ transition model gốc.

Một thuật toán trả về path có cost thấp nhưng chứa cạnh không tồn tại không phải nghiệm tốt.

### 6.2. Solution cost

Với path gồm các cạnh có trọng số:

**C(path) = Σᵢ c(sᵢ, aᵢ, sᵢ₊₁)**

Nếu mục tiêu là tìm đường đi ngắn nhất, cost có thể là tổng khoảng cách hoặc thời gian. Nếu là lập lịch, cost có thể là makespan hoặc penalty. Metric phải phù hợp objective thật.

### 6.3. Solution length

Solution length có thể là:
- Số cạnh.
- Số action.
- Số bước.
- Số quyết định.

Length không nhất thiết đồng nghĩa cost. Một đường có ít bước có thể có tổng chi phí cao hơn đường nhiều bước nếu edge costs khác nhau.

### 6.4. Optimality gap

Với bài toán minimization, gọi C là cost nghiệm thuật toán tìm được và C* là optimal cost đã biết:

**Absolute gap = C − C***

**Relative gap = (C − C*) / C* × 100%**, khi C* > 0.

Nếu C* = 0 hoặc rất gần 0, relative gap không ổn định; báo absolute gap hoặc dùng một scale có ý nghĩa đã xác định trước.

Với thuật toán tối ưu và bài toán đáp ứng giả định của nó, gap phải bằng 0 nếu nghiệm được tính đúng. Với heuristic search không bảo đảm optimality, gap đo mức đánh đổi chất lượng.

### 6.5. Khi không biết nghiệm tối ưu

Có thể dùng:
- Lower bound từ relaxation.
- Upper bound tốt nhất đã biết.
- Reference solver trên instance nhỏ.
- Known optimum từ benchmark công khai.
- Best-known solution.

Nếu chỉ có lower bound L cho bài toán minimization, có thể báo khoảng cách C−L. Không gọi đó là exact optimality gap nếu L chưa phải optimum.

### 6.6. Không có nghiệm và nghiệm không hợp lệ

Cần tách các trạng thái:
- Found valid solution.
- Proven no solution.
- Timeout without solution.
- Memory limit exceeded.
- Search aborted.
- Returned invalid path/assignment.

Không gộp tất cả thành một cost vô hạn rồi tính trung bình mà không giải thích.

## 7. Completeness, Optimality và Efficiency

Ba khái niệm thường bị nhầm:

- **Completeness:** nếu có nghiệm và điều kiện giả định thỏa mãn, thuật toán có đảm bảo tìm được nghiệm không?
- **Optimality:** nếu tìm được nghiệm, có đảm bảo đó là nghiệm tối ưu không?
- **Efficiency:** cần bao nhiêu thời gian, bộ nhớ và tài nguyên để tìm nghiệm?

Một thuật toán có thể complete nhưng không optimal. Một thuật toán có thể optimal nhưng không thực tế do memory bùng nổ. Một thuật toán không complete vẫn có thể hữu ích nếu cần nghiệm nhanh trong budget nhỏ.

Cần đánh giá cả guarantee lý thuyết và kết quả thực nghiệm. Benchmark không chứng minh tính complete/optimal cho mọi input; guarantee đến từ định nghĩa thuật toán và các giả định.

## 8. Tổng quan các thuật toán tìm kiếm

| Thuật toán | Complete? | Optimal? | Đặc điểm thực nghiệm |
| --- | --- | --- | --- |
| BFS | Có nếu branching hữu hạn và goal ở độ sâu hữu hạn | Có nếu mọi step cost bằng nhau | Frontier có thể rất lớn |
| DFS | Không trong không gian vô hạn nếu không kiểm soát | Không | Memory thấp theo độ sâu nhưng có thể đi sâu sai nhánh |
| UCS | Có nếu step cost bị chặn dưới bởi số dương | Có với edge cost không âm và điều kiện chuẩn | Priority queue và explored set có thể lớn |
| Greedy Best-First | Không trong không gian vô hạn nói chung | Không | Có thể nhanh nhưng phụ thuộc heuristic |
| A* | Có với điều kiện branching/cost phù hợp | Có với heuristic admissible và xử lý graph search phù hợp | Có thể tiêu tốn nhiều memory |
| IDA* | Có trong điều kiện hữu hạn/positive cost phù hợp | Có với heuristic admissible và thiết kế chuẩn | Memory thấp hơn, có thể lặp mở rộng |
| Beam Search | Không bảo đảm | Không bảo đảm | Giới hạn frontier theo beam width |

Các bảo đảm trên phụ thuộc mô hình bài toán, chi phí cạnh, kiểm tra lặp trạng thái và cách triển khai. Không dùng bảng này thay cho việc nêu giả định cụ thể trong báo cáo.

## 9. Độ phức tạp thời gian và bộ nhớ

Ký hiệu:
- b: branching factor trung bình.
- d: độ sâu của nghiệm nông nhất.
- m: độ sâu tối đa của không gian tìm kiếm.
- C*: optimal path cost.
- ε: lower bound dương của mỗi step cost.
- k: beam width.

Các độ phức tạp sau là mô tả tiệm cận thường dùng cho cây tìm kiếm hoặc mô hình đơn giản; graph search thực tế còn phụ thuộc số trạng thái duy nhất, cạnh, duplicate detection và heuristic.

| Thuật toán | Time complexity điển hình | Space complexity điển hình |
| --- | --- | --- |
| BFS | O(b^(d+1)) | O(b^(d+1)) |
| DFS | O(b^m) | O(bm) với stack/path checking |
| UCS | O(b^(1+floor(C*/ε))) trong mô hình chi phí chuẩn | Cùng bậc với số trạng thái frontier/explored |
| Greedy | O(b^m) worst case | Có thể exponential |
| A* | Exponential worst case, phụ thuộc heuristic | Thường exponential do open/closed |
| IDA* | O(b^d) worst case, có thể lặp nhiều lần | O(d) stack/path |
| Beam | Mỗi tầng sinh tối đa khoảng k·b successors | O(k·b) candidates và O(k) retained nodes mỗi tầng |

Không nên so sánh Big-O như thể nó dự đoán chính xác runtime trên một instance. Big-O bỏ qua constant factors, cấu trúc dữ liệu, heuristic, branching thực tế và cache behavior.

## 10. Heuristic ảnh hưởng đến hiệu năng ra sao?

### 10.1. Heuristic informativeness

A* dùng:

**f(n) = g(n) + h(n)**

Trong đó:
- g(n): cost từ start đến n.
- h(n): ước lượng cost từ n đến goal.

Một heuristic tốt có thể giảm số node cần mở rộng. Tuy nhiên, tính heuristic cũng có chi phí.

### 10.2. Admissibility và consistency

- Admissible: h(n) không vượt quá cost tối ưu còn lại.
- Consistent: h(n) ≤ c(n,n') + h(n') cho mọi successor phù hợp.

Admissibility hỗ trợ optimality của A* trong điều kiện chuẩn. Consistency giúp f-values không giảm dọc path và đơn giản hóa graph search không cần reopen. Nếu heuristic không consistent, implementation cần xử lý trạng thái được cải thiện lại.

### 10.3. Heuristic đắt có thể làm A* chậm hơn

Nếu mỗi lần tính h cần truy vấn database, gọi service hoặc giải một bài toán con tốn kém, số node mở rộng giảm chưa chắc bù được thời gian tính heuristic.

Nên đo riêng:
- Node expansions.
- Heuristic evaluation count.
- Tổng heuristic time.
- Cache hit rate.
- Runtime tổng.

### 10.4. So sánh heuristic công bằng

Nếu benchmark A* với nhiều heuristic:
- Ghi rõ heuristic definition.
- Ghi preprocessing cost.
- Ghi heuristic cache.
- Không dùng thông tin từ test solution nếu không hợp lệ.
- So sánh cùng problem instances.
- Đo cả số lần gọi và thời gian tính h.

## 11. Số trạng thái sinh, mở rộng và frontier

### 11.1. Generated nodes

Số trạng thái được sinh ra khi áp dụng action lên trạng thái đã mở rộng. Cần xác định có tính start state hay không và có đếm duplicate entries không.

### 11.2. Expanded nodes

Số trạng thái được lấy khỏi frontier và xử lý successor. Với thuật toán có reopen, một state có thể được expanded nhiều lần. Vì vậy nên báo:
- Total expansions.
- Unique states expanded.
- Re-expansions nếu đo được.

### 11.3. Frontier peak

Peak frontier là số entry lớn nhất trong open list. Với priority queue có stale entries, cần nói rõ đang đếm heap entries hay logical states chưa xử lý.

### 11.4. Vì sao các chỉ số này hữu ích?

Chúng giúp giải thích runtime và memory:
- Runtime cao, expansions cao: có thể do search space lớn.
- Runtime cao, expansions thấp: có thể do successor generation hoặc heuristic đắt.
- Memory cao, frontier thấp: explored set hoặc cache có thể chiếm nhiều.
- A* expansions ít nhưng memory cao: open/closed bookkeeping có thể là bottleneck.

Chúng là diagnostic metrics, không thay thế wall-clock time và peak memory.

## 12. Thiết kế benchmark công bằng

Một benchmark tốt cần kiểm soát:

1. **Same instances:** tất cả thuật toán chạy cùng input.
2. **Same objective:** cost và goal condition giống nhau.
3. **Same budget:** time limit và memory limit được áp dụng nhất quán.
4. **Same environment:** hardware, OS, runtime và dependency được ghi lại.
5. **Same input representation:** graph/state encoding và preprocessing được định nghĩa.
6. **Same stopping rule:** dừng khi tìm nghiệm, chứng minh tối ưu hoặc hết budget theo mục tiêu đã chọn.
7. **No hidden tuning:** hyperparameter/heuristic tuning không dùng test instances để chọn cấu hình cuối.
8. **Reproducible seeds:** ghi seed cho instance generation và randomized search.

### 12.1. Paired benchmark

Mỗi thuật toán nên chạy trên cùng một danh sách instances. Sau đó tính chênh lệch theo từng instance. Cách paired giúp giảm ảnh hưởng do một thuật toán tình cờ nhận các bài toán dễ hơn.

### 12.2. Thứ tự chạy

Nếu một thuật toán luôn chạy đầu tiên và thuật toán khác luôn chạy sau, nhiệt độ CPU, cache hoặc tải hệ thống có thể tạo bias. Có thể:
- Randomize thứ tự thuật toán.
- Chạy trong process riêng.
- Warm-up theo protocol.
- Lặp lại thứ tự ở nhiều batch.

### 12.3. Implementation fairness

So sánh thuật toán không đồng nghĩa so sánh implementation yếu và mạnh tùy ý. Cần:
- Dùng cấu trúc dữ liệu phù hợp.
- Kiểm tra correctness.
- Tối ưu ở mức hợp lý và tương đương.
- Ghi version code.
- Tránh thêm preprocessing vào một phía nhưng không phía còn lại.

Nếu mục tiêu là so sánh implementation production, hãy nói rõ đó là benchmark implementation chứ không chỉ là benchmark ý tưởng thuật toán.

## 13. Chọn bộ benchmark đại diện

### 13.1. Nhiều dạng instance

Với pathfinding, có thể gồm:
- Grid trống.
- Grid có chướng ngại vật.
- Maze.
- Weighted road network.
- Graph thưa và graph dày.
- Nhiều cặp start-goal khác nhau.
- Graph có nhiều đường vòng hoặc dead end.

Với puzzle/search planning:
- Trạng thái gần goal.
- Trạng thái xa goal.
- Branching factor khác nhau.
- Nhiều dead ends.
- Heuristic yếu và mạnh.

### 13.2. Stratify theo độ khó

Có thể chia instance thành:
- Easy.
- Medium.
- Hard.
- Stress/extreme.

Định nghĩa nhóm dựa trên đặc trưng của bài toán hoặc reference solver, không phân loại chỉ dựa trên kết quả của thuật toán đang được đánh giá.

### 13.3. Giữ test instances riêng

Nếu chọn heuristic hoặc parameter dựa trên một bộ instance, cần bộ instance khác để báo kết quả cuối. Điều này tránh tuning quá sát benchmark.

### 13.4. Tính đại diện quan trọng hơn số lượng lớn

Một triệu instance cùng một cấu trúc đơn giản có thể kém hữu ích hơn vài trăm instance đa dạng. Cần giải thích benchmark đại diện cho workload production ở điểm nào.

## 14. Timeout và Resource Budget

### 14.1. Timeout là kết quả, không phải missing data

Nếu thuật toán không hoàn tất trong 60 giây, ghi:
- Timeout.
- Thời gian dừng.
- Best solution đã có hay chưa.
- Best cost nếu có.
- Frontier size lúc dừng.
- Memory lúc dừng.
- Lý do dừng.

Không loại timeout khỏi báo cáo rồi chỉ tính mean trên các instance đã giải xong. Cách đó thiên vị thuật toán chỉ giải được các bài dễ.

### 14.2. Success rate trong budget

Với N instances và budget B:

**Success Rate(B) = số instance tìm được nghiệm hợp lệ trong B / N**.

Có thể báo riêng:
- Feasible-solution rate.
- Proven-optimal rate.
- No-solution proof rate.
- Timeout rate.
- Memory-limit rate.

### 14.3. Censored runtime

Với instance timeout ở B giây, thời gian hoàn tất thật chưa biết; không được coi B là runtime chính xác. Có thể:
- Báo success rate và timeout rate.
- Báo median runtime trên các success kèm số success/N.
- Dùng survival/time-to-event analysis khi phù hợp.
- Vẽ success-vs-time curve.

Nếu tính average runtime chỉ trên success, phải ghi rõ đó là conditional runtime và luôn báo tỷ lệ success bên cạnh.

### 14.4. Memory budget

Tương tự, nếu vượt RAM limit:
- Ghi memory limit.
- Ghi thời điểm hoặc peak quan sát trước khi dừng.
- Ghi thuật toán có tìm được nghiệm chưa.
- Không thay bằng một con số memory giả định rồi tính trung bình như một phép đo.

## 15. Thuật toán ngẫu nhiên và nhiều lần chạy

Một số thuật toán như randomized local search, stochastic beam search hoặc randomized tie-breaking có kết quả thay đổi theo seed.

Nên:
- Chạy nhiều seed đã định trước.
- Dùng cùng danh sách seeds giữa thuật toán nếu phù hợp.
- Báo success rate, median runtime và phân phối solution cost.
- Báo mean/std hoặc quantile khi hữu ích.
- Giữ log từng run để có thể kiểm tra.

Một thuật toán có median cost tốt nhưng variance rất lớn có thể rủi ro hơn thuật toán hơi chậm nhưng ổn định.

### 15.1. Phân biệt nguồn biến động

- Random seed của thuật toán.
- Random seed sinh instance.
- Hardware/system noise.
- Khác biệt giữa problem instances.
- Khác biệt do implementation.

Không gộp tất cả thành một độ lệch chuẩn mà không nêu đơn vị lặp.

### 15.2. Deterministic algorithm vẫn cần đo lặp runtime

BFS trên cùng graph và cùng implementation thường cho cùng đường đi, nhưng runtime có thể thay đổi do hệ thống. Có thể chạy lặp để đo timing noise, nhưng không xem các lần đo trên cùng instance là nhiều bài toán độc lập.

## 16. Thống kê và cách trình bày kết quả

### 16.1. Bảng tổng hợp

Một bảng benchmark nên có:

| Algorithm | Success rate | Median time | p95 time | Peak memory | Median cost | Median gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| BFS | ... | ... | ... | ... | ... | ... |
| UCS | ... | ... | ... | ... | ... | ... |
| Greedy | ... | ... | ... | ... | ... | ... |
| A* | ... | ... | ... | ... | ... | ... |

Không điền số minh họa vào báo cáo thật. Dùng dữ liệu đo được và ghi rõ đơn vị.

### 16.2. Median và IQR

Median giảm ảnh hưởng của outlier runtime. IQR = Q3−Q1 cho biết độ phân tán của 50% quan sát ở giữa.

Mean và standard deviation vẫn có ích khi phân phối phù hợp hoặc khi muốn ước lượng chi phí trung bình kỳ vọng, nhưng nên xem thêm percentile.

### 16.3. Confidence interval

Có thể bootstrap theo instance để ước lượng CI cho:
- Median runtime difference.
- Mean/median solution cost.
- Success-rate difference.
- Optimality gap.

Nếu các instance có cấu trúc group hoặc cùng graph, bootstrap theo đơn vị độc lập phù hợp thay vì lấy mẫu từng query một cách tùy tiện.

### 16.4. Paired comparison

Với hai thuật toán A và B trên cùng instance i:

**Δᵢ = metric(A, i) − metric(B, i)**.

Báo phân phối của Δ qua instances. Với metric càng thấp càng tốt như runtime/cost, Δ dương có nghĩa A kém hơn B. Luôn ghi chiều trừ để tránh diễn giải ngược.

Có thể dùng paired bootstrap hoặc kiểm định paired phù hợp. Không chọn kiểm định chỉ vì nó cho p-value nhỏ.

## 17. Speedup, Memory Ratio và Quality Gap

### 17.1. Speedup

Với baseline runtime T_base và candidate runtime T_new:

**Speedup = T_base / T_new**.

- Speedup > 1: candidate nhanh hơn.
- Speedup = 1: tương đương.
- Speedup < 1: candidate chậm hơn.

Nên tính theo từng instance rồi tóm tắt, hoặc nêu rõ cách tổng hợp. Tỷ số của hai median không luôn bằng median của các tỷ số.

### 17.2. Memory ratio

**Memory Ratio = M_new / M_base**.

Giá trị nhỏ hơn 1 nghĩa candidate dùng ít memory hơn baseline theo cách đo đã định.

### 17.3. Quality gap

Với minimization, dùng absolute/relative optimality gap nếu optimum biết. Nếu không biết, báo cost và best-known/lower-bound cùng giới hạn.

Không kết hợp speedup, memory ratio và quality gap thành một score duy nhất trừ khi trọng số và ý nghĩa quyết định được xác định rõ.

## 18. Pareto Frontier và lựa chọn theo mục tiêu

Một thuật toán A bị B thống trị nếu B:
- Không chậm hơn A.
- Không dùng nhiều memory hơn A.
- Không có nghiệm kém hơn A.
- Và tốt hơn ít nhất một tiêu chí.

Các thuật toán không bị thống trị tạo thành Pareto frontier.

Ví dụ:
- A* có cost tối ưu nhưng memory lớn.
- IDA* có cost tối ưu nhưng runtime cao hơn.
- Beam search có runtime và memory thấp nhưng nghiệm kém hơn.
- Greedy tìm nghiệm nhanh nhưng không bảo đảm optimality.

Không có thuật toán tốt nhất trong mọi tình huống. Lựa chọn phụ thuộc:
- Có bắt buộc tối ưu không?
- Deadline bao lâu?
- Memory budget bao nhiêu?
- Có chấp nhận nghiệm gần tối ưu không?
- Tỷ lệ không tìm được nghiệm chấp nhận được là bao nhiêu?

### 18.1. Weighted score cần thận trọng

Một score tổng hợp như 0,4×runtime + 0,3×memory + 0,3×cost có thể che giấu trade-off. Các đại lượng có đơn vị khác nhau và kết quả phụ thuộc normalization/weight.

Nếu dùng score tổng hợp:
- Chuẩn hóa minh bạch.
- Công bố trọng số.
- Phân tích sensitivity.
- Báo metric gốc bên cạnh score.
- Không dùng score để che giấu hard constraint.

## 19. Ví dụ: BFS và UCS trên graph có trọng số

Xét graph có các cạnh:

- S → A, cost 1.
- S → B, cost 1.
- A → G, cost 10.
- B → C, cost 1.
- C → G, cost 1.

Nếu BFS xét successor theo thứ tự A rồi B:
- BFS tìm path S → A → G với 2 edges, cost 11.
- UCS xét cumulative cost và tìm path S → B → C → G với 3 edges, cost 3.

BFS tối thiểu số bước khi các bước có cost bằng nhau; nó không tối thiểu tổng cost trên graph weighted. UCS tối ưu tổng cost khi điều kiện về edge cost thỏa mãn.

Một heuristic admissible cho ví dụ:
- h(S)=3.
- h(A)=10.
- h(B)=2.
- h(C)=1.
- h(G)=0.

A* dùng f(n)=g(n)+h(n), ưu tiên nhánh B rồi C và tìm cost 3.

Ví dụ cho thấy không thể dùng path length làm đại diện cho solution quality nếu objective là weighted path cost.

## 20. Python: Cài đặt BFS, UCS và A* có instrumentation

Ví dụ dưới đây dùng graph có trọng số không âm. Ba thuật toán trả về cùng một schema thống kê gồm path, cost, expanded, generated và peak frontier.

~~~python
from collections import deque
from heapq import heappush, heappop
from itertools import count
from math import inf


def reconstruct_path(parent, goal):
    path = [goal]
    while path[-1] in parent:
        path.append(parent[path[-1]])
    path.reverse()
    return path


def bfs(graph, start, goal):
    queue = deque([start])
    parent = {}
    discovered = {start}
    generated = 1
    expanded = 0
    peak_frontier = 1

    while queue:
        node = queue.popleft()
        expanded += 1

        if node == goal:
            path = reconstruct_path(parent, goal)
            cost = sum(
                next(weight for nxt, weight in graph[u] if nxt == v)
                for u, v in zip(path, path[1:])
            )
            return {
                "found": True,
                "path": path,
                "cost": cost,
                "expanded": expanded,
                "generated": generated,
                "peak_frontier": peak_frontier,
            }

        for neighbor, _weight in graph.get(node, []):
            if neighbor in discovered:
                continue

            discovered.add(neighbor)
            parent[neighbor] = node
            queue.append(neighbor)
            generated += 1
            peak_frontier = max(peak_frontier, len(queue))

    return {
        "found": False,
        "path": None,
        "cost": None,
        "expanded": expanded,
        "generated": generated,
        "peak_frontier": peak_frontier,
    }


def uniform_cost_search(graph, start, goal):
    tie_breaker = count()
    frontier = [(0, next(tie_breaker), start)]
    best_g = {start: 0}
    parent = {}
    generated = 1
    expanded = 0
    peak_frontier = 1

    while frontier:
        cost_so_far, _order, node = heappop(frontier)

        if cost_so_far != best_g.get(node):
            continue

        expanded += 1
        if node == goal:
            return {
                "found": True,
                "path": reconstruct_path(parent, goal),
                "cost": cost_so_far,
                "expanded": expanded,
                "generated": generated,
                "peak_frontier": peak_frontier,
            }

        for neighbor, weight in graph.get(node, []):
            if weight < 0:
                raise ValueError("UCS requires non-negative edge costs")

            new_cost = cost_so_far + weight
            if new_cost >= best_g.get(neighbor, inf):
                continue

            best_g[neighbor] = new_cost
            parent[neighbor] = node
            heappush(
                frontier,
                (new_cost, next(tie_breaker), neighbor),
            )
            generated += 1
            peak_frontier = max(peak_frontier, len(frontier))

    return {
        "found": False,
        "path": None,
        "cost": None,
        "expanded": expanded,
        "generated": generated,
        "peak_frontier": peak_frontier,
    }


def a_star(graph, start, goal, heuristic):
    tie_breaker = count()
    start_h = heuristic.get(start, 0)
    frontier = [(start_h, next(tie_breaker), 0, start)]
    best_g = {start: 0}
    parent = {}
    generated = 1
    expanded = 0
    peak_frontier = 1

    while frontier:
        _f, _order, cost_so_far, node = heappop(frontier)

        if cost_so_far != best_g.get(node):
            continue

        expanded += 1
        if node == goal:
            return {
                "found": True,
                "path": reconstruct_path(parent, goal),
                "cost": cost_so_far,
                "expanded": expanded,
                "generated": generated,
                "peak_frontier": peak_frontier,
            }

        for neighbor, weight in graph.get(node, []):
            if weight < 0:
                raise ValueError("A* requires non-negative edge costs")

            new_cost = cost_so_far + weight
            if new_cost >= best_g.get(neighbor, inf):
                continue

            best_g[neighbor] = new_cost
            parent[neighbor] = node
            estimate = new_cost + heuristic.get(neighbor, 0)
            heappush(
                frontier,
                (estimate, next(tie_breaker), new_cost, neighbor),
            )
            generated += 1
            peak_frontier = max(peak_frontier, len(frontier))

    return {
        "found": False,
        "path": None,
        "cost": None,
        "expanded": expanded,
        "generated": generated,
        "peak_frontier": peak_frontier,
    }


graph = {
    "S": [("A", 1), ("B", 1)],
    "A": [("G", 10)],
    "B": [("C", 1)],
    "C": [("G", 1)],
    "G": [],
}

heuristic = {
    "S": 3,
    "A": 10,
    "B": 2,
    "C": 1,
    "G": 0,
}

print("BFS:", bfs(graph, "S", "G"))
print("UCS:", uniform_cost_search(graph, "S", "G"))
print("A*:", a_star(graph, "S", "G", heuristic))
~~~

### 20.1. Cách đọc kết quả

- BFS tìm đường ít cạnh nhất theo thứ tự successor; trong ví dụ cost của path là 11.
- UCS tìm path có tổng edge cost thấp nhất; cost là 3.
- A* dùng heuristic để ưu tiên trạng thái có f nhỏ hơn; heuristic trong ví dụ admissible và consistent.
- expanded là số lần pop và xử lý state.
- generated tính start state và các lần thêm state mới/cải thiện best cost vào frontier; cách đếm cần được giữ nhất quán giữa implementation.
- peak_frontier là số entry lớn nhất trong queue/heap, không phải bytes memory.

### 20.2. Giới hạn của implementation minh họa

- Graph là adjacency list và mỗi cặp node chỉ có một cạnh trong ví dụ.
- BFS không kiểm tra edge cost âm vì BFS chỉ dùng số bước để chọn path; cost được tính lại sau khi tìm.
- UCS và A* từ chối edge cost âm.
- A* cho phép một node được thêm lại khi tìm được g tốt hơn; với heuristic admissible và điều kiện graph search phù hợp, điều này hỗ trợ xử lý heuristic không consistent.
- Code không có timeout, memory cap hoặc process isolation.
- Không dùng code minh họa này thay cho implementation đã kiểm thử trên workload production.

## 21. Python: Đo runtime và peak Python memory

Ví dụ sau đo runtime và memory trong các lượt riêng. Việc tách lượt giúp profiler memory không làm thay đổi trực tiếp phép đo thời gian.

~~~python
from statistics import median
from time import perf_counter
import tracemalloc


def measure_runtime(search_call, repeats=10):
    times = []
    last_result = None

    for _ in range(repeats):
        start_time = perf_counter()
        last_result = search_call()
        elapsed = perf_counter() - start_time
        times.append(elapsed)

    return {
        "result": last_result,
        "median_seconds": median(times),
        "min_seconds": min(times),
        "max_seconds": max(times),
        "repeats": repeats,
    }


def measure_python_peak(search_call):
    tracemalloc.start()
    try:
        result = search_call()
        _current, peak_bytes = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    return {
        "result": result,
        "python_peak_bytes": peak_bytes,
    }


searchers = {
    "BFS": lambda: bfs(graph, "S", "G"),
    "UCS": lambda: uniform_cost_search(graph, "S", "G"),
    "A*": lambda: a_star(graph, "S", "G", heuristic),
}

for name, search_call in searchers.items():
    timing = measure_runtime(search_call, repeats=10)
    memory = measure_python_peak(search_call)

    print({
        "algorithm": name,
        "median_seconds": timing["median_seconds"],
        "python_peak_bytes": memory["python_peak_bytes"],
        "cost": timing["result"]["cost"],
        "expanded": timing["result"]["expanded"],
        "generated": timing["result"]["generated"],
        "peak_frontier": timing["result"]["peak_frontier"],
    })
~~~

### 21.1. Đọc kết quả và tránh diễn giải sai

- Đây là minh họa đo allocation Python bằng tracemalloc, không phải peak RSS của toàn tiến trình.
- Runtime được đo riêng với memory profiling.
- Với bài toán rất nhỏ, overhead của Python và timer có thể lớn hơn thời gian thuật toán; cần benchmark instance đủ lớn.
- Nên chạy mỗi thuật toán trong process riêng khi cần cô lập memory và timeout.
- Cần lặp trên nhiều instances, không chỉ lặp cùng một graph.
- Không dùng kết quả từ ví dụ nhỏ để kết luận thuật toán nào nhanh nhất nói chung.

## 22. Phân tích kết quả và chọn thuật toán

### 22.1. Trường hợp ưu tiên nghiệm tối ưu

Nếu ứng dụng yêu cầu đường đi tối ưu và có heuristic tốt:
- A* có thể giảm expansions so với UCS.
- UCS là baseline khi không có heuristic đáng tin.
- IDA* có thể hữu ích khi memory là giới hạn chính nhưng chấp nhận re-expansion.

Cần kiểm tra heuristic admissibility/consistency và cost assumptions.

### 22.2. Trường hợp ưu tiên nghiệm nhanh trong budget

Nếu deadline nghiêm ngặt và nghiệm gần tối ưu chấp nhận được:
- Greedy hoặc Beam Search có thể tìm nghiệm nhanh.
- Weighted A* có thể trade optimality guarantee để ưu tiên tiến độ.
- Anytime search có thể trả nghiệm ban đầu rồi cải thiện dần.

Cần báo quality theo thời gian, không chỉ cost cuối cùng.

### 22.3. Trường hợp memory là bottleneck

Có thể xem xét:
- IDA* hoặc depth-first variants.
- Beam Search với beam width kiểm soát.
- State compression.
- Duplicate detection phù hợp.
- External-memory search nếu dữ liệu rất lớn.

Giảm memory có thể làm tăng runtime hoặc giảm completeness/optimality. Phải đo lại cả ba tiêu chí.

### 22.4. Trường hợp graph thay đổi thường xuyên

Nếu graph hoặc cost thay đổi:
- Preprocessing/cache có thể cần làm lại.
- Search từ đầu có thể không còn tối ưu.
- Incremental search có thể phù hợp.
- Cần benchmark cả chi phí cập nhật và truy vấn.

Không chỉ đo một query sau khi đã xây dựng cache nếu production phải trả chi phí tạo cache thường xuyên.

## 23. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ đo runtime | Bỏ qua cost và memory | Báo cả ba nhóm metric |
| So sánh trên instance khác nhau | Benchmark không paired | Dùng cùng danh sách instance |
| Chỉ chạy một instance nhỏ | Kết luận không khái quát | Dùng suite đa dạng theo độ khó |
| Dùng path length thay path cost | Đánh giá sai bài toán weighted | Tính tổng edge/action cost |
| Không kiểm tra feasibility | Nghiệm sai vẫn được tính | Validate path/constraints độc lập |
| Bỏ timeout khỏi thống kê | Thiên vị thuật toán khó giải | Báo success/timeout rate |
| Coi timeout là runtime chính xác | Sai lệch phân phối thời gian | Ghi censored outcome và budget |
| Đếm generated/expanded không nhất quán | So sánh sai implementation | Định nghĩa quy tắc đếm trước |
| Dùng peak frontier làm bytes memory | Bỏ qua object và explored set | Đo peak memory riêng |
| Profiler chỉ bật cho một thuật toán | Measurement overhead không công bằng | Tách lượt đo và dùng cùng công cụ |
| Dùng một seed cho thuật toán ngẫu nhiên | Không thấy variance | Chạy nhiều seed định trước |
| Tuning trên benchmark test | Overfit benchmark | Tách tuning instances và final test |
| Dùng heuristic không admissible nhưng tuyên bố A* optimal | Guarantee sai | Ghi giả định và tính chất heuristic |
| So sánh mean khi runtime lệch mạnh | Outlier chi phối | Báo median, IQR và p95 |
| Chỉ báo best run | Winner's curse | Lưu mọi run và báo phân phối |
| Gộp no-solution, timeout và memory failure | Không hiểu nguyên nhân thất bại | Báo status riêng |
| Chọn một weighted score tùy ý | Che giấu trade-off | Báo Pareto frontier và metric gốc |

## 24. Checklist thiết kế benchmark

- [ ] Đã định nghĩa state, action, goal và cost.
- [ ] Mọi thuật toán dùng cùng problem instances.
- [ ] Benchmark suite có nhiều mức độ khó và cấu trúc.
- [ ] Đã tách tuning instances và final evaluation instances.
- [ ] Đã định nghĩa feasibility và cách xác minh nghiệm.
- [ ] Đã xác định optimal cost hoặc lower bound nếu có.
- [ ] Đã định nghĩa time limit và memory limit.
- [ ] Đã phân biệt time to first solution và time to prove optimality.
- [ ] Đã quy định cách đếm generated, expanded và frontier.
- [ ] Đã đo peak memory bằng công cụ và phạm vi rõ ràng.
- [ ] Runtime và memory profiling không tạo bias giữa thuật toán.
- [ ] Có nhiều seed cho thuật toán ngẫu nhiên.
- [ ] Timeout và memory failures được giữ trong báo cáo.
- [ ] Có success rate và quality distribution.
- [ ] Có median, IQR/p95 và uncertainty phù hợp.
- [ ] Hardware, OS, runtime, dependencies và code version được ghi lại.
- [ ] Có log từng instance và từng run.
- [ ] Kết luận gắn với workload và budget cụ thể.

## 25. Bài tập tự luyện

### Bài 1 — Runtime và Speedup

Trên cùng một benchmark suite, BFS có median runtime 120 ms và A* có median runtime 30 ms.

1. Tính speedup của A* so với BFS.
2. Có thể kết luận A* luôn nhanh hơn BFS không?
3. Cần xem thêm những metric nào?
4. Vì sao cần báo phân phối runtime qua nhiều instance?

### Bài 2 — Path length và Path cost

Graph có hai path:
- Path A: 2 edges, cost lần lượt 1 và 10.
- Path B: 3 edges, cost lần lượt 1, 1 và 1.

1. Path nào ngắn hơn theo số cạnh?
2. Path nào có tổng cost thấp hơn?
3. BFS tối ưu đại lượng nào?
4. UCS tối ưu đại lượng nào?

### Bài 3 — Optimality gap

Optimal cost là 40. Một thuật toán trả nghiệm cost 46.

1. Tính absolute gap.
2. Tính relative gap phần trăm.
3. Nếu một thuật toán khác trả cost 40 nhưng dùng memory gấp 8 lần, lựa chọn có phụ thuộc yêu cầu không?
4. Nếu optimal cost chưa biết, có thể dùng đại lượng nào thay thế?

### Bài 4 — Timeout và Success Rate

Có 20 instances với budget 10 giây. Thuật toán tìm được nghiệm hợp lệ trên 15 instances, 3 instances timeout không có nghiệm, 2 instances vượt memory limit.

1. Tính success rate trong budget.
2. Timeout rate là bao nhiêu?
3. Memory-limit rate là bao nhiêu?
4. Vì sao không nên chỉ tính median runtime của 15 instances thành công mà không báo status còn lại?

### Bài 5 — Memory

Thuật toán A có peak frontier 100.000 entries và thuật toán B có 60.000 entries. Tuy nhiên B dùng state object lớn hơn và explored set lớn hơn.

1. Có thể kết luận B dùng ít memory hơn không?
2. Nên đo thêm gì?
3. Phân biệt peak frontier và peak RSS.
4. Vì sao cần dùng cùng phạm vi đo?

### Bài 6 — Thiết kế benchmark ngẫu nhiên

Một thuật toán randomized search được chạy 5 seeds trên một instance và cho solution cost khác nhau.

1. Cần báo những thống kê nào?
2. Năm seeds có tương đương năm problem instances độc lập không?
3. Cần thêm loại lặp nào để đánh giá generalization qua instances?
4. Vì sao phải ghi seed?

### Bài 7 — Pareto trade-off

Ba thuật toán có kết quả minh họa:
- A: 10 ms, 800 MB, cost 100.
- B: 25 ms, 200 MB, cost 100.
- C: 8 ms, 150 MB, cost 120.

1. Có thuật toán nào bị thống trị không?
2. Có thuật toán nào nằm trên Pareto frontier?
3. Nếu memory limit là 250 MB và cost tối đa chấp nhận là 110, thuật toán nào khả thi?
4. Vì sao không thể chọn chỉ bằng runtime?

---

## 26. Đáp án tự đối chiếu

**Bài 1.**

- Speedup = 120/30 = **4 lần**.
- Không. Kết quả chỉ nói A* nhanh hơn theo median trên suite đã đo; instance khác hoặc heuristic khác có thể thay đổi thứ hạng.
- Xem peak memory, solution cost/gap, success rate, expansions, heuristic evaluation và timeout.
- Runtime có thể lệch và thay đổi mạnh theo độ khó; phân phối cho biết độ ổn định và tail latency.

**Bài 2.**

- Path A có 2 edges nên ngắn hơn theo số bước.
- Path A cost = 11; Path B cost = 3, nên B có tổng cost thấp hơn.
- BFS tối thiểu số edges khi step costs bằng nhau.
- UCS tối thiểu tổng path cost với điều kiện edge cost phù hợp.

**Bài 3.**

- Absolute gap = 46−40 = **6**.
- Relative gap = 6/40×100% = **15%**.
- Có. Nếu memory limit nhỏ, thuật toán dùng ít memory có thể phù hợp hơn; nếu yêu cầu cost tối ưu, thuật toán trả cost 40 có lợi thế.
- Có thể báo gap so với best-known solution hoặc lower bound, nhưng phải ghi rõ đó không phải exact optimality gap nếu optimum chưa biết.

**Bài 4.**

- Success rate = 15/20 = **75%**.
- Timeout rate = 3/20 = **15%**.
- Memory-limit rate = 2/20 = **10%**.
- Chỉ báo median của success cases bỏ qua 25% workload không được giải trong budget và làm thuật toán có vẻ tốt hơn.

**Bài 5.**

- Không. Frontier chỉ là một phần bộ nhớ; B có thể dùng nhiều bytes hơn do state object và explored set.
- Đo peak RSS, traced allocations nếu phù hợp, explored-set size, parent map, queue entries và memory của input.
- Peak frontier là số entry lớn nhất trong open list; peak RSS là bộ nhớ vật lý tiến trình đã chiếm.
- Phạm vi đo khác nhau làm kết quả không so sánh trực tiếp.

**Bài 6.**

- Báo mean/median cost, standard deviation hoặc IQR, best/worst, success rate và runtime distribution.
- Không. Chúng là các lần chạy của cùng instance với seed khác nhau, không phải năm bài toán độc lập.
- Chạy trên nhiều problem instances được sinh hoặc lấy độc lập, có thể lặp nhiều seed trong mỗi instance.
- Seed giúp tái lập kết quả và xác định nguồn biến động.

**Bài 7.**

- Không thuật toán nào bị thống trị. A nhanh hơn B nhưng dùng nhiều memory hơn; B tiết kiệm memory hơn A nhưng chậm hơn; C nhanh và ít memory hơn nhưng có cost cao hơn. Mỗi thuật toán có ít nhất một tiêu chí mà nó tốt hơn phương án còn lại.
- Cả A, B và C đều có thể nằm trên Pareto frontier theo ba tiêu chí đã cho.
- Với memory ≤250 MB và cost ≤110, chỉ B khả thi.
- Runtime thấp nhất không có ích nếu thuật toán vượt memory limit hoặc nghiệm không đạt chất lượng tối thiểu.

## 27. Ghi nhớ

- So sánh thuật toán tìm kiếm cần đồng thời đo thời gian, bộ nhớ, chất lượng nghiệm và độ tin cậy.
- Runtime nên tách time to first solution, total search time và time to prove optimality.
- Peak memory, frontier size và explored set là các đại lượng khác nhau.
- Solution length không nhất thiết bằng solution cost.
- Feasibility, completeness và optimality là các khái niệm riêng.
- Optimality gap cần optimum hoặc lower bound đáng tin; nếu không có, hãy ghi rõ best-known reference.
- Benchmark phải dùng cùng instances, objective, budget, environment và protocol.
- Timeout, memory failure và no-solution cần được báo riêng, không bỏ khỏi thống kê.
- Thuật toán ngẫu nhiên cần nhiều seed; nhiều seed không thay thế nhiều problem instances.
- Median, IQR, p95 và paired comparison giúp mô tả kết quả ổn định hơn một con số trung bình.
- Pareto frontier cho thấy trade-off; thuật toán phù hợp phụ thuộc deadline, memory limit và chất lượng tối thiểu.
- Ghi lại code, seeds, instance IDs, environment, heuristic, cost model và mọi run để tái lập.

Không có một thuật toán tìm kiếm tốt nhất cho mọi bài toán. Một benchmark tốt cho biết thuật toán nào đáp ứng yêu cầu về thời gian, bộ nhớ và chất lượng nghiệm trên workload cụ thể, trong ngân sách cụ thể và dưới các giả định được công bố rõ ràng.
