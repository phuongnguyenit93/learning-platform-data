# Đọc flame graph và so sánh profile theo thời gian

Một flame graph giúp tìm những đường code chiếm nhiều tài nguyên trong tập dữ liệu profiling. Nhưng frame rộng chưa chắc là một hàm tự nó tốn nhiều CPU, frame nằm bên phải không có nghĩa chạy muộn hơn, và màu đỏ trong phép so sánh chưa đủ để kết luận một bản phát hành gây regression.

Bài học thuộc chương **Profiling liên tục** của module Datadog. Bạn sẽ đọc một profile theo đúng đại lượng, phân biệt chi phí của hàm với chi phí các lời gọi con, rồi so sánh hai giai đoạn với điều kiện và mẫu số rõ ràng.

Mục tiêu cuối cùng là đưa ra một giả thuyết tối ưu có bằng chứng: đoạn code nào thay đổi, thay đổi bao nhiêu, dưới workload nào và cần kiểm chứng điều gì tiếp theo.

## 1. Xác định đang xem profile gì trước khi nhìn hình

Trước mỗi lần đọc, ghi lại bốn thông tin:

| Thông tin | Ví dụ |
| --- | --- |
| Phạm vi | Service, env, version, host/process hoặc endpoint |
| Khoảng thời gian | Một profile hay tập profile trong một cửa sổ |
| Đại lượng | CPU time, allocated bytes, allocations, wall time… |
| Đơn vị | Giây CPU, byte, số đối tượng hoặc đại lượng tương ứng |

