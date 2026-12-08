# Thiết kế cho màn hình nhỏ, bàn điều hành và chế độ trình chiếu

## 1. Vì sao một dashboard không thể tối ưu cho mọi màn hình?

Một dashboard Grafana có thể được mở trên điện thoại khi kỹ sư nhận cảnh báo, trên màn hình lớn của trung tâm vận hành (NOC/SOC), hoặc trong một cuộc họp báo cáo sự cố. Ba tình huống này cùng sử dụng metrics, logs và traces nhưng **khác hoàn toàn về khoảng cách xem, thời gian chú ý và hành động tiếp theo**.

- **Điện thoại hoặc màn hình hẹp:** một người xem gần, có thể tương tác bằng cảm ứng, thường cần trả lời một câu hỏi khẩn cấp và mở chi tiết sau.
- **Bàn điều hành / màn hình treo tường:** nhiều người đứng hoặc ngồi xa cùng quan sát, gần như không tương tác; cần nhận biết trạng thái bất thường trong vài giây.
- **Chế độ trình chiếu:** người trình bày dẫn khán giả qua một diễn giải có thứ tự, cần số liệu dễ hiểu, thông điệp rõ và bối cảnh thời gian nhất quán.

Không nên lấy dashboard nhiều cột được tối ưu cho desktop rồi chỉ mở chế độ toàn màn hình và xem đó là một thiết kế tốt cho TV. Ngược lại, một wallboard chỉ có các ô trạng thái lớn không đủ để điều tra chi tiết log, trace hoặc sự phân bố latency trên điện thoại.

Trong chương **Thiết kế giao diện** của mô-đun `OBSERVABILITY_VISUALIZATION_GRAFANA`, người học thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để điều tra sự cố hệ thống. Bài học này tập trung vào **việc chuyển cùng mục tiêu quan sát thành các bố cục đúng ngữ cảnh hiển thị**, không đổi nghĩa dữ liệu chỉ để làm biểu đồ trông đẹp.

### 1.1. Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt mục tiêu sử dụng **mobile**, **bàn điều hành** và **trình chiếu**.
2. Thiết kế thứ bậc thông tin theo câu hỏi vận hành và khoảng cách quan sát.
3. Sắp xếp panels, rows, variables, legends, tables và links để nội dung vẫn đọc được trên màn hình hẹp.
4. Tạo wallboard với tín hiệu lỗi/độ trễ/traffic, kiểm tra độ tươi dữ liệu và trạng thái không xác định.
5. Chuẩn bị dashboard để chạy **kiosk/fullscreen** và **playlist** khi phiên bản Grafana hỗ trợ.
6. Hiểu khác biệt giữa thời gian truy vấn, khoảng refresh, browser refresh và thời gian lưu dữ liệu.
7. Chọn visualization phù hợp metrics, logs, traces và tránh nhồi raw logs/traces vào màn hình treo tường.
8. Kiểm soát chi phí truy vấn, số lượng series, panel load và hiệu năng khi trình chiếu liên tục.
9. Đảm bảo độ tương phản, ngôn ngữ, đơn vị, tính dễ tiếp cận, bảo mật và quyền xem.
10. Kiểm tra trên thiết bị thật và xây dựng tiêu chí nghiệm thu cho ba tình huống.

> **Nguyên tắc cốt lõi:** Tối ưu thiết kế theo **quyết định mà người xem cần đưa ra**, chứ không theo số pixel hay số panel có thể nhét vào màn hình.

## 2. Phân loại ba ngữ cảnh sử dụng

| Tiêu chí | Màn hình nhỏ | Bàn điều hành / NOC | Chế độ trình chiếu |
|---|---|---|---|
| Người xem | Một kỹ sư đang xử lý sự cố | Nhiều người trực, nhiều vị trí | Người thuyết trình và khán giả |
| Khoảng cách | Gần, trong tầm tay | Thường xa vài mét | Có thể xa, phụ thuộc phòng họp |
| Thiết bị | Điện thoại, tablet nhỏ, cửa sổ laptop hẹp | TV, màn hình ghép, kiosk, máy trạm treo tường | Máy chiếu, TV phòng họp, chia sẻ màn hình |
| Tương tác | Chạm, cuộn, mở drilldown | Rất ít, theo dõi liên tục | Điều hướng theo câu chuyện của người nói |
| Thời gian đọc | Vài giây đến vài phút | Nhìn lướt lặp lại, 1–5 giây cho trạng thái | Theo nhịp trình bày |
| Ưu tiên | Đúng câu hỏi, thao tác ít | Trạng thái tổng thể, bất thường, dữ liệu mới | Thông điệp, bối cảnh, so sánh |
| Nội dung phù hợp | Stat, xu hướng quan trọng, danh sách ngắn, links | SLI, trạng thái theo service, traffic, latency, freshness | 1–3 biểu đồ trọng tâm theo chủ đề |
| Nội dung không phù hợp | Bảng 30 cột, legend quá dài | Tràn ngập raw logs, truy vấn Explore tương tác | Live stream không kiểm soát, bảng chữ quá nhỏ |
| Quản lý thời gian | Time picker cần dễ hiểu | Relative range + refresh hợp lý | Absolute range/snapshot khi cần tính nhất quán |
| Rủi ro | Ngón tay thao tác khó, cắt chữ | Dữ liệu cũ bị hiểu là “hệ thống khỏe” | Số liệu thay đổi giữa hai lần chiếu |

Đây là những xu hướng thiết kế, không phải luật tuyệt đối. Tablet dùng để trực tại bàn có thể cần tương tác giống desktop; màn hình NOC riêng cho một nhóm chuyên môn có thể hiển thị thêm chi tiết. Phải xác định **người xem, hành động và môi trường thật**.

### 2.1. Ba câu hỏi mở đầu

Trước khi thiết kế, ghi lại:

1. **Ai xem?** SRE/on-call, incident commander, người quản trị nền tảng, quản lý sản phẩm hay người chưa quen thuật ngữ?
2. **Cần biết gì trong vài giây đầu?** “Có lỗi tăng không?”, “Service nào bị ảnh hưởng?”, “Đã hồi phục sau rollout chưa?”.
3. **Có thể làm gì sau khi thấy bất thường?** Chạm để mở Explore, thông báo người trực, chuyển sang dashboard khác, hoặc tạm dừng trình chiếu để giải thích.

### 2.2. Ba mức chi tiết

Một mô hình hữu ích:

- **Tổng quan (glance):** trạng thái, mức độ ảnh hưởng, thời điểm cập nhật;
- **Phân rã (diagnose):** service, route, pod, region, phân vị latency, traffic;
- **Điều tra (investigate):** logs, trace details, exemplars, annotations và runbooks.

Không bắt buộc đặt cả ba mức trên cùng một màn hình. Wallboard ưu tiên tổng quan; điện thoại ưu tiên tổng quan kèm đường dẫn một chạm sang phân rã; desktop/Explore giữ phần điều tra chuyên sâu.

```mermaid
flowchart TD
    A[Triệu chứng<br/>Lỗi, latency, độ tươi dữ liệu]
    B[Phạm vi<br/>Service, route, pod, region]
    C[Bằng chứng<br/>Logs, traces, exemplars]
    D[Hành động<br/>Runbook, xác minh hồi phục]
    A --> B --> C --> D
    E[Màn hình nhỏ<br/>A + link sang B/C] -.-> A
    F[Bàn điều hành<br/>A + vài thành phần B] -.-> A
    G[Trình chiếu<br/>A rồi B/C theo câu chuyện] -.-> A
```

## 3. Thiết kế từ câu hỏi thay vì từ số lượng panel

Một dashboard giao dịch checkout có thể dùng các câu hỏi:

1. **Tỷ lệ HTTP 5xx có vượt mục tiêu?**
2. **p95 latency có tăng?**
3. **Có bao nhiêu yêu cầu/giây, traffic tăng hay giảm?**
4. **Dịch vụ/route nào chịu ảnh hưởng chính?**
5. **Dữ liệu mới nhất đã được cập nhật chưa?**
6. **Có log/trace nào cần điều tra tiếp?**

Trên mỗi thiết bị, **câu hỏi không đổi**, nhưng cách trình bày và mức chi tiết được thay đổi.

| Câu hỏi | Mobile | Wallboard | Trình chiếu |
|---|---|---|---|
| Tỷ lệ 5xx | Stat + xu hướng ngắn | Ô trạng thái lớn + time series | Biểu đồ trước/sau thay đổi |
| p95 latency | Stat/line có đơn vị rõ | Time series và ngưỡng nổi bật | Xu hướng chính cùng annotation deploy |
| Traffic | Line đơn giản | Line để diễn giải tỉ lệ lỗi | Một biểu đồ bối cảnh lưu lượng |
| Service ảnh hưởng | Bảng ngắn 3–5 hàng + link | Top 5 hoặc nhóm dịch vụ trọng yếu | Bar chart xếp theo tác động |
| Freshness | Timestamp/last sample | Mốc cập nhật + trạng thái rõ | Ghi thời điểm lấy snapshot |
| Logs/traces | Nút mở Explore | Số đếm tóm tắt + runbook | Một ví dụ cụ thể đã chọn |

### 3.1. Thứ bậc thị giác

Người trực nên nhìn thấy theo thứ tự: **trạng thái và quy mô ảnh hưởng → xu hướng → chi tiết**. Khi quá nhiều panel cùng kích thước, người xem phải tự xác định cái nào quan trọng.

Có thể phân tầng:

- Vùng trên: 2–4 KPIs/SLIs quyết định;
- Vùng giữa: xu hướng lưu lượng, lỗi và latency;
- Vùng dưới: breakdown theo service/route/pod và links điều tra.

Không có con số “4 KPIs” tối ưu cho mọi hệ thống; chọn theo những chỉ số thật sự kích hoạt hành động. Nếu 12 chỉ số đều được tô đỏ, người trực khó tìm nguyên nhân có ảnh hưởng lớn nhất.

### 3.2. Chỉ số phải có ngữ cảnh

Stat `p95 = 0.62` không nói rõ 0.62 giây hay mili giây. Stat `Error = 2.3` không nói rõ request/giây hay %. Với mọi kích thước, cần:

- Title nêu rõ đại lượng và phạm vi;
- Field unit và decimals phù hợp;
- Threshold nếu có được giải thích bằng SLO/quy định vận hành;
- Time range hoặc rolling window;
- Phân biệt **No data** và **giá trị 0 thực sự**.

Khi tăng cỡ chữ cho TV, không được cắt mất đơn vị hoặc nhãn trạng thái — hai thứ này quan trọng hơn trang trí.

## 4. Bố cục Grafana và cách kiểm soát responsive

### 4.1. Grid dashboard là bố cục, không phải bảo đảm về mobile

Grafana cho phép sắp xếp panel bằng những cơ chế layout khác nhau tùy phiên bản, chẳng hạn grid, rows, tabs hoặc các hình thức bố cục mới. Một số grid truyền thống biểu diễn độ rộng/vị trí panel bằng các đơn vị lưới; cách tự sắp xếp lại trên viewport hẹp **phụ thuộc phiên bản, layout mode và visualization**.

Không khẳng định panel sẽ luôn tự chuyển thành một cột theo đúng thứ tự mong muốn. Hãy kiểm tra trên **viewport thật hoặc trình giả lập responsive** sau khi lưu; trình tự row, panel positioning và repeated panels có thể khác điều kỳ vọng.

