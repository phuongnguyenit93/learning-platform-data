# Điện năng, nhiệt độ, điều chỉnh tần số và giới hạn tăng tốc

Hiệu năng của CPU không chỉ phụ thuộc vào số lõi hoặc xung nhịp ghi trên hộp. Khi xử lý công việc, CPU tiêu thụ điện, sinh nhiệt và phải hoạt động trong giới hạn của mạch cấp nguồn, hệ thống tản nhiệt, firmware và chính sách quản lý năng lượng. Nếu còn dư ngân sách điện và nhiệt, CPU có thể tăng tần số vượt mức cơ bản trong một khoảng thời gian hoặc trên một số lõi. Khi chạm giới hạn, CPU giảm điện áp, tần số hoặc mức hoạt động để bảo vệ phần cứng.

Các cơ chế này liên kết với nhau:

- **Power management:** điều khiển điện năng và trạng thái hoạt động của CPU.
- **DVFS (Dynamic Voltage and Frequency Scaling):** thay đổi điện áp và tần số theo tải và giới hạn hệ thống.
- **Turbo/boost:** tăng tần số trên mức cơ bản khi còn đủ ngân sách.
- **Thermal management:** theo dõi và giới hạn nhiệt độ.
- **Throttling:** giảm hiệu năng khi chạm giới hạn nhiệt, điện, dòng hoặc giới hạn vận hành khác.

Trong module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, bài học này kết nối tổ chức bộ xử lý với hiệu năng, bộ nhớ, hệ điều hành và độ tin cậy. Ta sẽ tìm hiểu nguồn gốc điện năng CPU, quan hệ điện áp–tần số–nhiệt, trạng thái P/C, thuật toán boost, TDP và power limit, thermal throttling, ảnh hưởng của workload, cách đo lường và cách tối ưu mà không đánh đổi độ ổn định.

## 1. Vì sao CPU phải quản lý điện năng và nhiệt?

Transistor trong CPU chuyển trạng thái để thực hiện phép toán và di chuyển dữ liệu. Mỗi lần chuyển trạng thái, mạch tiêu thụ năng lượng; các phần tử điện cũng có dòng rò. Năng lượng điện phần lớn cuối cùng chuyển thành nhiệt trong chip và các thành phần cấp nguồn.

CPU không thể tăng tần số vô hạn vì:

- Đường truyền tín hiệu và transistor có giới hạn thời gian chuyển trạng thái.
- Tần số cao thường cần điện áp cao hơn để bảo đảm timing.
- Điện áp và tần số cao làm tăng công suất tiêu thụ.
- Công suất lớn tạo nhiều nhiệt hơn.
- VRM, socket, bo mạch, pin và adapter có giới hạn dòng/công suất.
- Hệ thống tản nhiệt chỉ có thể chuyển một lượng nhiệt nhất định ra môi trường.

Nếu vượt giới hạn vận hành, chip có thể không còn bảo đảm timing, gây lỗi tính toán hoặc giảm tuổi thọ. CPU vì vậy liên tục cân bằng giữa hiệu năng, điện năng và nhiệt độ.

## 2. Công suất động: hoạt động chuyển mạch của transistor

Một thành phần quan trọng của công suất CPU là **dynamic power** (công suất động), phát sinh khi điện dung trong mạch được nạp và xả trong quá trình chuyển trạng thái.

Mô hình gần đúng:

\[
P_{\text{dynamic}}\approx \alpha C V^2 f
\]

Trong đó:

- \(\alpha\): activity factor, tỷ lệ hoạt động chuyển mạch của mạch.
- \(C\): điện dung tải hiệu dụng.
- \(V\): điện áp hoạt động.
- \(f\): tần số chuyển mạch/xung nhịp.

Mô hình này cho thấy công suất động tăng gần tuyến tính theo tần số nếu các yếu tố khác giữ nguyên, nhưng tăng theo bình phương điện áp. Trong thực tế, activity factor, điện áp và tần số thay đổi theo workload và thiết kế mạch.

Ví dụ, nếu giữ nguyên activity và điện dung, tăng điện áp 10% làm thành phần \(V^2\) tăng khoảng 21%. Nếu đồng thời tăng tần số, công suất động còn tăng thêm theo tỷ lệ tần số.

Đây là lý do tăng xung nhịp thường không miễn phí. Để chạy nhanh hơn, CPU có thể phải tăng điện áp; mức tăng điện áp có thể khiến công suất và nhiệt tăng mạnh.

## 3. Công suất tĩnh và dòng rò

Ngay cả khi mạch không chuyển trạng thái, transistor vẫn có thể có dòng rò. Công suất do dòng rò thường được gọi là **static power** hoặc leakage power:

\[
P_{\text{static}}\approx V I_{\text{leakage}}
\]

Dòng rò phụ thuộc vào:

- Công nghệ bán dẫn và cấu trúc transistor.
- Điện áp.
- Nhiệt độ.
- Trạng thái hoạt động và các miền nguồn.
- Khác biệt vật lý giữa các chip.

Ở nhiệt độ cao, dòng rò thường tăng, làm công suất tĩnh tăng. Điều này có thể tạo phản hồi bất lợi: chip nóng hơn dẫn đến rò nhiều hơn, công suất tăng và tiếp tục sinh nhiệt. Cơ chế thermal management giúp giữ hoạt động trong giới hạn an toàn.

Tổng công suất CPU có thể được mô hình hóa khái quát:

\[
P_{\text{total}}\approx P_{\text{dynamic}}+P_{\text{static}}+P_{\text{other}}
\]

Trong đó \(P_{\text{other}}\) có thể gồm các thành phần nội bộ khác tùy cách đo và định nghĩa của nhà sản xuất.

## 4. Vì sao tăng điện áp làm tăng nhiệt nhanh?

