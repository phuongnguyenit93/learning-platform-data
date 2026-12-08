# Chọn kích thước, khoảng cách và vị trí panel theo mức quan trọng

> **Chương:** Bố cục linh hoạt  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Phạm vi:** Thiết kế dashboard Grafana cho metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng panels, Explore, variables, transformations, data links, phân quyền và provisioning để xây bố cục dễ theo dõi, dễ điều tra sự cố và không gây hiểu nhầm khi màn hình, thời gian hoặc phạm vi dữ liệu thay đổi.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định **mức quan trọng của panel** từ câu hỏi vận hành, mức ảnh hưởng khi bỏ lỡ tín hiệu, tốc độ cần ra quyết định và hành động tiếp theo.
2. Phân biệt **kích thước**, **khoảng cách**, **vị trí**, **thứ tự đọc** và **độ ưu tiên nội dung**; không lấy kích thước panel thay cho chất lượng phép đo.
3. Phân bố các panel trên dashboard theo cấu trúc **tổng quan → bất thường → phân rã → bằng chứng** để người trực phát hiện và điều tra nhanh.
4. Tổ chức **lưới dashboard cổ điển 24 cột** của Grafana với các thuộc tính vị trí tương đương **x, y, w, h**, đồng thời nhận biết các loại layout và điều khiển có thể khác theo phiên bản.
5. Chọn chiều rộng và chiều cao phù hợp với **Stat, Gauge, Time series, Table, State timeline, Logs** và các liên kết tới Traces/Explore.
6. Dùng **khoảng trắng, nhóm nội dung, hàng (Row), tiêu đề, văn bản mô tả và liên kết** để hình thành hệ phân cấp thị giác.
7. Đánh giá khả năng đọc ở màn hình lớn, laptop, màn hình hẹp và với người dùng cần hỗ trợ tiếp cận.
8. Giải thích mối quan hệ giữa kích thước panel, **Max data points**, query step, số series, transformations và chi phí truy vấn; không nhầm “đồ thị rõ hơn” với “telemetry chính xác hơn”.
9. Tạo bố cục có thể giữ nhất quán qua **variables, dashboard links, provisioning và quyền truy cập**.
10. Hoàn thành bài lab và bảo vệ được quyết định tại sao panel này lớn hơn hoặc xuất hiện trước panel khác.

**Câu hỏi trung tâm:** “Người trực mở dashboard trong 10–30 giây đầu tiên sẽ thấy tín hiệu nào trước, hiểu điều gì và biết bấm vào đâu để xác minh?”

## 2. Bố cục là cách ưu tiên quyết định, không chỉ là trang trí

Một dashboard có thể chứa toàn bộ chỉ số đúng mà vẫn **khó dùng** nếu người xem phải cuộn qua 20 panel để tìm error ratio hoặc không phân biệt được cái nào là tình trạng hiện tại và cái nào là thống kê 24 giờ.

Một bố cục tốt trả lời theo thứ tự:

1. **Chuyện gì đang xảy ra?** Service có dấu hiệu lỗi, chậm, quá tải hoặc mất dữ liệu không?
2. **Nặng tới mức nào?** Error ratio, số requests bị ảnh hưởng, thời gian và xu hướng.
3. **Phạm vi ở đâu?** Region, service, route, version, dependency hay pod nào?
4. **Bằng chứng chi tiết ở đâu?** Logs Loki, traces Tempo, annotations deploy, runbook.
5. **Quyết định hoặc hành động nào có thể làm tiếp?** Điều tra, chuyển người phụ trách, mitigation theo runbook hoặc xác minh phục hồi.

**Nguyên tắc:** Thứ tự và diện tích panel phải phù hợp thứ tự ra quyết định. Không phóng to một metric chỉ vì widget đó có đồ họa đẹp.

### 2.1. Ba cấp độ chú ý

| Mức | Vai trò | Ví dụ | Vị trí và diện tích gợi ý |
|---|---|---|---|
| **P1 — Phải thấy ngay** | Phát hiện ảnh hưởng người dùng và mất khả năng quan sát | 5xx ratio, RPS, latency p95, probe health, telemetry freshness | Phần đầu dashboard; Stat rõ và Time series đủ rộng |
| **P2 — Khoanh vùng** | Tìm nhóm gây sự cố, so trước–sau deploy | 5xx theo region/version/route; saturation; deployment annotations | Ngay dưới P1, nhóm theo câu hỏi |
| **P3 — Bằng chứng chi tiết** | Xem raw logs, traces, instance/route cụ thể | Bảng lỗi, LogQL, traces link, full list, metadata | Bên dưới, vùng có thể mở rộng hoặc dashboard chuyên sâu |

P1/P2/P3 chỉ là cách phân nhóm trong bài; không phải severity level hay tiêu chuẩn gán nhãn mặc định của Grafana.

### 2.2. Ví dụ hai màn hình có cùng dữ liệu

**Bố cục khó sử dụng:**

~~~text
┌──────────────────┬──────────────────┬──────────────────┐
│ 200 instance IDs │ Chi tiết logs    │ Logo / mô tả dài│
├──────────────────┼──────────────────┼──────────────────┤
│ Metadata deploy  │ CPU một pod      │ Error ratio nhỏ │
├──────────────────┴──────────────────┴──────────────────┤
│ Bảng 500 routes, phải cuộn rất lâu                     │
└────────────────────────────────────────────────────────┘
 5xx trend và SLO nằm ở phía dưới màn hình
~~~

**Bố cục theo quyết định:**

~~~text
┌──────────────┬──────────────┬──────────────┬──────────────┐
│ Health      │ 5xx ratio    │ RPS          │ p95 latency  │
├──────────────┴──────────────┼──────────────┴──────────────┤
│ 5xx ratio qua thời gian     │ RPS + p95 qua thời gian     │
│ kèm deploy annotations      │ so trước và sau sự cố       │
├─────────────────────────────┼─────────────────────────────┤
│ 5xx theo region/version     │ Top errors theo route      │
├─────────────────────────────┴─────────────────────────────┤
│ Đi sâu: Explore Prometheus / Loki logs / Tempo traces    │
└───────────────────────────────────────────────────────────┘
~~~

Bố cục thứ hai đặt các tín hiệu quan trọng ở chỗ dễ tìm, sau đó phân rã và mở bằng chứng. Nó không cần nhiều panel hơn để hiệu quả hơn.

## 3. Chọn mức quan trọng của panel theo câu hỏi vận hành

Trước khi di chuyển các panel, hãy lập **bảng phân loại**. Không xếp ưu tiên chỉ bằng số lần metric được nhắc tới trong tài liệu.

| Câu hỏi | Tín hiệu | Quyết định hỗ trợ | Độ ưu tiên thường gặp |
|---|---|---|---|
| Người dùng có đang bị ảnh hưởng? | Availability, 5xx, latency, traffic | Nhận diện/đánh giá incident | P1 |
| Telemetry có còn đáng tin không? | Freshness, No data, up/probe | Có thể tin các Stat khác không? | P1 |
| Lỗi có tập trung ở một vùng/version? | 5xx theo region, version, route | Khoanh vùng và kiểm tra rollout | P2 |
| Có thành phần quá tải không? | CPU, queue, connections, saturation | Điều tra bottleneck | P2 |
| Những thay đổi nào diễn ra? | Deploy, config, incident annotations | Kiểm tra mốc tương quan | P2 |
| Log lỗi có pattern nào? | Loki log stream và fields | Tìm error signature | P3 |
| Request chậm qua dependency nào? | Tempo trace spans | Kiểm tra đường request | P3 |
| Mỗi pod có bao nhiêu labels? | Bảng metadata dài | Chẩn đoán sâu | P3 |

Độ ưu tiên **phụ thuộc persona**. Với người điều tra sự cố mạng, saturation/latency theo node có thể là P1. Với SRE dịch vụ checkout, business 5xx và traffic thường gần đầu hơn.

### 3.1. Một cách chấm điểm để tranh luận có căn cứ

Nhóm có thể thử cho mỗi panel ba điểm từ 1 đến 3:

- **Tác động nếu bỏ lỡ (I):** 1 = thấp, 3 = ảnh hưởng lớn tới người dùng.
- **Tính khẩn cấp (U):** 1 = có thể xem sau, 3 = cần thấy ngay khi mở.
- **Khả năng dẫn tới hành động (A):** 1 = thông tin tham khảo, 3 = có điều tra/mitigation rõ ràng.

Điểm minh họa:

\[
P = 3I + 2U + A
\]

Ví dụ:

| Panel | I | U | A | P |
|---|---:|---:|---:|---:|
| Checkout 5xx ratio | 3 | 3 | 3 | 18 |
| Telemetry freshness | 3 | 3 | 3 | 18 |
| p95 latency | 3 | 2 | 3 | 16 |
| Bảng pod metadata | 1 | 1 | 2 | 7 |