### 4.2. Thiết kế theo khối thông tin có thể tách rời

Một panel tốt vẫn hiểu được khi nó chiếm toàn chiều rộng ở điện thoại. Tránh panel chỉ có tên `Errors` nhưng cần nhìn sang panel bên cạnh `Requests` để hiểu mẫu số; nếu cần hai panel để giải thích một câu hỏi, hãy bổ sung title/description cho mỗi panel.

Một khối nên có:

1. Tiêu đề tự mô tả;
2. Một visualization chính;
3. Đơn vị và legend cần thiết;
4. Thông tin freshness hoặc time context;
5. Link hành động tiếp theo.

### 4.3. Rows và tabs theo mức ưu tiên

Rows có thể gom **Sức khỏe dịch vụ**, **Nguyên nhân khả dĩ**, **Logs và traces**. Nếu một row bị thu gọn, người xem không nên mất luôn thông tin quyết định như error ratio và p95. Tabs có thể phù hợp desktop hoặc màn hình điều hành có tương tác; nhưng với kiosk ít thao tác, dữ liệu ở tab không chọn có thể bị bỏ qua.

Tính khả dụng của rows/tabs và layout behavior thay đổi theo bản Grafana. Dùng chức năng thực tế của phiên bản đang triển khai; khi cung cấp dashboard-as-code, xác minh JSON schema và rendering sau khi import.

### 4.4. Bố cục thử nghiệm

```text
Desktop 16:9 / bàn làm việc
┌───────────────────────┬─────────────────────────┐
│ Tỷ lệ HTTP 5xx        │ p95 latency             │
├───────────────────────┴─────────────────────────┤
│ Request rate + error ratio qua thời gian          │
├───────────────────────┬─────────────────────────┤
│ Top services bị lỗi  │ Top routes chậm          │
├───────────────────────┴─────────────────────────┤
│ Link: logs, traces, runbook                        │
└───────────────────────────────────────────────────┘

Mobile dọc
┌──────────────────────────────┐
│ Tỷ lệ 5xx                   │
├──────────────────────────────┤
│ p95 latency                 │
├──────────────────────────────┤
│ Request rate                │
├──────────────────────────────┤
│ Top service ảnh hưởng       │
├──────────────────────────────┤
│ Điều tra: Logs / Trace      │
└──────────────────────────────┘
```

Sơ đồ là **định hướng thông tin**, không phải cam kết rằng Grafana tự chuyển chính xác thành hình này. Nếu dashboard quan trọng trên mobile, kiểm tra render hoặc tạo **một phiên bản mobile riêng** thay vì phụ thuộc hoàn toàn vào reflow tự động.

### 4.5. Khi nào tạo dashboard riêng?

Dùng **một dashboard responsive** khi các thiết bị có cùng audience, câu hỏi và độ chi tiết. Tạo các dashboard **Mobile / Wallboard / Investigation** riêng khi:

- Cần thứ tự panel khác biệt mạnh;
- Wallboard chỉ hiển thị tổng quan nhưng desktop phải có bảng dài;
- Kiosk dùng variables cố định và không có người thay;
- Tablet/điện thoại cần điều hướng bằng link nhiều cấp;
- Trình chiếu cần snapshot/thuyết minh có kiểm soát.

Nên dùng chung query concepts, SLI definitions, alert rules và datasource provisioning để tránh mỗi bản tính một kiểu. “Khác bố cục” không nên có nghĩa “khác định nghĩa tỷ lệ lỗi”.

## 5. Thiết kế cho điện thoại và màn hình hẹp

### 5.1. Đặt quyết định đầu tiên lên đầu màn hình

Điện thoại thường hiện rất ít panel trong vùng nhìn đầu tiên. Người dùng đang trực có thể mở link khi nhận alert trong lúc di chuyển. Hãy ưu tiên:

1. Tên service và environment;
2. Error ratio / availability;
3. p95 latency hoặc chỉ số SLO thiết yếu;
4. Dữ liệu có mới không;
5. Link mở logs/traces/runbook.

Không buộc người trực cuộn qua hàng loạt biểu đồ CPU, disk và network trước khi thấy 5xx của service đang được cảnh báo.

### 5.2. Một câu hỏi chính trên mỗi panel

Trên màn hình hẹp:

- Một Stat lớn thường hiệu quả hơn bốn Stat rất nhỏ;
- Một Time series quan trọng hơn nhiều series chồng lên nhau;
- Một bảng chỉ 3–5 cột cần thiết hiệu quả hơn bảng 20 cột;
- Nên có nút/link mở Explore để điều tra đầy đủ;
- Tránh panel “nửa màn hình” mà legend chiếm toàn bộ chiều cao.

### 5.3. Chọn loại biểu đồ theo diện tích có sẵn

| Visualization | Phù hợp trên mobile khi | Cần kiểm tra |
|---|---|---|
| **Stat** | Một chỉ số chính, có đơn vị/threshold | Chữ, đơn vị, No data và thời điểm |
| **Time series** | Một vài đường xu hướng | Tick labels, tooltip, legend, khoảng thời gian |
| **Bar chart** | Top 3–5 hạng mục | Tên hạng mục không bị cắt gây nhầm |
| **Table** | Ít cột, cho phép drilldown | Cuộn ngang, thứ tự cột, cells dài |
| **Logs** | Vài dòng đại diện và link | Dòng dài, thời gian, dữ liệu nhạy cảm |
| **Trace view** | Một trace cụ thể trên tablet hoặc desktop | Waterfall và span details có quá hẹp? |
| **Geomap** | Vị trí thực sự quyết định câu hỏi | Pin/tooltip chồng nhau, cần zoom |
| **Node Graph** | Ít nodes/edges và màn hình đủ chỗ | Nhiều nodes thành rối, khó chạm |

Một visualization không phù hợp trên điện thoại có thể được thay bằng **link “Mở trong Explore trên màn hình lớn”** mà không làm mất chức năng điều tra.

### 5.4. Bảng và legends phải ưu tiên thông tin

Với Table chứa `service, cluster, namespace, route, status, value, timestamp, team, deployment`, hỏi người trực thực sự cần cột nào để ra quyết định đầu tiên. Có thể tạo bảng tóm tắt:

| Service | Tỷ lệ 5xx | p95 |
|---|---:|---:|
| checkout | 2,4% | 720 ms |
| payment | 0,5% | 350 ms |
| catalog | 0,1% | 160 ms |

Đây là dữ liệu giả định. Tạo data link từ hàng/cell sang trang chi tiết thay vì ép mọi metadata vào một bảng nhỏ. Việc **ẩn cột trên giao diện không làm thay đổi dữ liệu nguồn hoặc quyền truy cập**.

### 5.5. Màn hình cảm ứng

Đối tượng chạm cần đủ lớn và đủ cách nhau; có thể tham khảo cỡ tối thiểu quanh **44 × 44 CSS px** cho thao tác chạm trong thiết kế giao diện nói chung, nhưng Grafana controls phụ thuộc phiên bản và browser zoom. Kiểm tra bằng ngón tay trên thiết bị thật:

- Dropdown variables có dễ mở không?
- Tooltip có che giá trị khi chạm không?
- Data link trong bảng có thể chọn chính xác không?
- Panel menu có quá nhỏ không?
- Có cần cuộn ngang lặp lại để xem giá trị không?

Không giả định thao tác hover của desktop có phiên bản tương đương khi chạm; mọi thông tin quyết định phải nhìn thấy được mà không cần hover.

### 5.6. Portrait và landscape

Chế độ dọc phù hợp Stat và danh sách; landscape có thể phù hợp biểu đồ theo thời gian hoặc trace waterfall hơn. Nhưng landscape khiến chiều cao rất thấp. Hãy thử cả hai, bao gồm trường hợp bàn phím ảo mở và thanh trình duyệt chiếm không gian.

### 5.7. Tiết kiệm băng thông và pin

Nếu dashboard mobile mở qua mạng di động:

- Chỉ giữ các panel cần thiết;
- Hạn chế queries tốn nhiều series;
- Không bật refresh vài giây một lần khi không cần;
- Tránh tải raw logs/traces vô hạn;
- Có thể dùng bản mobile với query range và panel count nhỏ hơn;
- Kiểm tra kết nối yếu/gián đoạn.

## 6. Thiết kế cho bàn điều hành và màn hình treo tường

### 6.1. Wallboard là bảng trạng thái, không phải IDE điều tra

Màn hình NOC có thể được nhìn từ cách xa vài mét. Người trực cần phân biệt:

- Dịch vụ nào ảnh hưởng người dùng;
- Mức độ nghiêm trọng theo tiêu chí nào;
- Lỗi/latency bắt đầu từ khi nào;
- Có traffic đủ để tin tỷ lệ lỗi không;
- Dữ liệu còn mới không;
- Ai cần điều tra hoặc hành động tiếp.

Nếu phải đến sát màn hình, rê chuột để xem tooltip hoặc mở Query inspector mới biết hệ thống đang lỗi, wallboard đã chưa làm tròn mục tiêu.

### 6.2. Dàn trang “một cái nhìn”

Một bố cục gợi ý:

```text
┌───────────────────────────────────────────────────────────┐
│ CHECKOUT / PRODUCTION          14:30 ICT • data age 20s  │
├───────────────┬───────────────┬───────────────┬───────────┤
│ 5xx ratio     │ p95 latency   │ Request rate  │ No data?  │
│ 2.4% WARNING  │ 720 ms HIGH   │ 1.2k req/s    │ NONE      │
├───────────────────────────────┴───────────────────────────┤
│ Error ratio & p95: 60 phút gần nhất, mốc deploy          │
├───────────────────────────────┬───────────────────────────┤
│ Top 5 services ảnh hưởng      │ Top 5 routes chậm        │
├───────────────────────────────┴───────────────────────────┤
│ Runbook / incident channel / người trực                 │
└───────────────────────────────────────────────────────────┘
```

Ví dụ chỉ mang tính minh họa; mức `WARNING` và `HIGH` phải dựa trên ngưỡng vận hành thật. Không nên suy trạng thái toàn hệ thống chỉ từ CPU/latency của một service.

### 6.3. Quy tắc đọc từ xa

- Nhấn mạnh **chỉ số, đơn vị, trạng thái và service name**;
- Dùng chữ ngắn, không viết tắt khó hiểu;
- Hạn chế các biểu đồ quá nhiều series/đường;
- Tránh labels/legends bé đến mức không đọc được;
- Cân nhắc khoảng trống giữa các vùng để mắt nhận diện;
- Đặt timestamp/timezone/freshness ở vùng có thể đọc;
- Thử ở đúng khoảng cách thực tế, không chỉ xem screenshot trên laptop.

Độ phân giải 4K không bảo đảm đọc tốt hơn 1080p nếu CSS fonts/zoom và khoảng cách xem không thay đổi. Bản thiết kế phải kiểm tra **kích thước vật lý, DPI scaling, độ sáng, phản xạ, browser zoom và khoảng cách**.

### 6.4. Trạng thái cần nhãn chữ, không chỉ màu