Giả sử một workload giữ activity factor gần như không đổi. Nếu CPU tăng điện áp từ \(V\) lên \(1,1V\), công suất động theo mô hình gần đúng tăng theo:

\[
\frac{(1,1V)^2}{V^2}=1,21
\]

Tức khoảng 21%, ngay cả khi tần số chưa tăng. Nếu tần số cũng tăng 10%, tỷ lệ công suất động gần đúng là:

\[
1,21\times1,10=1,331
\]

Tức khoảng 33,1% so với ban đầu.

Đây là minh họa xu hướng, không phải công thức dự đoán chính xác công suất của một CPU cụ thể. Điện áp thực tế có thể thay đổi phi tuyến theo tần số, workload, nhiệt độ và chất lượng silicon.

## 5. Tần số CPU và hiệu năng thực tế

Tần số CPU cho biết số chu kỳ xung nhịp mỗi giây. Một CPU chạy ở 4 GHz có khoảng 4 tỷ chu kỳ mỗi giây, nhưng không có nghĩa nó hoàn thành đúng 4 tỷ lệnh mỗi giây.

Hiệu năng phụ thuộc vào:

- **IPC (Instructions Per Cycle):** số lệnh hoàn thành trung bình mỗi chu kỳ trong một workload.
- Số lõi và số luồng phần cứng.
- Khả năng khai thác song song.
- Cache hit/miss và độ trễ bộ nhớ.
- Branch prediction và pipeline stalls.
- Giới hạn băng thông bộ nhớ.
- I/O và thời gian chờ tài nguyên khác.

Một chương trình bị giới hạn bởi memory latency có thể không nhanh hơn nhiều khi tăng xung nhịp. Một chương trình tính toán nặng có thể hưởng lợi rõ hơn từ tần số cao.

Do đó, xung nhịp là một yếu tố hiệu năng, không phải thước đo độc lập cho tốc độ ứng dụng.

## 6. DVFS: Dynamic Voltage and Frequency Scaling

**DVFS** là cơ chế điều chỉnh điện áp và tần số hoạt động để cân bằng hiệu năng với công suất tiêu thụ. Khi tải thấp, CPU có thể giảm tần số và điện áp. Khi tải tăng, CPU có thể tăng chúng trong giới hạn phần cứng.

Mục tiêu của DVFS:

- Giảm điện năng khi không cần hiệu năng tối đa.
- Hạn chế nhiệt và tiếng ồn quạt.
- Kéo dài thời lượng pin trên thiết bị di động.
- Đáp ứng deadline hoặc nhu cầu hiệu năng khi tải tăng.
- Tuân thủ giới hạn nguồn và nhiệt của hệ thống.

Điện áp và tần số thường được chọn từ các mức hoặc miền vận hành hợp lệ. CPU hiện đại có thể điều khiển rất nhanh và chi tiết, nhưng giao diện điều khiển cụ thể phụ thuộc kiến trúc, firmware và hệ điều hành.

### Ví dụ trực quan

| Trạng thái tải | Hành vi có thể xảy ra |
|---|---|
| Nhàn rỗi | Giảm tần số, điện áp; đưa lõi vào idle state |
| Tải nhẹ | Chạy ở mức điện áp/tần số vừa đủ |
| Burst ngắn | Tăng nhanh tần số để hoàn thành công việc |
| Tải đa lõi kéo dài | Phân bổ công suất giữa nhiều lõi, có thể giảm all-core frequency |
| Chạm giới hạn nhiệt/điện | Giảm tần số hoặc mức hoạt động để ở trong giới hạn |

## 7. P-states và C-states

Trong mô hình quản lý năng lượng ACPI truyền thống:

- **P-states (performance states):** các mức hiệu năng hoạt động, thường liên quan đến điện áp và tần số.
- **C-states (idle states):** các mức nhàn rỗi, trong đó CPU hoặc lõi tắt/giảm hoạt động của một phần mạch để tiết kiệm điện.

P-state thường được dùng khi lõi vẫn thực thi lệnh nhưng cần điều chỉnh hiệu năng. C-state được dùng khi lõi không có việc cần chạy.

### C-state càng sâu

Các idle state sâu hơn thường tiết kiệm điện nhiều hơn nhưng có thể cần thời gian thoát trạng thái lâu hơn. Nếu workload thức dậy liên tục, trạng thái quá sâu có thể làm tăng wake-up latency hoặc gây dao động hiệu năng.

Các mức C-state và tên gọi cụ thể phụ thuộc CPU, platform và firmware. Một lõi có thể vào C-state sâu trong khi package vẫn không thể vào trạng thái sâu tương ứng vì lõi khác hoặc uncore còn hoạt động.

### P-state không phải một bảng cố định giống nhau trên mọi CPU

CPU hiện đại có thể dùng hardware-managed P-states hoặc cơ chế tương tự, trong đó hệ điều hành gửi gợi ý hiệu năng còn phần cứng chọn điểm vận hành cụ thể. Vì vậy, không nên giả định mỗi hệ thống có một danh sách tần số cố định mà phần mềm luôn chọn trực tiếp.

## 8. Turbo Boost và các cơ chế tăng tốc

**Turbo/boost** cho phép CPU chạy cao hơn base frequency khi còn đủ ngân sách nhiệt, điện và dòng. Cơ chế này tận dụng thực tế workload không phải lúc nào cũng dùng toàn bộ lõi và toàn bộ package.

Ví dụ, một CPU có thể:

- Có base frequency được công bố cho một điều kiện công suất nhất định.
- Tăng tần số một lõi lên mức cao khi tải đơn luồng.
- Chạy tất cả lõi ở tần số thấp hơn mức boost đơn lõi khi tải đa luồng.
- Giảm boost khi package nóng hoặc vượt power/current limit.

