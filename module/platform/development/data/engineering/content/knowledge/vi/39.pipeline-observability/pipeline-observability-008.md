# Giảm cảnh báo nhiễu bằng ngưỡng theo mùa vụ và điều kiện thực tế

## 1. Vì sao một ngưỡng cố định dễ gây cảnh báo sai?

Một pipeline ghi nhận **10.000 sự kiện mỗi 15 phút vào giờ làm việc**, nhưng chỉ ghi nhận **2.000 sự kiện vào cuối tuần**. Nếu đặt cảnh báo “số sự kiện dưới 5.000” cho mọi thời điểm, nhóm trực sẽ liên tục nhận thông báo vào ngày nghỉ dù hệ thống hoạt động bình thường. Nếu hạ ngưỡng toàn cục xuống 1.000 để tránh nhiễu, pipeline có thể mất phần lớn lưu lượng trong giờ cao điểm mà không ai được cảnh báo.

Đây là vấn đề phổ biến trong **quan sát pipeline (pipeline observability)**: các tín hiệu như lưu lượng, độ trễ, độ mới dữ liệu, tỷ lệ null, số bản ghi lỗi hoặc thời gian chạy thay đổi tự nhiên theo giờ, ngày trong tuần, ngày lễ, chiến dịch và lịch hoạt động của nguồn. Một cảnh báo hữu ích phải phân biệt được **biến động hợp lệ** với **sự cố có tác động**.

Trong Data Engineering, việc này quan trọng với batch ingestion, streaming, điều phối tác vụ, Spark, dbt, kiểm tra chất lượng, lineage và vận hành DataOps. **Mục tiêu không phải làm số cảnh báo giảm về 0, mà là giảm thông báo không cần hành động trong khi vẫn phát hiện kịp thời sự cố thật.**

### Kết quả học tập

Sau bài học, bạn có thể:

1. Chọn đúng chỉ số và nhóm ngữ cảnh để so sánh pipeline theo giờ, ngày, mùa vụ và sự kiện kinh doanh.
2. Tính một ngưỡng động bằng trung vị, MAD hoặc phân vị lịch sử; hiểu khi nào dữ liệu nền chưa đủ tin cậy.
3. Kết hợp ngưỡng động với lịch vận hành, độ hoàn tất dữ liệu, SLO, ngưỡng tuyệt đối và trạng thái telemetry.
4. Thiết kế quy tắc chống nhiễu như thời gian chờ, xác nhận qua nhiều cửa sổ, hysteresis, gộp sự cố và điều kiện chuyển cấp.
5. Đánh giá tác động thực tế của chính sách cảnh báo, ghi phiên bản quy tắc và cải tiến qua CI/CD, DataOps và runbook.

## 2. Đo đúng tín hiệu trước khi xây cảnh báo

Cần phân biệt **metrics của hệ thống xử lý** và **metrics của dữ liệu**. Một job báo thành công không bảo đảm dữ liệu đúng; ngược lại, một cửa sổ có 0 sự kiện chưa chắc là lỗi nếu nguồn được lên lịch nghỉ.

| Tín hiệu | Cách đo | Dấu hiệu bất thường | Ngữ cảnh cần xét |
|---|---|---|---|
| **Khối lượng (volume)** | Số bản ghi/sự kiện hợp lệ trong cửa sổ | Giảm mạnh hoặc tăng đột ngột | Giờ/ngày, thị trường, sự kiện kinh doanh, cửa sổ đã hoàn tất hay chưa |
| **Độ mới (freshness)** | Tuổi của dữ liệu gần nhất hoặc thời điểm phân vùng sẵn sàng | Không có dữ liệu mới đúng hạn | Lịch nguồn, giờ hoàn tất theo SLO, thời gian được phép đến muộn |
| **Thời gian chạy** | Thời gian từ bắt đầu tới kết thúc job | Chạy lâu bất thường | Kích thước input, loại job, ngày cuối tháng, mức tài nguyên |
| **Độ trễ streaming** | Consumer lag, chênh lệch event-time/processing-time, backlog | Backlog tăng lâu hoặc chậm xử lý | Lưu lượng đầu vào, số partition, rebalance, thời gian giữ dữ liệu |
| **Chất lượng dữ liệu** | Tỷ lệ null, duplicate, lỗi schema, sai lệch đối soát | Vượt ngưỡng nghiệp vụ | Cấu trúc nguồn, phiên bản schema, quy tắc chất lượng, mẫu số |
| **Độ tin cậy điều phối** | Lần chạy lỗi, retry, tác vụ bỏ lỡ lịch | Không hoàn thành hoặc phụ thuộc bị chặn | Kỳ chạy, maintenance, dependency, sự cố upstream |
| **Sức khỏe telemetry** | Heartbeat của collector, lần nhận metric cuối | Không có số đo | Collector còn hoạt động không, có bị mất nhãn hoặc mất kết nối không |

Ví dụ một tỷ lệ null tăng từ 1% lên 3% có thể là lỗi nghiêm trọng ở cột khóa, nhưng bình thường ở trường tùy chọn mới được thêm. Không nên sử dụng cùng ngưỡng cho mọi cột, mọi dataset hoặc mọi môi trường.

### Bốn trạng thái phải phân biệt

| Trạng thái | Ý nghĩa | Quy tắc phản ứng |
|---|---|---|
| **Bình thường** | Có đủ telemetry, cửa sổ dữ liệu đã hoàn tất và giá trị nằm trong phạm vi chấp nhận | Ghi số đo, không thông báo |
| **Bất thường được xác nhận** | Có đủ dữ kiện, vi phạm ngưỡng/SLO và điều kiện cảnh báo | Tạo hoặc cập nhật sự cố |
| **Đang chờ hoàn tất** | Cửa sổ chưa đóng hoặc dữ liệu được phép đến muộn | Chờ đến mốc đánh giá, không so với baseline như thể đã hoàn tất |
| **Không quan sát được** | Collector, heartbeat hoặc nguồn metric không báo cáo | Cảnh báo về **mất khả năng quan sát**, không kết luận volume bằng 0 |