Đây là **công cụ thảo luận**, không phải công thức chuẩn của Grafana. Cần cân nhắc thêm tính tin cậy, số lượng người xem, chi phí query và khả năng hiển thị trên màn hình. Một panel quan trọng nhưng dữ liệu không đáng tin không nên được làm nổi bật mà thiếu nhãn cảnh báo.

### 3.2. Tiêu chí phụ để chọn diện tích

Hai panel có cùng ưu tiên không nhất thiết cùng kích thước:

- **Stat** thường chỉ cần một số, đơn vị, tiêu đề và trạng thái → ô nhỏ có thể đủ.
- **Time series** cần chiều ngang để thấy thay đổi theo thời gian → ô rộng hơn.
- **Table** cần chiều rộng cho các cột và chiều cao cho số hàng cần đọc → không nên ép bằng kích thước Stat.
- **State timeline** cần chiều rộng của trục thời gian và chiều cao theo số nhóm → phụ thuộc số hàng.
- **Logs** có dòng dài, nhiều trường → thường cần không gian đọc hoặc mở Explore.
- **Trace** có cây spans, thao tác mở/đóng → thường hợp với trang/Explore chi tiết hơn một panel bé.

**Kích thước theo yêu cầu của thông tin**, không chỉ theo độ nghiêm trọng.

## 4. Lưới (grid) và tọa độ panel của Grafana

Trong **kiểu dashboard grid cổ điển** của Grafana, diện tích ngang thường được chia thành **24 cột logic**. Mỗi panel có vị trí và kích thước ở dạng tương đương:

~~~json
{
  "gridPos": {
    "x": 0,
    "y": 0,
    "w": 12,
    "h": 8
  }
}
~~~

Các trường có ý nghĩa khái niệm:

| Trường | Ý nghĩa | Ví dụ |
|---|---|---|
| **x** | Vị trí bắt đầu theo cột tính từ trái | x=0 |
| **y** | Vị trí bắt đầu theo hàng logic từ trên xuống | y=0 |
| **w** | Chiều rộng theo số cột logic | w=12: một nửa lưới 24 cột |
| **h** | Chiều cao theo đơn vị lưới | h=8: cao hơn Stat h=4 |

Với lưới 24 cột, một panel bình thường cần thỏa **x ≥ 0**, **w > 0** và **x + w ≤ 24**. Giá trị y/h theo đơn vị lưới, **không phải số pixel cố định trên mọi màn hình**.

Một số phiên bản Grafana có các trải nghiệm bố cục linh hoạt khác như grid tự động, Rows hoặc Tabs và cách lưu schema có thể khác. Vì vậy, ví dụ gridPos bên dưới chỉ áp dụng cho **classic grid/định dạng tương ứng**, không phải khẳng định mọi dashboard mới đều lưu cùng một cấu trúc.

### 4.1. Các kích thước ngang dễ bố trí

Trong lưới 24 cột:

| Số panel trên hàng | Độ rộng mỗi panel | Ví dụ |
|---|---:|---|
| 1 | 24 | Biểu đồ tổng quan rộng |
| 2 | 12 | Hai Time series so sánh |
| 3 | 8 | Ba nhóm metrics cùng tầm quan trọng |
| 4 | 6 | Bốn Stat KPI |
| 6 | 4 | Chỉ nên dùng cho KPI/indicator rất gọn, nếu đọc được |

Không coi đây là công thức phải tuân thủ. Nếu một tiêu đề, đơn vị hoặc giá trị không còn đọc được ở w=6, phải tăng độ rộng, rút gọn nhãn có chủ đích hoặc giảm số panel.

### 4.2. Ví dụ x, y, w, h có bố cục hợp lệ

~~~text
Hàng 1 (y=0, h=4):
  Health        x=0  w=6
  Error ratio   x=6  w=6
  RPS           x=12 w=6
  p95 latency   x=18 w=6

Hàng 2 (y=4, h=9):
  Error ratio time series    x=0  w=12
  RPS + latency time series  x=12 w=12

Hàng 3 (y=13, h=9):
  5xx by region/version      x=0  w=12
  Top failing routes         x=12 w=12
~~~

Tại mỗi hàng, tổng chiều rộng các panel kề nhau là 24 và không có chồng lấp vị trí logic. Một dashboard thật có thể được Grafana tự sắp vị trí khi người dùng kéo thả hoặc khi layout xử lý va chạm; hãy kiểm tra kết quả sau khi lưu.

### 4.3. Chiều cao không chỉ là “đủ để nhìn thấy”

- Stat h nhỏ có thể ổn nếu tiêu đề, số, đơn vị và ngưỡng không bị cắt.
- Time series h quá thấp khiến các đường nhiều series, legend và annotation chồng lên nhau.
- Table h quá thấp chỉ hiển thị một hàng, người dùng phải cuộn dù chiều ngang còn thừa.
- Logs h quá thấp khiến việc đọc timestamp/message rất vất vả.
- State timeline h cần theo số hàng service/region hiển thị.

**Không để chiều cao của mọi panel giống nhau một cách máy móc.** Tính cân bằng thị giác quan trọng nhưng không được làm mất dữ liệu cần đọc.

## 5. Lập hệ phân cấp: phía trên dành cho tín hiệu thiết yếu

Một cách sắp xếp theo bốn tầng:

~~~mermaid
flowchart TD
    A["Tầng 1: Tổng quan tình trạng hiện tại"] --> B["Tầng 2: Diễn biến và mốc sự kiện"]
    B --> C["Tầng 3: Phân rã theo region, version, route"]
    C --> D["Tầng 4: Logs, traces, raw details và runbooks"]
~~~

### 5.1. Tầng 1 — Nhìn nhanh trong vài giây

Thường gồm 3–5 KPI tiêu biểu:

- Availability hoặc health probe, ghi rõ **loại health**.
- Error ratio 5xx và mẫu số/traffic cần thiết.
- Request rate, với đơn vị requests/s.
- p95 latency, với đơn vị seconds hoặc milliseconds đúng.
- Freshness/No data của nguồn nếu mất telemetry có rủi ro lớn.

Stat nên có **số lớn vừa đủ**, tiêu đề ngắn, đơn vị đúng và value mapping/threshold có ý nghĩa. Với chỉ số nhạy theo thời gian, có thể hiển thị xu hướng nhỏ/sparkline nếu visualization và cấu hình hỗ trợ, nhưng không thay được một Time series rõ ràng bên dưới.

### 5.2. Tầng 2 — Diễn biến qua thời gian

Đặt các Time series rộng, dễ thấy:

- Error ratio và số requests lỗi theo cùng phạm vi.
- RPS, p95 latency, saturation.
- Các deployment annotations/incident markers trên biểu đồ có hỗ trợ.

Tầng này thường cần **nhiều diện tích hơn** Stat vì câu hỏi là “tín hiệu thay đổi từ khi nào, kéo dài bao lâu và có liên quan mốc nào?”.

### 5.3. Tầng 3 — Tìm nơi ảnh hưởng

Các panel phân rã:

- 5xx theo region và deployment version.
- Top routes có nhiều lỗi; kèm traffic để tránh tỷ lệ nhiễu.
- Queue depth, CPU throttling hoặc database latency theo dependency.
- State timeline theo service hoặc region.
- Bảng error signatures, endpoint/status code.

Nếu nhiều nhóm, ưu tiên **Top N có ghi cách chọn và cách xem phần còn lại**. Đừng giấu service ít traffic nhưng quan trọng trong một hàng Other mà không có đường drill-down.

### 5.4. Tầng 4 — Bằng chứng và hành động

Phần chi tiết có thể là:

- Panel logs có số dòng vừa phải hoặc liên kết thẳng Explore Loki theo time range đã chọn.
- Liên kết trace ID hoặc Explore Tempo.
- Event table chứa deploy/incident timeline.
- Dashboard link tới runbook, release details, postmortem.
- Bảng cấu hình/pod metadata dành cho người điều tra chuyên sâu.

Không đặt một khung trace quá nhỏ khiến người dùng không mở được span tree. Đối với thông tin dài, **link sang không gian làm việc chuyên sâu** có thể tốt hơn việc cố nhồi vào dashboard tổng quan.

## 6. Chọn kích thước theo loại visualization

| Visualization | Độ rộng gợi ý ban đầu | Chiều cao gợi ý | Điều phải đọc được |
|---|---|---|---|
| **Stat / trạng thái** | 6–8 cột | Thấp–vừa | Tên, số, đơn vị, No data, freshness |
| **Gauge** | 6–8 cột | Vừa | Giá trị, thang, ngưỡng, không bị mất nhãn |
| **Time series** | 12–24 cột | Vừa–cao | Trục thời gian, chú giải, biến động và annotations |
| **Bar chart** | 12–24 cột | Theo số nhóm và độ dài tên | Tên nhóm, giá trị và thứ tự |
| **Bar gauge** | 8–12 cột | Theo số hàng/series | Không bị cắt labels quan trọng |
| **Table** | 12–24 cột | Theo số hàng cần đọc | Các cột chính, unit, sorting, links |
| **State timeline** | 12–24 cột | Cao theo số region/service | Các đoạn trạng thái và timestamps |
| **Status history** | 12–24 cột | Cao theo số hàng/nhịp mẫu | Khoảng No data và mốc thời gian |
| **Logs** | 16–24 cột hoặc Explore | Cao | Timestamp, service, severity, message |
| **Traces** | Trang drill-down/Explore | Theo spans | Call tree, timing, dependency, attributes |