Tên thương mại tùy nhà sản xuất, ví dụ Intel Turbo Boost hoặc AMD Precision Boost. Nguyên lý chung là tăng hiệu năng trong giới hạn vận hành; thuật toán, cảm biến và ngưỡng cụ thể không giống nhau.

## 9. Base frequency, maximum boost và all-core frequency

Ba khái niệm cần phân biệt:

| Khái niệm | Ý nghĩa |
|---|---|
| Base frequency | Mức tần số tham chiếu gắn với điều kiện công suất/nhiệt được nhà sản xuất công bố |
| Maximum boost frequency | Mức boost tối đa có thể đạt trong điều kiện phù hợp, thường trên một hoặc một số lõi |
| All-core frequency | Tần số khi nhiều hoặc tất cả lõi cùng hoạt động; phụ thuộc workload và giới hạn package |

Maximum boost không phải lời hứa rằng mọi lõi sẽ chạy ở mức đó liên tục. Tần số thực tế phụ thuộc số lõi đang hoạt động, loại lệnh, nhiệt độ, điện áp, dòng, firmware và chất lượng từng chip.

Một CPU có mức boost đơn lõi cao có thể chạy tải render toàn lõi ở mức thấp hơn đáng kể. Điều đó là hành vi bình thường nếu vẫn nằm trong đặc tính vận hành.

## 10. Vì sao boost chỉ duy trì trong một giới hạn?

Khi tải tăng, CPU có thể tăng điện áp và tần số. Công suất package tăng, nhiệt độ tăng và mạch cấp nguồn chịu dòng lớn hơn. Hệ thống phải theo dõi nhiều giới hạn:

- Giới hạn công suất theo thời gian.
- Giới hạn dòng điện.
- Giới hạn nhiệt độ.
- Giới hạn điện áp và độ ổn định timing.
- Giới hạn của VRM, socket, bo mạch, adapter hoặc pin.
- Giới hạn do firmware hoặc chính sách người dùng đặt.

Khi một giới hạn trở thành ràng buộc, thuật toán boost không thể tiếp tục tăng tần số dù các giới hạn khác còn dư. Vì vậy, boost là kết quả của ngân sách tổng thể, không chỉ phụ thuộc nhiệt độ.

## 11. TDP không đồng nghĩa công suất tối đa tức thời

**TDP (Thermal Design Power)** là một thông số thiết kế nhiệt do nhà sản xuất định nghĩa. Nó thường được dùng để hướng dẫn thiết kế giải pháp tản nhiệt hoặc mô tả một mức công suất theo điều kiện nhất định.

TDP không nhất thiết bằng:

- Công suất điện tối đa CPU có thể tiêu thụ trong mọi tình huống.
- Công suất package đo được khi turbo.
- Công suất toàn hệ thống ở ổ cắm điện.
- Công suất mà CPU luôn tiêu thụ khi chạy tải.

Các nhà sản xuất có thể dùng định nghĩa và quy trình đo khác nhau. Khi so sánh CPU, cần đọc đúng tài liệu của model và phân biệt TDP với package power, power limit và mức tiêu thụ thực tế.

## 12. Power limit và giới hạn theo thời gian

Một số nền tảng dùng nhiều mức giới hạn công suất:

- Giới hạn dài hạn để kiểm soát nhiệt ổn định.
- Giới hạn ngắn hạn cho phép burst trong một khoảng thời gian.
- Giới hạn dòng hoặc điện áp để bảo vệ mạch cấp nguồn.

Trên một số nền tảng Intel, các thuật ngữ như PL1, PL2 và Tau được dùng cho các giới hạn công suất và cửa sổ thời gian. Ý nghĩa chi tiết phụ thuộc thế hệ CPU và cách firmware/bo mạch triển khai.

Trên một số nền tảng AMD, các giới hạn package/socket có thể được mô tả bằng PPT, cùng giới hạn dòng như TDC/EDC. Các tên gọi và quan hệ cụ thể phụ thuộc dòng sản phẩm và thế hệ.

Không nên áp dụng giá trị hoặc công thức của một thế hệ CPU cho mọi model. Bo mạch chủ và laptop OEM cũng có thể đặt power limit khác nhau trong phạm vi được nhà sản xuất cho phép.

Trong cách mô tả Intel truyền thống, PL1 thường đại diện giới hạn công suất dài hạn, PL2 là giới hạn cao hơn cho khoảng ngắn hạn, còn Tau liên quan cửa sổ trung bình công suất dùng trong điều khiển. Đây là mô hình khái quát; firmware hiện đại có thể dùng thuật toán và giới hạn bổ sung nên không nên xem Tau như một đồng hồ đếm ngược đơn giản mà sau đó CPU luôn chuyển chính xác về một tần số cố định.

### Vì sao burst ngắn có thể nhanh hơn tải dài?

CPU có thể tăng boost trong vài giây khi nhiệt độ ban đầu thấp và power budget ngắn hạn còn dư. Khi tải kéo dài, nhiệt tích tụ và giới hạn dài hạn trở thành ràng buộc. Tần số giảm xuống mức duy trì ổn định.

Do đó, benchmark 10 giây và workload render 30 phút có thể cho kết quả khác nhau dù dùng cùng CPU.

## 13. Thermal resistance và đường truyền nhiệt

Nhiệt được tạo trong silicon rồi truyền qua các lớp vật liệu đến hệ thống tản nhiệt và môi trường:

~~~text
Transistor / silicon die
        |
        v
Integrated heat spreader (nếu có)
        |
        v
Thermal interface material
        |
        v
Heatsink / heat pipe / vapor chamber
        |
        v
Airflow / coolant
        |
        v
Ambient environment
~~~