| Trạng thái | Trình bày phù hợp | Không nên |
|---|---|---|
| Bình thường | “Bình thường”, đơn vị, ngưỡng | Chỉ một ô xanh |
| Cảnh báo | “Cảnh báo – 5xx 1,4%”, tăng độ nổi bật | Chỉ chuyển từ xanh sang vàng |
| Nghiêm trọng | “Nghiêm trọng – 5xx 5,2%” | Chỉ đỏ, không nêu metric |
| Không có traffic | “Không có lưu lượng” nếu được xác định | “0% lỗi = khỏe” |
| Không có dữ liệu | “Không có dữ liệu / chưa xác minh” | Biến thành số 0 |
| Dữ liệu cũ | “Dữ liệu lần cuối 12 phút trước” | Giữ trạng thái xanh cũ |

Những nhãn này là **quy ước trình bày**, không tự tạo Grafana alert rules. Việc cảnh báo/chuyển ca vẫn cần alerting và quy trình ứng cứu riêng; wallboard không thay thế hệ thống thông báo.

### 6.5. Top N thay vì mọi đối tượng

Wallboard không cần hiển thị mọi pod hay tất cả 200 routes. Có thể dùng:

- Top 5 services theo tỷ lệ lỗi *kèm traffic/số request*;
- Top 5 routes theo p95 *kèm volume*;
- Số lượng pods không Ready;
- Tổng số incidents đang mở;
- Mốc deploy gần nhất và biến động SLI.

Với tỷ lệ, phải đặc biệt lưu ý mẫu số: một route chỉ có 1 request lỗi/1 request có tỷ lệ 100%, nhưng tác động thấp hơn route 1.000 lỗi/10.000 requests. Nếu xếp hạng theo tỷ lệ, hiển thị thêm **request volume** hoặc áp dụng ngưỡng mẫu số có lý do.

### 6.6. Vùng hiển thị không phải nguồn chân lý duy nhất

Kiosk có thể mất kết nối, browser treo hoặc datasource lỗi. Người trực không nên dựa vào một bức ảnh đã đứng yên như dữ liệu trực tiếp. Thiết kế thêm tín hiệu:

- Độ tươi của metric/scrape;
- Thời điểm dashboard được làm mới;
- Trạng thái nguồn dữ liệu;
- Cảnh báo độc lập bằng Grafana Alerting/Alertmanager hoặc hệ thống được tổ chức chọn;
- Quy trình fallback khi màn hình mất tín hiệu.

## 7. Thiết kế cho trình chiếu và cuộc họp

### 7.1. Bản trình chiếu có người dẫn dắt

Trong cuộc họp incident review, mục đích không phải nhìn mọi SLI liên tục mà là **chứng minh một diễn biến**:

1. Trước sự cố, baseline bình thường ra sao?
2. Khi nào error ratio/p95 bắt đầu tăng?
3. Những services/regions nào bị ảnh hưởng?
4. Deployment/annotation nào trùng thời điểm?
5. Logs/traces xác nhận điều gì?
6. Sau can thiệp, chỉ số đã hồi phục đến đâu?

Thứ tự này có thể tương ứng với các dashboards/tabs hoặc trang trình chiếu; không nhất thiết là một dashboard khổng lồ.

### 7.2. Một thông điệp chính cho mỗi màn hình

Ví dụ:

- **“Tỷ lệ 5xx tăng sau rollout lúc 14:05”** → Time series 5xx có annotation deploy và traffic;
- **“Ảnh hưởng tập trung ở checkout v2”** → Bar chart so service/version;
- **“Payment span chậm trong trace đại diện”** → Trace view đã chọn;
- **“Sau rollback, p95 giảm về mức trước thay đổi”** → Time series trước/sau rollback.

Tiêu đề nên nêu thông điệp, nhưng không nói chắc “rollout gây lỗi” chỉ vì hai sự kiện gần thời điểm; cần log/trace/deploy evidence để xác minh quan hệ nhân quả.

### 7.3. Live hay snapshot?

| Cách trình bày | Khi phù hợp | Rủi ro |
|---|---|---|
| **Live Grafana** | Họp điều hành theo thời gian thực | Số liệu biến đổi, refresh/network lỗi, thời điểm không đồng nhất |
| **Dashboard absolute range** | Review một khoảng sự cố đã biết | Dữ liệu có thể backfill hoặc thay đổi do retention/aggregation |
| **Ảnh chụp/snapshot được kiểm chứng** | Báo cáo cần tái hiện ổn định | Dễ lỗi thời; phải ghi nguồn và thời điểm lấy |
| **Playlist** | Chiếu luân phiên nhiều dashboards cho NOC | Người xem có thể bỏ lỡ thông tin giữa các trang |

Trong báo cáo hậu kiểm, ghi **khoảng thời gian tuyệt đối, timezone, datasource và thời điểm trích xuất**. Không dùng nhãn “hiện tại” trên screenshot chụp hôm trước.

### 7.4. Người xem không thể tương tác như người trình bày

Khi chia sẻ màn hình:

- Không phụ thuộc vào tooltip/hover chứa thông tin chính;
- Không dùng bảng dài phải cuộn trước khán giả;
- Chuẩn bị variable filters và queries trước;
- Thu gọn legend hoặc tách biểu đồ khi quá nhiều đường;
- Không để refresh làm dịch chuyển khung/giá trị ngay lúc đang giải thích;
- Có kế hoạch dừng ở một biểu đồ để trả lời câu hỏi.

### 7.5. Kiosk không đồng nghĩa presentation

**Grafana kiosk** chủ yếu ẩn các thành phần giao diện điều hướng để dành thêm diện tích; **browser fullscreen** ẩn chrome của trình duyệt/hệ điều hành; **playlist** chuyển giữa dashboards theo thời gian. Một bản trình chiếu tốt cần thêm **bố cục, nhịp thông tin và ngữ cảnh**, không chỉ bật một trong ba tính năng trên.

## 8. Chữ, nhãn, màu sắc và khả năng đọc ở các khoảng cách

### 8.1. Kiểm tra bằng thiết bị thật thay vì cỡ chữ tuyệt đối

Không có một giá trị font size duy nhất đúng cho mọi TV và phòng họp. Một panel có title 16 CSS px có thể đọc tốt trên laptop nhưng quá nhỏ khi chiếu ở cuối phòng. Thử:

1. Ở mức zoom và độ phân giải sẽ dùng thật;
2. Từ vị trí ngồi/đứng xa nhất;
3. Với độ sáng/độ tương phản thực tế;
4. Khi panel ở trạng thái No data hoặc lỗi;
5. Khi tên service/route dài nhất xuất hiện;
6. Khi dashboard đang refresh.

Nếu khó đọc, ưu tiên giảm số thành phần và tăng kích thước **chỉ số, nhãn và đơn vị**, thay vì chỉ tăng zoom làm vỡ bố cục.

### 8.2. Màu có ngữ nghĩa ổn định

Quy ước màu cho normal/warning/critical nên đồng nhất trong toàn bộ bộ dashboard; không đổi màu chỉ để “đẹp”. Khi dùng thresholds, kiểm tra:

- Threshold theo đơn vị query raw, không theo cách đọc nhầm;
- Giá trị % là 0–1 hay 0–100;
- Màu sáng/tối vẫn đủ tương phản;
- Có nhãn chữ/biểu tượng đi kèm, không chỉ màu;
- No data/unknown không dùng màu “healthy”.

### 8.3. Kiểu chữ và số

Trong dashboard có nhiều số:

- Chọn số lẻ/decimals theo độ chính xác hữu ích: 2,3% thay vì 2,347891% nếu không cần;
- Dùng dấu phân cách hàng nghìn nhất quán;
- Giữ đơn vị: `req/s`, `ms`, `MiB`, `cores`;
- Tránh title nhiều chữ viết tắt chưa được giải thích;
- Xác minh kiểu ngày tháng và timezone trên máy chiếu.

### 8.4. Chú giải theo nguyên tắc tối giản

Khi Time series có vài đường, legend nên hiển thị giá trị phân biệt như route/service. Khi có hàng chục series, legend sẽ chiếm diện tích và khiến đường gần như không đọc được. Với wallboard, hãy:

- Tổng hợp theo service/region thay vì từng pod nếu mục tiêu tổng quan;
- Tách thành Top N khi cần so sánh;
- Chỉ giữ legend có nghĩa;
- Dùng description/runbook cho quy ước chuyên sâu;
- Không loại bỏ một series quan trọng khỏi sự chú ý chỉ bằng cách giấu legend.

## 9. Chọn visualization theo chức năng của màn hình

### 9.1. Stat và Gauge

Stat phù hợp khi câu hỏi là “giá trị quan trọng lúc này là bao nhiêu?”. Gauge/Bar gauge phù hợp khi một **dải giá trị có ý nghĩa** và min/max/threshold được định nghĩa. Không tự đặt max=100 cho CPU cores, RSS bytes hoặc latency nếu dữ liệu không thuộc thang đó.

Một Gauge có khoảng 0–100% có thể hữu ích cho tỷ lệ quota utilization đã được tính đúng; với p95 latency, cần ngưỡng SLO và thang tương ứng. Với mobile, một Stat có text rõ có thể dễ đọc hơn Gauge nhỏ có thước số.

### 9.2. Time series

Time series phù hợp cho xu hướng error ratio, p95, traffic hoặc resource utilization. Trên wallboard/trình chiếu:

- Hạn chế series;
- Chọn line width/axis/threshold phù hợp;
- Cân nhắc dùng cùng trục chỉ khi các series có cùng đơn vị;
- Tránh vẽ CPU cores và latency ms trên cùng trục làm người xem hiểu nhầm;
- Nếu nhiều trục, phải có legend/unit đủ rõ và kiểm tra khả năng đọc từ xa.

### 9.3. Table và Bar chart

Table dùng khi cần so sánh chính xác nhiều trường; Bar chart dùng khi cần xếp hạng. Một câu hỏi “Route nào lỗi nhiều nhất?” thường dễ trình chiếu bằng bar chart hơn bảng 50 hàng. Nhưng để biết số request nhỏ hay lớn, có thể thêm cột volume/traffic.

### 9.4. Logs, Trace view và Node Graph

Raw logs có thể dày đặc, dài dòng, khó đọc và chứa PII. Trace waterfall đòi hỏi thấy parent–child/timing chi tiết. Node Graph nhiều edges có thể rất rối. Vì thế:

- **Mobile:** chỉ hiện vài log entries quan trọng và link mở Explore; một Trace ID cụ thể có thể xem chi tiết khi thiết bị đủ rộng.
- **Wallboard:** thay raw logs bằng số log lỗi/tốc độ log lỗi, số trace tìm được, link hoặc QR code theo chính sách tổ chức; không để log message nhạy cảm chạy liên tục trên TV.
- **Trình chiếu:** dùng một ví dụ log/trace đã chọn có bối cảnh, không trình chiếu stream vô tận.

Đối với logs, số dòng có `level=error` **khác** số HTTP requests lỗi. Đối với traces, duration một trace **khác** p95 toàn service. Đổi visualization không đổi ngữ nghĩa nguồn.

## 10. Time range, refresh, độ tươi dữ liệu và trạng thái “đang trực tiếp”

### 10.1. Bốn khái niệm khác nhau