Các con số chỉ là **điểm xuất phát trong classic grid**, không phải quy tắc cứng. Các layout khác hoặc màn hình hẹp có thể sắp xếp khác, và một dashboard chỉ có hai panel quan trọng hoàn toàn có thể cho mỗi panel toàn chiều ngang.

### 6.1. Không so bằng chiều rộng tuyệt đối của số

Một Stat hiển thị “0.03” không rõ nghĩa bằng “3.0% 5xx / 5m”. Một ô lớn nhưng unit sai có thể gây nguy hiểm hơn một ô nhỏ có định nghĩa đúng.

Với số rất dài, dùng định dạng compact khi phù hợp nhưng vẫn cần hover/description hoặc query để xem giá trị chuẩn xác.

### 6.2. Thời gian là chiều thông tin quan trọng

Time series chứa các mốc t, cần đủ chiều ngang để thấy một spike 30 giây giữa nhiều điểm. Tuy nhiên, **mở rộng panel** không tự làm Prometheus scrape nhanh hơn; nó có thể khiến Grafana tính Max data points/interval khác và gửi step khác, tùy cấu hình.

Khi điều tra một spike bị bỏ lỡ, phải xem time range, query step, rate window, dữ liệu raw và retention, chứ không chỉ kéo rộng panel.

### 6.3. Chiều cao của Table phải phục vụ thao tác

Một bảng Top 10 lỗi gồm 10 dòng và cột route, lỗi, RPS, error ratio thường cần nhiều chiều cao hơn một Stat. Nếu trong diện tích cho phép chỉ thấy 2 dòng, có thể:

- Tăng chiều cao.
- Giảm số cột hoặc dùng Organize fields hợp lý.
- Chuyển bảng dài sang dashboard chi tiết.
- Dùng pagination/filter khi phù hợp với phiên bản.
- Giữ một bảng Top 5 ngắn trên overview và link tới bảng đầy đủ.

Đừng xóa cột request count khi bảng xếp theo error ratio, vì người xem cần mẫu số để đánh giá độ tin cậy.

## 7. Khoảng cách và khoảng trắng: công cụ phân nhóm

**Khoảng trắng (whitespace)** giúp mắt người xem nhận biết đâu là các nhóm câu hỏi khác nhau. Nhưng lạm dụng khoảng trống có thể đẩy P1 xuống dưới vùng nhìn thấy.

### 7.1. Ba mức khoảng cách hữu ích

| Mức | Dùng khi | Ví dụ |
|---|---|---|
| **Hẹp** | Hai panel trả lời cùng một câu hỏi | Error ratio và traffic cùng hàng |
| **Vừa** | Chuyển sang nhóm phân tích liên quan nhưng khác mục đích | KPI hàng đầu → Time series |
| **Rõ ràng/lớn hơn** | Bắt đầu nhóm thông tin có hành động khác | Overview → Logs/Traces/Raw detail |

Trong classic grid, nhiều khoảng cách được tạo ra bởi hệ lưới/panel chrome và cách đặt hàng; không cần cố tạo “panel rỗng” lớn để trang có vẻ đẹp. Có thể dùng Row, section heading hoặc Text panel khi chúng giúp người xem hiểu phần mới.

### 7.2. Nhóm theo câu hỏi, không theo đội ngũ sở hữu

Ví dụ:

- **“Người dùng có đang bị ảnh hưởng?”**: 5xx, availability, latency, RPS.
- **“Ảnh hưởng tập trung ở đâu?”**: region, service version, route.
- **“Nguyên nhân có thể ở đâu?”**: dependency, queue, database, logs/traces.

Điều này thường dễ đọc hơn chia cứng theo “panel team A, panel team B, panel team C” khi người trực cần giải quyết một luồng incident xuyên đội ngũ.

### 7.3. Giảm đường ranh trang trí

Các panel tự có header, border/background tùy theme. Thêm nhiều đường kẻ, Text panel rỗng hoặc hàng ngang lớn có thể khiến thông tin bị chia vụn.

Một quy tắc thực hành: **nếu bỏ một khoảng cách hoặc khung viền mà người xem vẫn hiểu rõ nhóm nội dung, hãy cân nhắc bỏ nó**.

### 7.4. Giữ tương quan cạnh nhau

Các panel cần so nên đặt gần nhau:

- Error ratio cạnh RPS để biết mẫu số traffic.
- p95 cạnh latency của dependency để so thời điểm.
- Trước–sau deploy cùng trục thời gian.
- Healthy/Degraded state cạnh Time series giải thích state.
- Version mới và cũ có cùng scale nếu so trực tiếp.

Đừng tách error ratio khỏi RPS bằng năm panel ít liên quan; việc cuộn lên xuống làm tăng nguy cơ đọc nhầm thời gian hoặc môi trường.

## 8. Vị trí panel và hướng đọc

### 8.1. Từ trái sang phải, trên xuống dưới

Trong nhiều ngữ cảnh người xem tiếng Việt/tiếng Anh, thông tin thường được quét từ phía trên và từ trái qua phải. Vì thế:

- Đặt nhóm P1 ở hàng đầu.
- Trong cùng một hàng, đưa tín hiệu quyết định nhanh lên trước.
- Đặt panel bổ sung chứng cứ **ngay dưới** panel cảnh báo khi có thể.
- Tạo tên nhóm cho tầng phân tích tiếp theo.
- Đừng giả định mọi người nhìn màn hình toàn chiều rộng; thử ở laptop.

Bố cục không phải quy tắc tuyệt đối về hành vi mắt người dùng. Cần kiểm thử với đối tượng thật và tránh giấu tín hiệu khẩn cấp ở vị trí ít được chú ý.

### 8.2. Ghép hai panel cạnh nhau khi so sánh có ý nghĩa

Tốt:

~~~text
┌───────────────────────┬─────────────────────────┐
│ Error ratio prod      │ RPS prod                │
│ Cùng service/time     │ Cùng service/time       │
└───────────────────────┴─────────────────────────┘
~~~

Dễ gây hiểu lầm:

~~~text
┌───────────────────────┬─────────────────────────┐
│ Error ratio prod      │ RPS staging             │
│ Last 1h               │ Yesterday               │
└───────────────────────┴─────────────────────────┘
~~~

Nếu cố ý so hai môi trường hoặc hai khoảng thời gian, phải **ghi rõ scope và time shift** để người xem không tưởng chúng đồng nhất.

### 8.3. Các vùng cần ưu tiên phản hồi nhanh

Phần trên cùng của dashboard thường thích hợp cho:

- Time picker và variables quan trọng.
- Chỉ số đang ảnh hưởng người dùng.
- Thông điệp thiếu telemetry, nếu có.
- Một số đường điều tra chính.

Đừng đưa danh sách 30 variables hoặc một đoạn hướng dẫn dài lên đầu khiến chỉ số P1 rơi khỏi vùng nhìn thấy. Những biến hiếm dùng có thể chuyển sang dashboard chi tiết hoặc cấu trúc điều hướng thích hợp.

## 9. Cách tổ chức dashboard dài bằng Rows và trang chuyên biệt

Khi một dashboard có nhiều panel, giải pháp không luôn là giảm từng panel đến mức khó đọc.

### 9.1. Dùng Rows khi giúp người xem đổi cấp chi tiết

Một số kiểu dashboard Grafana hỗ trợ **Rows/collapsible groups** theo phiên bản và layout. Có thể tổ chức:

~~~text
[01] Health & User Impact       (mở mặc định)
     KPI, 5xx, RPS, latency

[02] Scope & Change Events      (mở hoặc tùy vai trò)
     Region, version, deployment markers

[03] Infrastructure Details     (thu gọn khi chưa cần)
     CPU, memory, queue, connection pools

[04] Logs & Trace Investigation (thu gọn hoặc link đi)
     Log patterns, trace links, raw details
~~~

Khi người dùng thu gọn một Row, không nên hiểu là telemetry đã biến mất; đây chỉ là cách tổ chức giao diện. Hành vi query của các panel bị thu gọn có thể khác theo phiên bản và plugin; đo lường thay vì mặc định nó luôn giảm tải.

### 9.2. Một dashboard không phải luôn đủ cho mọi persona

Có thể thiết kế hai trang:

- **Service overview:** rất ít panel, phù hợp on-call trong 30 giây đầu tiên.
- **Incident investigation:** có phân rã region/version/route, logs/traces, deployment events, nhiều controls.