**Thermal resistance** \(R_\theta\) mô tả mức chênh nhiệt cần có để truyền một đơn vị công suất nhiệt qua đường dẫn:

\[
\Delta T\approx P R_\theta
\]

Trong đó:

- \(\Delta T\): chênh lệch nhiệt độ giữa hai điểm.
- \(P\): công suất nhiệt truyền qua đường dẫn.
- \(R_\theta\): điện trở nhiệt, thường tính bằng °C/W hoặc K/W.

Mô hình này đơn giản hóa một hệ thống có nhiều lớp và nhiều đường truyền nhiệt. Nó giúp thấy rằng cùng một công suất, tản nhiệt có thermal resistance thấp hơn sẽ tạo chênh lệch nhiệt độ nhỏ hơn.

## 14. Thermal capacitance và thời gian nóng lên

Hệ thống tản nhiệt có khả năng tích trữ nhiệt. **Thermal capacitance** mô tả lượng năng lượng cần để tăng nhiệt độ của một vật lên một đơn vị. Vì vậy, CPU không lập tức đạt nhiệt độ ổn định khi tải bắt đầu.

Một mô hình nhiệt RC đơn giản:

\[
\tau=R_\theta C_\theta
\]

Trong đó \(C_\theta\) là thermal capacitance và \(\tau\) là hằng số thời gian gần đúng. Sau khi tải thay đổi, nhiệt độ tiến dần đến trạng thái mới theo động học của hệ thống.

Hệ quả:

- Burst ngắn có thể kết thúc trước khi heatsink nóng lên nhiều.
- Tải dài làm nhiệt tích tụ trong die, heat spreader, heatsink và chassis.
- Quạt có độ trễ khi tăng tốc, nên nhiệt có thể tăng trước khi airflow đạt mức mới.
- Nhiệt độ phòng và airflow xung quanh ảnh hưởng đến nhiệt độ ổn định.

## 15. Thermal throttling là gì?

**Thermal throttling** là việc CPU tự giảm hiệu năng khi nhiệt độ tiến đến hoặc chạm giới hạn nhiệt được thiết kế. CPU có thể:

- Giảm tần số.
- Giảm điện áp.
- Giảm mức công suất cho phép.
- Tạm dừng hoặc điều tiết một phần hoạt động.
- Phối hợp với firmware để tăng tốc quạt hoặc điều chỉnh hệ thống.

Mục tiêu là giữ chip trong vùng vận hành an toàn. Throttling là một cơ chế bảo vệ, không nhất thiết biểu thị CPU bị lỗi. Tuy nhiên, throttling liên tục trong workload thông thường có thể cho thấy hệ thống tản nhiệt hoặc power policy không đáp ứng tải.

### Thermal limit và sensor

CPU có cảm biến nhiệt tích hợp tại các vị trí trên die. Một số nền tảng báo nhiệt độ từng core, package hoặc khoảng cách đến nhiệt độ giới hạn. Giá trị có thể được tổng hợp bởi firmware hoặc driver.

Không phải mọi công cụ đều đọc cùng một cảm biến hoặc dùng cùng cách tổng hợp. Khi so sánh, cần biết đang xem core temperature, package temperature, hotspot hay distance-to-limit.

## 16. PROCHOT và tín hiệu giới hạn nhiệt

Trên một số nền tảng Intel, **PROCHOT** là tín hiệu liên quan đến điều kiện nhiệt yêu cầu CPU giảm hoạt động. Một số nền tảng có thể cho thành phần khác như VRM hoặc hệ thống cấp nguồn kích hoạt cơ chế tương ứng khi chúng quá nóng hoặc gặp giới hạn.

Vì vậy, CPU có thể bị điều tiết dù nhiệt độ core chưa chạm ngưỡng tối đa mà người dùng đang nhìn thấy. Nguyên nhân có thể nằm ở VRM, adapter, pin hoặc giới hạn nền tảng.

Tên tín hiệu và semantics cụ thể phụ thuộc kiến trúc. Không nên vô hiệu hóa cơ chế bảo vệ nhiệt hoặc tín hiệu giới hạn chỉ để giữ tần số cao.

## 17. Thermal throttling và power throttling khác nhau

Hai tình trạng có thể cùng làm tần số giảm nhưng nguyên nhân khác:

| Loại giới hạn | Nguyên nhân chính | Dấu hiệu có thể thấy |
|---|---|---|
| Thermal throttling | Chạm giới hạn nhiệt | Nhiệt độ gần ngưỡng, thermal status/flag hoạt động |
| Power limit throttling | Vượt ngân sách công suất theo thời gian | Package power chạm power limit, cờ power limit hoạt động |
| Current/EDP limit | Dòng điện hoặc giới hạn điện của nền tảng | Current/EDP limit flag, tần số bị giới hạn dù nhiệt còn dư |
| VRM/platform limit | Mạch cấp nguồn hoặc adapter giới hạn | Có thể thấy power/current cap hoặc tín hiệu từ firmware |
| Firmware policy | Chính sách OEM/BIOS hoặc chế độ pin/nguồn | Giới hạn thay đổi theo profile hoặc trạng thái adapter |

Một CPU chạy thấp hơn maximum boost không đủ để kết luận đang thermal throttle. Cần quan sát limit reason và dữ liệu công suất/nhiệt đồng thời.

## 18. Thuật toán điều khiển nhiệt và điện năng

CPU, firmware và hệ điều hành phối hợp điều chỉnh hoạt động dựa trên sensor và chính sách:

1. Đo nhiệt độ, dòng, công suất và trạng thái workload.
2. Ước lượng headroom nhiệt và điện.
3. Chọn mức điện áp/tần số hoặc giới hạn công suất.
4. Điều chỉnh quạt hoặc các thành phần platform nếu cần.
5. Đo lại và tiếp tục điều khiển.