**Không có số đo** khác **có số đo bằng 0**. Nếu hệ thống giám sát ngừng nhận metric, tự điền 0 và chạy quy tắc volume sẽ tạo cảnh báo sai nguyên nhân; tệ hơn, một hệ thống mặc định điền giá trị cuối có thể che khuất sự cố mất telemetry.

## 3. Chọn mức phân đoạn và yếu tố mùa vụ

**Mùa vụ (seasonality)** là biến động lặp lại theo chu kỳ. Với pipeline dữ liệu, chu kỳ thường là giờ trong ngày, thứ trong tuần, ngày đầu/cuối tháng, kỳ trả lương, ngày lễ hoặc mùa bán hàng. Ngoài chu kỳ có thể đoán trước, còn có các sự kiện đặc biệt như chiến dịch marketing, flash sale, dừng hoạt động theo lịch hoặc sự cố bên thứ ba.

### 3.1. Thiết kế nhóm so sánh

Một baseline hợp lý nên so sánh **những cửa sổ có điều kiện tương tự**:

- **Cùng pipeline hoặc data product:** không gộp dữ liệu của hai hệ thống có mô hình nhu cầu khác nhau.
- **Cùng loại ngày:** ngày làm việc, cuối tuần, ngày lễ hoặc ngày diễn ra chiến dịch nếu có bằng chứng lưu lượng khác biệt.
- **Cùng khung giờ và múi giờ nghiệp vụ:** 09:00 thứ Hai nên so với các cửa sổ tương tự, không lấy trung bình mọi giờ trong ngày.
- **Cùng đơn vị và kích thước cửa sổ:** không so số bản ghi trong 5 phút với số trong 1 giờ.
- **Cùng phạm vi thị trường hoặc sản phẩm khi cần:** một vùng có volume nhỏ cần được đánh giá khác vùng có volume lớn.
- **Cùng giai đoạn phiên bản có ý nghĩa:** khi hệ thống đổi cách lọc, schema hoặc đếm bản ghi, cần cân nhắc xây lại baseline.

Ví dụ, một pipeline thanh toán có thể tăng mạnh vào ngày trả lương; một hệ thống bán lẻ có thể tăng dịp khuyến mãi. Calendar giúp đánh dấu **ngữ cảnh đã biết**, nhưng không nên tự động coi mọi ngày lễ là cùng một loại: một số thị trường đóng cửa, một số ngành lại đạt đỉnh giao dịch.

### 3.2. Cân bằng số nhóm và lượng dữ liệu lịch sử

Nếu tách theo pipeline × vùng × ngày trong tuần × từng 5 phút × loại chiến dịch, mỗi nhóm có thể chỉ có vài điểm dữ liệu. Baseline khi đó không đáng tin và dễ báo nhiễu. Chỉ tách chiều nào thực sự giải thích biến động và có đủ quan sát.

Một chiến lược thực tế:

1. Bắt đầu với nhóm **pipeline + loại ngày + khung giờ**.
2. Thêm vùng/nguồn nếu một nhóm lớn che khuất sự cố cục bộ và mỗi nhóm có đủ lịch sử.
3. Với nhóm ít dữ liệu, dùng baseline ở mức tổng hợp cao hơn và một ngưỡng nghiệp vụ bảo vệ; đánh dấu mức tin cậy thấp.
4. Khi có lịch đặc biệt chưa có lịch sử tương đương, dùng quy tắc riêng được phê duyệt hoặc theo dõi sát, **không tự coi dữ liệu ngày thường là chuẩn**.

Lịch sử thường phải đủ nhiều chu kỳ tương đương, chẳng hạn **8–12 tuần** cho mùa vụ theo thứ trong tuần nếu dữ liệu ổn định. Khoảng này là gợi ý thiết kế, không phải chuẩn cố định: sản phẩm mới, chiến dịch kéo dài hoặc dữ liệu biến động nhanh cần cách khác.

## 4. Tính ngưỡng động bằng thống kê bền vững

Với một nhóm cửa sổ tương đương, gọi các giá trị volume lịch sử là \(x_1, x_2, \ldots, x_n\). Một cách dễ giải thích là dùng:

- **Trung vị:** \(m = \operatorname{median}(x_1,\ldots,x_n)\), đại diện mức điển hình và ít bị kéo lệch bởi một ngày tăng đột biến.
- **MAD (Median Absolute Deviation):** \(\operatorname{MAD}=\operatorname{median}(|x_i-m|)\), đo mức dao động quanh trung vị.
- **Ước lượng độ phân tán:** \(\sigma_{\text{robust}} \approx 1.4826\times\operatorname{MAD}\), là hệ số chuẩn hóa thường dùng khi giả định phân phối gần chuẩn; không có nghĩa dữ liệu luôn tuân theo phân phối chuẩn.

Ví dụ quy tắc **phát hiện giảm volume** kết hợp hai lớp dung sai:

\[
T=\max\left(k\cdot 1.4826\cdot\operatorname{MAD},\ r\cdot m,\ a\right)
\]

\[
\text{lower\_bound}=\max(0,\ m-T)
\]

Trong đó **k** là hệ số độ nhạy, **r** là tỷ lệ lệch tối thiểu và **a** là dung sai tuyệt đối tối thiểu. Một cửa sổ đủ điều kiện được đánh dấu **ứng viên bất thường** khi volume thực tế nhỏ hơn lower_bound. Các hệ số phải hiệu chỉnh bằng dữ liệu lịch sử, hậu quả nghiệp vụ và tỷ lệ báo sai; không dùng nguyên mẫu cho mọi pipeline.

**Vì sao cần nhiều dung sai?** Nếu MAD bằng 0 vì nhiều ngày có cùng một số lượng, công thức chỉ dựa vào MAD có thể báo sự cố chỉ vì biến động rất nhỏ. Dung sai tương đối và tuyệt đối tạo biên an toàn. Ngược lại, ở pipeline có lưu lượng rất nhỏ, biên tuyệt đối có thể khiến giảm về 0 mà không vượt ngưỡng; lúc ấy phải dựa thêm vào lịch hoạt động, freshness hoặc gộp cửa sổ dài hơn.

### 4.1. Ví dụ tính tay cho khung giờ làm việc