Khi có nhiều team sử dụng, có thể thêm dashboard riêng cho database/network nhưng giữ đường link hai chiều. Việc lặp lại tất cả panel vào mọi dashboard khiến chi phí và maintenance tăng.

### 9.3. Đặt liên kết nơi người dùng cần

Một data link cạnh đỉnh 5xx có ích hơn một danh sách link vô hướng ở cuối trang. Tuy nhiên, phải phân biệt:

- **Panel data link:** mở Explore hoặc dashboard chi tiết với variables/time range.
- **Dashboard link:** chuyển sang dashboard khác.
- **Correlation/exemplar:** đi từ metric/log sang trace khi dữ liệu và cấu hình hỗ trợ.

Link cần **hoạt động trong vai trò Viewer**, không chỉ khi đăng nhập Admin.

## 10. Cân bằng số lượng panel với nội dung hữu ích

Một dashboard 50 panel có thể đúng kỹ thuật nhưng quá tải nhận thức. Trước khi thêm panel, hỏi:

1. Nó trả lời một câu hỏi chưa được panel khác trả lời?
2. Nó thay đổi một hành động hoặc quyết định?
3. Nó có thể trở thành một field/breakdown trên panel hiện có không?
4. Nó có biến phù hợp để thu hẹp phạm vi thay vì sao chép 20 panel?
5. Nó có nên là một trang/Row chi tiết thay vì xuất hiện trên overview?

### 10.1. Không nhân bản panel chỉ vì nhiều region

Grafana có cơ chế lặp panel hoặc Row theo variable (tùy phiên bản/layout). Khi lặp theo region, có thể nhanh chóng tạo hàng chục biểu đồ.

Rủi ro:

- Mỗi panel trở nên quá hẹp.
- Thứ tự sau khi variable thay đổi khó dự đoán.
- Số queries và lượng dữ liệu tăng.
- Người xem phải cuộn nhiều để tìm region lỗi.

Cân nhắc một Time series **sum by(region)** hoặc Table Top N theo region, sau đó drill-down vào một region bằng variable.

### 10.2. Đừng bỏ mất ngữ cảnh vì muốn dashboard ít panel

Nếu giảm từ 20 panel xuống 4 panel nhưng loại bỏ **RPS**, người xem chỉ thấy error ratio mà không biết có traffic hay không. Vì vậy, cắt giảm phải dựa vào **hành động cần hỗ trợ**, không đơn thuần số lượng.

## 11. Bố cục theo nhóm tín hiệu metrics, logs và traces

Grafana có thể truy vấn nhiều datasource nhưng không nên ép mọi loại tín hiệu vào cùng một dạng panel và diện tích.

### 11.1. Metrics — nhanh để phát hiện, tốt cho timeline

Metrics Prometheus thường phù hợp:

- Stat: hiện trạng/tóm tắt.
- Time series: diễn biến và đánh dấu deploy.
- Table/Bar chart: so region, route, version, dependency.
- State timeline: trạng thái được định nghĩa rõ.

Ví dụ error ratio giả định metric và labels có thật:

~~~promql
sum(
  rate(http_requests_total{
    service="checkout", environment="prod",
    status_code=~"5.."
  }[5m])
)
/
sum(
  rate(http_requests_total{
    service="checkout", environment="prod"
  }[5m])
)
~~~

Panel cần đơn vị percent đúng theo thang dữ liệu và có RPS bên cạnh. Một ratio 0 khi không có requests hoặc thiếu numerator không tự có nghĩa Healthy; kiểm tra mẫu số và No data.

### 11.2. Loki logs — chi tiết chữ, cần khoảng đọc

Ví dụ LogQL cho dịch vụ có log JSON:

~~~logql
{service_name="checkout", env="prod"}
| json
| level="error"
~~~

Log messages dài khó đọc ở panel hẹp. Các lựa chọn:

- Một bảng ngắn các **top error patterns** (nếu dữ liệu và plugin hỗ trợ).
- Một panel Logs rộng, cao vừa đủ.
- Link tới **Explore Loki** để xem raw logs theo time range của spike.

**Không lấy số dòng đang hiển thị trong Logs panel làm tổng số lỗi** nếu query có limit dòng.

### 11.3. Tempo traces — hợp với điều tra tương tác

TraceQL minh họa:

~~~traceql
{ resource.service.name = "checkout" && duration > 500ms }
~~~

Một trace có thể có hàng chục spans và metadata. Trên overview, thường chỉ cần:

- Link tới traces chậm/lỗi trong khoảng.
- Một trace ID liên quan, nếu có exemplar/correlation.
- Số liệu latency hoặc dependencies đã tổng hợp đúng nếu stack hỗ trợ.

Việc đọc cây spans nên dành cho **Explore/Traces Drilldown hoặc trang có đủ không gian**. Không khẳng định mọi bản Grafana/Tempo có cùng widget embedded trace tree.

### 11.4. Đường đi đa tín hiệu

~~~mermaid
flowchart TD
    A["Stat 5xx tăng — hàng đầu"] --> B["Time series xác định thời gian"]
    B --> C["Bảng region/version/route khoanh vùng"]
    C --> D["Explore Loki trong khoảng lỗi"]
    D --> E{"Có trace_id và Tempo ingest?"}
    E -->|Có| F["Mở trace chi tiết trong Tempo"]
    E -->|Không| G["Tìm theo service/time hoặc xem instrumentation"]
    F --> H["Đối chiếu dependency và giả thuyết"]
    G --> H
~~~

Một bố cục theo đường đi này giúp giảm số lần tìm kiếm. Nếu đường link không được cấu hình hoặc thiếu quyền, ghi rõ để tránh người xem nghĩ “không có trace”.

## 12. Bố trí variables và time picker cho dễ sử dụng

Một dashboard chứa nhiều biến thường cần xác định **thứ tự theo phạm vi**:

~~~text
[Datasource ▼] [Environment ▼] [Region ▼] [Service ▼] [Version ▼]
[Time range: Last 1h] [Refresh: 30s]
~~~

Thứ tự minh họa:

1. Datasource khi người dùng được phép chọn.
2. Environment (prod/staging/lab).
3. Region/cluster.
4. Service.
5. Version, route hoặc instance khi cần drill-down.

Thứ tự biến có thể khác tùy dashboard; giữ **cha trước con** để tránh lựa chọn service/instance thuộc environment cũ.

### 12.1. Thứ tự điều khiển và vị trí panel phải nhất quán

Nếu variables đang chọn **service=checkout, region=A**, mọi panel về service-level phải dùng đúng scope đó hoặc ghi rõ ngoại lệ.

Ví dụ dashboard có các panel so region A và All Regions là có chủ đích; nhưng nếu title chỉ ghi “RPS” cho cả hai, người xem sẽ so nhầm.

### 12.2. Biến dài có thể chiếm mất phần đầu

Nếu dashboard có 12 dropdown, diện tích phía trên có thể bị biến chiếm chỗ, khiến P1 tụt xuống dưới. Cân nhắc:

- Gộp hoặc loại các variables không cần cho use case overview.
- Dùng service overview theo một phạm vi ổn định, drill-down sang trang chi tiết cho version/instance.
- Sắp các variables phụ thuộc thành trình tự hợp lý.
- Đặt tên biến gọn và có mô tả nếu cần.
- Kiểm tra hiển thị ở laptop và điện thoại nếu đội ngũ sử dụng.

### 12.3. Dashboard auto-refresh không thay đổi nghĩa của kích thước

Panel có thể refresh 30s nhưng Prometheus scrape 60s. Đặt Stat rộng hơn hoặc query nhanh hơn không tạo thêm mẫu. Cần có freshness/No data và kiểm tra query semantics để người xem hiểu số hiện ra có đáng tin không.

## 13. Độ phân giải và hiệu năng: panel lớn cũng có chi phí

Một Time series rộng có thể được Grafana chọn **nhiều Max data points hơn** hoặc query interval nhỏ hơn theo bề rộng hiển thị, tùy cấu hình datasource. Do vậy, mở rộng panel có thể thay số điểm/chi phí query.

### 13.1. Ví dụ minh họa

Time range = 1 giờ = 3.600 giây.

- Panel mục tiêu 300 điểm → khoảng thô **12 giây/điểm**.
- Panel mục tiêu 600 điểm → khoảng thô **6 giây/điểm**.

Grafana có thể làm tròn và áp **Min interval/Min step**, nên đây chỉ là phép tính định hướng. Nếu Prometheus scrape 15s, step 6s không tạo thêm raw samples.

### 13.2. Các yếu tố hiệu năng cần kiểm tra