Đây là một vòng phản hồi. Nếu phản ứng quá chậm, nhiệt có thể vượt ngưỡng trước khi hệ thống giảm tải. Nếu phản ứng quá mạnh, tần số và quạt có thể dao động liên tục. Firmware thường dùng bộ lọc, hysteresis và thời gian giữ để làm hành vi ổn định.

### Hysteresis

Hysteresis dùng ngưỡng bật và ngưỡng tắt khác nhau. Ví dụ, quạt tăng tốc khi nhiệt vượt 75°C nhưng chỉ giảm cấp khi nhiệt xuống dưới 68°C. Khoảng chênh giúp tránh quạt thay đổi tốc độ liên tục quanh một điểm.

## 19. Thermal headroom và power headroom

**Thermal headroom** là khoảng cách giữa nhiệt độ hiện tại và giới hạn nhiệt. **Power headroom** là phần công suất còn lại trước khi chạm power limit. CPU boost có thể tận dụng cả hai.

Một lõi có thermal headroom lớn nhưng package đã chạm power limit vẫn có thể không tăng tần số. Ngược lại, package có power headroom nhưng nhiệt độ đã sát giới hạn thì boost cũng bị hạn chế.

Tần số boost là kết quả của giới hạn chặt nhất tại thời điểm đó, cùng với các quy tắc phân bổ giữa lõi.

## 20. Số lõi hoạt động ảnh hưởng boost

Khi chỉ một lõi hoạt động, package có thể dành phần lớn power budget cho lõi đó. Khi nhiều lõi cùng chạy, tổng công suất và nhiệt tăng; thuật toán có thể phân bổ ngân sách và giảm tần số từng lõi.

Một ví dụ minh họa:

| Workload | Hành vi có thể gặp |
|---|---|
| Một thread tính toán | Một lõi đạt boost cao |
| Hai đến bốn thread | Các lõi tăng tốc nhưng tần số có thể thấp hơn |
| Tải toàn bộ lõi | Package power/thermal limit chi phối, all-core frequency thấp hơn |
| Tải AVX/vector nặng | Công suất và dòng có thể cao; một số CPU áp dụng giới hạn tần số riêng |
| Tải hỗn hợp CPU và GPU | Chia sẻ giới hạn nhiệt/công suất của package hoặc chassis trên thiết bị di động |

Các giá trị tần số không cố định theo bảng này. Cần đo trên model cụ thể.

## 21. Loại lệnh và workload cũng ảnh hưởng power

Hai chương trình có cùng số thread và thời gian chạy có thể tiêu thụ công suất khác nhau. Nguyên nhân:

- Tập lệnh và đơn vị thực thi được sử dụng.
- Mức vectorization và độ rộng SIMD.
- Cache hit/miss và truy cập DRAM.
- Branch prediction và stall.
- Số đơn vị thực thi hoạt động đồng thời.
- Mức song song và thời gian lõi thực sự bận.

Một workload vector nặng có thể kích hoạt giới hạn công suất/dòng khác với workload integer nhẹ. Một workload chờ DRAM có thể dùng ít đơn vị tính toán hơn nhưng kéo dài thời gian hoàn thành.

Một số thế hệ CPU có thể điều chỉnh tần số theo loại lệnh hoặc áp dụng AVX frequency behavior. Đây là chi tiết theo vi kiến trúc; không nên suy rộng một mức offset cụ thể cho mọi CPU.

## 22. Hiệu năng theo năng lượng: race-to-idle

Một chiến lược có thể hiệu quả là **race-to-idle**: chạy nhanh để hoàn thành công việc sớm rồi đưa CPU về trạng thái nhàn rỗi tiết kiệm điện.

Ví dụ:

- CPU A chạy ở công suất cao trong 2 giây rồi idle 8 giây.
- CPU B chạy ở công suất thấp trong 5 giây rồi idle 5 giây.

Không thể kết luận CPU A tiêu thụ nhiều năng lượng hơn chỉ từ công suất đỉnh. Năng lượng là tích phân công suất theo thời gian:

\[
E=\int_{t_0}^{t_1}P(t)\,dt
\]

Với công suất gần như không đổi:

\[
E\approx P\times t
\]

Race-to-idle có thể tiết kiệm năng lượng nếu hoàn thành nhanh và vào idle sâu. Nhưng nếu tăng điện áp làm công suất tăng quá mạnh, hoặc workload bị giới hạn bởi bộ nhớ/I/O, chạy nhanh hơn có thể không tiết kiệm.

## 23. Hiệu suất năng lượng và performance per watt

Một cách đánh giá là throughput trên mỗi watt:

\[
\text{Performance per watt}=\frac{\text{Throughput}}{\text{Average power}}
\]

Hoặc năng lượng trên mỗi công việc:

\[
\text{Energy per task}=\frac{\text{Energy consumed}}{\text{Completed tasks}}
\]

Kết quả cần gắn với workload và phạm vi đo:

- Công suất CPU package hay toàn hệ thống?
- Có tính DRAM, GPU, quạt, VRM và nguồn không?
- Throughput đo trong cửa sổ ngắn hay dài?
- Có tính thời gian idle sau khi hoàn thành không?
- Chất lượng dịch vụ và latency có giữ nguyên không?

Performance per watt cao không tự động có nghĩa latency thấp nhất. Một hệ thống có thể tiết kiệm điện hơn bằng cách giảm tần số nhưng hoàn thành công việc chậm hơn.

## 24. Cooling: heatsink, heat pipe, vapor chamber và liquid cooling

Các hệ thống tản nhiệt phổ biến:

### Heatsink và quạt

Heatsink tăng diện tích bề mặt để truyền nhiệt ra không khí. Quạt tạo airflow qua các lá tản nhiệt. Hiệu quả phụ thuộc vật liệu, diện tích, áp suất gió, bụi và cách lắp.