| Khái niệm | Trả lời | Ví dụ |
|---|---|---|
| **Dashboard time range** | Dữ liệu được hỏi trong khoảng nào? | Last 1 hour, 14:00–15:00 |
| **Query evaluation / rolling window** | Mỗi điểm được tính trên khoảng nào? | `rate(metric[5m])` |
| **Refresh interval** | Grafana chạy lại query cách bao lâu? | 30 giây, 1 phút |
| **Data freshness / ingestion delay** | Quan sát cuối cùng thực sự mới đến mức nào? | Sample cuối cùng cách đây 2 phút |

Các khái niệm này **không thay thế cho nhau**. Dashboard có refresh 5 giây nhưng Prometheus chỉ scrape mỗi phút hoặc datasource đang mất kết nối vẫn có thể hiển thị dữ liệu cũ. Time range Last 1h không làm mỗi điểm `rate(metric[5m])` biến thành trung bình một giờ.

### 10.2. Chọn refresh theo nhu cầu quyết định

Ví dụ chính sách *minh họa, không phải giá trị bắt buộc*:

| Ngữ cảnh | Cách chọn refresh | Lý do |
|---|---|---|
| Mobile mở theo alert | Manual/refresh theo thao tác hoặc 30–60 giây nếu theo dõi | Tiết kiệm tài nguyên và pin; điều tra chủ động |
| Wallboard NOC | 30–60 giây hoặc theo độ trễ SLI thực tế | Cập nhật đủ nhanh nhưng tránh tải backend quá mức |
| Trình chiếu tình hình live | Theo tốc độ thay đổi được cần giải thích | Tránh đồ thị nhảy liên tục trong lúc thuyết trình |
| Báo cáo postmortem | Absolute range, thường không auto-refresh | Giữ bối cảnh thời gian ổn định |

Refresh nên xét **scrape interval, ingestion latency, query cost, số panels, số người xem và giới hạn backend**. Refresh 1 giây với hàng trăm panel và 10 TV có thể gây quá tải dù mục tiêu không cần độ chính xác ở mức giây.

### 10.3. Chỉ số freshness phải đo nguồn, không chỉ đồng hồ browser

Chỉ hiển thị đồng hồ hệ thống “14:30” không bảo đảm metric được cập nhật lúc 14:30. Với Prometheus, một cách xem tuổi của mẫu mới nhất là:

```promql
time() - timestamp(
  up{job="checkout"}
)
```

Đây là ví dụ mô tả **tuổi sample của metric `up` cho target** tại evaluation time, tính bằng giây. Nếu query trả nhiều targets thì có nhiều series; cần group hoặc chọn target phù hợp khi lên wallboard. Nó không chứng minh tất cả metrics/logs/traces của service còn mới; datasource khác cần freshness check tương ứng.

Nếu target ngừng báo và series trở thành stale/biến mất, query có thể trả **No data** thay vì một số tuổi tăng mãi. Thiết kế trạng thái freshness phải xử lý cả missing series và lỗi query, không chỉ threshold trên tuổi số liệu.

### 10.4. Timezone và mốc sự kiện

NOC có thể nằm ở Việt Nam nhưng các services chạy đa vùng. Người trực cần biết timezone của timestamps, đặc biệt khi đối chiếu log và deployment.

- Dashboard dùng timezone theo thiết lập tổ chức/browser có thể hiển thị khác UTC;
- Trình chiếu một incident nên ghi **UTC hoặc Asia/Ho_Chi_Minh** rõ ràng ở mốc thời gian;
- Với absolute range, luôn xác nhận ngày/tháng/năm và DST của các vùng liên quan;
- Nếu ảnh chụp được chia sẻ cho nhóm khác timezone, ghi timezone ngay trong chú thích.

### 10.5. No data, error, zero và stale

Một panel `HTTP 5xx = 0%` có thể xuất hiện khi traffic về 0 và query bị ép thành 0 bằng phép thay thế không phù hợp. Đừng tạo “green board” bằng cách ép mọi No data thành 0.

Phân biệt ít nhất:

1. **0 đo được:** dữ liệu hợp lệ và giá trị thực bằng 0;
2. **Không có traffic:** không có yêu cầu hợp lệ trong cửa sổ;
3. **No data:** query không có kết quả hoặc ngoài retention;
4. **Error:** datasource/query thất bại;
5. **Stale:** điểm mới nhất đã quá cũ để ra quyết định.

Với wallboard, trạng thái 3–5 cần nhãn **Chưa xác minh / Mất tín hiệu**, không được mô tả là bình thường.

### 10.6. Bản trình chiếu và relative time

Một presentation dùng `Last 1h` sẽ di chuyển cửa sổ theo thời gian, và query sau refresh có thể thay đổi kết quả giữa hai câu nói của diễn giả. Nếu mục tiêu là phân tích sự cố đã kết thúc, dùng **absolute From/To**, ghi rõ múi giờ và tạm tắt refresh. Nếu mục tiêu là tình hình thực tế, giữ relative range nhưng nói rõ “số liệu đang cập nhật”.

## 11. Grafana Kiosk mode, browser fullscreen và Playlists

### 11.1. Ba lớp hiển thị khác nhau

| Cơ chế | Chức năng | Điều không tự làm |
|---|---|---|
| **Grafana kiosk mode** | Ẩn bớt sidebar/navigation/top controls để tăng diện tích dashboard | Không tự tối ưu từng panel, không tự sửa query |
| **Browser fullscreen** | Ẩn thanh tab/address và một phần giao diện browser/OS | Không ẩn mọi Grafana controls; có thể còn hệ điều hành |
| **Grafana Playlist** | Hiển thị luân phiên dashboards theo trình tự và interval | Không tự bảo đảm mọi dashboard có data mới/permission đúng |

Trong nhiều phiên bản Grafana, kiosk có thể bật qua menu/shortcut hoặc tham số URL như `?kiosk`. Tên nút, shortcut và hành vi cụ thể có thể đổi theo phiên bản/giao diện. Kiểm tra trong instance; đừng dựa vào một shortcut hoặc URL cũ mà chưa thử trên TV triển khai.

### 11.2. Cách chuẩn bị một wallboard thực tế

1. Tạo dashboard với nội dung và phạm vi rõ;
2. Chọn time range/refresh vừa đủ;
3. Mở dashboard bằng tài khoản/phiên đăng nhập có quyền xem đúng datasource;
4. Kiểm tra tất cả panels chạy và có data;
5. Bật Grafana kiosk mode bằng chức năng phiên bản đang dùng;
6. Bật browser fullscreen nếu cần và được chính sách thiết bị cho phép;
7. Thử ở độ phân giải, zoom và khoảng cách thực tế;
8. Kiểm tra hệ thống sau khi mất mạng, reload, logout, token hết hạn, monitor sleep và browser crash;
9. Ghi runbook khôi phục hiển thị cho ca trực.

**Kiosk là chế độ trình bày**, không phải phương thức kiểm soát quyền. Người có thể thoát kiosk hoặc dùng công cụ khác vẫn chịu quyền datasource/backend tương ứng, vì vậy không dựa vào việc ẩn navigation để bảo vệ dữ liệu.

### 11.3. URL presets: hữu ích nhưng cần cẩn thận

Trong những phiên bản hỗ trợ, URL dashboard có thể mang tham số thời gian và variable, ví dụ:

```text
https://grafana.example.com/d/checkout-ops/checkout-wallboard
  ?from=now-1h
  &to=now
  &var-environment=production
  &var-service=checkout
```

**Lưu ý:** ví dụ tách dòng cho dễ đọc, URL thực phải được ghép theo cú pháp hợp lệ và escape/encode giá trị. Các tham số `from`, `to` và `var-<name>` là những quy ước Grafana thường dùng; việc kết hợp với `kiosk`, `refresh` và các tùy chọn playlist nên kiểm tra trên phiên bản đích.

Không đưa token, API key, session ID hay thông tin khách hàng nhạy cảm vào URL để chiếu trên màn hình công cộng. Một URL chứa giá trị variable không giới hạn được quyền truy cập; quyền backend mới có hiệu lực.

### 11.4. Playlist cho màn hình điều hành

Playlist giúp hiển thị theo lượt nhiều dashboards, chẳng hạn:

1. **Tổng quan hệ thống** – trạng thái chung;
2. **Checkout** – HTTP 5xx, p95, traffic;
3. **Payment** – latency và dependency;
4. **Nền tảng** – Kubernetes capacity/saturation.

Khi cấu hình playlist:

- Chọn tập dashboard người trực cần theo dõi;
- Đặt interval **đủ lâu để đọc** mỗi màn hình;
- Đừng đưa dashboard điều tra nhiều bảng/row vào một lượt quá ngắn;
- Giữ timezone, refresh và labels nhất quán;
- Thử khi có lỗi trên dashboard bất kỳ;
- Có dashboard tổng quan luôn dễ quay lại, hoặc màn hình cảnh báo độc lập;
- Tránh coi playlist tự động là thay thế việc xử lý alert.

Các tính năng tạo/chạy playlist và chế độ kiosk có thể khác ở từng phiên bản Grafana; thao tác theo giao diện đang triển khai, sau đó xem lại runtime trên TV.

### 11.5. Cân nhắc số màn hình và phân nhiệm

Một NOC có ba màn hình không nhất thiết nên chiếu một playlist dài trên cả ba. Có thể giao:

- Màn hình A: sức khỏe dịch vụ và trải nghiệm người dùng;
- Màn hình B: hạ tầng/năng lực;
- Màn hình C: incident/alerts và kênh điều phối được phép hiển thị.

Nếu chỉ có một màn hình, ưu tiên dashboard tổng quan luôn có thể thấy; playlist được dùng khi giá trị chuyển trang thực sự cao và người xem có thể bỏ lỡ một panel giữa các lượt.

### 11.6. Máy tính chạy kiosk là một thành phần vận hành

Cần kiểm tra:

- Mất điện/khởi động lại: dashboard có phục hồi theo chính sách không?
- Monitor ngủ/đổi input: có người trực nhận biết không?
- Browser update/reload: session có còn không?
- Mất mạng: Grafana có hiển thị dấu hiệu mất dữ liệu không?
- Login/token expiry: không kẹt màn hình đăng nhập bị bỏ qua;
- Time synchronization và timezone của máy;
- Pin CPU/GPU của browser khi rendering liên tục;
- Quyền của tài khoản dùng trên màn hình chung.

Nên dùng thiết bị được quản lý theo chính sách tổ chức, tài khoản **read-only/quyền tối thiểu**, và một runbook xử lý sự cố trình chiếu. Không vô hiệu hóa kiểm soát bảo mật chỉ để giữ màn hình luôn đăng nhập.

## 12. Variables, bộ lọc và phạm vi dữ liệu

### 12.1. Variable ảnh hưởng nghĩa của số liệu

Dashboard có variables `environment`, `service`, `cluster` và `route`. Nếu chọn tất cả services nhưng title vẫn là “Checkout p95”, nó trở nên sai. Thiết kế rõ:

- Variable nào được phép người xem đổi?
- Variable nào cố định theo dashboard preset?
- Khi chọn Multi-value/All, query đang **gộp** hay **tách series**?
- Title/legend có thể hiện đúng population đang đo?
- Có dịch vụ nào không có metric/log/trace cần thiết?

### 12.2. Mobile: ít biến, dễ đọc

Điện thoại không phù hợp một hàng 8 dropdown quá nhỏ. Chỉ giữ 2–3 bộ lọc có tác động lớn (như service/environment/time range) trên bản mobile; chuyển bộ lọc chuyên sâu sang dashboard điều tra hoặc Explore.