| Yếu tố | Tác động | Hành động |
|---|---|---|
| **Số panels** | Nhiều queries đồng thời | Chỉ giữ panels cần thiết trên overview |
| **Số series** | Nhiều labels, response lớn | Tổng hợp/giới hạn group hợp lý |
| **Max data points** | Độ phân giải mục tiêu của query/display | Điều chỉnh theo giá trị thông tin |
| **Min interval/Min step** | Floor cho interval/step tùy plugin | Cân với scrape và spike cần phát hiện |
| **Time range** | Lịch sử dài tạo query nặng | Dashboard overview và incident chuyên dụng |
| **Transformations** | Xử lý sau query, đôi khi nhiều dữ liệu | Đẩy aggregation hợp lý xuống backend khi cần |
| **Repeated panels** | Số queries tăng theo biến | Cân nhắc multi-series/Table thay vì lặp |
| **Logs limit** | Dòng hiển thị có thể không đủ toàn bộ | Filter đúng và mở Explore |
| **Trace search limit** | Không bao quát mọi traces | Xem sampling/retention/search behavior |

### 13.3. Query Inspector là công cụ xác minh

Sau khi thay kích thước Time series:

1. Ghi time range, datasource, query expression.
2. Mở **Query Inspector** hoặc tính năng tương đương.
3. Ghi step/interval, số series, số points và query duration khi có.
4. Thay đổi duy nhất kích thước panel.
5. Chạy lại và so kết quả với cùng time range/filters.
6. Kiểm tra panel có giữ được spike và không trở nên quá tải.
7. Giữ cấu hình tốt nhất cho câu hỏi vận hành.

Không khẳng định thay đổi kích thước chắc chắn đổi step nếu inspector cho thấy backend vẫn nhận cùng thông số.

## 14. Ngăn bố cục dẫn đến kết luận sai

### 14.1. Panel lớn màu xanh nhưng dữ liệu cũ

Một Stat lớn hiển thị **Healthy**, còn small panel “Last scrape” ở cuối dashboard báo mẫu 20 phút trước. Người xem chỉ nhìn Stat đầu và bỏ qua mất telemetry.

**Giải pháp:** đưa freshness lên cùng tầng P1, có cảnh báo No data và đừng dùng Last not null một cách che giấu khoảng trống.

### 14.2. 5xx ratio đứng một mình

Nếu error ratio=50% nhưng RPS gần 0 vì chỉ hai requests, độ tin cậy và mức độ ảnh hưởng khác với 10% của một triệu requests.

**Giải pháp:** đặt requests/s hoặc request count gần error ratio, cùng time range và service/region scope.

### 14.3. p95 cạnh một panel có unit khác

Một panel latency tính seconds, panel kế bên hiển thị milliseconds nhưng nhãn đơn vị không rõ, người xem có thể nghĩ có chênh lệch 1.000 lần.

**Giải pháp:** thống nhất units, tiêu đề, ngưỡng và scope trước khi dùng vị trí cạnh nhau để so sánh.

### 14.4. Trục Y tự điều chỉnh gây ảo giác

Hai Time series đặt cạnh nhau có auto-scaled Y-axis khác nhau. Hai đường có biên độ tương đối lớn bằng nhau không có nghĩa giá trị tuyệt đối tương đương.

**Giải pháp:** hiển thị trục/đơn vị rõ ràng, dùng cùng scale khi cần so trực tiếp và nêu khác biệt nếu scale không thể thống nhất.

### 14.5. Logs đặt trên hết khiến mất khả năng phát hiện

Logs có thể rất quan trọng trong incident, nhưng để một khung logs 24 cột x 20 hàng ngay đầu dashboard có thể đẩy các SLI xuống dưới.

**Giải pháp:** giữ một tóm tắt log/đường link gần panel cảnh báo; đưa raw logs chi tiết xuống dưới hoặc sang Explore.

### 14.6. Màu sắc thay thế ngôn ngữ

Một State timeline có các ô đỏ/xanh nhưng không có legend/labels sẽ gây khó đọc cho người mù màu, người dùng theme khác hoặc người mới.

**Giải pháp:** thêm tên trạng thái, thresholds/legends rõ, mô tả No data và khi có thể dùng cả vị trí, text, icon hoặc hình dạng để phân biệt.

## 15. Khả năng đọc trên các kích thước màn hình

Một dashboard được thiết kế trên màn hình 27 inch có thể khó dùng trên laptop 13 inch hoặc màn hình điện thoại. Cần **kiểm thử có chủ đích** thay vì giả định layout luôn co giãn lý tưởng.

### 15.1. Ba kịch bản kiểm thử

| Ngữ cảnh | Câu hỏi cần kiểm tra |
|---|---|
| **Màn hình lớn/NOC** | KPI P1 có thấy từ xa không? Các màu/mốc có đọc được không? |
| **Laptop on-call** | Mở dashboard có thấy health/5xx/RPS trước khi cuộn không? |
| **Màn hình hẹp/mobile** | Panel có bị xếp lại thứ tự không? Title/legends/links còn dùng được không? |

Cách Grafana tái bố trí panels trên màn hình hẹp phụ thuộc phiên bản, loại layout và plugin. **Đừng dựa vào một quy tắc responsive cố định chưa kiểm thử**.

### 15.2. Tối ưu khi panel bị hẹp

- Giảm số Stat cùng hàng, tăng w hoặc rút gọn title có chủ đích.
- Đưa chú giải (legend) tới vị trí có đủ chỗ.
- Chỉ giữ vài đường chính trong Time series overview, các nhóm khác dùng Table/Explore.
- Không dùng text dài trong title để giải thích cả metric; dùng description/tooltip/link.
- Kiểm tra đơn vị và ngưỡng còn đọc được.
- Đặt vùng click/data link đủ rõ cho người dùng.

### 15.3. Không ép mobile thành ảnh thu nhỏ của desktop

Với màn hình nhỏ, mục tiêu là giữ **trình tự quyết định**: trạng thái → ảnh hưởng → xu hướng → drill-down. Một bảng 12 cột có thể cần trang chi tiết hoặc cách trình bày khác thay vì cố nhét vào một khung hẹp.

## 16. Khả năng tiếp cận và ngôn ngữ trực quan

### 16.1. Đừng chỉ dùng màu

Một Stat đỏ và xanh cần có text/đơn vị hoặc mô tả giúp phân biệt. Với trạng thái:

- Healthy;
- Degraded;
- Down;
- Unknown.

Mỗi trạng thái nên có mapping/label rõ khi visualization hỗ trợ. Màu được dùng như tín hiệu phụ, không phải nguồn nghĩa duy nhất.

### 16.2. Tiêu đề đủ thông tin để đứng riêng

Tốt:

- **Checkout 5xx ratio — 5m, prod**.
- **p95 latency — checkout, seconds**.
- **Top 5 routes by 5xx count — Last 1h**.
- **Error logs — Loki, checkout**.

Khó dùng:

- **Chart 1**.
- **Value**.
- **Latency** (không có loại latency, unit, service).
- **Healthy** (không rõ scrape hay business state).

Một panel cần có thể hiểu ngay cả khi người xem không nhìn toàn bộ trang.

### 16.3. Thứ tự đọc và bàn phím

Khi sử dụng các tương tác (dropdown, panel menu, data links), kiểm tra chúng có thể thao tác bằng bàn phím/thiết bị của đội ngũ và được nhận diện rõ. Không thêm các link nhỏ dày đặc trong một panel khiến người dùng khó chọn đúng.

### 16.4. Nội dung chữ trên đồ thị

Nếu legend chiếm 50% diện tích một Time series, đồ thị dù đặt w=12 cũng mất không gian cho dữ liệu. Có thể:

- Giảm số series bằng query/variables.
- Dùng display names nhất quán.
- Chuyển legend theo vị trí được phiên bản hỗ trợ.
- Tách dashboard nếu có quá nhiều nhóm.
- Đặt Table riêng khi việc so số chính xác quan trọng hơn xem đường.

## 17. Tổ chức annotations và các mốc sự cố

Một Time series lớn thường thích hợp để đặt annotations:

- Deployment started/completed.
- Rollback.
- Config change.
- Incident declared/resolved.

### 17.1. Cần đủ chiều rộng để đọc mốc

Nếu Time series bị ép vào một ô w=6, các vạch deploy có thể rất sát nhau, khó phân biệt. Với use case phân tích rollout, cho panel 5xx time series w=12–24 để thấy **trước–trong–sau** deployment.

### 17.2. Tách sự kiện và trạng thái

Một deployment success không có nghĩa business health Healthy. Nên giữ:

- Annotation cho sự kiện CI/CD.
- Metrics và State timeline cho trạng thái.
- Incident event/table cho quá trình ứng cứu.
- Logs/traces cho bằng chứng nguyên nhân.

Đặt các panel cạnh nhau không tự chứng minh nhân quả; cần xác minh version/region, time range, ingestion delay và các giả thuyết thay thế.

### 17.3. Thời gian thống nhất

Chuyển dashboard timezone rõ ràng, dùng cùng time picker và check panel overrides. Đừng dùng một Time series ở UTC và một bảng log ở timezone khác rồi so bằng chữ “14:05” thiếu timezone.