### Heat pipe

Heat pipe dùng chất lỏng bay hơi/ngưng tụ trong ống kín để vận chuyển nhiệt từ vùng nóng đến vùng tản nhiệt. Nó giúp đưa nhiệt ra khỏi vị trí chip trong không gian hạn chế.

### Vapor chamber

Vapor chamber trải nhiệt theo mặt phẳng rộng hơn, thường hữu ích trong thiết kế mỏng hoặc có nhiều nguồn nhiệt gần nhau.

### Liquid cooling

Chất lỏng mang nhiệt từ cold plate đến radiator. Hệ thống có thể có bơm, ống, radiator và quạt. Liquid cooling không loại bỏ giới hạn nhiệt; radiator vẫn phải thải nhiệt ra môi trường.

Mỗi giải pháp có giới hạn về tiếng ồn, chi phí, độ tin cậy, bảo trì, kích thước và nhiệt độ môi trường.

## 25. Các yếu tố làm tản nhiệt kém

- Bụi bám ở heatsink hoặc lọc gió.
- Quạt hỏng, quay chậm hoặc airflow bị cản.
- Thermal paste/TIM lắp sai hoặc xuống cấp.
- Heatsink tiếp xúc không đều với bề mặt chip.
- Chassis nhỏ và nhiệt từ GPU/VRM cùng làm nóng không gian.
- Nhiệt độ phòng cao.
- Laptop đặt trên bề mặt mềm che khe hút gió.
- Quạt hoặc radiator không có đường thoát khí phù hợp.

Khi nhiệt độ tăng dần theo thời gian và tần số giảm trong cùng workload, cần xem cả nhiệt độ môi trường, tốc độ quạt, package power và tình trạng cooling.

## 26. CPU trên laptop và thiết bị di động

Laptop có giới hạn nhiệt và điện khác desktop:

- Chassis nhỏ, thermal mass và diện tích tản nhiệt hạn chế.
- CPU và GPU có thể chia sẻ heat pipe, vapor chamber hoặc power budget.
- Adapter và pin giới hạn công suất đầu vào.
- Firmware có profile quiet, balanced và performance.
- Quạt có giới hạn tiếng ồn.
- Nhiệt độ bàn phím và bề mặt máy cũng là ràng buộc trải nghiệm.

Một laptop có thể boost rất cao trong vài giây rồi giảm về mức duy trì. Khi chạy CPU và GPU cùng lúc, CPU có thể giảm công suất dù riêng CPU chưa chạm thermal limit, vì toàn hệ thống đã chạm giới hạn chassis hoặc nguồn.

## 27. Hệ điều hành tham gia quản lý năng lượng thế nào?

Hệ điều hành có thể:

- Chọn hoặc gợi ý performance policy.
- Đưa lõi nhàn rỗi vào C-state.
- Điều phối thread để gom tải hoặc phân tán tải.
- Phản hồi thermal event.
- Đặt giới hạn công suất theo profile.
- Chọn mức ưu tiên hiệu năng/tiết kiệm điện.

Trên Linux, CPUFreq và CPUIdle là các framework phổ biến; driver và governor phụ thuộc phần cứng. Một số nền tảng dùng giao diện hardware-managed như Intel HWP hoặc CPPC trên AMD để phần cứng tự chọn điểm vận hành trong giới hạn do OS cung cấp.

Trên Windows, power plan và processor power management phối hợp với firmware/driver. Tên setting và khả năng điều khiển phụ thuộc phiên bản, nhà sản xuất và nền tảng.

Hệ điều hành không phải lúc nào cũng trực tiếp đặt một tần số cố định. Nó có thể gửi mức ưu tiên, giới hạn hoặc yêu cầu để CPU/firmware tự điều chỉnh.

## 28. Performance governor và power profile

Một số chính sách thường gặp:

- **Performance:** ưu tiên đáp ứng và hiệu năng, có thể giữ trạng thái hoạt động cao hơn.
- **Powersave:** ưu tiên tiết kiệm năng lượng, có thể giảm mức hiệu năng mục tiêu.
- **Balanced/schedutil hoặc policy tương đương:** điều chỉnh theo tải và yêu cầu scheduler.
- **OEM quiet mode:** giới hạn công suất/quạt để giảm tiếng ồn.
- **OEM performance mode:** cho phép công suất và quạt cao hơn nếu hệ thống có headroom.

Tên governor không bảo đảm tần số cụ thể. Driver, firmware, thermal limit và power limit vẫn có quyền giới hạn mức vận hành thực tế.

## 29. Đo tần số: requested, reported và effective frequency

Ba khái niệm dễ bị nhầm:

- **Requested/target frequency:** mức phần mềm hoặc bộ điều khiển yêu cầu.
- **Reported frequency:** giá trị công cụ đọc từ bộ đếm hoặc giao diện hệ thống.
- **Effective frequency:** tần số hiệu dụng trung bình tính cả thời gian lõi ngủ, clock modulation hoặc các khoảng không thực thi.

Một lõi có thể báo xung cao trong lúc hoạt động nhưng dành nhiều thời gian idle. Effective frequency phản ánh sát hơn lượng chu kỳ thực sự tích lũy trong cửa sổ đo, tùy phương pháp.

Khi so sánh benchmark, nên dùng cùng công cụ và cùng phương pháp đo. Một số công cụ đọc multiplier tức thời, một số dùng APERF/MPERF hoặc counter tương đương để ước lượng effective clock.

## 30. Công cụ theo dõi trên Linux

Các công cụ và giao diện hữu ích:

