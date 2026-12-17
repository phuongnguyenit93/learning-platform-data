# Đo frame time, bộ nhớ và kích thước bản thử trên cùng thiết bị rồi chọn engine theo ngân sách cùng chi phí bảo trì

> Một phép so sánh engine có ích phải nối cùng yêu cầu trải nghiệm với cùng điều kiện đo, rồi mới xét những tài nguyên mà từng cấu hình tiêu thụ. Nguyên tắc cốt lõi là loại phương án không đạt điều kiện bắt buộc hoặc chưa đủ bằng chứng trước khi dùng chi phí và lợi thế tương đối để ra quyết định.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Viết một giao thức đo cho các bản thử có cùng hành vi, chất lượng đầu ra và thiết bị đích.
- Phân biệt thời gian khung hình, thời gian CPU/GPU, tốc độ trung bình và những lần khựng ở phần đuôi phân phối.
- Định nghĩa đúng loại bộ nhớ và loại kích thước bản phân phối đang được so sánh.
- Tạo báo cáo lặp lại được, giữ nguyên các lượt đo không hợp lệ và dữ kiện còn thiếu thay vì tự biến chúng thành số 0.
- Chọn một cấu hình đáp ứng ngân sách kỹ thuật, sau đó kiểm tra chi phí chuyển đổi, vận hành và bảo trì trên một thời hạn cụ thể.

## 1. Đối tượng được so sánh là một cấu hình có bằng chứng

Câu hỏi “engine nào nhẹ nhất?” thiếu điều kiện để trả lời. Một bản game nhỏ có thể bị chi phối bởi tài nguyên ảnh, một bản khác bởi số thực thể được mô phỏng, một bản nữa bởi thiết lập ánh sáng. Ngay trong cùng engine, thay renderer, ngôn ngữ, cách nhập tài nguyên hoặc loại build có thể đổi kết quả.

Đơn vị so sánh nên được mô tả như sau:

```text
Cấu hình được thử =
  engine + phiên bản chính xác + renderer/backend
  + ngôn ngữ và chế độ biên dịch
  + package/plugin được khóa
  + thiết lập chất lượng
  + mã/tài nguyên của bản thử
  + nền tảng và loại bản xuất
```

Hai bản thử không cần có mã nguồn giống nhau. Chúng cần đáp ứng **cùng hợp đồng hành vi và đầu ra**. Nếu một bản bỏ va chạm, bỏ âm thanh hoặc giảm độ phân giải để đạt chỉ số đẹp, nó không còn là bản đối chứng tương đương, trừ khi giảm chất lượng chính là một phương án được dự án chấp nhận và ghi riêng.

### 1.1. Tách ba câu hỏi trước khi đo

| Câu hỏi | Bằng chứng cần có | Điều chưa thể kết luận từ đó |
| --- | --- | --- |
| Cấu hình có tạo được đúng nguyên mẫu không? | Ca nghiệm thu hành vi, đầu vào, hình ảnh và bản xuất | Chưa chứng minh đạt hiệu năng |
| Cấu hình có chạy trong ngân sách không? | Số đo từ bản chạy trên thiết bị đích với giao thức cố định | Chưa chứng minh nhóm bảo trì được lâu dài |
| Cấu hình có phù hợp với dự án không? | Chi phí, năng lực nhóm, đường nâng cấp, hỗ trợ và rủi ro | Không thể suy chỉ từ một điểm benchmark |

Một phương án chạy nhanh nhưng không xuất được nền tảng bắt buộc không được “bù” bằng điểm tốc độ. Một phương án chưa đo bộ nhớ phải mang trạng thái **chưa biết**, không được tự coi là không tốn bộ nhớ.

### 1.2. Xây ngân sách từ sản phẩm, không từ kết quả mong muốn

Ngân sách cần được đặt **trước** khi xem bảng so sánh. Chẳng hạn, dự án giả định có thể đặt:

- Vòng chơi hướng tới trung bình ít nhất 60 khung/giây trên thiết bị D01.
- Trong từng cửa sổ chơi đã định nghĩa, thời gian trung bình mỗi khung không quá `1000 / 60` ms.
- P95 không quá 18 ms và P99 không quá 25 ms để hạn chế phần đuôi chậm.
- Đỉnh bộ nhớ private committed quan sát được của tiến trình không quá 512 MiB theo cùng một bộ thu.
- Tổng độ dài tệp của gói đã cài không quá 200 MiB theo một chính sách đóng gói chung.

Đây là **ngưỡng minh họa**, không phải chuẩn áp dụng cho mọi game. Cho phép P95 bằng 18 ms cũng không có nghĩa game giữ được 60 khung/giây ở mọi thời điểm. Nhóm đã chấp nhận một mức dao động được mô tả cụ thể; vẫn cần thử cảm giác điều khiển và nhịp trình bày thực tế.

Ngân sách bộ nhớ phải chừa chỗ cho hệ điều hành, ứng dụng nền và các đỉnh tải nội dung. Dung lượng RAM lắp trên máy không phải toàn bộ phần game được phép sử dụng. Tương tự, giới hạn phát hành trên một kênh không tự trở thành ngân sách cài đặt hay tải xuống của người chơi.

## 2. Đọc thời gian khung hình thay vì chỉ nhìn bộ đếm FPS

Với một khung dài `t` mili giây, đại lượng tương ứng là `1000 / t` khung/giây. Nhưng khi có nhiều khung với thời lượng khác nhau, cách tổng hợp cần được giữ đúng.

Nếu đã thu đủ thời lượng của `n` khung liên tiếp trong cùng cửa sổ, tốc độ trung bình của cửa sổ là:

```text
FPS của cửa sổ = 1000 × n / tổng thời lượng các khung (ms)
              = 1000 / thời lượng trung bình một khung
```

Không lấy trung bình số học của từng giá trị `1000 / frameMs` rồi gọi đó là cùng một kết quả. Phép nghịch đảo không bảo toàn trung bình.

Ví dụ, hai khung lần lượt dài 10 ms và 30 ms dùng tổng cộng 40 ms. Cửa sổ đó có tốc độ `2 / 0,04 = 50` khung/giây. Trung bình của 100 và 33,33 lại xấp xỉ 66,67, diễn đạt sai lượng công việc đã hoàn tất trong tổng thời gian.

### 2.1. Chọn rõ phép đo nào được gọi là frame time

Tên giống nhau trên hai công cụ chưa bảo đảm phạm vi giống nhau:

- **Khoảng cách giữa các mốc trình bày hoặc bắt đầu khung:** mô tả nhịp tiến triển quan sát ở lớp được đánh dấu; có thể chứa thời gian chờ.
- **Thời gian CPU của vòng game hoặc luồng render:** mô tả công việc trên CPU theo phạm vi bộ đo, không nhất thiết bao trùm toàn bộ đường ra màn hình.
- **Thời gian GPU:** được đo bằng cơ chế phù hợp trên GPU; không được suy bằng cách bấm đồng hồ CPU quanh lệnh gửi vẽ vốn có thể chỉ xếp hàng.
- **Độ trễ từ thao tác tới hình ảnh:** còn gồm lấy input, xếp hàng, mô phỏng, render, trình bày và màn hình. Nó không bằng một số frame time duy nhất.

CPU và GPU có thể hoạt động chồng lấp giữa các khung. Không cộng mù thời gian CPU với GPU để tính tổng frame time; cũng không luôn lấy giá trị lớn nhất làm công thức chính xác cho mọi pipeline. Cần xem trace và quan hệ chờ, thay vì gán nguyên nhân từ một biểu đồ FPS.