Một cửa sổ 15 phút trong giờ làm việc có tám quan sát lịch sử tương đương:

| Quan sát | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Volume | 9.600 | 9.700 | 9.800 | 9.900 | 10.100 | 10.200 | 10.300 | 10.400 |

Trung vị là **(9.900 + 10.100)/2 = 10.000**. Các độ lệch tuyệt đối đã sắp xếp là **100, 100, 200, 200, 300, 300, 400, 400**, nên MAD = **(200 + 300)/2 = 250**.

Giả sử chọn **k = 3**, **r = 15%** và **a = 20 sự kiện**, ta có:

- \(k\times 1.4826\times MAD = 3\times1.4826\times250=1.111{,}95\).
- \(r\times m=0{,}15\times10.000=1.500\).
- \(T=\max(1.111{,}95,\ 1.500,\ 20)=1.500\).
- **lower_bound = 10.000 − 1.500 = 8.500 sự kiện**.

Nếu cửa sổ mới chỉ có **8.200 sự kiện**, đây là một **ứng viên bất thường**. Chưa vội gửi cảnh báo: phải kiểm tra nguồn đã hoàn tất kỳ dữ liệu, lịch kinh doanh có hoạt động hay không và điều kiện xác nhận qua nhiều cửa sổ.

### 4.2. So sánh với cuối tuần

Tám quan sát cuối tuần cùng khung giờ lần lượt là **1.800, 1.850, 1.900, 1.950, 2.050, 2.100, 2.150, 2.200**. Ta có:

- Trung vị **2.000**.
- Độ lệch tuyệt đối là **50, 50, 100, 100, 150, 150, 200, 200**, nên MAD = **125**.
- Dung sai lớn nhất là \(\max(3\times1.4826\times125,\ 300,\ 20)=555{,}975\).
- Ngưỡng dưới khoảng **1.444,025**.

Volume cuối tuần **1.900** là bình thường trong ví dụ. Quy tắc cố định “volume dưới 5.000” lại báo lỗi mọi cuối tuần dù luồng không có vấn đề. Tách baseline theo loại ngày giúp tránh nhiễu, còn SLO về độ mới và sức khỏe hệ thống vẫn phải theo dõi riêng.

**Lưu ý:** tám quan sát ở đây đủ để minh họa phép tính, không chứng minh đã đủ cho một hệ thống production. Cần kiểm tra tính đại diện, các mùa vụ dài hơn, độ ổn định theo thời gian và dữ liệu bị ảnh hưởng bởi incident.

### 4.3. Khi nào nên dùng phân vị thay cho MAD?

Với volume lệch nhiều, phân phối nhiều đỉnh hoặc xuất hiện những đợt spike hợp lệ, có thể dùng **phân vị thấp như P05/P10** để phát hiện giảm volume và **phân vị cao P90/P95/P99** để phát hiện latency tăng. Cần số mẫu đủ lớn và hiểu rằng phân vị từ một nhóm lịch sử rất nhỏ có thể không ổn định.

Không nên áp dụng ngay ngưỡng trung bình ± 3 độ lệch chuẩn trên tập có outlier lớn, vì trung bình và độ lệch chuẩn có thể bị chính outlier kéo lệch. Cũng không mặc định MAD luôn tốt hơn: chọn phương pháp dựa trên hành vi số liệu, số mẫu và kết quả kiểm chứng trên incident đã biết.

## 5. Điều kiện thực tế trước khi đánh giá bất thường

**Baseline chỉ có ý nghĩa nếu giá trị đang đo đại diện cho kỳ dữ liệu cần đánh giá.** Một cửa sổ mới mở hoặc dữ liệu chưa nạp hết có thể có volume thấp hợp lệ.

### 5.1. Cửa sổ phải đủ chín

Giả sử ingestion xử lý các cửa sổ **09:00–09:15** và cho phép dữ liệu đến muộn tối đa **15 phút**. Không đánh giá volume tại **09:16** như một cửa sổ đã hoàn chỉnh; chỉ thực hiện đánh giá đầy đủ ở thời điểm phù hợp, ví dụ sau **09:30**, hoặc dựa vào tín hiệu hoàn tất được nguồn xác nhận.

Cần phân biệt:

- **Thời gian sự kiện (event time):** sự kiện thực sự diễn ra lúc nào.
- **Thời gian đến (ingestion time):** hệ thống nhận sự kiện lúc nào.
- **Mốc kết thúc cửa sổ:** phạm vi kỳ dữ liệu đang đo.
- **Tín hiệu hoàn tất:** một marker/bản đối soát/số lượng nguồn hoặc điều kiện cụ thể chứng minh cửa sổ đủ dữ liệu.
- **Watermark của streaming engine:** cơ chế xử lý dữ liệu trễ theo event time; **không tự động là bằng chứng nguồn đã gửi hết mọi sự kiện**.

Nếu nguồn chưa hoàn tất nhưng chưa quá mốc SLO, trạng thái là **PENDING**. Nếu đã quá mốc cam kết mà dữ liệu chưa hoàn tất, tạo cảnh báo **FRESHNESS_BREACH** có nguyên nhân phù hợp, không im lặng chờ vô hạn rồi đánh giá volume.

### 5.2. Nguồn có được kỳ vọng phát dữ liệu không?

Nếu hệ thống đặt hàng đóng cửa theo lịch vào ngày lễ, việc không xuất hiện đơn hàng là hợp lệ. Cần một **lịch hoạt động được duy trì** hoặc tín hiệu nghiệp vụ có thẩm quyền để đánh dấu **EXPECTED_IDLE**. Tuy nhiên, khi hệ thống nguồn vẫn phải gửi heartbeat kỹ thuật, mất heartbeat trong ngày nghỉ vẫn có thể là sự cố vận hành.

Không lấy việc không có dữ liệu làm bằng chứng nguồn được phép nghỉ. Một lịch ngoại lệ phải có **phạm vi, thời gian hiệu lực, người phê duyệt và thời điểm hết hạn**; tránh dùng chế độ bảo trì vô hạn để che cảnh báo.

### 5.3. SLO và ngưỡng tuyệt đối không thể bị mùa vụ che khuất

Đặt các **hàng rào bắt buộc** độc lập với ngưỡng thống kê:

| Hàng rào | Ý nghĩa | Hành động |
|---|---|---|
| **Freshness SLO** | Dữ liệu phải sẵn sàng trước giờ cam kết, ví dụ bảng doanh thu ngày trước 08:30 | Nếu vi phạm, cảnh báo dù volume trông “bình thường” theo thống kê |
| **Source/pipeline heartbeat** | Hệ thống phải báo có hoạt động theo lịch kỹ thuật | Nếu mất tín hiệu quá hạn, cảnh báo mất khả năng quan sát hoặc sự cố nguồn |
| **Chất lượng bắt buộc** | Khóa chính không được null, schema bắt buộc, đối soát tài chính phải đạt | Chặn công bố và chuyển cấp khi vi phạm |
| **Ngưỡng nguy cấp tuyệt đối** | Ví dụ lỗi 100%, không có partition bắt buộc, backlog đe dọa retention | Không chờ nhiều cửa sổ bình thường để gửi sự cố khẩn |

Đây là điểm cân bằng: **ngưỡng động giúp phát hiện xu hướng; SLO và ràng buộc nghiệp vụ bảo vệ cam kết không thể thương lượng**.

## 6. Thiết kế thứ tự đánh giá và mức độ phản ứng

Một thứ tự hữu ích cho hệ thống cảnh báo:

~~~mermaid
flowchart TD
    A["Nhận metric và ngữ cảnh"] --> B{"Telemetry / heartbeat còn tin cậy?"}
    B -- "Không" --> C["TELEMETRY_GAP: điều tra quan sát"]
    B -- "Có" --> D{"Nguồn được kỳ vọng hoạt động?"}
    D -- "Không" --> E["EXPECTED_IDLE: vẫn kiểm tra heartbeat cần thiết"]
    D -- "Có" --> F{"Vi phạm SLO/hàng rào nguy cấp?"}
    F -- "Có" --> G["CRITICAL: định tuyến trực tiếp"]
    F -- "Không" --> H{"Cửa sổ đã đủ dữ liệu?"}
    H -- "Chưa" --> I["PENDING: chờ đến deadline"]
    H -- "Rồi" --> J{"Baseline đủ lịch sử?"}
    J -- "Không" --> K["FALLBACK: kiểm tra SLO và ngưỡng nghiệp vụ"]
    J -- "Có" --> L{"Vượt ngưỡng động?"}
    L -- "Không" --> M["OK: lưu số đo"]
    L -- "Có" --> N["CANDIDATE: xét persistence và tác động"]
    N --> O["ALERT khi đạt điều kiện xác nhận"]
~~~

Thứ tự trên là **một mẫu thiết kế**, cần điều chỉnh cho từng loại chỉ số. Ví dụ pipeline cố định giờ hoàn thành có thể kiểm tra deadline sớm ngay cả khi nguồn báo đang nghỉ bất thường. Điều quan trọng là **không dùng một điều kiện suppress chung để tắt luôn cảnh báo nguy cấp**.

### 6.1. Dùng nhiều cửa sổ để loại dao động ngắn

Với tín hiệu tương đối ít rủi ro, có thể yêu cầu:

- **Mở sự cố:** hai cửa sổ đã hoàn tất liên tiếp có volume dưới ngưỡng dưới tương ứng, hoặc 3 trong 4 cửa sổ theo chính sách đã thử nghiệm.
- **Đóng sự cố:** ba cửa sổ liên tiếp phục hồi trên ngưỡng thoát riêng, ví dụ trên **90% baseline**, trong khi ngưỡng vào là dưới **85% baseline**.
- **Nguy cấp:** vi phạm SLO, mất nguồn quan trọng hoặc hỏng kiểm tra bắt buộc được báo ngay theo quy định, không bắt buộc chờ hai cửa sổ.

Hai ngưỡng **mở** và **đóng** khác nhau tạo **hysteresis**, tránh trạng thái cảnh báo bật/tắt liên tục khi chỉ số dao động gần ranh giới. Với phân đoạn có giá trị kỳ vọng thấp, có thể dùng khoảng đo dài hơn thay vì ép điều kiện tương đối cho từng cửa sổ ngắn.

### 6.2. Gộp và định tuyến cảnh báo

Một lỗi ingestion có thể làm trễ hàng chục bảng silver/gold. Nếu mỗi bảng gửi một trang riêng, nhóm trực bị ngập thông báo:

1. Xác định **fingerprint** của sự cố từ pipeline, loại lỗi, nguồn và phạm vi; giới hạn nhãn để không tạo cardinality quá lớn.
2. Gộp những cảnh báo có chung nguyên nhân rõ ràng, giữ **danh sách tài sản bị ảnh hưởng** và mức độ nghiêm trọng cao nhất.
3. Chỉ gửi thêm thông báo khi mức ảnh hưởng tăng, qua mốc SLO hoặc có diễn biến cần hành động; các số đo còn lại cập nhật incident đang mở.
4. Dùng **deduplication**, **cooldown** và chính sách chuyển cấp có thời hạn, nhưng vẫn ghi nhận các vi phạm trong hệ thống để không mất bằng chứng.
5. Phân định Owner/Support Contact của nguồn, pipeline và sản phẩm downstream; gắn link tới runbook và lineage.

**Giảm số thông báo gửi đi không đồng nghĩa bỏ ghi nhận sự kiện.** Có thể lưu mọi tín hiệu và thay đổi trạng thái, trong khi chỉ thông báo sự cố có người nhận và việc cần làm.

## 7. Quy tắc đánh giá minh họa bằng Python

Hàm dưới đây chỉ mô phỏng **đánh giá một cửa sổ volume** đã có metadata từ nguồn và DataOps. Nó không tự kết nối Spark, dbt, alert manager hoặc ticketing; cũng chưa thực hiện việc đếm hai cửa sổ liên tiếp.

~~~python
from datetime import datetime, timedelta
from statistics import median