- lscpu: thông tin kiến trúc, socket, core và topology.
- cpupower frequency-info: thông tin driver, policy và frequency range khi nền tảng hỗ trợ.
- turbostat: theo dõi tần số, C-state, package power và một số counter trên nền tảng được hỗ trợ.
- sensors: đọc sensor qua hwmon khi driver cung cấp.
- perf stat: đo counter hiệu năng như cycles, instructions và các event được CPU hỗ trợ.
- /sys/devices/system/cpu/: một số giao diện CPUFreq/CPUIdle tùy kernel và driver.

Ví dụ:

~~~bash
lscpu
cpupower frequency-info
turbostat --Summary --interval 1
sensors
perf stat -e cycles,instructions,branches,branch-misses -- ./workload
~~~

Các lệnh có thể cần cài package, quyền phù hợp hoặc hỗ trợ của CPU/kernel. Không phải mọi hệ thống đều có đầy đủ sensor hoặc event. Tránh ghi giá trị từ một máy thành quy luật chung.

## 31. Theo dõi trên Windows

Có thể dùng:

- Task Manager để xem mức sử dụng CPU và tốc độ báo cáo.
- Resource Monitor để xem tải theo tiến trình.
- Performance Monitor để thu thập counter.
- Event Viewer để xem thermal/power event do platform hoặc driver ghi nhận.
- Công cụ của nhà sản xuất CPU/bo mạch/laptop để xem package power, nhiệt và limit reason.

Task Manager thường không đủ để xác định chính xác nguyên nhân throttling. Cần công cụ có thể hiển thị thermal limit, power limit và current/EDP limit nếu nền tảng cung cấp.

## 32. Đọc telemetry: không kết luận từ một con số

Khi CPU chạy thấp hơn mức boost quảng cáo, hãy kiểm tra đồng thời:

| Dữ liệu | Câu hỏi |
|---|---|
| CPU utilization | Lõi có thực sự bận không? |
| Effective clock | Tần số thực thi trung bình là bao nhiêu? |
| Core/package temperature | Có gần giới hạn nhiệt không? |
| Package power | Có chạm giới hạn công suất không? |
| Current/EDP status | Có giới hạn dòng hoặc điện áp không? |
| Thermal/throttle flags | Cơ chế bảo vệ nào đang hoạt động? |
| Fan speed/airflow | Hệ thống tản nhiệt có đáp ứng không? |
| AC/battery state | Thiết bị có đang chạy bằng pin hoặc adapter giới hạn không? |
| Workload type | Tải đơn luồng, đa luồng, vector hay memory-bound? |

Một lần đọc nhiệt độ thấp không chứng minh không có throttling trước đó. Một lần đọc xung cao cũng không chứng minh CPU duy trì được mức đó trong workload dài.

## 33. Quy trình benchmark CPU có kiểm soát

Để đánh giá boost và thermal behavior:

1. Ghi model CPU, bo mạch/laptop, firmware, hệ điều hành và profile nguồn.
2. Ghi nhiệt độ môi trường và điều kiện airflow.
3. Chọn workload đại diện: đơn luồng, đa luồng và tải dài.
4. Đo baseline khi máy nguội.
5. Ghi effective clock, package power, nhiệt độ, fan speed và limit flags theo thời gian.
6. Chạy đủ lâu để thấy trạng thái nhiệt ổn định, không chỉ burst đầu tiên.
7. Lặp lại với cùng điều kiện để kiểm tra độ biến thiên.
8. So sánh throughput và energy per task, không chỉ peak clock.
9. Kiểm tra kết quả có sai số do background process hoặc thermal soak không.

Không nên thay nhiều setting cùng lúc vì sẽ khó xác định nguyên nhân kết quả thay đổi.

## 34. Tối ưu hiệu năng và nhiệt độ

Các hướng tối ưu thường có ích:

- Cải thiện airflow và vệ sinh tản nhiệt theo hướng dẫn của nhà sản xuất.
- Dùng heatsink/TIM đúng chuẩn và lắp đặt đúng lực/tiếp xúc.
- Giảm workload không cần thiết và tránh oversubscription.
- Tối ưu thuật toán, cache locality và vectorization để hoàn thành công việc với ít chu kỳ hơn.
- Chọn concurrency phù hợp thay vì luôn dùng mọi logical CPU.
- Dùng power profile phù hợp với mục tiêu latency hoặc pin.
- Đặt power limit trong phạm vi được nhà sản xuất hỗ trợ nếu cần cân bằng nhiệt/ồn.
- Cải thiện cooling khi workload dài hạn thực sự cần công suất cao hơn.

Undervolting hoặc thay đổi power limit có thể giảm nhiệt và điện năng, nhưng khả năng hỗ trợ và độ ổn định phụ thuộc CPU, firmware và bo mạch. Thay đổi điện áp không phù hợp có thể gây lỗi tính toán, crash hoặc mất dữ liệu. Cần kiểm thử ổn định kỹ và giữ cơ chế bảo vệ phần cứng.

Không nên vô hiệu hóa thermal protection, PROCHOT hoặc giới hạn an toàn để đạt benchmark ngắn hạn.

## 35. Vì sao tăng quạt không phải lúc nào cũng tăng hiệu năng?

Nếu CPU đang power-limited hoặc current-limited nhưng nhiệt độ còn thấp, tăng tốc quạt có thể không làm tần số tăng. Tương tự, nếu workload bị giới hạn bởi memory bandwidth, làm mát tốt hơn có thể không cải thiện throughput.

Cooling chỉ giúp khi thermal headroom là giới hạn đang chi phối hoặc nhiệt độ làm tăng leakage đủ đáng kể. Muốn biết có lợi hay không, cần xem limit reason và đo workload sau thay đổi.