## 18. Cấu hình bố cục trong Dashboard-as-code

Một dashboard được provision có thể lưu vị trí và kích thước panel, cho phép thay đổi được review như code. Với định dạng **classic grid**, dưới đây là **đoạn JSON minh họa phần panels**, không phải dashboard JSON đầy đủ có thể import ngay:

~~~json
{
  "panels": [
    {
      "id": 1,
      "type": "stat",
      "title": "Checkout health",
      "gridPos": {"x": 0, "y": 0, "w": 6, "h": 4}
    },
    {
      "id": 2,
      "type": "stat",
      "title": "5xx ratio (5m)",
      "gridPos": {"x": 6, "y": 0, "w": 6, "h": 4}
    },
    {
      "id": 3,
      "type": "stat",
      "title": "Requests/s",
      "gridPos": {"x": 12, "y": 0, "w": 6, "h": 4}
    },
    {
      "id": 4,
      "type": "stat",
      "title": "p95 latency",
      "gridPos": {"x": 18, "y": 0, "w": 6, "h": 4}
    },
    {
      "id": 5,
      "type": "timeseries",
      "title": "5xx ratio over time",
      "gridPos": {"x": 0, "y": 4, "w": 12, "h": 9}
    },
    {
      "id": 6,
      "type": "timeseries",
      "title": "RPS and latency context",
      "gridPos": {"x": 12, "y": 4, "w": 12, "h": 9}
    }
  ]
}
~~~

Đoạn trên **thiếu** datasource, targets/queries, fieldConfig, options, schema/metadata và nhiều phần khác. Trong production cần dùng định dạng chính thức tương ứng bản Grafana, kiểm tra schema, import/provision trên môi trường thử nghiệm và xem kết quả render. Các dashboard ở layout khác có thể không dùng gridPos theo cùng cách.

### 18.1. Kiểm tra tính nhất quán của bố cục

Trong code review:

- Các panel cùng hàng có cộng chiều rộng bằng 24 hoặc đặt có chủ đích.
- Không chồng lấp logic.
- Y/h không tạo khoảng trắng vô lý.
- ID và titles nhất quán.
- Panel P1 vẫn nằm đầu trang sau thay đổi.
- Query và threshold không bị mất khi chỉnh layout.
- Datasource UID và variable references phù hợp môi trường.
- Dashboard sau provisioning render đúng ở nhiều kích thước màn hình.

### 18.2. Không sửa trực tiếp file cấu hình sai phạm vi

Trong module thực hành, người học chỉ cần chỉnh dashboard lab hoặc theo workflow được cấp quyền. Không tùy ý sửa một dashboard production provisioned bằng UI nếu hệ thống quản trị sẽ ghi đè thay đổi đó ở lần đồng bộ sau.

### 18.3. Repeated panels và rows trong cấu hình

Khi có cấu hình lặp theo variable, số lượng panels hiển thị có thể phụ thuộc giá trị variable và thay đổi theo thời gian. Cần kiểm thử với **1, 5 và nhiều lựa chọn**, đặc biệt ở màn hình hẹp và khi tenant có số region khác nhau.

## 19. Quy trình thiết kế bố cục từ đầu tới cuối

### 19.1. Bước 1 — Xác định persona và hành động

Ví dụ persona **SRE on-call của checkout**. Câu hỏi đầu tiên:

- Có cần kích hoạt incident không?
- Có tác động người dùng không?
- Có lỗi liên quan deployment không?
- Nơi nào cần phân rã trước?
- Bằng chứng nào nên mở tiếp?

Nếu dashboard dành cho ban điều hành, mức kỹ thuật và số panel chi tiết có thể khác.

### 19.2. Bước 2 — Kiểm kê các panel hiện có

Lập bảng:

| Panel hiện có | Câu hỏi | Mức ưu tiên | Hành động |
|---|---|---|---|
| Error ratio 5m | Có lỗi người dùng? | P1 | Đưa lên đầu |
| RPS 5m | Traffic và mẫu số? | P1 | Đặt cạnh error ratio |
| p95 latency | Có chậm? | P1 | Đặt cạnh RPS |
| up target | Telemetry ổn? | P1/P2 theo risk | Có freshness; ghi đúng tên |
| Error trend | Lỗi xuất hiện từ khi nào? | P1 | Time series rộng |
| 5xx theo region | Phạm vi? | P2 | Đặt dưới Time series |
| 100 route details | Endpoint nào? | P3 | Table chi tiết/link |
| Raw logs | Lỗi cụ thể? | P3 | Chuyển Explore hoặc vùng rộng |
| Trace ID | Span/dependency nào? | P3 | Link Tempo, không ép ô nhỏ |

### 19.3. Bước 3 — Phác thảo trước khi kéo panel

Dùng bản phác thảo:

~~~text
HÀNG 1: 4 Stat P1, mỗi ô w=6
HÀNG 2: 2 Time series, mỗi ô w=12, h=9
HÀNG 3: 2 panel phân rã, mỗi ô w=12, h=9
HÀNG 4: Một Table/Log panel rộng hoặc một Row có thể thu gọn
~~~

Không cần dùng toàn bộ diện tích chỉ vì lưới còn chỗ. Nếu có hai panel phân rã ít hữu ích, có thể giữ một panel rộng hơn.

### 19.4. Bước 4 — Kiểm tra dữ liệu thật

Trong Explore:

- Query Prometheus đã trả series đúng nhãn/service/time.
- Với error ratio, có request count/RPS cùng thời gian.
- Với Loki, log stream có data và thông điệp phù hợp.
- Với Tempo, có trace thật nếu dashboard đặt đường link.
- Không có nhãn “healthy” giả do dùng Last not null hoặc thiếu telemetry.

Dữ liệu thật quyết định **panel cần chứa bao nhiêu fields/series**, từ đó quyết định kích thước.

### 19.5. Bước 5 — Cấu hình panel, units và links

- Chọn visualization theo câu hỏi.
- Đặt title, unit, thresholds và description.
- Cấu hình value mappings và No data.
- Cấu hình variables/time range.
- Thêm data links/correlations có scope và quyền phù hợp.
- Đặt size/position theo bản phác thảo.

### 19.6. Bước 6 — Kiểm thử ở ba mức màn hình

- Màn hình lớn.
- Laptop on-call.
- Màn hình hẹp/mobile nếu trong phạm vi sử dụng.

Ghi lại panel bị cắt chữ, legend chiếm quá nhiều chỗ, link khó bấm, bảng phải cuộn nhiều hoặc thứ tự đọc bị đảo. Điều chỉnh ưu tiên, không chỉ kéo panel theo mắt.

### 19.7. Bước 7 — Đo chi phí query

Trong Query Inspector/metrics hệ thống khi có quyền:

- Kiểm tra step/interval và Max data points.
- Số series/points trả về.
- Query duration.
- Số queries do repeated panels.
- Time range và refresh interval.

Không tối ưu bằng cách giấu một panel thiết yếu; cân nhắc aggregation, Top N, variable filters và dashboard chi tiết.

### 19.8. Bước 8 — Thử tình huống bất thường

- Service đang Degraded.
- Một datasource No data.
- Error ratio cao nhưng traffic rất thấp.
- Multi-region với một region lỗi.
- Deployment annotations dày.
- Biến All làm panel nhiều series.
- Người xem chỉ có vai trò Viewer.

Dashboard cần giữ nguyên thứ tự đọc hợp lý và không giấu triệu chứng quan trọng.

## 20. Lab: tổ chức lại dashboard checkout

### 20.1. Điều kiện

Có quyền chỉnh sửa dashboard **trong môi trường lab**. Grafana có Prometheus datasource hoạt động; nếu chưa có checkout metrics, dùng các series thực có sẵn để thực hành bố cục và **ghi rõ tên metric minh họa**, không bịa kết quả sản xuất.

Nếu Loki/Tempo chưa có dữ liệu, để link hoặc ghi phần thử tương quan chưa thực hiện; không tự báo đã tìm thấy logs/traces.

### 20.2. Bước A — Chọn KPI và phân loại

Chọn tối đa **bốn KPI P1** để thực hành. Gợi ý:

1. Scrape/probe health của service (đặt tên đúng).
2. Error ratio 5m.
3. Requests/s.
4. p95 latency.

Nếu metric không có, thay bằng metric đã kiểm chứng và nêu mục đích của nó.

### 20.3. Bước B — Tạo hàng Stat

Trong classic grid, đặt bốn Stat có w=6, h vừa đủ đọc. Nếu bản Grafana có layout khác, chọn cách sắp xếp tương đương và kiểm tra kết quả thay vì cố thao tác theo cấu hình không tồn tại.

Đặt title ngắn, rõ scope; kiểm tra chữ, đơn vị và No data.

### 20.4. Bước C — Tạo hai Time series lớn