def evaluate_volume(
    observed_count: int,
    comparable_history: list[int],
    now: datetime,
    window_end: datetime,
    expected_open: bool,
    heartbeat_ok: bool,
    source_complete: bool,
) -> dict:
    """Đánh giá một cửa sổ, trả trạng thái và lý do."""
    if not heartbeat_ok:
        return {"state": "TELEMETRY_GAP", "reason": "Thiếu heartbeat"}

    if not expected_open:
        return {"state": "EXPECTED_IDLE", "reason": "Lịch nguồn nghỉ"}

    deadline = window_end + timedelta(minutes=30)
    if not source_complete:
        if now < deadline:
            return {"state": "PENDING", "reason": "Nguồn chưa hoàn tất"}
        return {
            "state": "FRESHNESS_BREACH",
            "reason": "Quá deadline nhưng chưa hoàn tất cửa sổ",
        }

    if len(comparable_history) < 8:
        return {
            "state": "NO_BASELINE",
            "reason": "Không đủ lịch sử tương đương",
        }

    center = median(comparable_history)
    mad = median(abs(value - center) for value in comparable_history)
    tolerance = max(3 * 1.4826 * mad, 0.15 * center, 20)
    lower_bound = max(0, center - tolerance)

    if observed_count < lower_bound:
        return {
            "state": "CANDIDATE_DROP",
            "baseline": center,
            "lower_bound": lower_bound,
        }

    return {
        "state": "OK",
        "baseline": center,
        "lower_bound": lower_bound,
    }
~~~

Giả định: **now** và **window_end** là datetime tương thích cùng múi giờ; **source_complete** là tín hiệu đã được xác thực theo hợp đồng nguồn, **không phải** chỉ việc engine tăng watermark. Lịch nguồn và heartbeat được tính bởi hệ thống bên ngoài. **30 phút** là deadline ví dụ; khi triển khai phải dùng SLO theo asset, không hard-code.

Hàm còn thiếu nhiều chức năng cần có trong production: kiểm tra số âm/bản ghi trùng, missing hoặc NaN, lấy lịch sử theo nhóm, loại incident khỏi tập huấn luyện, tính trạng thái qua nhiều cửa sổ, ngưỡng chất lượng bắt buộc, routing, cảnh báo thiếu metric và quản lý phiên bản quy tắc. Với lưu lượng rất thấp, cần ngưỡng nghiệp vụ khác để tránh **lower_bound = 0** làm mất tín hiệu giảm volume.

### 7.1. Cấu hình quy tắc tách khỏi mã

Một cấu hình **giả định, trung lập công cụ** có thể mô tả policy:

~~~yaml
rule_id: orders-volume-seasonal-v1
asset_id: lakehouse.silver.orders_clean
metric: accepted_events_per_15m
window_minutes: 15
calendar:
  timezone: Asia/Ho_Chi_Minh
  dimensions: [day_type, quarter_hour_slot, region]
  closed_calendar_ref: operations/approved-source-calendar
baseline:
  lookback_weeks: 12
  min_peer_samples: 8
  statistic: median_mad
  mad_multiplier: 3
  min_relative_tolerance: 0.15
  min_absolute_tolerance: 20
gating:
  require_source_completion: true
  evaluate_after_minutes: 30
  require_telemetry_health: true
notification:
  open_after_consecutive_mature_windows: 2
  resolve_after_consecutive_healthy_windows: 3
  severity: warning
  route: data-platform-oncall
critical_guardrails:
  freshness_slo_ref: slo/orders-ingestion
  quality_policy_ref: quality/orders
~~~

Đây **không phải file YAML hợp lệ cho một hệ thống cảnh báo cụ thể** nếu chưa có thành phần tích hợp đọc các khóa trên. Muốn vận hành, phải ánh xạ sang rule engine, nguồn metric, lịch nghiệp vụ và hệ thống thông báo thực tế; kiểm chứng các tên metric, đơn vị, nhóm và quyền của người nhận.

### 7.2. Không huấn luyện baseline bằng chính lỗi đang phát hiện

Dữ liệu lịch sử dùng làm baseline cần:

- Chỉ lấy **cửa sổ đã hoàn tất**, có metric tin cậy và cùng cấu hình đếm.
- Loại hoặc đánh dấu các khoảng **incident xác nhận**, đợt backfill, bảo trì hoặc outage làm lệch số liệu nền.
- Không dùng dữ liệu tương lai để tính ngưỡng cho một cửa sổ trong quá khứ khi kiểm tra hiệu năng (tránh **data leakage**).
- Có phiên bản baseline và thời điểm được tạo; khi xử lý lại lịch sử, phải truy được **rule version** và **baseline version** đã áp dụng lúc đó.
- Theo dõi **concept drift**: mức volume thay đổi bền vững do sản phẩm phát triển, khách hàng tăng, lịch vận hành đổi hoặc schema thay đổi.

Một pipeline dần giảm lưu lượng trong vài tuần có thể khiến baseline tự giảm theo và “bình thường hóa” sự cố. Nên theo dõi thêm **độ lệch dài hạn so với kỳ vọng nghiệp vụ**, cảnh báo trend hoặc mục tiêu số liệu độc lập. Việc loại incident khỏi baseline phải có lịch sử phê duyệt, không tùy ý gắn nhãn để làm đẹp tỷ lệ cảnh báo.

## 8. Từ metric đến cảnh báo có thể hành động

Một bản ghi quan sát nên chứa đủ thông tin để người trực hiểu **vì sao quy tắc đưa ra quyết định**.

| Trường | Ví dụ | Mục đích |
|---|---|---|
| **asset_id / pipeline_id** | lakehouse.silver.orders_clean / orders-ingestion | Xác định đối tượng bị ảnh hưởng |
| **window_start / window_end** | 09:00 / 09:15, Asia/Ho_Chi_Minh | Nêu chính xác kỳ số liệu |
| **observed / baseline / bound** | 8.200 / 10.000 / 8.500 | Giải thích độ lệch và ngưỡng |
| **baseline_version / rule_version** | baseline-2026-w50 / orders-volume-v1 | Truy vết phương pháp đã áp dụng |
| **calendar_context** | business_day, slot-09:00 | Biết ngữ cảnh so sánh |
| **source_complete / telemetry_ok** | true / true | Chứng minh số liệu đủ điều kiện đánh giá |
| **run_id / deployment_id** | run-0715 / release-42 | Đối chiếu thay đổi pipeline gần nhất |
| **state / severity / reason** | CANDIDATE_DROP / warning / below seasonal bound | Phân biệt phát hiện và incident |
| **owner / runbook / lineage_ref** | Data Engineering / runbook/orders-volume / catalog | Rút ngắn thời gian tìm đúng người và kiểm tra nguồn |