## 36. Những hiểu nhầm thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| TDP là công suất tối đa CPU luôn tiêu thụ | TDP là thông số thiết kế theo định nghĩa nhà sản xuất; turbo power có thể khác |
| Maximum boost là tần số mọi lõi duy trì | Mức tối đa thường chỉ đạt trong điều kiện phù hợp và trên một số lõi |
| CPU nóng nghĩa là đang thermal throttle | Có thể đang power/current-limited; cần xem throttle reason |
| Tăng quạt luôn làm CPU nhanh hơn | Chỉ có ích nếu nhiệt là giới hạn chi phối |
| Tần số cao hơn luôn nhanh hơn | IPC, memory, I/O và parallelism cũng quyết định throughput |
| Công suất cao hơn luôn tốn năng lượng hơn cho mỗi tác vụ | Cần tính công suất theo thời gian và năng lượng trên mỗi task |
| CPU nhàn rỗi vẫn chạy ở tần số tối đa | DVFS và C-state có thể giảm điện áp, tần số và hoạt động |
| Mọi CPU dùng cùng PL1/PL2 hoặc PPT/TDC/EDC | Tên và semantics phụ thuộc nhà sản xuất, thế hệ và firmware |
| Một sensor là đủ để chẩn đoán | Cần kết hợp nhiệt, power, current, effective clock và workload |
| Tắt thermal protection là cách ép xung an toàn | Có thể làm phần cứng hoạt động ngoài giới hạn thiết kế và gây hỏng hóc |

## 37. Bài tập tính công suất động

Giả sử một mạch có activity factor và điện dung không đổi. CPU thay đổi điện áp từ 1,0 V lên 1,1 V và tần số từ 3,0 GHz lên 3,3 GHz.

Hãy tính tỷ lệ công suất động mới so với cũ theo mô hình:

\[
P_{\text{dynamic}}\propto V^2f
\]

Gợi ý:

\[
\frac{P_2}{P_1}=
\left(\frac{1,1}{1,0}\right)^2
\times
\left(\frac{3,3}{3,0}\right)
=1,331
\]

Tức công suất động gần đúng tăng 33,1%. Mô hình chưa tính thay đổi activity factor, leakage, nhiệt độ và các giới hạn thực tế.

## 38. Bài tập phân tích boost

Một CPU có maximum boost đơn lõi cao. Khi chạy benchmark đa luồng 20 phút, effective clock giảm dần và throughput thấp hơn 2 phút đầu.

Hãy xác định dữ liệu cần thu thập:

1. Nhiệt độ core/package theo thời gian.
2. Package power và power limit.
3. Current/EDP hoặc giới hạn điện nền tảng.
4. Effective clock từng lõi.
5. Số lõi hoạt động và utilization.
6. Fan speed, airflow và nhiệt độ môi trường.
7. Cờ thermal/power/current throttling.
8. Profile nguồn và trạng thái adapter/pin.

Nếu nhiệt tăng đến giới hạn và thermal flag hoạt động, cooling có thể là nút thắt. Nếu nhiệt còn thấp nhưng package power chạm giới hạn, cần xem power policy. Nếu CPU không bận hoặc workload chờ DRAM, tần số giảm có thể không phải nguyên nhân chính của throughput.

## 39. Checklist thiết kế và vận hành

- [ ] Đã phân biệt dynamic power và static/leakage power chưa?
- [ ] Đã hiểu tác động bình phương của điện áp trong mô hình công suất động chưa?
- [ ] Có đo effective frequency thay vì chỉ nhìn peak clock không?
- [ ] Đã phân biệt P-state, C-state và hardware-managed performance control chưa?
- [ ] Đã phân biệt base frequency, maximum boost và all-core frequency chưa?
- [ ] Có đọc đúng định nghĩa TDP của nhà sản xuất không?
- [ ] Đã theo dõi power limit, current limit và thermal limit riêng chưa?
- [ ] Cooling có đáp ứng workload kéo dài không?
- [ ] Có tính nhiệt độ môi trường và airflow không?
- [ ] Benchmark có đủ dài để quan sát trạng thái ổn định không?
- [ ] Đã so sánh throughput, latency và energy per task chưa?
- [ ] Có tối ưu workload trước khi tăng điện áp hoặc power limit không?
- [ ] Mọi thay đổi điện áp/tần số có được kiểm thử ổn định và giữ bảo vệ phần cứng không?
- [ ] Đã xác định giới hạn nào thực sự chi phối trước khi thay đổi cooling hoặc power policy chưa?

## 40. Kết nối với tổ chức bộ xử lý và hiệu năng hệ thống

CPU chuyển đổi năng lượng điện thành hoạt động tính toán và nhiệt. Công suất động phụ thuộc activity, điện dung, điện áp và tần số; công suất tĩnh đến từ dòng rò. DVFS điều chỉnh điểm vận hành; P-state mô tả mức hiệu năng, C-state mô tả trạng thái nhàn rỗi; turbo/boost tận dụng power và thermal headroom để tăng tốc trong giới hạn.

TDP, power limit, current limit và thermal limit mô tả những ràng buộc khác nhau. Hệ thống tản nhiệt truyền nhiệt từ silicon qua TIM, heatsink/heat pipe hoặc liquid loop ra môi trường. Khi giới hạn bị chạm, CPU có thể throttling để bảo vệ hoạt động. Hiệu năng thực tế còn phụ thuộc IPC, số lõi, cache, bộ nhớ và loại workload; vì vậy peak frequency không đại diện cho throughput dài hạn.

Khi đánh giá một CPU, hãy xem đồng thời **workload, effective clock, package power, nhiệt độ, limit reason, cooling và năng lượng trên mỗi tác vụ**. Cách nhìn này giúp phân biệt CPU bị giới hạn bởi nhiệt, điện, dòng hay chính workload, từ đó chọn biện pháp phù hợp mà vẫn giữ độ ổn định và tuổi thọ phần cứng.