- Bên trái: 5xx ratio qua thời gian, annotations deploy nếu có.
- Bên phải: RPS và một chỉ số ngữ cảnh phù hợp. Nếu RPS và p95 khác đơn vị, cân nhắc **hai panel riêng** hoặc dùng trục/units được cấu hình rõ; không mặc định cộng chung vào một trục.

Time range ví dụ Last 1h. Ghi step thực trong Query Inspector.

### 20.5. Bước D — Tạo hàng phân rã

Thêm:

- 5xx theo region hoặc service version.
- Top lỗi theo route với số request và tỷ lệ lỗi nếu có.

Nếu labels không tồn tại, dùng ví dụ khác từ dữ liệu lab và mô tả rõ. Giới hạn nhóm có chủ đích: Top N và phần còn lại không bị coi là “không lỗi”.

### 20.6. Bước E — Thêm đường điều tra

Tạo link/description:

- Explore Prometheus để xem biểu thức gốc.
- Explore Loki với service/time range.
- Tempo với trace ID hoặc service/time khi stack hỗ trợ.
- Runbook/deployment events khi tổ chức cho phép.

Không nhúng token hoặc bí mật vào URLs.

### 20.7. Bước F — So bản trước và sau

Làm hai lần kiểm tra:

1. Một người mở dashboard không được hướng dẫn, chỉ có 20 giây để nói **service có lỗi không, mức độ thế nào, phải mở đâu tiếp**.
2. Một người điều tra có 2–3 phút để tìm region/route gây lỗi và đi tới logs/traces.

Ghi thời gian tìm đúng thông tin, số lần cuộn, chỗ nhầm lẫn và panel bị thiếu.

### 20.8. Bước G — Kiểm tra màn hình hẹp và No data

Thu nhỏ cửa sổ, xem lại title/legends/table columns và thứ tự hiển thị. Giả lập No data **bằng nguồn lab đã biết hoặc thảo luận trường hợp thiếu telemetry**, không gây mất dữ liệu production.

### 20.9. Mẫu bảng nghiệm thu

| Hạng mục | Bằng chứng | Tiêu chí đạt |
|---|---|---|
| P1 ở đầu | Ảnh/layout thực | Nhìn thấy health, errors, traffic |
| Kích thước Stat | Không cắt chữ/đơn vị | Số đọc được |
| Time series | Cùng time range/filters | Thấy xu hướng và mốc |
| Table/Bar | Sort và labels rõ | Tìm được nhóm lỗi |
| Logs/Traces | Link đến Explore thực | Không mất context/quyền |
| No data | Thử nghiệm/inspection | Không hiện xanh giả |
| Responsive | Kiểm tra ba cỡ màn hình | Thứ tự đọc và links còn dùng được |
| Hiệu năng | Inspector | Query không tăng tải vô lý |
| Provisioning nếu có | JSON/preview đã được review | Bố cục được giữ sau deploy |
| Câu hỏi người dùng | Bài thử on-call | Chỉ ra bước điều tra tiếp theo |

## 21. Case study: một dashboard làm chậm xử lý sự cố

### 21.1. Kịch bản

Một dashboard checkout có 30 panel, trên đầu là 12 biểu đồ CPU từng pod. Error ratio nằm ở hàng thứ tư, nhỏ và bị legend che. Logs có một panel rất dài ở giữa. Lúc 14:08, region A phát sinh 5xx cao sau rollout.

Người trực mở dashboard lúc 14:10 nhưng mất thời gian cuộn; khi thấy error ratio, không có RPS cạnh bên để biết mức ảnh hưởng. Link tới Loki nằm cuối trang, không chuyển đúng region/time range.

### 21.2. Phân tích nguyên nhân khó sử dụng

- **Thứ tự:** metrics hạ tầng P2 chiếm chỗ của business SLI P1.
- **Kích thước:** error ratio quan trọng nhưng quá nhỏ.
- **Khoảng cách:** Time series lỗi tách khỏi RPS và deployment annotation.
- **Nội dung:** nhiều panel CPU lặp nhau, chưa có phân rã theo region.
- **Tương tác:** link logs thiếu scope/time range.
- **Bằng chứng:** dữ liệu có thể tồn tại nhưng người trực không tìm thấy trong luồng quyết định.

### 21.3. Bố cục cải tiến

~~~text
┌────────────┬────────────┬────────────┬────────────┐
│ Health     │ 5xx ratio  │ RPS        │ p95        │
├────────────┴────────────┼────────────┴────────────┤
│ 5xx timeline + deploy   │ RPS / latency timeline  │
├─────────────────────────┼─────────────────────────┤
│ Error by region/version │ Top failing routes      │
├─────────────────────────┴─────────────────────────┤
│ Investigation: Loki / Tempo / runbook links        │
├───────────────────────────────────────────────────┤
│ Technical details — collapsed row / subdashboard  │
└───────────────────────────────────────────────────┘
~~~

Đây là bản phác thảo. Cần điều chỉnh theo số series, screen size và khả năng của phiên bản Grafana thực.

### 21.4. Điều cải tiến có thể đo được

- Người trực thấy 5xx và traffic ngay sau khi mở.
- Region A xuất hiện ở hàng phân rã, giảm thời gian khoanh vùng.
- Các mốc deployment nằm gần biểu đồ lỗi, phục vụ xây giả thuyết.
- Link Loki mở đúng service/region/time range, giảm thao tác lặp.
- CPU pod được giữ trong dashboard chi tiết để điều tra khi cần, không bị xóa hoàn toàn.
- Nếu mất metrics, thông tin freshness/Unknown vẫn nằm trong vùng P1.

**Lưu ý:** Bố cục tốt hơn không làm telemetry chính xác hơn hoặc tự chứng minh deployment là nguyên nhân. Nó giúp người trực **nhìn và kiểm chứng đúng dữ liệu nhanh hơn**.

## 22. Một số mẫu bố cục dùng lại được

### 22.1. Mẫu A — Service on-call overview

~~~text
KPI P1: 4 Stat w=6
Hai Time series w=12
Hai breakdown panels w=12
Links đến điều tra
~~~

Dùng khi người xem cần biết health và mức ảnh hưởng trong vài giây.

### 22.2. Mẫu B — Deployment investigation

~~~text
State timeline service/version       w=24
5xx ratio + deployment annotations   w=24
Version A vs B (2 panels)            w=12 + w=12
Log errors / trace navigation        w=24 hoặc Explore
~~~

Dùng khi ưu tiên so thời điểm rollout, scope và triệu chứng. Không kết luận quan hệ nhân quả chỉ từ mốc trùng nhau.

### 22.3. Mẫu C — Capacity planning

~~~text
Capacity/Saturation KPIs             3 panels x w=8
CPU/memory/storage trends            2 panels x w=12
Top nodes/namespace consumption      w=24
Detailed node table                  w=24 hoặc subdashboard
~~~

Dùng khi mục tiêu là xu hướng tài nguyên hơn là 5xx tức thời. Đối tượng người xem có thể khác nhóm trực incident.

### 22.4. Mẫu D — Executive service health

~~~text
SLO status + user impact             vài KPI lớn, rõ
SLI trend dài hạn                    w=24
Incidents/changes summary            Table ngắn
Link đến SRE investigation           một đường rõ ràng
~~~

Không hiển thị raw logs hoặc bảng 500 pods chỉ vì dữ liệu có sẵn.

## 23. Bảng lỗi bố cục thường gặp

| Lỗi | Hậu quả | Khắc phục |
|---|---|---|
| Mọi panel cùng kích thước | Stat quá to, Time series/Table quá nhỏ | Chọn theo dạng thông tin và ưu tiên |
| KPI quan trọng ở dưới | Tìm triệu chứng chậm | Đưa P1 lên đầu |
| Quá nhiều Stat trên một hàng | Tiêu đề/đơn vị bị cắt | Giảm số ô hoặc tăng w |
| Time series h quá thấp | Legend che đường, khó đọc spike | Tăng h, giảm số series |
| Table 20 cột w=6 | Không đọc được/scroll ngang nhiều | Mở rộng, bỏ cột phụ hoặc drill-down |
| Logs raw nằm trên đầu | Đẩy SLI xuống dưới | Tóm tắt và link Explore |
| Trace tree ép vào panel bé | Không kiểm tra được spans | Mở Tempo Explore/Drilldown |
| Không có khoảng nhóm | Người xem không phân biệt mục tiêu | Thêm heading/Row và khoảng hợp lý |
| Quá nhiều khoảng trắng | Cần cuộn mới thấy P1 | Giảm spacing trang trí |
| Hai panel so có scope khác nhưng không ghi | Suy diễn sai | Ghi environment, region, time |
| Axis tự scale nhưng trông như cùng scale | So sai biên độ | Ghi scale/units rõ |
| Chỉ dùng màu đỏ/xanh | Người dùng khó phân biệt | Value mapping, text, legend |
| Stat xanh dù dữ liệu stale | Che mất telemetry | Freshness/No data ở P1 |
| Variables chiếm đầu trang | KPI bị đẩy xuống | Rút gọn biến, phân tầng dashboard |
| Lặp panel theo 100 regions | Dashboard cực dài, query nặng | Multi-series, Table, Top N, filters |
| Mở rộng panel làm query chậm | Thêm points/series mà không cần | Kiểm tra Inspector, step và filter |
| Dùng Row collapsed và nghĩ backend luôn không query | Suy hiệu năng sai | Đo theo phiên bản/plugin |
| Data link không truyền time range | Điều tra sai mốc | Kiểm tra link/variables |
| Provisioning đổi layout | Bố cục thủ công bị ghi đè | Review layout-as-code |
| Chỉ test trên màn hình lớn | Laptop/mobile khó dùng | Test responsive có mục tiêu |
| Đổi kích thước làm mất query/config | Hỏng dashboard | Thử và review trước/sau lưu |
| Ngưỡng màu đẹp nhưng metric sai | Ra quyết định sai | Sửa SLI/units trước khi ưu tiên thị giác |