Thông báo gửi nhóm trực nên có **điều cần làm ngay**, ví dụ: “Hai cửa sổ 15 phút đã hoàn tất đều thấp hơn baseline giờ làm việc; kiểm tra source lag, bản deploy mới và chất lượng nguồn.” Tránh ghi payload khách hàng, số điện thoại, thông tin định danh hay token vào nhãn/alert body.

### 8.1. Khi nào cần cảnh báo ngay, khi nào chỉ ghi nhận?

| Tình huống | Quyết định tham khảo | Lý do |
|---|---|---|
| Volume giảm 12% trong một cửa sổ, nguồn hoàn tất, baseline dao động 15% | Ghi nhận, chưa báo | Biến động còn trong biên chấp nhận |
| Volume thấp hơn ngưỡng hai cửa sổ liên tiếp, nguồn đầy đủ và có tác động downstream | Cảnh báo warning, gắn người xử lý | Đã vượt ngưỡng động và có persistence |
| Nguồn chưa nạp xong nhưng còn trong thời gian cho phép | PENDING, không dùng volume tạm làm bằng chứng | Cửa sổ chưa hoàn tất |
| Đã quá freshness SLO | Cảnh báo theo mức ảnh hưởng, dù baseline volume bình thường | Vi phạm cam kết vận hành |
| Ngày nghỉ được phê duyệt, không có giao dịch, heartbeat kỹ thuật bình thường | EXPECTED_IDLE | Không có dữ liệu là hành vi dự kiến |
| Không có metric do collector ngừng gửi | TELEMETRY_GAP theo chính sách health | Không biết pipeline thực sự có bao nhiêu sự kiện |
| Kiểm thử đối soát tài chính thất bại | Chặn công bố và chuyển đúng Owner/Steward | Đây là vi phạm chất lượng bắt buộc, không chỉ là biến động thống kê |

## 9. Đánh giá hiệu quả: ít cảnh báo hơn nhưng vẫn thấy sự cố

Không thể đánh giá một chính sách mới chỉ bằng số lượng thông báo giảm. Cần đối chiếu với **incident được xác nhận**, ảnh hưởng nghiệp vụ và thời gian phát hiện.

| Chỉ số | Cách hiểu | Cảnh báo về cách diễn giải |
|---|---|---|
| **Precision** | Tỷ lệ cảnh báo tương ứng với sự cố có hành động cần thiết | Cao hơn có thể do hệ thống đã bỏ qua sự cố nhỏ; cần xem cả recall |
| **Recall** | Tỷ lệ sự cố thực tế được hệ thống phát hiện | Cần bộ sự cố được gắn nhãn, bao gồm sự cố không sinh cảnh báo |
| **False alerts / tuần** | Số thông báo không cần hành động được xác nhận | Phải phân biệt noise do detector với spam do routing/dedup |
| **Time to detect** | Thời gian từ lúc xảy ra sự cố tới lúc detector phát hiện | Cửa sổ chờ quá dài có thể khiến phát hiện chậm |
| **Time to acknowledge / resolve** | Thời gian nhận và xử lý sự cố | Còn chịu ảnh hưởng quy trình trực và độ rõ runbook |
| **Alert pages per incident** | Số lần làm phiền nhóm trực cho cùng một vấn đề | Hữu ích để đánh giá gộp và chống trùng |
| **SLO breach missed** | Số lần vi phạm cam kết không được thông báo kịp | Nguy cơ chính khi suppress hoặc xây baseline sai |

Công thức minh họa:

\[
\text{Precision}=\frac{TP}{TP+FP},\qquad
\text{Recall}=\frac{TP}{TP+FN}
\]

Với **TP** là phát hiện đúng, **FP** là cảnh báo sai và **FN** là sự cố bị bỏ sót. Nếu không có dữ liệu về FN, không thể kết luận hệ thống tốt hơn chỉ vì ít thông báo hơn.

### 9.1. Cách triển khai chính sách mới an toàn

1. **Thu thập lịch sử:** ít nhất các chu kỳ cần so sánh, gồm cả lỗi đã xác nhận, ngày nghỉ, chiến dịch và giai đoạn thay đổi schema.
2. **Chạy lại trên lịch sử (backtest):** tạo baseline chỉ từ dữ liệu có sẵn trước mỗi thời điểm; đo FP, FN và time to detect.
3. **Chạy song song (shadow mode):** tính ngưỡng mới nhưng chưa dùng để tắt quy tắc hiện hành; so sánh với cảnh báo thực tế.
4. **Triển khai có giới hạn:** bắt đầu với tập pipeline không quá trọng yếu hoặc severity warning; giữ SLO/guardrail nguy cấp.
5. **Review cùng on-call và Data Owner:** kiểm tra các cảnh báo bỏ đi có thực sự không cần hành động và độ trễ phát hiện có chấp nhận được không.
6. **Theo dõi và cải tiến:** ghi version của rule, baseline, lịch ngoại lệ và liên kết pull request/ADR nếu thay đổi cách đánh giá quan trọng.

Không tự động thay mọi ngưỡng cố định bằng thuật toán chỉ vì công cụ có tính năng anomaly detection. Với kiểm tra ràng buộc bắt buộc như duplicate key hay chất lượng tài chính, một ngưỡng nghiệp vụ tuyệt đối vẫn có giá trị hơn mô hình thống kê.

## 10. Runbook khi nhận cảnh báo volume bất thường

Một cảnh báo hiệu quả phải chỉ tới hành động có thể thực hiện. Quy trình điều tra tham khảo:

1. **Xác định điều kiện cảnh báo:** kiểm tra kỳ dữ liệu, múi giờ, baseline, rule version, ngưỡng, lịch hoạt động và trạng thái hoàn tất.
2. **Kiểm tra nguồn:** số sự kiện phát sinh ở hệ thống nguồn, trạng thái connector/CDC, source heartbeat, độ trễ upstream, thông báo maintenance hoặc thay đổi lịch kinh doanh.
3. **Kiểm tra luồng xử lý:** Spark job, orchestration, consumer lag, checkpoint, retry, backfill, thời gian chạy và deployment/config gần đây.
4. **Đối chiếu dữ liệu ở các lớp:** raw/bronze được phép, silver và gold; dùng lineage để xác định mất mát ở bước nào. Không chép dữ liệu nhạy cảm vào ticket.
5. **Kiểm tra chất lượng:** điều kiện lọc, schema drift, duplicate, null, data contract, thời điểm nạp và kết quả dbt test/đối soát.
6. **Phân loại và xử lý:** nguồn có biến động kinh doanh hợp lệ, nguồn lỗi, ingestion trễ, filter sai, dữ liệu đến muộn hoặc collector lỗi.
7. **Xác nhận phục hồi:** dữ liệu đã đúng, đủ, kịp hoặc có ngoại lệ được phê duyệt; các cửa sổ kế tiếp ổn định; incident được đóng với bằng chứng.
8. **Cập nhật chính sách:** nếu cảnh báo là nhiễu do lịch đã biết, điều chỉnh calendar/baseline có review. Nếu phát hiện sai logic, bổ sung kiểm thử và sửa pipeline.

### Phân biệt ba lỗi dễ nhầm

| Triệu chứng | Kiểm tra ưu tiên | Hướng xử lý |
|---|---|---|
| Event count giảm nhưng heartbeat nguồn khỏe, số đơn nguồn cũng giảm | Lịch kinh doanh, chiến dịch kết thúc, ngày nghỉ, thay đổi hợp lệ | Xác nhận với Owner; cập nhật context nếu có bằng chứng |
| Event count giảm ở silver, nguồn vẫn phát bình thường | CDC lag, filter/schema mapping, Spark exception, DLQ | Điều tra ingestion/transform; backfill theo runbook có kiểm soát |
| Metric mất hẳn cùng lúc collector lỗi | Health của metric collector, cấu hình scrape, network, thay đổi nhãn | Phục hồi observability, không kết luận là 0 sự kiện |

Không chạy backfill hoặc xóa checkpoint chỉ vì một cảnh báo volume. Trước mọi thao tác ghi dữ liệu, xác minh idempotency, phạm vi partition, khả năng tạo trùng, dữ liệu đến muộn và quyền phê duyệt.

## 11. Bài thực hành: xây ngưỡng cho ingestion theo giờ/ngày

### Dữ kiện bài toán

Một pipeline **orders_ingestion** nhận sự kiện từ ứng dụng bán hàng, chạy theo cửa sổ **15 phút**, lưu vào tầng silver của lakehouse và phục vụ mô hình doanh thu ngày trong dbt. Mỗi cửa sổ được đánh giá sau khi nguồn xác nhận hoàn tất. Nhóm DataOps đang dùng ngưỡng cố định **dưới 5.000 sự kiện/cửa sổ** và bị báo sai vào cuối tuần.

Tập lịch sử minh họa cho hai loại cửa sổ:

| Quan sát | Ngày làm việc, 09:00 | Cuối tuần, 09:00 |
|---|---:|---:|
| 1 | 9.600 | 1.800 |
| 2 | 9.700 | 1.850 |
| 3 | 9.800 | 1.900 |
| 4 | 9.900 | 1.950 |
| 5 | 10.100 | 2.050 |
| 6 | 10.200 | 2.100 |
| 7 | 10.300 | 2.150 |
| 8 | 10.400 | 2.200 |

Sử dụng ngưỡng dưới:

\[
\max\left(0,\ m-\max(3\times1.4826\times MAD,\ 0{,}15\times m,\ 20)\right)
\]

Các tình huống mới:

| Cửa sổ | Giá trị | Ngữ cảnh |
|---|---:|---|
| **A – Thứ Ba 09:00** | 8.200 | Chưa nhận marker hoàn tất; vẫn trong deadline cho phép; heartbeat bình thường |
| **B – Thứ Ba 09:00 sau khi hoàn tất** | 8.200 | Marker hoàn tất đã tới, heartbeat bình thường |
| **C – Thứ Ba 09:15** | 8.100 | Marker hoàn tất, heartbeat bình thường; giả sử baseline và giới hạn tương đương cửa sổ 09:00 |
| **D – Chủ nhật 09:00** | 1.900 | Cửa sổ hoàn tất, nguồn hoạt động bình thường |
| **E – Ngày nghỉ có lịch đóng cửa** | 0 | Lịch nghỉ đã được phê duyệt, heartbeat kỹ thuật bình thường |
| **F – Ngày làm việc, collector mất heartbeat** | Không có số đo | Không xác định được volume thực tế |

Giả định chính sách: cảnh báo **warning** cần hai cửa sổ hoàn tất liên tiếp vượt ngưỡng; freshness SLO và mất khả năng quan sát có quy tắc xử lý độc lập. Phạm vi lịch sử được giả định đủ điều kiện chỉ để làm phép tính bài tập.

### Yêu cầu

1. Tính **trung vị, MAD, dung sai và ngưỡng dưới** cho hai loại ngày; giải thích vì sao ngưỡng cố định 5.000 gây nhiễu.
2. Quyết định trạng thái phù hợp với A–F: **PENDING**, **CANDIDATE_DROP**, **ALERT**, **OK**, **EXPECTED_IDLE** hoặc **TELEMETRY_GAP**; nêu lý do.
3. Nếu cả B và C đều bất thường, quy tắc nào giúp gộp thành **một sự cố** thay vì hai lần làm phiền nhóm trực?
4. Hãy nêu ba chỉ số để chứng minh chính sách mới tốt hơn, trong đó ít nhất một chỉ số kiểm tra nguy cơ **bỏ sót sự cố**.
5. Nếu nguồn có chiến dịch flash sale làm lưu lượng tăng gấp ba, cần làm gì với calendar, baseline và chính sách review trước khi áp dụng?

### Gợi ý tự đối chiếu sau khi tự làm