Datadog cho phép tìm profiles theo các facets như service, environment, version, host và runtime. Loại profile có sẵn phụ thuộc ngôn ngữ. [Nguồn: Profile Visualizations](https://docs.datadoghq.com/profiler/profile_visualizations/).

Một flame graph allocations rộng không chứng minh cùng đường code đó dùng nhiều CPU. Một CPU profile không mô tả toàn bộ thời gian chờ của request. Tài liệu Profile Types phân biệt các đại lượng này, bao gồm allocations với live heap và CPU với wall time. [Nguồn: Profile Types](https://docs.datadoghq.com/profiler/profile_types/).

Một câu mô tả tốt trước khi điều tra là:

> Đang xem CPU profile của orders-api, env lab, version v2, trong cửa sổ ổn định sau warm-up.

Câu “hàm này rộng nhất” chỉ có ý nghĩa khi người đọc biết rộng nhất theo đại lượng và tập dữ liệu nào.

## 2. Hình học của flame graph

Một frame đại diện cho một đơn vị code ở mức hiển thị đã chọn, chẳng hạn method hoặc line. Độ rộng thể hiện phần đóng góp của frame trong metric profiling đang chọn; các frame con biểu diễn code được gọi từ frame cha. [Nguồn: Profiling Flame Graph Widget](https://docs.datadoghq.com/dashboards/widgets/profiling_flame_graph/).

Trong cách trình bày của Datadog, có thể đọc chuỗi gọi từ hàng cha xuống các hàng code được gọi:

```text
handleOrder
  |
  +--> parseInput
  |      |
  |      +--> normalize
  |
  +--> encodeResponse
  |
  +--> writeResult
```

Sơ đồ trên chỉ mô tả quan hệ gọi, không biểu diễn tỷ lệ bằng độ rộng.

Những cách đọc cần tránh:

- Chiều ngang không phải trục thời gian của từng request.
- Độ cao không phải độ trễ hay mức nghiêm trọng.
- Một hàm xuất hiện nhiều vị trí có thể do được gọi qua nhiều call paths.
- Frame rất rộng ở tầng framework có thể bao gồm nhiều công việc con.

Flame graph gộp các stacks có cấu trúc liên quan để thể hiện phân bố; thứ tự ngang không cho biết một lời gọi cụ thể xảy ra trước hay sau. [Nguồn: Brendan Gregg — Flame Graphs](https://www.brendangregg.com/flamegraphs.html).

Khi muốn biết một đợt CPU spike xuất hiện lúc nào hoặc những thread nào chồng lấp, cần dữ liệu có trục thời gian, chẳng hạn timeline, thay vì suy từ vị trí ngang của flame graph.

## 3. Total cost và self cost trả lời hai câu hỏi khác nhau

Dùng một mô hình 200 đơn vị CPU samples đã được quy về cùng trọng số:

| Frame | Total/inclusive | Self/exclusive | Đường con chính |
| --- | ---: | ---: | --- |
| handleOrder | 200 | 20 | parseInput, encodeResponse, writeResult |
| parseInput | 80 | 30 | normalize |
| normalize | 50 | 50 | Không có trong mô hình |
| encodeResponse | 60 | 60 | Không có trong mô hình |
| writeResult | 40 | 40 | Không có trong mô hình |

Trong mô hình này:

```text
handleOrder total
= handleOrder self + parseInput total
  + encodeResponse total + writeResult total
= 20 + 80 + 60 + 40
= 200

parseInput total
= parseInput self + normalize total
= 30 + 50
= 80
```

`handleOrder` rộng nhất vì nó chứa toàn bộ công việc. Nếu mục tiêu là giảm CPU thực thi trực tiếp trong một hàm, `encodeResponse` có self cost 60 đáng xem hơn self cost 20 của `handleOrder`.

Nếu mục tiêu là thay đổi cả một đường xử lý, `parseInput` với inclusive cost 80 vẫn là ứng viên có ý nghĩa, nhưng cần xem 50 đơn vị nằm ở `normalize`.

Không cộng inclusive của cha với inclusive của con rồi gọi là tổng CPU:

```text
200 + 80 + 50
```

Phép cộng đó đếm lại cùng samples nhiều lần.

Datadog có top list theo method dùng self time trong CPU view. Vì vậy, một frame rộng trong graph và một method đứng đầu self-time list có thể là hai kết quả khác nhau mà đều đúng. [Nguồn: Flame graph và self time](https://docs.datadoghq.com/profiler/profile_visualizations/#flame-graph).

Các đơn vị samples ở ví dụ cũng không phải số lần hàm được gọi. Một hàm tốn thời gian có thể nhận nhiều samples dù số lần gọi ít hơn một hàm rất nhanh.

## 4. Đọc một nhánh từ ngoài vào rồi xác nhận bằng tooltip

Một quy trình đọc profile đơn lẻ:

1. Xác nhận scope, profile type và unit.
2. Tìm nhánh chiếm nhiều phần của metric.
3. Đi qua các frame cha để biết đường gọi.
4. Kiểm tra frame có self cost lớn ở đâu.
5. Hover để ghi giá trị và tỷ trọng đang hiển thị.
6. Reset focus khi cần so với toàn bộ profile.

Ví dụ một đường giả định:

```text
HTTP handler
  -> OrderController.lookup
     -> ResponseAssembler.build
        -> DateFormatter.format
```

Tên `DateFormatter.format` là một gợi ý, chưa phải kết luận phải thay thư viện format ngày. Cần xác nhận nó được gọi bao nhiêu lần trong logic, dữ liệu đầu vào có gì khác và chi phí nằm ở chính method hay một lời gọi con.

Khi zoom hoặc focus vào một nhánh, kiểm tra mẫu số của các tỷ lệ đang nhìn. Một tỷ lệ 70% trong nhánh đã focus có thể không phải 70% của toàn service.

Tương tự, đừng coi màu trong flame graph thông thường là cùng một quy ước với màu của comparison view. Đọc legend và các tùy chọn color/sort đang được dùng.

## 5. Chọn góc nhìn bổ sung khi graph chưa đủ

| Nhu cầu | Góc nhìn phù hợp để bổ sung |
| --- | --- |
| Biết đường gọi nào có chi phí lớn | Flame graph |
| Tìm method có self cost cao | Method top list/table |
| Gộp một method được gọi qua nhiều nơi | Call graph hoặc bảng phù hợp |
| Xem spike và tương tác thread theo thời gian | Timeline |
| Nối code với request chậm | Trace–profile integration nếu được hỗ trợ |

Datadog call graph biểu diễn mỗi method thành một node cùng quan hệ gọi; timeline giúp quan sát phân bố công việc theo thời gian của process/profile. [Nguồn: các visualization của profiler](https://docs.datadoghq.com/profiler/profile_visualizations/).

Ví dụ, một nhánh nhỏ trong profile tổng hợp năm phút vẫn có thể gây spike ngắn và ảnh hưởng tail latency. Flame graph tổng hợp làm nổi phần tích lũy; timeline hoặc trace cụ thể giúp kiểm tra phần spike.

Ngược lại, một method có inclusive cost cao vì nằm trên nhiều đường gọi chưa chắc là nơi cần sửa code. Top list self cost giúp tìm nơi thực sự dùng phần tài nguyên đang xét.

Kết hợp các góc nhìn nhằm kiểm tra cùng một giả thuyết. Không cần mở mọi visualization khi profile và bằng chứng bổ sung đã đủ để chọn bước tiếp theo.

## 6. So sánh hai giai đoạn bắt đầu bằng một câu hỏi

Những câu hỏi hữu ích:

- Bản phát hành v2 có làm tăng CPU trên mỗi request checkout không?
- Thay đổi formatter có giảm lượng allocation trong cùng workload không?
- Một đợt latency tăng có đi cùng đường code mới hay chỉ do traffic thay đổi?
- Profile của canary khác nhóm baseline ở nhánh nào?

Datadog hỗ trợ so sánh hai profiles hoặc hai tập profiles theo thời gian/tags; kết quả phù hợp hơn khi workload tương tự. [Nguồn: Compare Profiles](https://docs.datadoghq.com/profiler/compare_profiles/).

Trước khi mở comparison, điền bảng:

| Thuộc tính | A — baseline | B — target |
| --- | --- | --- |
| Service/env | Điền thực tế | Điền thực tế |
| Version | Điền thực tế | Điền thực tế |
| Khoảng thời gian | Điền thực tế | Điền thực tế |
| Profile type/unit | Điền thực tế | Điền thực tế |
| Số process/instances | Điền thực tế | Điền thực tế |
| Traffic và request mix | Điền thực tế | Điền thực tế |
| Runtime/SDK/engine | Điền thực tế | Điền thực tế |
| Warm-up/background jobs | Điền thực tế | Điền thực tế |

Thời lượng bằng nhau chưa đủ nếu một giai đoạn xử lý gấp đôi request hoặc có nhiều jobs nền hơn. Hai version cũng có thể đang chạy trên instance sizes khác nhau.

## 7. Hiểu chiều A–B và legend của comparison

Trong phép so sánh, xác định rõ A là baseline và B là target. Datadog hiện dùng legend phân biệt:

| Màu trong comparison | Ý nghĩa so với hai tập A–B |
| --- | --- |
| Đỏ | Method dùng nhiều hơn trong B |
| Xanh lá | Method dùng ít hơn trong B |
| Tím | Method chỉ có trong A |
| Xanh dương | Method chỉ có trong B |

Mở comparison từ một single profile sẽ đặt profile đang xem làm B; baseline A có thể là một tập theo thời gian/tags hoặc profile cụ thể. Cần đọc tooltip và metric đang chọn để hiểu phần chênh lệch. [Nguồn: comparison view và màu](https://docs.datadoghq.com/profiler/compare_profiles/#accessing-the-comparison-view).

Màu đỏ là tín hiệu tìm hiểu, không phải nhãn “code xấu”. Nếu B nhận nhiều công việc hơn, tăng tổng chi phí có thể là kết quả dự kiến.

Tương tự, xanh dương chỉ cho biết frame xuất hiện ở B trong dữ liệu so sánh. Nó có thể là code mới, method đổi tên, thay đổi inlining/symbolization hoặc một nhánh hiếm chưa được lấy mẫu ở A.

Đảo A và B sẽ đảo ý nghĩa chiều thay đổi. Ghi tên baseline/target trong báo cáo để người đọc không phải suy từ một ảnh có màu.

## 8. Phân biệt giá trị tuyệt đối với tỷ trọng

Xét mô hình giả định:

| Đại lượng | A | B |
| --- | ---: | ---: |
| Tổng CPU của tập so sánh | 100 s | 200 s |
| CPU của method M | 30 s | 40 s |
| Tỷ trọng M | 30% | 20% |
| Requests của cùng tập workload | 10.000 | 20.000 |

Có thể viết ba nhận xét khác nhau:

```text
CPU tuyệt đối của M:
40 - 30 = +10 s, tăng khoảng 33,3%

Tỷ trọng của M:
20% - 30% = -10 điểm phần trăm

CPU của M trên mỗi request trong mô hình:
A: 30 s / 10.000 = 3 ms/request
B: 40 s / 20.000 = 2 ms/request
```

M chiếm tỷ trọng nhỏ hơn, dùng tổng CPU nhiều hơn, nhưng dùng ít CPU hơn trên mỗi request trong mô hình. Ba kết luận không mâu thuẫn.

Ngược lại:

| Đại lượng | A | B |
| --- | ---: | ---: |
| Tổng CPU | 100 s | 80 s |
| CPU của M | 20 s | 24 s |
| Tỷ trọng M | 20% | 30% |

Ở đây tổng CPU giảm nhưng M tăng cả tuyệt đối lẫn tỷ trọng. Chỉ nhìn một hình đã chuẩn hóa tỷ lệ hoặc chỉ nhìn tổng service đều có thể bỏ sót một phần câu chuyện.

Khi giao diện dùng normalization hoặc tỷ lệ, ghi rõ mẫu số và giữ thêm giá trị gốc cần thiết từ tooltip/table. Không giả định hai frame cùng rộng nghĩa là cùng số giây CPU khi tổng mỗi profile khác nhau.

## 9. Chuẩn hóa theo workload có điều kiện

Những chỉ số có thể tính cho một tập đã kiểm soát:

```text
CPU trên mỗi request
= tổng CPU của tập process đã chọn / request count tương ứng

Allocated bytes trên mỗi request
= tổng allocated bytes của tập tương ứng / request count

CPU trên mỗi giây cửa sổ
= tổng CPU / thời lượng quan sát
```

Các công thức chỉ hữu ích khi tử số và mẫu số cùng phạm vi, cùng thời gian và có mức coverage phù hợp.

Ví dụ một profile chỉ thuộc một pod nhưng request count thuộc toàn cluster sẽ tạo ra con số sai. Profile tổng service bao gồm background jobs nhưng mẫu số chỉ đếm HTTP requests cũng cần được diễn giải thận trọng.

Các tình huống cần kiểm soát:

| Yếu tố | Cách làm cho phép so sánh rõ hơn |
| --- | --- |
| Request mix khác | So theo endpoint/loại công việc tương tự |
| Traffic khác | Giữ số liệu gốc và chỉ số trên mỗi đơn vị công việc |
| Autoscaling | Ghi process/instance coverage của hai tập |
| Jobs nền | Tách scope hoặc ghi hoạt động nền tương ứng |
| Warm-up/GC | Chọn giai đoạn ổn định và kiểm tra runtime activity |
| SDK/engine thay đổi | Đánh giá ảnh hưởng cách thu trước khi quy cho code |

Không dùng request count lấy từ số spans đã sample mà chưa xác nhận ý nghĩa. Mẫu số nên đến từ một nguồn đếm phù hợp hoặc workload lab đã biết.

Một tỷ lệ CPU/request trong bài là phép chuẩn hóa tài nguyên, không phải latency của một request. Nhiều threads có thể dùng CPU song song; request cũng có thể chờ I/O ngoài CPU.

## 10. Case study: formatter tăng chi phí sau phát hành

Giả sử đội orders kiểm tra hai cửa sổ năm phút sau warm-up. Hai tập có cùng service, instance coverage và 10.000 requests với request mix tương tự. Công việc nền đã được kiểm soát cho mô hình.

Dữ liệu CPU ước tính dùng để minh họa:

| Phần công việc | A — v1 | B — v2 | Thay đổi |
| --- | ---: | ---: | ---: |
| Serialize/format self CPU | 30 s | 60 s | +30 s |
| Cache-related self CPU | 48 s | 36 s | -12 s |
| Phần self CPU còn lại | 42 s | 54 s | +12 s |
| Tổng | 120 s | 150 s | +30 s |

Tổng CPU/request của mô hình:

```text
A: 120 s / 10.000 = 12 ms CPU/request
B: 150 s / 10.000 = 15 ms CPU/request

Chênh lệch: +3 ms CPU/request, tăng 25%
```

Serialize/format tăng từ 25% lên 40% tổng CPU. Cache giảm cả giá trị tuyệt đối và tỷ trọng; phần tiết kiệm đó chưa bù phần tăng ở formatter và các công việc khác.

Từ đây, đội có thể đặt giả thuyết:

> v2 thay đổi cách format hoặc số lần format trong đường serialize, làm tăng CPU trên cùng workload.

Đây chưa phải bằng chứng nhân quả hoàn tất. Những bước tiếp theo có thể gồm:

- Focus đúng call path đi qua formatter.
- Kiểm tra self cost và các lời gọi con.
- Đối chiếu diff code và dữ liệu đầu vào.
- Kiểm tra allocation profile của cùng tập.
- Chạy phép thử thay đổi hẹp trên workload tương tự.

Nếu p95 đồng thời tăng, ghi nhận đó là bằng chứng bổ sung. Không suy p95 từ tổng CPU/request hoặc lấy tỷ lệ tăng CPU làm tỷ lệ tăng latency.

## 11. Tìm code mới, code mất và đường gọi thay đổi

Trong comparison, một frame chỉ có ở B có thể chỉ ra một đường thực thi mới:

```text
A:
buildResponse -> cachedFormatter

B:
buildResponse -> newFormatter -> parsePattern -> allocateBuffer
```

Điều cần kiểm tra là nhánh mới có thực sự làm thêm công việc hay chỉ đổi cách biểu diễn.

Một số nguyên nhân hình dạng thay đổi:

| Nguyên nhân | Dấu hiệu cần đối chiếu |
| --- | --- |
| Refactor/đổi tên | Commit và symbol names |
| Thêm nhánh nghiệp vụ | Request mix hoặc feature flag |
| JIT/inlining/runtime khác | Runtime/engine và cấu hình thu |
| Thiếu symbols/truncated stacks | Frames không đầy đủ hoặc khó nhận diện |
| Sampling ít | Nhánh nhỏ xuất hiện/biến mất không ổn định |
| Scope khác | Endpoint/process/time window không đồng nhất |

Không gọi một frame biến mất là “đã tối ưu về 0” nếu tập B quá nhỏ hoặc không chạy nhánh tương ứng.

Cũng không xem frame rất sâu là mặc nhiên có lỗi đệ quy. Hãy đọc các tên frame và đường gọi cụ thể; độ sâu là thông tin cấu trúc, chưa phải độ lớn chi phí.

## 12. Nối profile tổng hợp với trace và timeline

Flame graph của một tập service có thể chứa công việc của nhiều requests, threads và jobs. Khi cần giải thích một request chậm, hãy thu hẹp bằng trace–profile integration hoặc timeline nếu runtime hỗ trợ.

Datadog có các scope khác nhau khi mở profiling từ trace, như span cùng children, span riêng, khoảng thời gian span và full profile. Chúng không có cùng tập dữ liệu. [Nguồn: Investigate Slow Traces or Endpoints](https://docs.datadoghq.com/profiler/connect_traces_and_profiles/).

Một cách điều tra:

1. Dùng metrics xác định cửa sổ có vấn đề.
2. Dùng comparison tìm call path tăng chi phí.
3. Chọn một trace chậm phù hợp với endpoint/version.
4. Kiểm tra profile scope đang áp dụng cho trace đó.
5. Dùng timeline xem hoạt động chờ, CPU hoặc runtime theo thời gian.
6. Quay lại profile tổng hợp để đánh giá mức phổ biến của giả thuyết.

Một function chiếm CPU lớn trong full process profile có thể thuộc background job không nằm trong request đang mở. Ngược lại, một request hiếm nhưng rất chậm có thể không chiếm phần lớn CPU profile toàn service.

Đừng dùng một trace duy nhất để đại diện cho toàn bộ tải; cũng đừng dùng profile tổng hợp để gán mọi hotspot cho một request cụ thể.

## 13. Thao tác so sánh trong Datadog

Tên và vị trí điều khiển có thể thay đổi theo giao diện, nhưng các giá trị cần thiết lập vẫn là scope A, scope B và metric.

Một quy trình thực hành:

1. Mở APM > Profiles, chọn service và environment.
2. Chọn profile type phù hợp câu hỏi.
3. Tìm cửa sổ baseline A và target B.
4. Dùng Comparison hoặc Compare/Compare To để mở phép so sánh.
5. Đối chiếu lại version, tags, thời gian và metric ở cả hai phía.
6. Đọc legend rồi hover các frame thay đổi lớn.
7. Ghi cả giá trị gốc, tỷ trọng và điều kiện workload cần thiết.

Datadog hỗ trợ vào comparison từ trang Comparison, từ single profile hoặc từ aggregated profile trong Explorer. [Nguồn: Compare Profiles](https://docs.datadoghq.com/profiler/compare_profiles/).

Không cần một kết quả rực nhiều màu mới có giá trị. Nếu hai tập tương tự nhau, đó vẫn là bằng chứng hữu ích cho giả thuyết rằng thay đổi code không tạo khác biệt lớn ở metric đang xét trong workload đã thử.

Khi lưu kết quả, giữ link truy vấn/profile và bảng số liệu. Dữ liệu profiling có thời hạn lưu; một link không tự bảo đảm baseline sẽ luôn còn khả dụng. Nếu cần lưu bằng chứng dài hơn, dùng khả năng lưu/xuất được tổ chức cho phép. [Nguồn: Continuous Profiler](https://docs.datadoghq.com/profiler/).

## 14. Bài thực hành: đọc một profile rồi so hai cửa sổ

Chuẩn bị một service lab đã có Continuous Profiler và workload có thể lặp lại. Không cần thay toàn bộ ứng dụng; chọn một đường xử lý đủ rõ để nhận diện trong stack.

### Bước 1 — Đặt câu hỏi và metric

Ví dụ: “Biến thể B có giảm allocated bytes của phần serialize trên cùng số request không?” Ghi rõ allocations hay allocated bytes; không dùng hai tên như cùng một đại lượng.

### Bước 2 — Thu baseline

Chạy workload sau warm-up, ghi version, số request, request mix, số instances và thời gian. Tìm profile có dữ liệu phù hợp.

Đọc một nhánh rộng và ghi total/self cost của ít nhất ba frame. Giải thích phần nào thuộc code cha và phần nào nằm ở callees.

### Bước 3 — Thu target

Đổi một yếu tố có chủ đích, chẳng hạn cách tái sử dụng formatter hoặc cấu hình trong lab. Chạy lại workload tương tự và ghi những yếu tố còn khác.

Nếu không thể làm workload giống nhau, ghi giới hạn đó và chuẩn bị mẫu số để phân tích; không giả vờ hai tập đã tương đương.

### Bước 4 — Mở comparison và đọc đúng chiều

Đặt A là baseline, B là target. Xác nhận metric và legend. Chọn ba vùng:

- Một vùng tăng trong B.
- Một vùng giảm trong B.
- Một vùng chỉ xuất hiện ở một phía nếu có.

Nếu không có một loại vùng nào, ghi không quan sát được; không tạo kết luận để điền cho đủ bảng.

### Bước 5 — Tính số liệu bổ sung

Dùng giá trị gốc và workload đã ghi để tính mức thay đổi phù hợp. Ghi rõ đây là giá trị ước tính từ profiling và mẫu số nào được dùng.

Không cộng inclusive cost ở các mức cha con. Không trộn CPU seconds với milliseconds latency.

### Bước 6 — Viết kết luận và phép kiểm chứng tiếp

Mẫu kết quả:

```text
Câu hỏi:
Baseline A:
Target B:
Profile type và unit:
Scope/filter:
Workload và coverage:

Call path thay đổi:
Giá trị A / B:
Chênh lệch tuyệt đối:
Chênh lệch tương đối:
Tỷ trọng trong mỗi tập:
Chỉ số trên mỗi đơn vị công việc nếu có:

Bằng chứng từ trace/timeline/metrics:
Giả thuyết:
Giới hạn:
Bước kiểm chứng tiếp theo:
```

Một kết luận tốt có thể là “allocation của nhánh formatter giảm trong workload lab, chưa đủ bằng chứng kết luận latency production giảm”. Mức chắc chắn phải đi cùng phạm vi bằng chứng.

## 15. Các lỗi đọc phổ biến và cách sửa

| Kết luận vội | Điều cần kiểm tra |
| --- | --- |
| Frame nằm bên phải chạy sau | Flame graph không phải timeline |
| Frame cha rộng nên chính method đó dùng CPU nhiều nhất | So total với self cost |
| Tỷ trọng giảm nghĩa là CPU tuyệt đối giảm | So thêm tổng CPU và giá trị gốc |
| Tổng CPU tăng nghĩa là hiệu suất mỗi request giảm | Kiểm tra request count và mix |
| Frame chỉ ở B chắc chắn là bug mới | Đối chiếu code, symbols, sampling và scope |
| Hai cửa sổ cùng năm phút là so sánh công bằng | Kiểm tra workload, instances và jobs nền |
| CPU profile giải thích mọi latency | Kiểm tra dữ liệu chờ và trace/timeline |
| Allocations cao chứng minh memory leak | Xem live heap/retention và bằng chứng khác |
| Một sample nhỏ biến mất nghĩa là đã tối ưu | Kiểm tra coverage và độ ổn định |
| Mọi log/trace cùng giờ đều thuộc hotspot | Xác nhận process, endpoint và context |

Một flame graph đẹp không thay thế được một câu hỏi tốt. Hãy luôn nói rõ metric, scope và điều kiện trước khi đánh giá độ lớn hoặc màu sắc.

## 16. Tự đánh giá

Hãy giải thích bằng lời của bạn:

1. Vì sao inclusive cost của một controller có thể lớn nhưng self cost nhỏ?
2. Vì sao CPU của một method tăng trong khi tỷ trọng giảm?
3. Khi nào dùng CPU/request và điều kiện nào khiến phép chia đó sai?
4. Một frame chỉ xuất hiện ở B có thể phản ánh những thay đổi nào?
5. Khi nào cần timeline hoặc trace thay cho profile tổng hợp?
6. Một kết quả profiling cần thêm bằng chứng gì trước khi quy thành regression của bản phát hành?

Bạn đã nắm được cách đọc và so sánh khi có thể nối hình dạng graph với số liệu, workload và giả thuyết có thể kiểm chứng. Khi đó, Continuous Profiler giúp xác định nơi cần điều tra và đo hiệu quả thay đổi code qua thời gian một cách có căn cứ.