Các công cụ của Unreal có trace riêng theo CPU/GPU và từng luồng trong Timing Insights. Unity hỗ trợ lấy dữ liệu từ Player trên thiết bị đích. Godot có profiler và monitor với phạm vi riêng. Dùng chúng để **tìm nguyên nhân**, đồng thời giữ một định nghĩa thống nhất cho chỉ số dùng để **so sánh**. [Unity: đo trên thiết bị đích](https://docs.unity.com/en-us/engine/6000.5/manual/analysis/profiler/profiling-applications/profiling-target-device), [Unreal: Timing Insights](https://dev.epicgames.com/documentation/unreal-engine/timing-insights-in-unreal-engine).

### 2.2. Phần đuôi và những khung bị khựng

Báo cáo tối thiểu nên giữ số mẫu, thời lượng cửa sổ, trung bình, P50, P95, P99, khung dài nhất và số khung vượt ngưỡng đã chọn. Một game có trung bình tốt vẫn có thể ngắt quãng khi tải cảnh, cấp phát, biên dịch shader hoặc tạo nhiều đối tượng.

Bài này dùng quy ước percentile **nearest rank**:

1. Sắp `n` mẫu tăng dần thành `x[0] ... x[n - 1]`.
2. Với `0 < p <= 1`, lấy hạng `ceil(p × n)` theo cách đếm từ 1.
3. Giá trị trả về là `x[ceil(p × n) - 1]`.

Với 20 mẫu, P95 là mẫu thứ 19 và P99 là mẫu thứ 20. Số mẫu ít như vậy chỉ đủ để kiểm tra phép tính trong ví dụ, không đủ để mô tả phần đuôi của một phiên game thật một cách đáng tin. Mỗi công cụ có thể dùng quy ước nội suy percentile khác; phải lưu tên phương pháp khi chuyển dữ liệu giữa công cụ.

Không gộp tất cả scenario thành một dãy để che một cảnh xấu bằng một cảnh nhẹ. Không lấy trung bình ba giá trị P99 rồi gọi đó là P99 của dữ liệu gộp. Nếu muốn tính trên dữ liệu gộp, cần giữ mẫu gốc, xác định lý do gộp và phạm vi được đại diện.

### 2.3. Giới hạn tốc độ, VSync và trạng thái nóng/lạnh

Một phép thử không giới hạn khung có thể giúp lộ chênh lệch năng lực, nhưng không trả lời toàn bộ câu hỏi khi game phát hành có VSync hoặc giới hạn khung. Nên tách:

- **Lượt đo năng lực:** điều kiện cap/VSync được ghi cố định; không trộn hai chế độ trong cùng bảng.
- **Lượt kiểm tra trải nghiệm:** đúng giới hạn dự kiến phát hành, quan sát pacing, input và nhiệt khi chơi kéo dài.
- **Lượt khởi động hoặc tải lần đầu:** ghi rõ trạng thái cache, shader và dữ liệu; không lặng lẽ loại chi phí lần đầu nếu người chơi sẽ gặp nó.
- **Lượt chơi đã làm nóng:** dùng để đánh giá đoạn ổn định theo một thủ tục làm nóng đã chốt.

“Cold start” phải có định nghĩa thao tác: tiến trình chưa chạy, cache nào được giữ, dữ liệu nào đã cài. Chỉ đóng rồi mở ứng dụng chưa chắc tạo trạng thái bộ nhớ đệm giống nhau giữa các lần.

## 3. Bộ nhớ và kích thước bản thử cần có mẫu số chung

### 3.1. Một nhãn “Memory” không đủ để so sánh

| Đại lượng | Diễn đạt điều gì? | Lưu ý khi đối chiếu |
| --- | --- | --- |
| Bộ nhớ do engine báo cáo | Những nhóm mà engine hoặc công cụ đã theo dõi | Có thể không bao gồm mọi cấp phát driver, native hoặc nền tảng |
| Bộ nhớ managed | Heap hoặc vùng do runtime quản lý | Không phải tổng bộ nhớ tiến trình |
| Private committed của tiến trình trên Windows | Cam kết bộ nhớ riêng theo bộ đếm hệ điều hành đã chọn | Không đồng nghĩa toàn bộ đang resident trong RAM |
| Working set/RSS theo công cụ nền tảng | Trang đang resident theo định nghĩa của công cụ | Không được gọi cùng tên với committed hoặc cộng tùy tiện giữa tiến trình |
| Bộ nhớ tài nguyên đồ họa | Một phần tài nguyên hình học/ảnh/buffer theo phạm vi bộ đo | Không mặc định bằng toàn bộ VRAM, cũng không cộng mù vào RAM của máy dùng bộ nhớ chung |

Trong một phép so sánh, chọn cùng công cụ hệ điều hành và cùng loại bộ đếm cho chỉ số tổng. Sau đó dùng profiler từng engine để giải thích thành phần. Nếu một phương án có nhiều tiến trình bắt buộc, phải khai báo tập tiến trình và cách tổng hợp; không tự lấy mỗi tiến trình chính để làm phương án đó trông nhỏ hơn.

Một số monitor tích hợp của Godot không có trong release build và có thể trả về 0. Số 0 đó không chứng minh bản release không dùng bộ nhớ. Phải kiểm tra khả năng của bộ đếm và ghi **không khả dụng** khi không thu được dữ liệu tương đương. [Godot 4.6: Performance](https://docs.godotengine.org/en/4.6/classes/class_performance.html).

### 3.2. Đo theo vòng đời chứ không chụp một ảnh lúc đứng yên

Thu ở các mốc ít nhất gồm mở ứng dụng, vào màn, chơi ổn định, cảnh đông, chuyển màn và quay lại. Một đường tăng qua nhiều vòng tải–hủy cần được khảo sát, nhưng chưa đủ để tự kết luận rò rỉ: cache có chủ đích, bộ nhớ giữ lại để tái sử dụng hoặc bộ thu gom chưa chạy có thể tạo đường tương tự.

Ghi đồng thời:

- Giá trị sau giai đoạn làm nóng đã quy định.
- Đỉnh quan sát được trong cửa sổ và chu kỳ lấy mẫu.
- Giá trị sau nhiều vòng cùng một kịch bản.
- Khoảng thời gian/bước thao tác đi kèm mỗi mẫu.
- Snapshot hoặc trace chẩn đoán khi cần phân biệt đối tượng còn sống với vùng đã cấp phát nhưng đang trống.

Một bộ thu cứ 500 ms mới đọc một lần có thể bỏ lỡ đỉnh chỉ tồn tại vài mili giây. Vì vậy phải ghi “đỉnh **quan sát được** theo chu kỳ X”, không biến nó thành lời bảo đảm về đỉnh tuyệt đối.

### 3.3. Có ít nhất ba loại kích thước phân phối

- **Dung lượng tải xuống:** số byte người chơi thực tải theo gói nén, kênh và cơ chế phân phối cụ thể.
- **Độ dài tệp sau cài đặt:** tổng độ dài logic của các tệp cần có để chạy theo chính sách đã chốt.
- **Dung lượng chiếm trên đĩa:** còn phụ thuộc hệ tệp, kích thước đơn vị cấp phát và cách lưu trữ.

Một bản ZIP nhỏ không tự chứng minh dùng ít bộ nhớ khi chạy. Một bản cài đặt lớn có thể gồm nội dung không được tải đồng thời. Ngược lại, ảnh nén trên đĩa có thể giải nén thành tài nguyên lớn hơn nhiều trong bộ nhớ.

Để đối chiếu các bản thử:

1. Tạo artifact từ cùng phiên bản nội dung và cùng lớp chất lượng.
2. Giữ riêng symbols và công cụ phát triển nếu chính sách phát hành không kèm chúng; nếu cần kèm một thành phần thì tính cho mọi phương án tương ứng.
3. Ghi rõ prerequisite/runtime dùng chung được tính trong gói nào, không bỏ qua chi phí cài mới ở một phương án rồi tính ở phương án khác.
4. Đo artifact cụ thể, lưu hash và danh sách tệp; không đo thư mục dự án có cache nhập tài nguyên.
5. Dùng byte làm dữ liệu gốc. Khi hiển thị MiB, chia cho `1024 × 1024`; không tráo với MB thập phân.

## 4. Giao thức đo giúp số liệu có thể so sánh

Một giao thức ngắn nhưng có thể thực thi tốt hơn một bảng nhiều cột thiếu nguồn gốc.

### 4.1. Hồ sơ chung của lượt thử

| Nhóm | Ví dụ dữ kiện cần lưu |
| --- | --- |
| Thiết bị | Mã máy, CPU/GPU, RAM, bộ lưu trữ, màn hình và độ phân giải |
| Phần mềm nền | OS/build, driver, chính sách điện năng, ứng dụng nền đáng chú ý |
| Bản thử | Commit/nội dung, engine chính xác, renderer, scripting backend, gói phụ thuộc, loại build, hash artifact |
| Chất lượng | Độ phân giải render thực, scale, texture, ánh sáng, bóng, âm thanh, số đối tượng hoạt động |
| Thời gian | Cap/VSync, bước mô phỏng, làm nóng, cửa sổ đo, trạng thái cache |
| Kịch bản | Điểm bắt đầu, seed, trace đầu vào hoặc đường đi, mốc kết thúc và điều kiện nghiệm thu |
| Bộ thu | Tên/phiên bản công cụ, định nghĩa counter, tần suất lấy mẫu, mức tracing |

Cùng máy nhưng một lần cắm nguồn, lần khác chạy pin và bị giới hạn nhiệt vẫn là hai điều kiện khác. Thứ tự chạy cố định A rồi B rồi C cũng có thể làm C luôn gặp trạng thái nóng hơn. Có thể luân phiên thứ tự hoặc lặp lại theo khối; ghi lại điều kiện và quy tắc loại lượt đo trước khi xem kết quả.

Không tắt phần mềm bảo vệ hay thay đổi thiết lập hệ thống ngoài phạm vi được cho phép chỉ để đạt số đẹp. Nếu tác vụ nền làm một lượt không hợp lệ, giữ dấu vết và lý do loại, rồi chạy lại theo giao thức; không xóa riêng khung chậm chỉ vì nó bất lợi.

### 4.2. Hai đường thu: so sánh và chẩn đoán

```mermaid
flowchart TD
    A["Chốt hành vi và ngân sách"] --> B["Khóa giao thức và cấu hình"]
    B --> C["Tạo artifact và nghiệm thu chức năng"]
    C --> D["Đo cùng thiết bị theo các scenario"]
    D --> E["Kiểm tra độ đầy đủ và điều kiện đo"]
    E --> F{"Đạt cổng kỹ thuật?"}
    F -->|"Chưa đủ dữ kiện"| G["Bổ sung lượt đo, không chấm thắng"]
    G --> D
    F -->|"Không đạt"| H["Trace chẩn đoán và thử sửa có giới hạn"]
    H --> C
    F -->|"Đạt"| I["Đối chiếu chi phí và rủi ro bảo trì"]
    I --> J["Chọn cấu hình cùng điều kiện xem xét lại"]
```

Lượt thu nhẹ dùng cho đối chiếu và lượt trace chi tiết dùng tìm nguyên nhân không nên bị trộn không nhãn. Bật instrumentation sâu có thể làm chương trình chậm hơn; profiler cũng có chi phí. Sau khi sửa, đo lại bằng cùng chế độ so sánh đã chốt. Godot mô tả chi phí của profiler và khuyến nghị đo lại khi tối ưu, thay vì giả định mọi thay đổi đều có lợi. [Godot: CPU optimization](https://docs.godotengine.org/en/stable/tutorials/performance/cpu_optimization.html).

Một báo cáo có trách nhiệm nói rõ đã chạy trên thiết bị nào và chưa chạy trên thiết bị nào. “Cùng thiết bị” giúp so sánh có kiểm soát; nó không tự đại diện mọi điện thoại, GPU hoặc bộ nhớ mà dự án sẽ hỗ trợ.

## 5. Ví dụ hoàn chỉnh: chọn cấu hình cho bản thử “Hai bến thư”

### 5.1. Bối cảnh và điều kiện chấp nhận

Nhóm cần một màn nhỏ có di chuyển, va chạm, nhặt kiện, trả kiện, giao diện điểm và âm thanh phản hồi. Hai scenario bắt buộc là `route` (đường chơi thường) và `crowd` (nhiều đối tượng hoạt động hơn). Các bản ứng viên phải giữ cùng luật, đường đi, tài nguyên và lớp chất lượng.

Nhóm có ba cấu hình A, B, C. **Các số dưới đây là dữ liệu tổng hợp để học cách đọc và quyết định, không được đo từ Unity, Unreal Engine, Godot hoặc một máy thật.** Không dùng bảng để xếp hạng các sản phẩm đó. Khi làm dự án thật, thay hồ sơ bằng artifact và dữ liệu thu đã kiểm chứng của từng cấu hình có tên/phiên bản rõ ràng.

Phòng bài tập có:

- Hai scenario, mỗi scenario ba lượt. Mỗi lượt chỉ có 20 mẫu frame và ba mẫu bộ nhớ để nhìn được toàn bộ phép tính.
- Cùng mã giao thức, thiết bị, chất lượng, chế độ không giới hạn khung và định nghĩa bộ nhớ.
- Ngân sách kỹ thuật đã nêu: trung bình `1000 / 60` ms, P95 ≤ 18 ms, P99 ≤ 25 ms; private committed quan sát ≤ 512 MiB; gói cài logic ≤ 200 MiB.
- Chỉ các cấu hình qua tất cả lượt của cả hai scenario mới được xét chi phí.
- Mốc quyết định ban đầu là sáu tháng. Đơn giá nội bộ giả định 200 nghìn đồng/giờ để quy đổi kế hoạch; đây không phải báo giá nhân sự hay giá giấy phép thực tế.

Chính sách “mọi lượt bắt buộc đều phải đạt” là lựa chọn bảo thủ của ví dụ. Dự án khác có thể dùng một quy tắc thống kê khác nhưng cần định nghĩa trước. Không đổi quy tắc sau khi thấy cấu hình mình thích bị loại.

### 5.2. Chương trình tự chứa

Lưu mã sau thành `compare.mjs` trong một thư mục thực hành riêng và chạy `node compare.mjs`. Chương trình không cài package, không mở engine và không đo máy. Nó phân tích dữ liệu **mô phỏng nằm ngay trong mã**, từ chối dữ liệu sai và giữ trạng thái chưa đủ bằng chứng.

```javascript
import assert from "node:assert/strict";

const MiB = 1024 * 1024;
const protocol = Object.freeze({
  id: "DEMO-SYNTHETIC-P1",
  device: "D01-DEMO",
  quality: "same-content-Q1",
  frameCounter: "demo-frame-interval-ms",
  cap: "uncapped",
  memoryCounter: "private-committed-bytes",
  scenarios: ["route", "crowd"],
  repeats: 3,
  minFrames: 20,
  minMemorySamples: 3
});
const budget = Object.freeze({
  meanMs: 1000 / 60,
  p95Ms: 18,
  p99Ms: 25,
  privateBytes: 512 * MiB,
  installedBytes: 200 * MiB
});

function nonnegative(x, name) {
  assert(Number.isFinite(x) && x >= 0, `invalid ${name}`);
  return x;
}
function samples(xs, name, positive = false) {
  assert(Array.isArray(xs), `invalid ${name}`);
  for (const x of xs) {
    nonnegative(x, name);
    if (positive) assert(x > 0, `${name} must be positive`);
  }
  return xs;
}
function nearestRank(xs, p) {
  assert(xs.length > 0 && p > 0 && p <= 1);
  const sorted = [...xs].sort((a, b) => a - b);
  return sorted[Math.ceil(p * sorted.length) - 1];
}
function frameSummary(xs) {
  samples(xs, "frameMs", true);
  assert(xs.length > 0);
  const totalMs = xs.reduce((sum, x) => sum + x, 0);
  assert(Number.isFinite(totalMs));
  return {
    frames: xs.length,
    meanMs: totalMs / xs.length,
    fps: 1000 * xs.length / totalMs,
    p95Ms: nearestRank(xs, 0.95),
    p99Ms: nearestRank(xs, 0.99),
    longestMs: Math.max(...xs),
    over25: xs.filter(x => x > 25).length
  };
}
function run(scenario, repeat, base, tail95, tail99, memoryMiB) {
  assert(base <= tail95 && tail95 <= tail99);
  return {
    scenario,
    repeat,
    protocolId: protocol.id,
    device: protocol.device,
    quality: protocol.quality,
    frameCounter: protocol.frameCounter,
    cap: protocol.cap,
    memoryCounter: protocol.memoryCounter,
    frameMs: [...Array(18).fill(base), tail95, tail99],
    privateSamples: [memoryMiB - 20, memoryMiB - 8, memoryMiB]
      .map(x => x * MiB)
  };
}
function makeRuns(routeBase, crowdBase, crowd95, crowd99, memoryMiB) {
  return protocol.scenarios.flatMap(scenario =>
    Array.from({ length: protocol.repeats }, (_, i) => {
      const shift = i * 0.2;
      return scenario === "route"
        ? run(scenario, i + 1, routeBase + shift,
            routeBase + 2 + shift, routeBase + 6 + shift,
            memoryMiB - 100 + i * 5)
        : run(scenario, i + 1, crowdBase + shift,
            crowd95 + shift, crowd99 + shift,
            memoryMiB + i * 5);
    })
  );
}
const candidates = [
  {
    id: "A", functionalPass: true,
    installedBytes: 180 * MiB,
    setupH: 80, monthlyH: 8, reserveH: 20,
    oneOffK: 0, recurringK: 0,
    runs: makeRuns(12, 14.5, 17, 23, 470)
  },
  {
    id: "B", functionalPass: true,
    installedBytes: 170 * MiB,
    setupH: 40, monthlyH: 4, reserveH: 20,
    oneOffK: 0, recurringK: 0,
    runs: makeRuns(11, 14, 19, 22, 440)
  },
  {
    id: "C", functionalPass: true,
    installedBytes: 150 * MiB,
    setupH: 120, monthlyH: 4, reserveH: 20,
    oneOffK: 0, recurringK: 0,
    runs: makeRuns(11, 13.8, 16.5, 22, 390)
  }
];

function evaluate(candidate) {
  const failures = [];
  const unknown = [];
  if (candidate.functionalPass === false) failures.push("functionality");
  else if (candidate.functionalPass !== true) unknown.push("functionality");

  if (candidate.installedBytes == null) unknown.push("installed size");
  else {
    nonnegative(candidate.installedBytes, "installedBytes");
    if (candidate.installedBytes > budget.installedBytes)
      failures.push("installed size");
  }
  assert(Array.isArray(candidate.runs));
  const seen = new Set();
  const rows = [];
  for (const r of candidate.runs) {
    for (const field of ["device", "quality", "frameCounter", "cap", "memoryCounter"])
      assert.equal(r[field], protocol[field], `incomparable ${field}`);
    assert.equal(r.protocolId, protocol.id, "incomparable protocol");
    assert(protocol.scenarios.includes(r.scenario), "unexpected scenario");
    assert(Number.isInteger(r.repeat) && r.repeat >= 1 &&
      r.repeat <= protocol.repeats, "invalid repeat");
    const key = `${r.scenario}/${r.repeat}`;
    assert(!seen.has(key), `duplicate ${key}`);
    seen.add(key);
    samples(r.frameMs, "frameMs", true);
    samples(r.privateSamples, "privateSamples");
    if (r.frameMs.length < protocol.minFrames ||
        r.privateSamples.length < protocol.minMemorySamples) {
      unknown.push(`insufficient samples ${key}`);
      continue;
    }
    const f = frameSummary(r.frameMs);
    const peakBytes = Math.max(...r.privateSamples);
    rows.push({ key, ...f, peakBytes });
    if (f.meanMs > budget.meanMs) failures.push(`${key} mean`);
    if (f.p95Ms > budget.p95Ms) failures.push(`${key} p95`);
    if (f.p99Ms > budget.p99Ms) failures.push(`${key} p99`);
    if (peakBytes > budget.privateBytes) failures.push(`${key} memory`);
  }
  for (const scenario of protocol.scenarios)
    for (let repeat = 1; repeat <= protocol.repeats; repeat++)
      if (!seen.has(`${scenario}/${repeat}`))
        unknown.push(`missing ${scenario}/${repeat}`);
  return {
    id: candidate.id,
    state: failures.length ? "FAIL" : unknown.length ? "UNKNOWN" : "PASS",
    failures, unknown, rows
  };
}
function cost(candidate, months, rateK) {
  assert(Number.isInteger(months) && months > 0);
  nonnegative(rateK, "rateK");
  for (const key of ["setupH", "monthlyH", "reserveH", "oneOffK", "recurringK"])
    nonnegative(candidate[key], key);
  const hours = candidate.setupH + months * candidate.monthlyH + candidate.reserveH;
  const costK = hours * rateK + candidate.oneOffK + months * candidate.recurringK;
  assert(Number.isFinite(hours) && Number.isFinite(costK));
  return { hours, costK };
}
function decide(list, months, rateK) {
  const reports = list.map(evaluate);
  const eligible = list.filter((_, i) => reports[i].state === "PASS")
    .map(c => ({ id: c.id, ...cost(c, months, rateK) }));
  if (!eligible.length) return { reports, winners: [], eligible };
  const bestCost = Math.min(...eligible.map(c => c.costK));
  return {
    reports,
    winners: eligible.filter(c => c.costK === bestCost).map(c => c.id),
    eligible
  };
}

const result = decide(candidates, 6, 200);
console.table(result.reports.map(report => ({
  id: report.id,
  gate: report.state,
  worstP95Ms: Math.max(...report.rows.map(r => r.p95Ms)),
  worstP99Ms: Math.max(...report.rows.map(r => r.p99Ms)),
  peakPrivateMiB: Math.max(...report.rows.map(r => r.peakBytes)) / MiB,
  reasons: [...report.failures, ...report.unknown].join("; ")
})));
console.table(result.eligible);
console.log("6 months:", result.winners);
console.log("12 months:", decide(candidates, 12, 200).winners);

assert.deepEqual(result.winners, ["A"]);
assert.deepEqual(decide(candidates, 12, 200).winners, ["C"]);
assert.deepEqual(decide(candidates, 10, 200).winners, ["A", "C"]);
assert.equal(result.reports.find(x => x.id === "B").state, "FAIL");
assert(result.reports.find(x => x.id === "B").rows.every(r => r.fps > 60));
const incomplete = structuredClone(candidates[2]);
incomplete.runs.pop();
assert.equal(evaluate(incomplete).state, "UNKNOWN");
assert.deepEqual(decide([incomplete], 6, 200).winners, []);
const wrongDevice = structuredClone(candidates[0]);
wrongDevice.runs[0].device = "ANOTHER-DEVICE";
assert.throws(() => evaluate(wrongDevice), /incomparable device/);
const invalidFrame = structuredClone(candidates[0]);
invalidFrame.runs[0].frameMs[0] = 0;
assert.throws(() => evaluate(invalidFrame), /must be positive/);
console.log("DEMO checks: PASS");
```

### 5.3. Đọc kết quả chứ không chỉ đọc tên người thắng

Theo dữ kiện mô phỏng:

| Cấu hình | P95 xấu nhất trong các lượt (ms) | P99 xấu nhất (ms) | Private committed quan sát cao nhất (MiB) | Cài logic (MiB) | Cổng |
| --- | ---: | ---: | ---: | ---: | --- |
| A | 17,4 | 23,4 | 480 | 180 | Đạt |
| B | 19,4 | 22,4 | 450 | 170 | Không đạt P95 ở `crowd` |
| C | 16,9 | 22,4 | 400 | 150 | Đạt |

B có trung bình trên 60 khung/giây trong mọi lượt của mô hình nhưng vẫn không đạt cổng P95. Đây là lý do tốc độ trung bình không thể thay phần đuôi. C nhỏ hơn ở một số chỉ số kỹ thuật, nhưng khi cả A và C đã qua giới hạn, khác biệt ấy chưa tự quyết định toàn bộ dự án.

Chi phí được tính bằng **nghìn đồng**, ký hiệu `K` trong mã:

```text
Tổng giờ kế hoạch = giờ thiết lập + số tháng × giờ bảo trì mỗi tháng + giờ dự phòng
Tổng chi phí K = tổng giờ × đơn giá K/giờ
                 + khoản một lần K + số tháng × khoản định kỳ K
```

| Thời hạn | A | C | Kết luận có điều kiện |
| --- | ---: | ---: | --- |
| 6 tháng | 148 giờ; 29.600 nghìn đồng | 164 giờ; 32.800 nghìn đồng | A thấp hơn 16 giờ, tương đương 3,2 triệu đồng theo giả định |
| 10 tháng | 180 giờ; 36.000 nghìn đồng | 180 giờ; 36.000 nghìn đồng | Hòa, cần tiêu chí phụ hoặc bằng chứng mới |
| 12 tháng | 196 giờ; 39.200 nghìn đồng | 188 giờ; 37.600 nghìn đồng | C thấp hơn 8 giờ theo giả định |

Các khoản giấy phép/dịch vụ trong bộ dữ liệu bằng 0 **chỉ vì phòng bài tập chưa gán khoản đó**, không phải khẳng định các engine thương mại miễn phí hoặc có cùng điều khoản. Hồ sơ dự án thật phải ghi khoản đã xác minh cho đúng sản phẩm, phạm vi sử dụng và thời điểm; khoản chưa biết phải được xử lý như thiếu dữ liệu quyết định, không lặng lẽ đặt 0.

Mức chênh 16 giờ ở sáu tháng có thể nhỏ hơn sai số dự toán. Vì vậy kết luận đầy đủ là: **chọn A cho phạm vi sáu tháng đã nêu, sau khi xác nhận ước lượng, giữ C làm phương án cần xem xét lại nếu thời hạn hoặc chi phí bảo trì đổi**. Không gọi A là engine tốt nhất hay rẻ nhất nói chung.

### 5.4. Vì sao thiết kế báo cáo như vậy?

1. **Tách cổng khỏi chi phí:** B không thể bù P95 không đạt bằng giá thấp. Điều kiện bắt buộc bảo vệ trải nghiệm đã cam kết.
2. **Giữ từng scenario và từng lượt:** một cảnh đông xấu không bị giấu trong thời lượng dài của cảnh nhẹ. Báo cáo vẫn cho biết lượt và tiêu chí bị vi phạm.
3. **Dùng cùng định nghĩa đo:** dữ liệu khác máy hoặc khác counter bị từ chối, thay vì trộn thành một con số tưởng như có thể xếp hạng.
4. **Phân biệt sai dữ liệu với hiệu năng kém:** `NaN`, frame bằng 0 hoặc lượt trùng là lỗi hồ sơ. Chúng không chứng minh engine chạy nhanh/chậm.
5. **Thời hạn là tham số:** thay sáu tháng thành mười hai tháng có thể đổi lựa chọn dù số đo không đổi. Chi phí bảo trì cần hiện diện trong quyết định ngay từ đầu.

Các nhánh biên đã thể hiện trong mã gồm thiếu lượt `crowd`, khác thiết bị, frame không hợp lệ, không có ứng viên đủ bằng chứng và hòa chi phí. Không có phương án đủ điều kiện là một kết quả hợp lệ: nhóm phải bổ sung dữ liệu, thay thiết kế hoặc chạy một vòng tối ưu có giới hạn, không được bắt chương trình luôn trả một tên.

## 6. Từ kết quả thử sang chi phí bảo trì có căn cứ

Chi phí bảo trì không chỉ là “mỗi tháng sửa vài lỗi”. Nên chia thành những công việc quan sát được:

| Nhóm công việc | Dữ kiện dùng để ước lượng |
| --- | --- |
| Duy trì chuỗi build | Thời gian tạo lại artifact từ nguồn sạch, hỗ trợ SDK/nền tảng đích |
| Thay đổi nội dung | Sửa một hành vi, nhập lại tài nguyên, kiểm thử và tạo bản thử |
| Nâng cấp | Phụ thuộc API, plugin/native extension, công cụ chuyển dữ liệu và hồi quy |
| Vận hành chất lượng | Thu crash/trace, tái lập trên thiết bị, xác minh bản sửa |
| Chuyển giao | Thời gian người thứ hai dựng dự án, hiểu đường sửa và thay người phụ trách |
| Rủi ro | Công việc có xác suất phát sinh, tác động và biện pháp giảm thiểu cụ thể |

Thực hiện cùng một thay đổi nhỏ trên các ứng viên để đo năng lực nhóm: chẳng hạn sửa quy tắc nhận kiện, đổi một tài nguyên và xuất lại. Ghi thời gian chủ động của người làm tách với thời gian máy chờ build, mức trợ giúp và lỗi phải sửa. Người đã dùng một engine nhiều năm không đại diện ngay cho người mới trong nhóm; mục đích là chọn cho **năng lực nhóm thực có**, không chứng minh ngôn ngữ nào có ưu thế vĩnh viễn.

Giấy phép, hỗ trợ nền tảng, công cụ trả phí và điều khoản phân phối cần được xác minh ở nguồn của nhà cung cấp tại thời điểm quyết định. Bài này không đưa giá hay diễn giải hợp đồng thực tế. Nếu một khoản có thể ảnh hưởng lựa chọn nhưng chưa xác minh, ghi nó thành việc còn mở với người chịu trách nhiệm và hạn chốt.

### 6.1. Phân tích độ nhạy trước khi cam kết

Thử ít nhất các thay đổi có khả năng xảy ra:

- Thời hạn bảo trì ngắn hơn/dài hơn dự kiến.
- Mỗi tháng cần thêm một lần xuất nền tảng mới.
- Một plugin phải thay hoặc người phụ trách rời dự án.
- Nội dung gấp đôi làm chạm ngân sách RAM hoặc gói cài.
- Thời gian sửa hành vi bị ước lượng thiếu.

Nếu lựa chọn đảo chiều với thay đổi rất nhỏ, báo cáo nên nói **quyết định nhạy**, không tô đậm một điểm tổng. Khi chưa cần cam kết, một phép thử có giới hạn có thể mua thêm thông tin rẻ hơn việc di chuyển toàn bộ dự án sau này.

### 6.2. Khi một phương án chưa đạt

Không tự tối ưu vô hạn cho ứng viên mình thích. Đặt một ngân sách thử sửa, ví dụ số giờ và loại vấn đề cần kiểm chứng. Giữ phạm vi nội dung/chất lượng; nếu thay chúng, tạo phiên bản giao thức mới. Sau sửa phải:

1. Nghiệm thu lại chức năng và đầu ra.
2. Tạo artifact mới với dấu vết thay đổi.
3. Chạy lại đủ scenario và lượt theo giao thức so sánh.
4. Cập nhật chi phí xây dựng/bảo trì nếu bản sửa làm kiến trúc phức tạp hơn.
5. Giữ báo cáo cũ để biết cải thiện đến từ đâu.

Một chiến thuật giảm frame time nhưng làm nhóm phụ thuộc một bản vá engine riêng có thể tăng công sức nâng cấp. Ngược lại, một phương án có phần dư kỹ thuật lớn hơn có thể đáng giá khi ngân sách nội dung còn tăng. Đó là đánh đổi phải được mô tả bằng dữ kiện, không phải lý do bỏ qua cổng bắt buộc.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả | Cách sửa |
| --- | --- | --- |
| Chụp FPS trong editor của ba engine rồi xếp hạng | Bao gồm chi phí editor, cửa sổ, công cụ và cấu hình khác nhau | Đo bản xuất trên thiết bị đích; dùng editor để hỗ trợ chẩn đoán và ghi rõ phạm vi |
| Chỉ so trung bình FPS | Che khung khựng và một scenario không đạt | Giữ frame time theo lượt/scenario, phần đuôi và timeline của khung chậm |
| Cộng thời gian CPU với GPU thành tổng | Đếm sai phần hoạt động chồng lấp hoặc bỏ thời gian chờ | Dùng trace đúng phạm vi và counter so sánh đã định nghĩa |
| Thấy monitor release bằng 0 rồi ghi RAM bằng 0 | Biến dữ kiện không khả dụng thành lợi thế giả | Kiểm tra khả năng counter; thu bằng công cụ nền tảng hoặc ghi chưa biết |
| So thư mục dự án với gói cài của ứng viên khác | Cache, source và symbols làm số liệu lệch nghĩa | Dùng artifact có danh sách tệp, hash, cùng chính sách prerequisite/symbols |
| Xóa các khung chậm hoặc chỉ lấy lượt đẹp nhất | Làm mất chi phí người chơi có thể gặp và thiên lệch kết luận | Chốt quy tắc loại trước; lưu toàn bộ lượt cùng lý do đo lại |
| Tối ưu một ứng viên bằng cách giảm hình ảnh mà không khai báo | Không còn đối chứng cùng chất lượng | Nghiệm thu đầu ra; tách biến thể chất lượng thành ứng viên riêng |
| Chọn phương án nhanh nhất mà bỏ chi phí bảo trì | Phần dư tốc độ nhỏ có thể đổi lấy nhiều tháng công sức | Qua cổng trước, sau đó xét thời hạn, năng lực, phụ thuộc và độ nhạy |

## Bài thực hành

Các con số ở đây là giả định cho từng bài riêng, không cộng dồn với hồ sơ “Hai bến thư”.

### Bài 1. Trung bình không thay được phần đuôi

Một cửa sổ có 20 khung: 18 khung dài 12 ms, một khung 18 ms và một khung 60 ms. Dùng nearest rank như trong bài.

Hãy tính tổng thời gian, thời gian trung bình, FPS của cửa sổ, P95 và P99. Với ngưỡng P95 ≤ 18 ms và P99 ≤ 25 ms, cửa sổ này có đạt không? Nêu một kết luận không được rút ra chỉ từ FPS trung bình.

### Bài 2. Kiểm tra khả năng so sánh của hồ sơ

Ba báo cáo ghi:

| Báo cáo | Môi trường | Frame time | Bộ nhớ | Kích thước |
| --- | --- | --- | --- | --- |
| X | Player release trên D01, Q1 | Trace đủ `route`, thiếu `crowd` | Private committed cùng công cụ nền tảng | Gói cài logic 180 MiB |
| Y | Play mode trong editor trên D01, Q1 | Cả hai scenario | Số engine báo là 0 vì counter không có trong chế độ đó | Thư mục dự án 2 GiB có cache |
| Z | Player release trên D02, Q1 | Cả hai scenario | Working set | ZIP tải xuống 90 MiB |

Mục tiêu là quyết định theo giao thức D01, Player release, đủ hai scenario, private committed và gói cài logic. Liệt kê dữ kiện thiếu hoặc khác nghĩa ở từng báo cáo. Có được chọn Z vì ZIP nhỏ nhất không? Đề xuất thứ tự sửa hồ sơ để không đo lại phần đã hợp lệ một cách vô ích.

### Bài 3. Thời hạn làm đổi chi phí

Hai ứng viên đều đã qua cổng kỹ thuật. P cần 60 giờ thiết lập, 10 giờ bảo trì/tháng; Q cần 108 giờ thiết lập, 4 giờ bảo trì/tháng. Cả hai có cùng dự phòng và khoản tiền khác bằng 0 nên bỏ chúng khỏi phần chênh lệch. Đơn giá nội bộ giả định giống nhau.

Tính tổng giờ ở 4 tháng và 12 tháng; tìm mốc hòa vốn theo tháng. Nếu sai số dự toán thiết lập của mỗi ứng viên có thể là ±16 giờ, kết luận ở 4 tháng cần được diễn đạt thế nào? Đề xuất một phép thử nhỏ có thể giảm bất định về công sức bảo trì.

### Bài 4. Không để chi phí thấp che dữ kiện thiếu

Hai cấu hình R và S dùng cùng bản nội dung, thiết bị D04, chất lượng Q2 và giao thức P2. Cả hai đã qua nghiệm thu chức năng. Mỗi cấu hình phải có hai lượt route và hai lượt crowd; mỗi lượt có đủ 20 mẫu frame và ba mẫu private committed của cùng bộ thu. Các giá trị sau là tóm tắt của mẫu thô, trừ ô ghi thiếu. Dữ liệu hoàn toàn giả định.

Ngưỡng áp dụng cho **từng lượt** là trung bình ≤ 1000/60 ms, P95 ≤ 18 ms, P99 ≤ 25 ms và đỉnh bộ nhớ quan sát ≤ 512 MiB. Gói cài logic R là 185 MiB, S là 190 MiB; giới hạn 200 MiB.

| Cấu hình/lượt | Trung bình (ms) | P95 (ms) | P99 (ms) | Private committed quan sát (MiB) |
| --- | ---: | ---: | ---: | ---: |
| R/route-1 | 14,8 | 17,0 | 23,0 | 490 |
| R/route-2 | 15,0 | 17,2 | 23,5 | 500 |
| R/crowd-1 | 15,8 | 18,0 | 25,0 | 512 |
| R/crowd-2 | 15,9 | 17,9 | 24,9 | Thiếu bộ thu hợp lệ; số 0 của monitor không được dùng |
| S/route-1 | 14,6 | 16,8 | 22,5 | 480 |
| S/route-2 | 14,9 | 17,0 | 23,0 | 490 |
| S/crowd-1 | 15,6 | 17,7 | 24,5 | 500 |
| S/crowd-2 | 15,8 | 17,9 | 24,8 | 505 |

R có 80 giờ thiết lập và 6 giờ bảo trì/tháng; S có 104 giờ thiết lập và 3 giờ bảo trì/tháng. Mỗi cấu hình có 16 giờ dự phòng, đơn giá 200 nghìn đồng/giờ; các khoản tiền khác trong bài bằng 0 và không có dữ kiện chi phí còn mở.

1. Phân loại R/S ban đầu thành PASS, FAIL hoặc UNKNOWN. Tính chi phí sáu tháng nhưng nêu rõ cấu hình nào đủ điều kiện để xét chọn; giải thích số 0 và giá trị đúng ngưỡng.
2. Khi bổ sung đúng bộ thu cho chính artifact R, lượt crowd-2 có đỉnh 514 MiB. Phân loại lại, không sửa những ngưỡng đã chốt.
3. Nhóm được duyệt thử sửa, tạo artifact **R2**, tăng đúng 6 giờ thiết lập; bảo trì/tháng và dự phòng không đổi. Sau khi nghiệm thu lại, R2 được đo mới đủ cả bốn lượt theo P2: mọi lượt đạt; các giá trị xấu nhất lần lượt là 16,0 ms, 18,0 ms, 25,0 ms, 510 MiB; gói cài 185 MiB. So sánh R2 với S ở sáu tháng và mười hai tháng. Nếu sáu tháng hòa, có được tự chọn R2 vì nó là bản vừa tối ưu không?
4. Nêu những dữ kiện cần ghi trong quyết định cuối và phần nào của hồ sơ R cũ còn giữ được làm chứng cứ cho R2.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Tổng là `18 × 12 + 18 + 60 = 294` ms. Trung bình `294 / 20 = 14,7` ms; FPS cửa sổ là `20.000 / 294 ≈ 68,03`. P95 là mẫu thứ 19, bằng 18 ms. P99 là mẫu thứ 20, bằng 60 ms. Cửa sổ không đạt vì P99 vượt 25 ms dù P95 vừa chạm ngưỡng và FPS trung bình cao hơn 60. Không được kết luận người chơi không gặp khựng hoặc mọi khung đều đạt ngân sách từ tốc độ trung bình này. Bộ 20 khung cũng quá ngắn để đại diện một game thật.

**Bài 2.** X giữ được các phép đo đã đúng nhưng còn thiếu scenario `crowd`; chưa đủ để chốt. Y không có phạm vi thời gian/bộ nhớ/kích thước tương đương: cần bản Player, bộ đếm hợp lệ và artifact đã cài. Số 0 do không hỗ trợ là thiếu bằng chứng, không phải thắng về RAM. Z khác máy, khác loại bộ nhớ và khác loại kích thước; không được so ZIP của Z với gói cài của X rồi chọn. Chốt manifest/giao thức chung, bổ sung phần thiếu của X, tạo artifact đúng cho Y và đưa Z về D01 với bộ thu/cách tính đúng. Có thể giữ các báo cáo cũ làm ghi chú chẩn đoán nhưng không dùng chúng như kết quả cùng giao thức. Cũng cần kiểm tra đủ các lượt lặp còn lại, không suy từ bảng tóm tắt rằng chúng đã tồn tại.

**Bài 3.** Ở bốn tháng, P dùng `60 + 4 × 10 = 100` giờ; Q dùng `108 + 4 × 4 = 124` giờ. Ở mười hai tháng, P là 180 giờ, Q là 156 giờ. Hòa khi `60 + 10m = 108 + 4m`, tức `m = 8`. Bốn tháng có chênh 24 giờ theo ước lượng điểm, nhưng sai số thiết lập có thể làm chênh lệch hai phương án thay đổi tới 32 giờ theo tổ hợp cực trị đã nêu; vì vậy chưa nên nói P chắc chắn rẻ hơn. Có thể giao cùng một thay đổi gồm sửa luật, nhập tài nguyên, kiểm thử và xuất bản thử cho cùng nhóm, ghi mức trợ giúp, thời gian chủ động và thời gian máy chờ. Phép thử này bổ sung bằng chứng năng lực của nhóm, không tự dự đoán mọi loại bảo trì tương lai.

**Bài 4.** Trạng thái ban đầu là **R UNKNOWN**, **S PASS**. R chưa có phép đo bộ nhớ hợp lệ ở một lượt bắt buộc; không có bằng chứng rằng lượt ấy đạt hoặc không đạt. S có đủ mọi lượt và không vượt ngân sách. Các dấu bằng tại P95, P99 hoặc 512 MiB đều được chấp nhận vì ngưỡng dùng ≤. Số 0 của monitor không hỗ trợ không thể thay một mẫu private committed hợp lệ.

| Tình huống | R hoặc R2 | S | Kết luận trong phạm vi bài |
| --- | ---: | ---: | --- |
| Ban đầu, sáu tháng | R: 80 + 6×6 + 16 = 132 giờ; 26.400 nghìn đồng | 104 + 6×3 + 16 = 138 giờ; 27.600 nghìn đồng | Chỉ S đủ điều kiện kỹ thuật; giá thấp hơn của R không bù dữ kiện thiếu |
| R được bổ sung đo 514 MiB | R FAIL vì 514 > 512 | S PASS | Không xét R vào tập lựa chọn dù frame time và gói cài đạt |
| R2, sáu tháng | 86 + 6×6 + 16 = 138 giờ; 27.600 nghìn đồng | 138 giờ; 27.600 nghìn đồng | Hai ứng viên hòa theo mô hình chi phí; chưa có người thắng duy nhất |
| R2, mười hai tháng | 86 + 12×6 + 16 = 174 giờ; 34.800 nghìn đồng | 104 + 12×3 + 16 = 156 giờ; 31.200 nghìn đồng | S thấp hơn 18 giờ, tức 3.600 nghìn đồng theo giả định |

Mốc hòa R2/S là 86 + 6m + 16 = 104 + 3m + 16, suy ra m = 6. Không gán chiến thắng cho bản vừa được tối ưu do tâm lý đã bỏ công. Ở sáu tháng, báo hòa và dùng tiêu chí phụ đã thống nhất, hoặc thực hiện phép thử ngắn để giảm bất định; không bịa kết quả của tiêu chí đó. Ở mười hai tháng, S là lựa chọn chi phí thấp hơn **nếu** thời hạn, cổng và ước lượng đã nêu vẫn đúng.

Hồ sơ quyết định phải giữ hash artifact, cấu hình/công cụ, P2, bốn lượt và mẫu thô, định nghĩa/chu kỳ bộ thu, nghiệm thu đầu ra, 6 giờ thay đổi, công thức chi phí, thời hạn và điều kiện xem xét lại. Dữ liệu R giữ làm lịch sử lỗi và chẩn đoán; không được gắn lại nhãn R2 để thay các lượt mới. Giao thức và ngân sách cũ có thể được dùng lại vì chúng không đổi; chính kết quả đo và nghiệm thu cho artifact mới phải có dấu vết riêng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao FPS tính bằng 1000 / mean(frameMs) không giống trung bình các giá trị 1000 / frameMs?
2. Cùng dùng nhãn P99 nhưng hai công cụ dùng cách nội suy khác nhau: điều gì cần lưu trước khi đối chiếu?
3. Khi trace có CPU 9 ms và GPU 12 ms, vì sao không được khẳng định frame time là 21 ms?
4. Vì sao monitor release trả 0 và tập mẫu bộ nhớ hợp lệ đo được 0 là hai loại bằng chứng khác nhau?
5. Một lượt đo cứ 500 ms ghi bộ nhớ một lần có bảo đảm đã bắt được mọi đỉnh tải không? Báo cáo nên đặt tên giá trị cực đại thế nào?
6. Khi A và C đã cùng qua cổng kỹ thuật, tại sao thời hạn bảo trì vẫn có thể đổi lựa chọn dù frame time không đổi?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Phép nghịch đảo không bảo toàn trung bình. Tốc độ của cửa sổ phải là số khung chia tổng thời gian; hai khung 10 ms và 30 ms cho 50 FPS, không phải khoảng 66,67 FPS từ trung bình hai nghịch đảo.
2. Lưu phương pháp percentile, số mẫu, cửa sổ và mẫu thô. Cùng nhãn không bảo đảm cùng phép tính; cần tính lại theo một quy ước đã chốt hoặc trình bày chúng là hai thống kê khác định nghĩa.
3. Công việc CPU/GPU có thể chồng lấp và có thời gian chờ qua nhiều khung. Hai counter cũng có thể đo phạm vi khác nhau; cần timeline và mốc frame chung, không cộng cơ học hoặc thay bằng max như một đẳng thức luôn đúng.
4. Giá trị do counter không hỗ trợ là không có số đo, nên phải ghi không khả dụng/chưa biết. Một giá trị 0 thực sự còn cần xác nhận counter, phạm vi và khả năng của bộ thu; không dùng riêng nhãn số để suy engine không tiêu thụ bộ nhớ.
5. Không; một đỉnh ngắn giữa hai lần lấy mẫu có thể bị bỏ qua. Ghi “đỉnh quan sát được theo chu kỳ 500 ms” cùng cửa sổ đo, không bảo đảm đó là đỉnh tuyệt đối; dùng trace phù hợp nếu nghi có đỉnh ngắn quan trọng.
6. Chi phí có phần thiết lập và phần lặp lại theo tháng. Các hệ số khác nhau tạo giao điểm; thời hạn khác có thể làm tổng giờ đổi thứ tự. Cần tính lại với cùng định nghĩa chi phí và kiểm tra độ nhạy, thay vì gọi cấu hình thắng là tốt nhất nói chung.

</details>

## Checklist nghiệm thu báo cáo so sánh engine

- [ ] Chốt cùng hành vi, nội dung và chất lượng đầu ra, có ca nghiệm thu cho từng cấu hình.
- [ ] Ghi đúng phiên bản engine, renderer/backend, gói phụ thuộc, loại build và hash artifact.
- [ ] Giữ thiết bị, driver, nguồn điện, cap/VSync, làm nóng và trạng thái cache theo giao thức.
- [ ] Có đủ scenario và lượt lặp; lưu lý do loại lượt và kết quả đo lại, không chọn riêng lượt đẹp.
- [ ] Tính FPS từ số khung và tổng thời gian; giữ mẫu frame thô và phương pháp percentile.
- [ ] Dùng cùng định nghĩa counter; không cộng CPU/GPU hoặc committed/RSS thành một số tùy ý.
- [ ] Ghi chu kỳ lấy mẫu và đỉnh bộ nhớ quan sát; phân biệt counter không khả dụng với số đo 0.
- [ ] Đo cùng loại kích thước artifact, cùng chính sách symbols/prerequisite và cùng đơn vị byte.
- [ ] Giữ FAIL, UNKNOWN và lỗi hồ sơ tách biệt; chỉ tập PASS mới được xét chi phí.
- [ ] Tính thiết lập, bảo trì, dự phòng và khoản tiền đã xác minh theo cùng thời hạn; báo độ nhạy/hòa.
- [ ] Lưu quyết định có điều kiện và đường xem xét lại, không biến số liệu tổng hợp thành benchmark engine thật.

## Ghi nhớ khi chốt lựa chọn

Một báo cáo lựa chọn tốt cần nói được **chọn cấu hình nào, cho sản phẩm nào, trên dữ kiện nào và điều kiện nào sẽ khiến nhóm xem xét lại**. Không dùng benchmark của một nguyên mẫu nhỏ để bảo đảm game lớn hơn tự động đạt cùng mức tài nguyên.

Giữ các artifact, giao thức, mẫu thô và phép tính đủ để người khác kiểm lại. Dùng profiler để tìm chỗ chậm, dùng ca nghiệm thu để bảo vệ trải nghiệm, dùng ngân sách để loại phương án không phù hợp và dùng chi phí theo thời hạn để quyết định giữa những phương án đã đạt. Một ô “chưa biết” đúng lúc có giá trị hơn một số 0 khiến quyết định sai trở nên trông có vẻ chính xác.

## Tài liệu tham khảo

- [Unity 6.5 — Collect performance data on a target platform](https://docs.unity.com/en-us/engine/6000.5/manual/analysis/profiler/profiling-applications/profiling-target-device): đối chiếu việc nối Profiler với Player trên thiết bị đích và loại build cần cho thu dữ liệu; không coi một bản Development có instrumentation là bản phát hành đã được đo cùng điều kiện.
- [Epic Games — Introduction to Performance Profiling and Configuration](https://dev.epicgames.com/documentation/unreal-engine/introduction-to-performance-profiling-and-configuration-in-unreal-engine): tra quan hệ frame time, FPS và ngân sách phần cứng; các ngưỡng của bài là giả định riêng.
- [Epic Games — Timing Insights](https://dev.epicgames.com/documentation/unreal-engine/timing-insights-in-unreal-engine): tra các track CPU/GPU, khung bị spike và cách đọc timeline khi tìm nguyên nhân thay vì chỉ nhìn trung bình.
- [Godot 4.6 — Performance](https://docs.godotengine.org/en/4.6/classes/class_performance.html): tra định nghĩa monitor, đơn vị và những monitor không khả dụng trong release; tránh diễn giải giá trị 0 ngoài phạm vi hỗ trợ thành số đo bộ nhớ thực.
- [Godot Engine — CPU optimization](https://docs.godotengine.org/en/stable/tutorials/performance/cpu_optimization.html): tra cách dùng profiler, chi phí quan sát và việc đo lại sau thay đổi. Nhánh `stable` có thể đổi; dự án thật cần lưu phiên bản tài liệu phù hợp cấu hình đã thử.