## 24. Bài tập tự đánh giá

### Bài tập A — Chọn diện tích

Có sáu panel: error ratio, RPS, p95 latency, raw logs, Time series 5xx 1h, bảng top routes. Hãy chọn thứ tự và kích thước tương đối trong lưới 24 cột. Giải thích tại sao Time series cần rộng hơn một Stat và raw logs không nên chiếm toàn bộ đầu trang.

### Bài tập B — Tính vị trí classic grid

Cần đặt bốn Stat mỗi panel w=6 tại y=0, h=4; hai Time series mỗi panel w=12 tại y=4, h=8.

Hãy ghi x/y/w/h cho sáu panel và kiểm tra mọi panel đều thỏa **x+w ≤ 24**, không chồng lấp.

**Đáp án gợi ý:** Stat x=0,6,12,18; Time series x=0 và 12. Y/h theo đề.

### Bài tập C — Tầm quan trọng so với lượng nội dung

Một Stat business availability nhỏ nhưng P1, một Table 100 dòng pod metadata rất lớn nhưng P3. Panel nào ở trên? Panel nào cần diện tích lớn hơn khi mở chi tiết? Vì sao **mức quan trọng** và **kích thước cần để đọc** là hai quyết định khác nhau?

### Bài tập D — So hai Time series

Một panel lỗi prod có y-axis từ 0 đến 0.2%, panel staging có 0 đến 20%; cả hai đường chiếm chiều cao gần bằng nhau. Hãy giải thích nguy cơ so nhầm và cách thể hiện scale/units/annotations rõ ràng.

### Bài tập E — Performance và kích thước

Trong cùng time range 1h, một panel nhắm 300 điểm và panel khác 600 điểm.

1. Khoảng thô R/N là bao nhiêu?
2. Vì sao query step thực có thể khác?
3. Nếu scrape interval 15s, có thể tạo sample 6s mới bằng cách kéo rộng panel không?
4. Cần đo gì trong Query Inspector?

**Đáp án:** 12s và 6s theo phép chia sơ bộ; step thực chịu rounding và Min interval/Min step; không sinh sample mới; đo step, series, points, duration.

### Bài tập F — Responsive

Trên màn hình lớn bốn Stat P1 cùng hàng đọc tốt; trên laptop title/units bị cắt. Hãy đề xuất hai cách thay đổi layout mà không làm mất P1 và nêu điều cần kiểm chứng trên mobile.

### Bài tập G — Logs/Traces

Một người muốn đưa 200 log lines và một trace tree 80 spans vào hàng đầu vì “chi tiết nhất”. Hãy mô tả vì sao điều đó có thể làm chậm phát hiện sự cố và thiết kế đường từ Time series 5xx đến Loki/Tempo thích hợp hơn.

### Bài tập H — Chọn bố cục theo persona

So hai dashboard:

- On-call SRE cần phát hiện incident trong 30 giây.
- Capacity planner cần xem dung lượng 90 ngày.

Chọn vị trí/diện tích tương đối của error ratio, saturation, trend dài hạn, bảng nodes và deployment markers cho từng persona.

### Bài tập I — Bảo trì layout-as-code

Một dashboard provisioned có panel gridPos w=12; người trực sửa thủ công thành w=24 nhưng hôm sau bị quay về w=12. Hãy giải thích nguyên nhân có thể, cách sửa đúng trong nguồn cấu hình và cách kiểm tra không làm ảnh hưởng query/permissions.

### Bài tập J — Kiểm tra sự cố

Dựa trên case checkout 14:08, hãy thiết kế 4 hàng đầu tiên của dashboard: KPI, diễn biến, phân rã, điều tra. Viết một câu giải thích cho từng hàng và xác định thao tác người trực làm sau khi thấy error ratio đỏ.

### Bài tập K — Kiểm tra khả năng tiếp cận

Một State timeline dùng đỏ/vàng/xanh nhưng không có legend hoặc nhãn. Hãy đề xuất mapping/text, cách chỉ ra Unknown/No data, và phép thử với người đọc không phân biệt màu.

### Bài tập L — Chứng minh giá trị bố cục

Đặt hai người thử cùng một incident giả lập: một dùng layout cũ, một dùng layout mới. Chọn ít nhất ba chỉ số đánh giá thực nghiệm (thời gian tìm 5xx, số lần cuộn, tìm đúng region, mở được logs/trace) và mô tả cách đo công bằng với cùng dữ liệu.

## 25. Checklist trước khi công bố dashboard

- [ ] Dashboard được thiết kế theo **persona** và quyết định cần hỗ trợ.
- [ ] Các panel P1 là **health, user impact và telemetry freshness** khi phù hợp.
- [ ] Các KPI P1 nằm trong vùng nhìn đầu tiên trên thiết bị chính.
- [ ] Stat đủ đọc tên, giá trị, đơn vị và trạng thái No data.
- [ ] Time series đủ rộng/cao cho thời gian, legend, annotations.
- [ ] Bảng có chỗ đọc các cột quan trọng và số hàng cần xem.
- [ ] Logs/Traces có không gian phù hợp hoặc link tới Explore/Drilldown.
- [ ] Không có nhiều panels trùng thông tin mà không hỗ trợ câu hỏi khác.
- [ ] Thứ tự **tổng quan → diễn biến → khoanh vùng → bằng chứng** rõ ràng.
- [ ] Khoảng trắng/Rows phân nhóm hữu ích mà không làm tăng cuộn vô lý.
- [ ] Variables/time picker không đẩy toàn bộ KPI quan trọng khỏi màn hình.
- [ ] Các panel đặt cạnh nhau có scope/time range/units so sánh được.
- [ ] Tên panel và description thể hiện đầy đủ metric, bộ lọc và cửa sổ.
- [ ] No data/Unknown không bị biến thành màu xanh Healthy.
- [ ] Màu không phải phương thức duy nhất truyền trạng thái.
- [ ] Axis/threshold/units không gây ảo giác so sánh.
- [ ] Data links đến Loki/Tempo giữ service, env và time range khi có thể.
- [ ] Viewer/on-call thực sự có quyền truy cập link và datasource đích.
- [ ] Đã thử màn hình lớn, laptop và màn hình hẹp theo đối tượng sử dụng.
- [ ] Query Inspector xác nhận step/points/query cost không tăng vô lý.
- [ ] Repeated panels và transformations không gây quá tải.
- [ ] Dashboard-as-code/provisioning giữ được layout sau deploy.
- [ ] Đã kiểm tra ẩn/hiện Rows trên phiên bản Grafana hiện tại.
- [ ] Có đường điều tra cho các nhóm bị ẩn trong Top N hoặc các panel chi tiết.
- [ ] Đã thử trường hợp nhiều series, ít series, No data và sự cố giả lập.
- [ ] Việc ưu tiên bằng diện tích không làm mất bằng chứng về tính đúng của metric.

## 26. Ghi nhớ

**Kích thước** giúp thông tin quan trọng hoặc phức tạp đủ chỗ để đọc; **khoảng cách** cho biết các panel thuộc cùng hay khác nhóm câu hỏi; **vị trí** quyết định tín hiệu nào được chú ý trước. Ba yếu tố phải đi từ **mức quan trọng của quyết định vận hành**, không phải từ sở thích căn chỉnh hình học.

Trên một dashboard Grafana cho observability, hãy đặt **health, 5xx, traffic, latency và freshness** ở nơi dễ thấy; dùng **Time series đủ rộng** để phân tích thay đổi theo thời gian; đưa **region/version/route breakdown** ngay sau tín hiệu tổng quan; và giữ **Loki/Tempo/Explore** làm đường đi tới bằng chứng chi tiết. Xác minh layout ở màn hình thật, giữ time range/variables/units rõ, đo chi phí query và review cấu hình provisioned để một bố cục đẹp cũng là một bố cục **đúng, đáng tin và hỗ trợ hành động**.