### 12.3. Wallboard: filter ít thay đổi

Kiosk thường không có người thao tác, nên dùng variables **được chọn trước** và hiển thị phạm vi ngay trên màn hình. Ví dụ:

> **Checkout / Production / cluster-a / Last 60m**

Đừng để variable mặc định từ phiên đăng nhập trước thay đổi sang staging mà title wallboard vẫn ghi production. Sau mỗi lần deploy/restart, xác minh preset.

### 12.4. Repeated panels và cardinality

Lặp một panel theo 20 services có thể làm wallboard dài và tốn nhiều query/render. Nếu muốn so sánh fleet:

- Dùng một bảng Top N hoặc Bar chart nếu câu hỏi là xếp hạng;
- Dùng repeated panel cho 3–5 services có mức độ ưu tiên rõ;
- Hạn chế series theo labels chọn lọc;
- Kiểm tra query cost khi số biến tăng;
- Không lặp dashboard full-detail cho hàng chục services trên TV.

### 12.5. Tỷ lệ gộp và đơn vị khi chọn nhiều services

Giả sử:

| Service | Requests trong cửa sổ | Lỗi 5xx | Tỷ lệ |
|---|---:|---:|---:|
| checkout | 10.000 | 100 | 1,0% |
| payment | 100 | 10 | 10,0% |

Tỷ lệ gộp đúng theo requests là **110 / 10.100 ≈ 1,09%**, không phải trung bình cộng hai tỷ lệ là 5,5%. Khi chọn All, query cộng tử số và mẫu số trước khi chia sẽ phản ánh tỷ lệ theo volume; còn nếu cần “service nào tệ nhất?”, phải tính tỷ lệ **theo từng service** rồi xếp hạng.

Trên wallboard, title cần phản ánh sự khác biệt:

- “Tỷ lệ 5xx gộp của các service đang chọn”;
- “Top services theo tỷ lệ 5xx” (có thể kèm request volume).

## 13. Ví dụ Prometheus cho dashboard đa thiết bị

Ví dụ sau dùng metrics/labels **giả định** `http_requests_total`, `http_request_duration_seconds_bucket`, `service` và `environment`. Chỉ dùng sau khi kiểm tra instrumentation thực tế. Các quy ước variable interpolation tùy query editor/Grafana version.

### 13.1. Tỷ lệ HTTP 5xx (%) cho một hoặc nhiều services

**Câu hỏi:** “Tỷ lệ HTTP 5xx gộp của các service đã chọn trong cửa sổ đo là bao nhiêu?”.

```promql
100 *
sum(
  rate(http_requests_total{
    service=~"${service:regex}",
    environment=~"${environment:regex}",
    status_code=~"5.."
  }[$__rate_interval])
)
/
sum(
  rate(http_requests_total{
    service=~"${service:regex}",
    environment=~"${environment:regex}"
  }[$__rate_interval])
)
```

Kết quả nhân 100 nên Unit phải là Percent (0–100), không phải kiểu Percent (0–1) nhân thêm 100. Cửa sổ tính là `$__rate_interval` do Grafana chọn theo điều kiện truy vấn, không nhất thiết cố định 5m. Nếu không có traffic, cần xử lý mẫu số bằng 0/No data đúng semantics; không ép thành “0% bình thường”.

Trên mobile, có thể dùng Stat + link mở Time series. Trên wallboard, Stat cho 5xx tỷ lệ và Time series 60 phút. Trình chiếu dùng Time series kèm mốc triển khai.

### 13.2. Tỷ lệ 5xx theo từng service

**Câu hỏi:** “Service nào đang có tỷ lệ 5xx cao nhất?”.

```promql
100 *
sum by (service) (
  rate(http_requests_total{
    environment="production",
    status_code=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{
    environment="production"
  }[5m])
)
```

Đây là ratio theo service, phục vụ Bar chart hoặc Table Top N. Để tránh hiểu nhầm service 100% lỗi với chỉ một request là ảnh hưởng lớn nhất, ghép thêm traffic/volume hoặc lọc theo ngưỡng mẫu số đã được đội vận hành xác định. Không trộn đơn vị của ratio với error rate.

### 13.3. Lưu lượng request/giây

**Câu hỏi:** “Lưu lượng của service đã chọn đang thay đổi như thế nào?”.

```promql
sum(
  rate(http_requests_total{
    service=~"${service:regex}",
    environment=~"${environment:regex}"
  }[$__rate_interval])
)
```

Kết quả là **requests/second**, không phải tổng requests trong toàn dashboard range. Đặt Unit requests/s hoặc rate phù hợp. Khi so với lỗi ratio, lưu lượng giúp phát hiện trường hợp tỷ lệ đẹp chỉ vì không còn traffic.

### 13.4. p95 latency với classic histogram

**Câu hỏi:** “p95 thời gian phản hồi của các service đã chọn có vượt 500 ms?”.

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service=~"${service:regex}",
      environment=~"${environment:regex}"
    }[$__rate_interval])
  )
)
```

Với metric `_seconds_bucket`, kết quả là **seconds**, trong khi ngưỡng 500 ms tương đương **0.5 s**. Có thể giữ raw seconds và chọn Unit seconds, hoặc nhân 1000 rồi chọn Unit milliseconds và threshold 500. Không đặt threshold 500 trên raw seconds.

Truy vấn trên tổng hợp histogram classic theo `le`, trả **p95 gộp** các series được chọn; nó không hiển thị p95 từng service. Nếu muốn so sánh theo service, dùng `sum by (le, service)` với metric có label service và kiểm tra tương thích schema. Native histograms cần công thức phù hợp riêng.

### 13.5. Bản trình chiếu trước/sau incident

Để chứng minh “p95 đã giảm sau rollback”, không chỉ chụp một Stat ở hai thời điểm khác nhau với traffic khác nhau. Nên dùng:

- Cùng query/đơn vị trước và sau;
- Absolute time ranges có chú thích;
- Deployment/rollback annotations;
- Request volume và error ratio tương ứng;
- So sánh nền theo weekday/time-of-day nếu load có mùa vụ;
- Nói rõ đây là tương quan thời điểm hay đã xác minh nguyên nhân.

## 14. Logs và traces trên ba loại màn hình

### 14.1. Loki: biến log thành thông tin đọc được

Ví dụ tìm log checkout chứa timeout:

```logql
{service_name="checkout", environment="production"}
  |= "timeout"