**1.** Với ngày làm việc, trung vị **10.000**, MAD **250**, dung sai **1.500** nên ngưỡng dưới **8.500**. Với cuối tuần, trung vị **2.000**, MAD **125**, dung sai **555,975** nên ngưỡng dưới khoảng **1.444,025**. Ngưỡng cố định 5.000 cảnh báo sai mọi cuối tuần trong ví dụ.

**2.** A = **PENDING** vì dữ liệu chưa đủ điều kiện đánh giá. B = **CANDIDATE_DROP** vì 8.200 dưới 8.500 nhưng mới là một cửa sổ đủ điều kiện. C = **ALERT** khi 8.100 tiếp tục thấp và hai cửa sổ đã xác nhận liên tiếp theo giả định. D = **OK** vì 1.900 trên ngưỡng cuối tuần. E = **EXPECTED_IDLE** theo lịch nguồn được phê duyệt. F = **TELEMETRY_GAP**, cần điều tra collector/nguồn metric; không coi là volume = 0.

**3.** Gộp B và C bằng fingerprint từ **pipeline + loại vấn đề + phạm vi**, cập nhật cùng incident; chỉ thông báo lại khi mức ảnh hưởng thay đổi hoặc tới mốc chuyển cấp.

**4.** Có thể đo **false alerts/tuần**, **precision**, **recall**, **time to detect** và **số SLO breach không được thông báo**. Không thể kết luận chỉ từ số cảnh báo gửi đi.

**5.** Đánh dấu chiến dịch như ngữ cảnh có thời hạn, được nghiệp vụ xác nhận; nếu thiếu lịch sử tương đương thì dùng ngưỡng kinh doanh và health/SLO độc lập, quan sát sát sao. Không tự trộn ba ngày flash sale vào baseline ngày thường hoặc tự suppress mọi cảnh báo trong chiến dịch.

## 12. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Một ngưỡng cố định cho mọi giờ, mọi ngày | Nhiều false alert hoặc bỏ sót lỗi giờ cao điểm | Phân nhóm theo ngữ cảnh có ý nghĩa và đủ lịch sử |
| So sánh cửa sổ đang nạp với lịch sử đã hoàn tất | Báo giảm volume vì dữ liệu chưa tới đủ | Có maturity gate và freshness SLO riêng |
| Coi không có metric bằng 0 | Chẩn đoán sai khi collector ngừng hoạt động | Theo dõi heartbeat/telemetry riêng |
| Cho rằng ngày nghỉ luôn có volume 0 | Bỏ qua mô hình kinh doanh hoạt động mạnh ngày lễ | Dùng lịch thật và kiểm tra theo thị trường/sản phẩm |
| Tính baseline bằng cả incident cũ | Hợp thức hóa những kỳ dữ liệu lỗi | Gắn nhãn sự cố, quản lý lịch sử và baseline version |
| Tách quá nhiều chiều trong baseline | Thiếu mẫu, ngưỡng dao động mạnh | Có min sample và fallback có giải thích |
| Giảm số alert bằng cách suppress toàn bộ | Mất luôn cảnh báo SLO/quality quan trọng | Tách detector, gộp thông báo và bảo toàn guardrail |
| Đòi hai cửa sổ cho mọi loại sự cố | Phát hiện chậm lỗi nghiêm trọng | Critical guardrail có quy tắc báo ngay |
| Đóng/mở sự cố cùng một ngưỡng | Trạng thái giật liên tục | Hysteresis và số cửa sổ phục hồi |
| Auto-retrain liên tục khi volume giảm | Baseline trượt theo sự cố kéo dài | Theo dõi drift dài hạn và tham chiếu mục tiêu nghiệp vụ |
| Không ghi version của rule và baseline | Không giải thích được vì sao hôm trước alert, hôm sau không | Lưu rule version, baseline version, nguồn lịch và dấu vết thay đổi |
| Chỉ đo số thông báo giảm | Dễ bỏ sót incident thật mà không biết | Backtest với TP, FP, FN và time to detect |

## 13. Checklist triển khai trong DataOps

- [ ] Mỗi cảnh báo có **asset ID, Owner/Support Contact, mức độ ảnh hưởng và runbook** rõ ràng.
- [ ] Tín hiệu volume, freshness, quality và telemetry được phân biệt về mục đích.
- [ ] Metric có **múi giờ, đơn vị, độ dài cửa sổ, thời điểm đo** và ngữ cảnh nguồn nhất quán.
- [ ] Baseline chỉ dùng **các cửa sổ lịch sử đủ dữ liệu**, cùng loại ngày/khung giờ phù hợp.
- [ ] Có **minimum sample, fallback**, xử lý ngày lễ và chiến dịch có thời hạn.
- [ ] Hệ thống không nhầm **dữ liệu chưa hoàn tất**, **số 0 hợp lệ** và **thiếu telemetry**.
- [ ] Freshness SLO và các ràng buộc chất lượng bắt buộc vẫn có cảnh báo độc lập.
- [ ] Cảnh báo động dùng **persistence/hysteresis** theo mức rủi ro, không áp dụng chậm trễ cho critical guardrail.
- [ ] Có **dedup/grouping/routing** và cơ chế cập nhật incident thay vì tạo nhiều trang cho cùng một lỗi.
- [ ] Quy tắc và baseline có **version, lịch sử review, liên kết deployment** và khả năng backtest.
- [ ] Đã thử trên incident lịch sử và shadow mode, đo **precision, recall, FP/FN và độ trễ phát hiện**.
- [ ] Khi cấu trúc nguồn, lịch, khối lượng hoặc mô hình dữ liệu thay đổi, policy được **đánh giá lại**.

**Điểm cốt lõi:** ngưỡng theo mùa vụ giúp nhận biết mức biến động bình thường; điều kiện vận hành cho biết **có nên đánh giá tín hiệu lúc này không**; SLO và ràng buộc nghiệp vụ giữ lại các cảnh báo không được phép bỏ qua. Khi kết hợp ba lớp đó với xác nhận qua thời gian, gộp sự cố và kiểm chứng hậu triển khai, Data Engineering có thể giảm cảnh báo nhiễu mà vẫn bảo vệ chất lượng và độ tin cậy của pipeline.