```

Trong Explore/Logs panel, đây là **danh sách dòng log**, thường không phù hợp wallboard vì dài và có thể chứa PII. Nếu chỉ muốn một chỉ số tóm tắt:

```logql
sum(
  count_over_time(
    {service_name="checkout", environment="production"}
      |= "timeout" [5m]
  )
)
```

Truy vấn thứ hai trả **số dòng log chứa timeout trong cửa sổ 5 phút**, không tự bằng số requests timeout hay số incidents. Đặt title rõ “Dòng log timeout/5 phút” và link sang Explore để điều tra. Không dùng log error count để thay HTTP error ratio nếu định nghĩa SLI yêu cầu requests làm mẫu số.

### 14.2. Tempo: trình chiếu trace đúng phạm vi

Ví dụ tìm traces có resource service name checkout:

```traceql
{ resource.service.name = "checkout" }
```

Tùy bản Tempo/Grafana, Explore có thể trả danh sách trace search results hoặc mở trace theo ID. Để điều tra “span nào chậm?”, cần xem **một trace waterfall** và span details. Một wallboard nên ưu tiên tín hiệu tổng hợp và đường dẫn mở trace; không nhồi hàng trăm spans vào ô nhỏ rồi giả định mọi người đọc được.

### 14.3. Metrics → Logs → Traces

Quy trình:

1. Nhìn wallboard thấy p95/5xx tăng;
2. Trên desktop/mobile, mở dashboard điều tra với service/environment/time range được giữ;
3. Mở Loki logs liên quan để tìm sự kiện và trace ID nếu instrumentation có;
4. Mở Tempo Trace view bằng trace ID đầy đủ;
5. Kiểm tra spans, duration và errors;
6. Đối chiếu Prometheus SLI và rollout annotations;
7. Kiểm chứng trên nhiều requests, không kết luận từ một trace.

### 14.4. Giữ điều kiện khi drilldown

Data links nên giữ:

- Service/environment/cluster;
- Relative/absolute time range phù hợp;
- Tên route hoặc status filter nếu có;
- Trace ID đầy đủ khi mở một trace;
- Datasource và tenant đúng;
- Quyền người xem.

Trên mobile, link cần dễ chạm; trên wallboard, link thường không phải thao tác trực tiếp nhưng có thể ghi rõ **tên dashboard/địa chỉ runbook** để kỹ sư mở trên máy cá nhân. Không dùng QR code chứa token hoặc truy vấn tiết lộ dữ liệu khách hàng ở vị trí công cộng.

## 15. Hiệu năng hiển thị và chi phí truy vấn

### 15.1. Số panel × số người xem × refresh

Một phép ước lượng thô cho tần suất truy vấn ở mức dashboard:

\[
\text{Số lượt query mỗi phút}
\approx
\text{số panel queries}
\times
\text{số lượt dashboard đang mở}
\times
\frac{60}{\text{refresh interval (giây)}}
\]

Ví dụ một dashboard có 12 panel queries, được mở liên tục trên 8 màn hình, refresh mỗi 10 giây có thể tạo khoảng **576 lượt query/phút** theo mô hình đơn giản (12 × 8 × 6). Thực tế có thể khác do query batching, caching, nhiều targets trong một panel, variables, annotations, retries và panel visibility. Dùng công thức để nhận diện mức độ tải, **không coi đó là phép đo backend chính xác**.

Nếu đổi refresh từ 10 giây lên 60 giây trong ví dụ, con số lý thuyết còn khoảng **96 lượt/phút**, giảm sáu lần. Nhưng refresh phải vẫn đáp ứng mục tiêu vận hành, không chỉ nhằm giảm tải.

### 15.2. Những nguồn gây chậm

| Vấn đề | Biểu hiện | Hướng xử lý |
|---|---|---|
| Quá nhiều panels | Dashboard load lâu, browser giật | Tách bản Overview/Investigation, giảm panel không thiết yếu |
| High cardinality | Query timeout, nhiều series | Giới hạn labels/grouping, chỉ Top N |
| Raw logs quá nhiều | Logs panel dài, load nặng | Lọc stream labels, thời gian hẹp, limit và link Explore |
| Trace quá lớn | Waterfall/trace detail khó render | Mở trace cụ thể trong Explore, không dùng làm wallboard |
| Refresh quá dày | Datasource/CPU load cao | Chọn theo scrape interval và latency mục tiêu |
| Time range quá dài | Query aggregate nặng | Overview khoảng ngắn, drilldown khi cần |
| Variables nặng | Dropdown load chậm | Dùng labels chọn lọc, cache/refresh logic phù hợp |
| Transformations phức tạp | Browser phải xử lý nhiều rows/frames | Tính toán ở backend khi thích hợp, giảm dữ liệu truyền |
| Nhiều viewers trên cùng dashboard | Tải tổng tăng | Phân phối/preset phù hợp, quan sát backend load |
| Browser kiosk chạy lâu | Memory/CPU tăng dần | Theo dõi thiết bị, cập nhật browser an toàn, runbook reload |

### 15.3. Query resolution và downsampling

Độ rộng panel ảnh hưởng số điểm Grafana yêu cầu khi query theo thời gian, nhưng phụ thuộc query/datasource/Max data points/Min interval. Một panel trên điện thoại không cần hàng triệu datapoints chỉ để hiển thị một đường xu hướng. Kiểm tra:

- `Max data points` và `Min interval` nếu visualization/datasource hỗ trợ;
- `$__interval` và `$__rate_interval` trong truy vấn phù hợp;
- Scrape interval và retention/downsampling của backend;
- Query Inspector để đo response size và query duration;
- Time-series có bị răng cưa, làm phẳng hoặc mất spike do resolution không?

Giảm độ phân giải để tăng tốc **không được che sự cố quan trọng**. Nếu cần phát hiện spike rất ngắn, thiết kế panel/alert có độ phân giải đủ thay vì chỉ hiển thị một chuỗi đã average quá mức.

### 15.4. Transformations và client-side work

Grafana transformations có thể join, reduce, group, filter và sắp xếp dữ liệu sau khi query trả về. Với nhiều rows hoặc series, xử lý ở browser có thể tốn CPU/memory, đặc biệt TV dùng mini PC. Khi có thể, lọc và tổng hợp tại datasource để giảm dữ liệu; tuy nhiên vẫn phải giữ đúng ngữ nghĩa và khả năng drilldown.

### 15.5. Kiểm tra với thiết bị yếu nhất

Một dashboard chạy mượt trên laptop mạnh chưa chắc ổn trên thiết bị kiosk. Nên thử:

- Thời gian tải lần đầu và khi refresh;
- CPU/memory của browser;
- Khi 2–3 dashboard luân phiên trong playlist;
- Sau nhiều giờ;
- Khi datasource chậm/mất kết nối;
- Trên độ phân giải/zoom thực tế.

Không cần đặt “100% hoạt động” làm tiêu chí nếu chưa xác định phép đo; ghi cụ thể mức chấp nhận của tổ chức, ví dụ tỷ lệ load lỗi, thời gian khôi phục sau browser reload và độ tươi dữ liệu tối đa.

## 16. Accessibility và thiết kế không phụ thuộc thị lực hoàn hảo

### 16.1. Thiết kế để một người không cần đọc chú giải bé

Trên màn hình TV hay máy chiếu, không phải ai cũng nhìn được các đường rất mảnh, những màu gần nhau hoặc chữ nhỏ. Một dashboard có thể đạt yêu cầu kỹ thuật truy vấn nhưng thất bại trong vận hành nếu chỉ một người đứng gần đọc được.

Các thực hành nên kiểm tra:

- Title và unit đọc được từ vị trí xa nhất dự kiến;
- Màu critical/warning/normal có nhãn chữ hoặc ký hiệu hỗ trợ;
- Không chỉ dựa vào nét đứt/màu sắc để phân biệt nhiều series;
- Legend ngắn, đủ phân biệt và có tương phản phù hợp;
- Tooltips là thông tin bổ sung, không chứa thông tin quyết định duy nhất;
- Text trong panel descriptions và links có ngôn ngữ dễ hiểu;
- Không tự động thay đổi màn hình quá nhanh khiến người đọc không kịp xem.

### 16.2. Sử dụng ngữ nghĩa rõ khi có màu

Ví dụ một Stat:

| Số liệu | Nhãn hiển thị | Tín hiệu cần giữ |
|---|---|---|
| 0,2% HTTP 5xx | “Bình thường” nếu dưới ngưỡng được xác lập | Ngưỡng và đơn vị |
| 1,8% HTTP 5xx | “Cảnh báo – 1,8% 5xx” | Không chỉ màu vàng |
| 6,2% HTTP 5xx | “Nghiêm trọng – 6,2% 5xx” | Không chỉ màu đỏ |
| Không có sample | “Chưa có dữ liệu” | Không thay bằng 0% |
| Sample quá cũ | “Dữ liệu cũ – cần kiểm tra” | Hiển thị độ tươi/mốc thời gian |

Các trạng thái này **chỉ đúng khi có ngưỡng, số liệu và logic kiểm tra rõ ràng**. Không đặt status “Critical” cho một biểu đồ chỉ vì màu nền bị cấu hình nhầm; một **Grafana alert rule** có logic đánh giá riêng, không tự được tạo từ threshold trang trí trên panel.

### 16.3. Hỗ trợ người dùng dùng keyboard hoặc screen reader

Trên desktop, người dùng có thể điều hướng bằng bàn phím hoặc công cụ hỗ trợ. Khả năng accessibility của từng Grafana visualization phụ thuộc phiên bản/plugin; kiểm tra thực tế:

- Có thể đi đến links và các bộ lọc bằng keyboard không?
- Tiêu đề panel có đủ mô tả để người dùng nhận biết ý nghĩa?
- Một biểu đồ chỉ dùng màu có thể được bổ sung bảng dữ liệu/description không?
- Nút điều hướng có nhãn ý nghĩa, không chỉ icon?
- Thứ tự keyboard focus có hợp lý khi rows/tabs xuất hiện?

Đừng khẳng định mọi chart đã hỗ trợ screen reader hoàn chỉnh nếu chưa thử. Có thể cung cấp **Table panel tóm tắt** hoặc runbook dạng văn bản như đường truy cập thay thế.

### 16.4. Ngôn ngữ, múi giờ và định dạng số

Trong một NOC có nhân viên nói tiếng Việt và tiếng Anh, cần thống nhất các từ cốt lõi:

- HTTP 5xx: tỷ lệ, không phải số dòng log;
- Latency p95: phân vị, không phải mean;
- Requests/s: tốc độ, không phải tổng request;
- No data: không có kết quả, không phải bình thường;
- Last 1h: cửa sổ tương đối, dịch theo thời gian;
- Data age: thời gian từ sample đến hiện tại.

Kiểm tra cách hiển thị dấu phẩy thập phân, dấu phân cách hàng nghìn, timestamp và timezone. Nếu wallboard chạy ở Việt Nam, có thể ghi `ICT (UTC+07:00)` khi phù hợp, nhưng logs/traces lưu UTC cần đối chiếu chính xác.

## 17. Bảo mật và quyền truy cập khi trình chiếu

### 17.1. Màn hình lớn là bề mặt lộ dữ liệu

Màn hình treo tường hoặc chia sẻ họp có thể được nhiều người ngoài nhóm kỹ thuật nhìn thấy. Trước khi chiếu:

- Bỏ/separate panel có raw PII, email, địa chỉ IP nội bộ nhạy cảm, thông tin khách hàng hoặc SQL query chứa dữ liệu;
- Không hiển thị auth headers, tokens, API keys, session IDs, credentials;
- Giới hạn labels/annotations có thể chứa tên người dùng hoặc ticket nhạy cảm;
- Không chiếu raw logs hoặc full trace attributes nếu chưa rà soát;
- Cân nhắc che định danh service/cluster nếu cuộc họp có người ngoài phạm vi được cấp quyền;
- Tránh share URL chứa filters có giá trị nhạy cảm.

Việc ẩn trường bằng transformation, display override hoặc panel visibility **không tương đương với loại dữ liệu khỏi nguồn**. Người có quyền query datasource vẫn có thể truy vấn dữ liệu khác. Cần áp dụng masking/redaction và permissions phù hợp ở nguồn/collector/backend.

### 17.2. Tài khoản kiosk không nên có quyền quản trị

Thiết bị hiển thị chung nên có tài khoản/identity được quản lý theo chính sách tổ chức với quyền xem tối thiểu cần thiết. Không để quyền sửa dashboard, datasource hoặc alert trên màn hình công cộng chỉ để kiosk tự refresh. Tránh tài khoản dùng chung không kiểm soát audit hoặc session dài vô hạn; làm theo chính sách quản lý thiết bị và xác thực của doanh nghiệp.

### 17.3. Dashboard sharing khác datasource authorization

Các lớp cần kiểm tra:

1. Quyền vào tổ chức/folder/dashboard;
2. Quyền truy vấn Prometheus/Loki/Tempo/Pyroscope datasource;
3. Backend tenant/namespace isolation;
4. Data links dẫn sang hệ thống khác;
5. Export/screenshot và nơi lưu giữ;
6. Kênh phản hồi sự cố nếu màn hình không truy cập được.

Một title chứa “Production” không tạo ranh giới quyền production. Một kiosk ẩn sidebar cũng không chặn truy cập dữ liệu ngoài phạm vi nếu quyền backend rộng.

### 17.4. Chế độ họp khác chế độ NOC

Khi chia sẻ màn hình trong cuộc họp:

- Chọn dashboard không chứa thông tin nhạy cảm ngay từ đầu;
- Chuẩn bị absolute time range nếu review sự cố cũ;
- Đóng các tab khác có notifications/logs riêng tư;
- Tránh vô tình mở Explore sang tenant không nên chia sẻ;
- Ghi rõ ảnh/snapshot thuộc môi trường nào và có giới hạn phát tán không.

## 18. Provisioning và duy trì nhiều biến thể giao diện

### 18.1. Một bộ định nghĩa tín hiệu, nhiều cách trình bày

Nếu tổ chức quản lý dashboard-as-code, có thể duy trì:

- **Checkout – Overview:** tương tác desktop;
- **Checkout – Mobile:** một cột thông tin ưu tiên, ít panel;
- **Checkout – Wallboard:** mức tổng quan lớn, bộ lọc cố định;
- **Checkout – Incident Review:** các đồ thị và annotations dùng cho trình chiếu.

Mỗi dashboard có thể có UID riêng **nếu thực sự là một dashboard khác**, và title/description/links thể hiện rõ mục đích. Tuy nhiên, cùng SLI 5xx phải cùng định nghĩa logic trong PromQL/recording rules; tránh biến thể mobile tính lỗi theo một tập status khác bản wallboard.

### 18.2. Quy ước title, tags và UID

| Trường | Mục đích | Ví dụ |
|---|---|---|
| `title` | Tên người dùng thấy | Checkout – Wallboard – Production |
| `uid` | Định danh dashboard ổn định | `checkout-wallboard-prod` |
| `tags` | Tìm kiếm/phân loại | `sre`, `checkout`, `wallboard` |
| `description` | Mục tiêu và giới hạn | Tổng quan SLI, không thay alerting |
| `refresh` | Auto-refresh theo cấu hình | `1m` nếu được thiết kế |
| `time.from` / `time.to` | Khoảng mặc định | `now-1h` / `now` |
| Panel title | Câu hỏi cụ thể | p95 checkout có vượt 500 ms? |

Các trường trên là **minh họa khái niệm**; Grafana dashboard schema/API có thể thay đổi theo phiên bản.

### 18.3. Ví dụ JSON fragment

Đoạn sau chỉ minh họa fields liên quan đến preset wallboard, **không phải một file dashboard import hoàn chỉnh**:

```json
{
  "uid": "checkout-wallboard-prod",
  "title": "Checkout – Wallboard – Production",
  "tags": ["checkout", "sre", "wallboard"],
  "description": "Tổng quan lỗi, latency, traffic và freshness cho ca trực.",
  "timezone": "browser",
  "refresh": "1m",
  "time": {
    "from": "now-1h",
    "to": "now"
  },
  "panels": [
    {
      "id": 1,
      "title": "Bao nhiêu % yêu cầu checkout trả 5xx?"
    },
    {
      "id": 2,
      "title": "p95 checkout có vượt 500 ms không?"
    }
  ]
}
```

Fragment này thiếu nhiều fields cần thiết như datasource, targets, layout coordinates và fieldConfig; không copy nguyên fragment để import. Hãy thiết kế trong Grafana version mục tiêu, export dashboard hoặc dùng provisioning schema chính xác, rồi review diff.

### 18.4. Giữ tính nhất quán giữa các biến thể

Có thể lập bảng đối chiếu:

| Định nghĩa chung | Mobile | Wallboard | Review |
|---|---|---|---|
| 5xx ratio | Stat | Stat + xu hướng | Trước/sau sự cố |
| p95 | Stat + đường ngắn | Line và ngưỡng | Line có annotation |
| Traffic | Mini chart | Line | Bối cảnh volume |
| Freshness | Mốc dữ liệu gần nhất | Nhãn dữ liệu cũ rõ | Timestamp snapshot |
| Logs/Traces | Links Explore | Thống kê/tình trạng | Ví dụ đã chọn |

Nếu sửa metric name, nhãn service, histogram type, SLO threshold hoặc timezone, phải review **mọi biến thể**. Không để wallboard nói 1% critical nhưng mobile nói 5% critical cho cùng SLI nếu không có lý do nghiệp vụ.

### 18.5. Kiosk settings không nhất thiết nằm trong dashboard JSON

Một số thiết lập kiosk/fullscreen/playlist thuộc **trạng thái hiển thị hoặc URL/runtime** chứ không phải các trường dashboard JSON thông thường. Không tự bịa thuộc tính `kiosk: true` trong dashboard provisioning nếu phiên bản không hỗ trợ schema đó. Cấu hình kiosk trên thiết bị/chế độ chạy và xác minh sau deployment.

## 19. Case study: ba giao diện cho cùng dữ liệu Checkout

### 19.1. Bộ dữ liệu giả định

Một cụm production theo dõi bốn services. Trong 5 phút gần nhất, có các số liệu **hoàn toàn giả định**:

| Service | Traffic | HTTP 5xx | p95 | Tuổi sample |
|---|---:|---:|---:|---:|
| checkout | 900 req/s | 2,4% | 780 ms | 20 s |
| payment | 100 req/s | 6,0% | 1.300 ms | 25 s |
| catalog | 240 req/s | 0,3% | 250 ms | 20 s |
| auth | Không xác định | No data | No data | 15 phút trước |

Giả sử ngưỡng SLO để thảo luận là **5xx dưới 1% và p95 dưới 500 ms** (đây chỉ là ví dụ; mục tiêu thực tế do đội vận hành quy định). Từ dữ liệu trên:

- Payment có **tỷ lệ 5xx cao nhất** là 6%;
- Checkout có traffic cao hơn payment 9 lần và khoảng **21,6 lỗi/giây**, nếu tỷ lệ được tính trên cùng population; payment khoảng **6 lỗi/giây**;
- Catalog hiện dưới ngưỡng giả định;
- Auth **không được kết luận bình thường**, vì dữ liệu đã cũ/không có kết quả.

Chỉ nhìn tỷ lệ lỗi thì dễ ưu tiên payment, nhưng nếu ưu tiên theo tác động tuyệt đối, checkout có thể cần điều tra trước. Quyết định incident còn phụ thuộc mức độ quan trọng nghiệp vụ, SLO, số người dùng bị ảnh hưởng và sự nghiêm trọng khác.

### 19.2. Biến thể mobile

**Tên:** “Checkout – kiểm tra nhanh (mobile)”.

Sắp xếp theo một cột:

1. Selector service/environment nhỏ gọn;
2. “Tỷ lệ 5xx của service đã chọn?”;
3. “p95 có vượt 500 ms?”;
4. “Traffic đang tăng hay giảm?”;
5. “Dữ liệu mới nhất cách hiện tại bao lâu?”;
6. “Mở logs / traces / runbook”;
7. Bảng Top 3 services có lỗi (nếu cần).

Không đưa toàn bộ Table nhiều cột hoặc trace waterfall phức tạp vào vùng nhìn đầu tiên. Nếu cần chọn auth, hiển thị “No data / kiểm tra telemetry” chứ không tô xanh.

### 19.3. Biến thể bàn điều hành

**Tên:** “Checkout – Wallboard – Production”.

Một bố cục NOC gợi ý:

Không bắt buộc chia đúng 4 cột; nguyên tắc là **4 vùng nhìn đủ lớn**:

- **Trạng thái tổng quan:** SLI 5xx, p95, request rate, data freshness;
- **Xu hướng:** 5xx và p95 trong Last 60m với threshold/rollout marker;
- **Ảnh hưởng:** Top 5 services theo error ratio **và traffic**, không chỉ ratio;
- **Ngoại lệ:** auth không có data, incident đang mở, đường dẫn runbook.

Đặt filter production cố định hoặc xác nhận preset ngay sau reboot. Giữ các labels “WARNING/CRITICAL/NO DATA” rõ ràng; không cho một ô không có dữ liệu bị thay bằng số 0 và mảng xanh.

### 19.4. Biến thể trình chiếu incident review

**Tên:** “Checkout – sự cố 5xx và độ trễ – Review”.

Thứ tự có người dẫn:

1. **“Khi nào 5xx bắt đầu tăng?”** – biểu đồ 5xx có absolute time range, traffic và deploy marker;
2. **“Service nào chịu ảnh hưởng lớn nhất?”** – bar chart cả lỗi tuyệt đối và tỷ lệ;
3. **“p95 checkout và payment thay đổi thế nào?”** – so sánh cùng đơn vị;
4. **“Log và trace nào xác nhận giả thuyết?”** – một log/trace đã được kiểm tra quyền và PII;
5. **“Sau rollback, SLI đã trở về mức nền chưa?”** – trước/sau cùng định nghĩa metrics.

Không dùng danh sách raw log dài hoặc cả thư viện dashboards đang auto-refresh quá nhanh. Nếu dùng ảnh chụp, thêm ngày giờ, timezone, môi trường và nguồn.

### 19.5. Ba quyết định thiết kế khác nhau

| Quyết định | Mobile | Wallboard | Review |
|---|---|---|---|
| Interaction | Chạm, cuộn, drilldown | Gần như không thao tác | Người thuyết trình chuyển cảnh |
| Số panel lúc đầu | Rất ít | Ít nhưng bao quát | Theo câu chuyện |
| Time range | Theo alert hoặc last 15–60m | Relative last 1h | Absolute khoảng incident |
| Refresh | Manual/hợp lý | 30–60s minh họa | Tắt hoặc kiểm soát |
| Raw logs/traces | Link/chi tiết khi cần | Tránh | Chỉ ví dụ đã chọn |
| Auth/privacy | Người dùng cá nhân | Tài khoản xem tối thiểu | Rà soát người dự họp |
| No data | Hiện rõ | Cực kỳ nổi bật | Giải thích hạn chế |

## 20. Anti-patterns và cách sửa

| Anti-pattern | Tại sao có hại | Hướng sửa |
|---|---|---|
| Copy nguyên dashboard desktop lên TV | Chữ bé, legend dài, có quá nhiều chi tiết | Tạo wallboard tóm tắt và links điều tra |
| “Bật kiosk là đã responsive” | Kiosk chỉ ẩn chrome, không thay layout | Thử viewport thực, điều chỉnh panel count/size |
| Tất cả panels cùng cỡ | Không rõ mức ưu tiên | Đặt SLI và freshness nổi bật |
| 20 series trên một graph | Đọc từ xa không phân biệt | Top N, group, tách theo service |
| Raw logs chiếm nửa TV | Khó đọc và lộ dữ liệu | Dùng log count + link Explore |
| Dùng CPU thay availability | CPU thấp có thể khi service chết | Dùng SLI, traffic, error, freshness |
| “No data = 0” | Tạo trạng thái an toàn giả | Nhãn No data/Unknown riêng |
| Kiosk không có cảnh báo độc lập | Người trực có thể không nhìn đúng lúc | Alerting và routing riêng |
| Refresh 1s mọi panel | Tốn backend/browser không cần thiết | Chọn theo mục tiêu và ingest rate |
| Playlist đổi trang quá nhanh | Không đọc được | Tăng thời gian hoặc giảm số dashboards |
| Auto-refresh khi giải thích số liệu cũ | Dữ liệu “nhảy” giữa cuộc họp | Absolute range, tắt refresh/snapshot |
| Không hiện timezone | Mốc deploy/log bị lệch | Ghi timezone rõ |
| Legend chỉ là “Value” | Không biết đường nào thuộc service nào | Legend theo labels |
| Dùng % với metric raw cores | Sai nghĩa | Đổi query hoặc field unit/title |
| Dựa vào màu đỏ/xanh | Khó đọc với người rối loạn phân biệt màu | Dùng chữ + biểu tượng/threshold |
| Chỉ thử ở laptop | TV/browser/device khác | Test thiết bị thật và khoảng cách thật |
| URL có token | Lộ secret khi chiếu/chia sẻ | Dùng auth và secret management |
| Tài khoản kiosk quyền admin | Rủi ro bảo mật lớn | Viewer/quyền tối thiểu |
| Tên dashboard quá chung | Không phân biệt preset | Thêm service, mục tiêu và mode |
| Bản mobile, TV tính SLI khác nhau | Ca trực không thống nhất | Dùng chung query concept/recording rule |

## 21. Checklist nghiệm thu kỹ thuật và trải nghiệm

### 21.1. Checklist nội dung

- [ ] Dashboard title nói rõ hệ thống, audience và mục đích.
- [ ] Câu hỏi ưu tiên nằm trên vùng nhìn đầu tiên.
- [ ] Mỗi panel title khớp metric/log/trace query thực tế.
- [ ] Trục, đơn vị, ngưỡng và population đúng.
- [ ] Tỷ lệ lỗi có mẫu số hợp lệ.
- [ ] No data, lỗi truy vấn, không traffic và stale phân biệt được.
- [ ] Logs/traces không bị hiểu là số requests hoặc phân vị SLI.
- [ ] Những panel không cần thiết đã bị loại khỏi bản tổng quan.

### 21.2. Checklist giao diện

- [ ] Title, giá trị, legend và đơn vị đọc được trên thiết bị thật.
- [ ] Các series/nhóm có thể phân biệt mà không chỉ nhờ màu.
- [ ] Row/tab và thứ tự panel hợp logic trên mobile.
- [ ] Touch targets và links dễ thao tác trên điện thoại.
- [ ] Không cần hover mới biết trạng thái quan trọng.
- [ ] Không mất nội dung vì cắt chữ/scroll ngang không lường trước.
- [ ] Màn hình trình chiếu có một thông điệp trọng tâm mỗi cảnh.
- [ ] Đã thử light/dark theme nếu môi trường thực tế có thể đổi.

### 21.3. Checklist vận hành

- [ ] Time range, refresh và timezone được đặt đúng.
- [ ] Thời gian nguồn dữ liệu được kiểm tra, không chỉ đồng hồ browser.
- [ ] Query latency và browser rendering chấp nhận được.
- [ ] Kiosk/fullscreen/playlist thực sự hoạt động trên phiên bản Grafana được triển khai.
- [ ] Tài khoản kiosk có quyền tối thiểu, không chứa secrets.
- [ ] Mất mạng, logout, browser crash và monitor sleep có runbook.
- [ ] Alerting độc lập với dashboard đang chiếu.
- [ ] Drilldown links giữ đúng service/tenant/time context.
- [ ] Dashboard UID, tags, datasource UIDs và provisioning diff được review.
- [ ] Đã thử khi data source trả No data hoặc lỗi.

## 22. Thực hành: thiết kế ba phiên bản từ một dashboard

**Bối cảnh bài tập:** Nhóm SRE vận hành checkout dùng Prometheus, Loki và Tempo. Dashboard desktop hiện có 18 panels, 8 variables, 12 series trên biểu đồ latency, bảng 30 cột và raw log stream. Sếp muốn chiếu lên TV NOC; kỹ sư muốn xem trên điện thoại khi nhận alert; sau incident cần trình chiếu trong cuộc họp review.

Mục tiêu là tạo **ba thiết kế có cùng định nghĩa SLI**, không làm ba bản báo cáo với số liệu mâu thuẫn.

### Phần A — Định nghĩa câu hỏi và dữ liệu

1. Viết ba quyết định người xem phải đưa ra cho mobile, NOC và review.
2. Xác định nguồn metrics/error ratio/p95/traffic, logs và traces.
3. Ghi rõ các label service/environment và đơn vị của mỗi query.
4. Chọn một ngưỡng lỗi, một ngưỡng latency *giả định* và giải thích không phải chuẩn chung.
5. Xác định hành động khi No data, zero traffic và stale.
6. Kiểm tra xem có quyền truy cập đủ để dùng Loki/Tempo links không.

### Phần B — Bản mobile

7. Tạo bản dashboard mobile hoặc thử bố cục responsive sẵn có, không ghi đè dashboard gốc.
8. Đặt tên theo mục đích kiểm tra nhanh.
9. Đưa 5xx ratio, p95, request rate và freshness lên đầu.
10. Bỏ hoặc thay bảng 30 cột bằng Top 3–5 rows và link.
11. Giảm bộ lọc còn service/environment/time range thiết yếu.
12. Thử tại viewport hẹp (ví dụ 390 CSS px) và thiết bị thật nếu có.
13. Kiểm tra portrait/landscape, touch targets, tooltip và data links.
14. Mở logs/traces qua Explore; xác minh link không mất time context.

### Phần C — Bản wallboard

15. Tạo bản **Checkout – Wallboard – Production** hoặc tên theo quy ước tổ chức.
16. Chọn 4–8 thành phần thật sự giúp nhìn lướt, không phải số lượng bắt buộc.
17. Dùng các trạng thái Normal/Warning/Critical/No data có nhãn chữ và threshold đã định nghĩa.
18. Thêm request volume để tỷ lệ lỗi không làm sai cảm nhận tác động.
19. Đặt time range/refresh phù hợp, ví dụ Last 1h + 1m khi backend đáp ứng.
20. Bật kiosk và browser fullscreen theo khả năng phiên bản.
21. Kiểm tra độ đọc ở khoảng cách thực tế và resolution của TV.
22. Tạo tình huống No data bằng nguồn test/query mô phỏng được kiểm soát, không cố ý gây lỗi production.
23. Kiểm tra truy cập, logout, mất mạng và khôi phục hiển thị.
24. Xác minh alerting độc lập vẫn gửi tới on-call.

### Phần D — Bản trình chiếu

25. Chọn một incident giả định có From/To tuyệt đối, timezone rõ.
26. Lập 4–5 màn hình giải thích diễn biến: baseline → tăng lỗi → khoanh vùng → log/trace → hồi phục.
27. Đặt title mỗi màn hình thành câu hỏi hoặc kết luận được bằng chứng hỗ trợ.
28. Thêm annotation deploy/rollback nếu có.
29. Dùng dữ liệu đã kiểm tra và ẩn các trường nhạy cảm.
30. Tắt refresh khi cần giữ số liệu nhất quán, hoặc nói rõ màn hình đang live.
31. Kiểm tra font, legend, tương phản và độ dài text trên máy chiếu.
32. Có phương án snapshot được ghi thời điểm nếu network không ổn định.

### Phần E — Kiểm thử và bàn giao

33. Mở cả ba bản với cùng định nghĩa 5xx, p95 và request rate; so sánh cùng time range/scope.
34. Dùng Query inspector để so query variables, units và response errors.
35. Ghi lý do lựa chọn panel nào được giữ/bỏ ở từng bản.
36. Đo thời gian tải/refresh ở môi trường thử nghiệm.
37. Xác nhận URL/UID, quyền xem, data links và bộ lọc.
38. Viết runbook một đoạn: khi kiosk trống, người trực làm gì trước?
39. Nhờ một người khác xem thử TV từ xa và thao tác mobile bằng cảm ứng.
40. Ghi lại những điều chưa đạt để sửa trước khi publish.

### 22.1. Sản phẩm bàn giao

Học viên chuẩn bị:

- **Bảng mục tiêu:** audience, quyết định, dữ liệu, độ tươi và phương thức tương tác cho ba ngữ cảnh;
- **Bố cục:** screenshot/mockup hoặc dashboard thử nghiệm của mobile, wallboard và review;
- **Bảng query–unit:** 5xx ratio, p95, traffic, log count, trace links;
- **Ma trận tình huống:** normal, warning, critical, No data, stale, offline;
- **Bằng chứng kiểm thử:** thiết bị/viewport, time range, refresh, thời gian tải, quyền;
- **Runbook:** cách đưa wallboard trở lại hoạt động sau sự cố.

### 22.2. Rubric đề xuất

| Tiêu chí | Điểm tối đa | Cách chấm |
|---|---:|---|
| Hiểu đúng ba mục tiêu sử dụng | 15 | Không ép chung một bản không phù hợp |
| Đúng SLI, đơn vị, thời gian, nguồn | 20 | Query và title không mâu thuẫn |
| Bản mobile rõ và thao tác được | 15 | Một cột/ưu tiên, links, touch, readability |
| Wallboard đọc được từ xa | 15 | Nhãn, trạng thái, Top N, volume, freshness |
| Trình chiếu có câu chuyện | 10 | Mốc thời gian, thông điệp, bằng chứng |
| No data/stale/alerting | 10 | Không làm đẹp dữ liệu sai |
| Hiệu năng và kiosk/runtime | 10 | Refresh hợp lý, kiểm tra thiết bị |
| Bảo mật và bàn giao | 5 | Quyền tối thiểu, không lộ secrets |
| **Tổng** | **100** | Gợi ý đạt từ 80 điểm và không có lỗi sai SLI/No data nghiêm trọng |

## 23. Câu hỏi tự kiểm tra

1. Vì sao cùng một dashboard nhiều panel thường không phù hợp cả điện thoại và TV?
2. Điểm khác biệt quan trọng nhất giữa wallboard và bản trình chiếu có người dẫn là gì?
3. Trong 5 giây đầu nhìn wallboard, người trực cần biết gì?
4. Vì sao độ phân giải 4K không tự làm font dễ đọc từ xa?
5. Kiosk mode, browser fullscreen và playlist khác nhau ra sao?
6. Bật kiosk có tự sắp xếp lại panels hoặc tối ưu query không?
7. Grafana alert rule và threshold màu của panel khác nhau thế nào?
8. Vì sao No data không nên được tô thành “Bình thường”?
9. Refresh 5 giây có bảo đảm sample Prometheus mới hơn 5 giây không?
10. “Last 1h” có đồng nghĩa `rate(metric[5m])` tính trung bình 1 giờ không?
11. Vì sao cần theo dõi data freshness riêng trên wallboard?
12. Người xem nhiều services thì ratio gộp nên tính như thế nào?
13. Với hai services 1%/10.000 requests và 10%/100 requests, có nên xếp hạng ảnh hưởng chỉ theo % không?
14. Vì sao log timeout count không phải số request timeout?
15. Một trace waterfall có đại diện p95 toàn service không?
16. Vì sao nên hạn chế raw logs và trace details trên TV công cộng?
17. Trên mobile, tại sao một Table ba cột cộng link thường hữu ích hơn Table 20 cột?
18. Multi-value/All có thể làm title ghi cứng “checkout” sai thế nào?
19. Playlist đổi trang quá nhanh gây vấn đề gì?
20. Khi review incident cũ, nên dùng relative hay absolute time range?
21. Vì sao một panel nhiều series có thể khó dùng hơn hai panel tách?
22. Có nên đưa API key vào URL kiosk để tự đăng nhập không?
23. Vì sao không nên coi kiosk ẩn sidebar là biện pháp bảo mật?
24. Một dashboard mobile và wallboard có nên tính 5xx theo hai định nghĩa khác nhau không?
25. Sau khi chuyển dashboard sang TV, cần kiểm tra những điều gì trên thiết bị thật?

**Gợi ý:** (1) khác người xem/khoảng cách/tương tác; (2) wallboard liên tục để nhìn lướt, presentation theo câu chuyện; (3) trạng thái, tác động, độ tươi, bước tiếp; (4) font/zoom/kích thước vật lý vẫn nhỏ; (5) ẩn Grafana chrome, ẩn browser chrome, luân phiên dashboards; (6) không; (7) threshold chủ yếu trình bày, alert rule đánh giá và định tuyến riêng; (8) tạo an toàn giả; (9) không; (10) không; (11) refresh không bảo đảm ingest; (12) tổng lỗi/tổng requests cùng population; (13) không, phải xét volume; (14) log lines có thể không tương ứng 1:1 requests; (15) không; (16) dày và có thể lộ PII; (17) đọc và chạm dễ; (18) đang gộp nhiều services; (19) người xem bỏ lỡ dữ liệu; (20) absolute khi cần tái hiện ổn định; (21) giảm nhiễu/đơn vị lẫn lộn; (22) không; (23) không thực thi backend permission; (24) không; (25) khoảng cách, độ phân giải, zoom, freshness, quyền, tốc độ, mất mạng, kiosk và refresh.

## 24. Ghi nhớ

**Thiết kế cho màn hình nhỏ, bàn điều hành và chế độ trình chiếu** bắt đầu bằng việc xác định **ai xem, xem từ đâu, cần quyết định gì và có thể tương tác ra sao**. Điện thoại cần ít panel, thứ tự ưu tiên rõ, touch targets và links điều tra. Bàn điều hành cần các SLI quan trọng, nhãn đọc được từ xa, traffic để diễn giải tỷ lệ, dữ liệu mới và trạng thái No data/stale tách biệt. Trình chiếu cần các biểu đồ có câu chuyện, absolute time range hoặc snapshot khi muốn tái hiện, annotations và giải thích giới hạn.

Grafana kiosk/fullscreen/playlist giúp tối ưu **không gian và cách chuyển dashboard**, nhưng không tự sửa bố cục, query hay quyền. Auto-refresh không đồng nghĩa dữ liệu mới; panel threshold không thay alerting; một dòng log hay trace không đại diện toàn bộ lưu lượng. Chọn layout, visualization, query resolution, variables và permissions theo thiết bị, nhưng giữ **cùng định nghĩa SLI/đơn vị/nguồn** trên mọi biến thể. Cuối cùng, nghiệm thu trên **màn hình và khoảng cách thật**, kể cả khi mất dữ liệu, mất mạng, refresh và đổi service.
