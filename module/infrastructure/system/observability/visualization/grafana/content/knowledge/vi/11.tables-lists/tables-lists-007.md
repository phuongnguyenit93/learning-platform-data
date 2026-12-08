# Phân biệt nhóm cột với cột xếp chồng trong Grafana

## 1. Mục tiêu: so thành phần hay xem tổng và cơ cấu?

Trong một dashboard, nhiều chỉ số thường được chia theo **danh mục** như service, endpoint, namespace, môi trường hay loại phản hồi HTTP. Cùng một bảng dữ liệu có thể được trực quan hóa bằng hai cách rất khác nhau:

- **Nhóm cột (grouped/clustered bars):** các cột thành phần **đứng cạnh nhau** trong từng danh mục. Mục tiêu là so sánh **từng thành phần**.
- **Cột xếp chồng (stacked bars):** các thành phần của một danh mục **được đặt nối tiếp** trên một cột. Mục tiêu là so sánh **tổng và các phần đóng góp**. Biến thể **100% stacked** chuẩn hóa mỗi danh mục thành 100% để so **tỷ trọng**.

Trong chương **Bảng và danh mục** của mô-đun `OBSERVABILITY_VISUALIZATION_GRAFANA`, đây là lựa chọn quan trọng khi tạo panel Grafana để truy vấn metrics từ Prometheus, logs từ Loki, traces từ Tempo hoặc nguồn tương thích; kết hợp Explore, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Sau bài học, người học có thể:

1. Chọn **grouped**, **stacked Normal** hoặc **stacked Percent** theo câu hỏi vận hành.
2. Chuẩn bị dữ liệu **danh mục và nhiều cột số**, phân biệt bảng long/wide.
3. Xác định khi nào việc xếp chồng và tính 100% có **ý nghĩa toán học**.
4. Cấu hình Bar chart, legend, trục, thứ tự, màu, đơn vị và xử lý dữ liệu thiếu.
5. Tránh nhầm **grouped bars** với `GROUP BY` trong truy vấn; phân biệt Bar chart với Bar gauge và Time series dạng cột.
6. Xây một ví dụ thực tế từ Prometheus, Loki hoặc bảng SQL, rồi liên kết sang Explore/Tempo khi điều tra sự cố.

> **Quy tắc nhớ:** **Grouped** trả lời “thành phần A của dịch vụ nào nhiều hơn?”; **stacked Normal** trả lời “tổng dịch vụ nào nhiều hơn và do thành phần nào đóng góp?”; **stacked 100%** trả lời “cơ cấu tỷ trọng của các dịch vụ khác nhau ra sao?”.

## 2. Cùng một bảng dữ liệu, ba hình thức trình bày

Giả sử trong cùng một khoảng 30 phút, hệ thống ghi nhận số lượng HTTP responses:

| Service | 2xx | 3xx | 4xx | 5xx | Tổng |
|---|---:|---:|---:|---:|---:|
| checkout | 190 | 10 | 30 | 20 | **250** |
| catalog | 280 | 10 | 8 | 2 | **300** |
| payment | 90 | 0 | 7 | 3 | **100** |

Các con số này **chỉ là dữ liệu giả định để học tập**. Giả sử mỗi request được tính đúng một lần tại cùng điểm đo, chỉ thuộc một status class 2xx, 3xx, 4xx hoặc 5xx, và cùng thuộc một môi trường/time range. Nếu giả định không đúng, cần sửa nguồn/truy vấn trước khi xem xét kiểu biểu đồ.

### 2.1. Nhóm cột: cột thành phần đặt cạnh nhau

Trong mỗi service, các cột 2xx, 3xx, 4xx, 5xx có **cùng đáy trục giá trị** và đứng cạnh nhau. Nhờ đó:

- Có thể so **5xx của checkout = 20** với **5xx của catalog = 2**.
- Có thể so **4xx của checkout = 30** với **4xx của payment = 7**.
- Người xem thấy từng thành phần rõ hơn, nhưng không có một cột duy nhất đại diện tổng 250, 300, 100.

Grouped bars thích hợp khi câu hỏi trọng tâm là **giá trị của từng thành phần ở nhiều danh mục**.

### 2.2. Xếp chồng Normal: tổng là chiều cao cột

Các đoạn của mỗi service được **xếp tiếp lên nhau**:

- checkout: `190 + 10 + 30 + 20 = 250`;
- catalog: `280 + 10 + 8 + 2 = 300`;
- payment: `90 + 0 + 7 + 3 = 100`.

Chiều cao cột thể hiện **tổng**, các đoạn màu thể hiện **đóng góp**. Catalog có tổng requests lớn nhất trong ví dụ. Tuy nhiên, đoạn 5xx ở mỗi service nằm trên một nền có chiều cao khác nhau, nên **so trực tiếp giá trị 5xx** có thể khó hơn grouped bars.

### 2.3. Xếp chồng Percent: chuẩn hóa thành 100%

Thay vì chiều cao 250, 300, 100, mỗi cột được quy về **100% của tổng các thành phần thuộc chính service đó**:

| Service | Tỷ trọng 2xx | 3xx | 4xx | 5xx | Tổng |
|---|---:|---:|---:|---:|---:|
| checkout | 76,0% | 4,0% | 12,0% | **8,0%** | 100% |
| catalog | 93,3% | 3,3% | 2,7% | **0,7%** | 100% |
| payment | 90,0% | 0,0% | 7,0% | **3,0%** | 100% |

Ví dụ checkout có 20 lỗi 5xx trong 250 responses nên 5xx chiếm **8%**. Catalog có 2 trong 300, xấp xỉ **0,67%**. Nhưng **cả ba cột sẽ cao bằng nhau** dù lưu lượng tổng rất khác. Nếu chỉ xem biểu đồ 100%, người dùng không biết service nào có nhiều request hơn.

```mermaid
flowchart TD
    Q{Cần trả lời câu hỏi nào?}
    Q -->|So từng thành phần| G[Grouped: các cột đứng cạnh nhau]
    Q -->|So tổng và cơ cấu| S[Stacked Normal: cộng chiều cao]
    Q -->|So tỷ trọng| P[Stacked Percent: mỗi cột 100%]
    G --> A[Giữ cùng gốc cho từng phần]
    S --> B[Thấy tổng, một số đoạn khó so]
    P --> C[Thấy cơ cấu, không thấy quy mô]
```

## 3. Bảng quyết định grouped, stacked Normal và 100%

| Tiêu chí | Grouped | Stacked Normal | Stacked Percent |
|---|---|---|---|
| Câu hỏi | Thành phần nào lớn hơn? | Tổng nào lớn hơn và cơ cấu thế nào? | Tỷ trọng khác nhau ra sao? |
| Chiều cao một cột | Giá trị **thành phần** | **Tổng** các phần | **100%** tổng phần được chọn |
| So cùng thành phần giữa category | Dễ nhất, cùng gốc | Khó với đoạn nằm ở phần trên | So được **tỷ trọng** |
| So tổng tuyệt đối | Cần cộng/đọc bảng | Dễ nhất nếu các phần cộng được | Không: mọi cột đầy 100% |
| Yêu cầu các phần cộng được | Không nhất thiết để so riêng, nhưng phải cùng thang/đơn vị để so | Bắt buộc nếu tổng có ý nghĩa | Bắt buộc, không âm và có mẫu số |
| Rủi ro chính | Rất nhiều cột, khó đọc | Tổng sai do đếm trùng; phần nhỏ bị che | Che traffic tuyệt đối, sai tỷ trọng do lọc thiếu phần |
| Gợi ý sử dụng | Lỗi 5xx theo service, bên cạnh các loại status khác | Tổng HTTP requests phân theo status | Cơ cấu status HTTP theo service |

**Lưu ý thuật ngữ:** `GROUP BY` trong SQL hoặc `sum by (...)` trong PromQL là **phép nhóm/tổng hợp dữ liệu ở nguồn**, không tự đồng nghĩa với **grouped bars**. Ngược lại, thiết lập `Stacking: Normal` ở Grafana là **cách hiển thị**, không sửa công thức `sum` trong query.

## 4. Điều kiện để xếp chồng có nghĩa

Độ cao cột xếp chồng chỉ biểu diễn một tổng hợp lệ khi các phần thoả mãn những điều kiện sau:

1. **Cùng đơn vị:** toàn bộ là requests, requests/s, bytes...; không trộn bytes với CPU cores.
2. **Cùng cửa sổ thời gian:** ví dụ cùng đếm trong 30 phút hoặc cùng `rate(...[5m])` tại một thời điểm.
3. **Cùng population/phạm vi:** cùng service, môi trường, vùng, tenant và điểm instrumentation cho mục tiêu so sánh.
4. **Không đếm trùng:** một request không thuộc đồng thời 2xx và 5xx khi hai lớp status được định nghĩa loại trừ nhau.
5. **Bao phủ đầy đủ nếu gọi là tổng:** tổng 2xx+4xx+5xx có thể **thiếu 3xx**; nó chỉ là tổng các loại đã chọn, không phải “mọi response”.
6. **Cùng quy tắc tính:** không stack raw counter với số increase hoặc rate.
7. **Xử lý mất dữ liệu:** thiếu một lớp trạng thái hoặc một pod có thể làm tổng thấp giả tạo.

### 4.1. Ví dụ xếp chồng sai

Một người xây chart với:

- Gateway request rate: **120 requests/s**;
- Checkout server request rate: **118 requests/s**;
- Loki error-log rate: **5 lines/s**.

Không được stack cả ba và gọi **243 requests/s**, vì request có thể đã được gateway và server đếm **hai lần**, còn log lines/s không cùng nghĩa với HTTP requests/s. Cả ba là số nhưng không phải các phần của cùng một tổng.

### 4.2. Phần trăm xếp chồng có mẫu số riêng cho từng category

Với service `s`, giá trị các thành phần không âm là `v₁, v₂, …, vₖ`. Khi tổng `T_s = v₁ + … + vₖ > 0`, tỷ trọng phần thứ `i` là:

\[
p_{s,i}=\frac{v_i}{T_s}\times 100\%
\]

**Mẫu số ở đây là tổng các phần thực sự tham gia biểu đồ.** Nếu bỏ 3xx ra khỏi series, 2xx/4xx/5xx vẫn có thể lấp đầy 100% nhưng đó **không phải** 100% toàn bộ HTTP responses. Nếu chỉ còn field 5xx trong Percent stacking, mỗi cột có giá trị dương sẽ có 5xx chiếm 100% của chính **tập đã chọn**, không phải “HTTP error rate 100%”.

Khi `T_s = 0` hoặc một phần không có dữ liệu, không thể suy ra một tỷ trọng đúng chỉ từ việc chart còn hoặc mất màu. Cần xem dữ liệu gốc và chính sách xử lý null.

### 4.3. Giá trị âm và phần trăm

Grouped bars có thể biểu diễn giá trị âm/dương nếu query và trục cho phép. Nhưng **100% stacking** phù hợp nhất với các thành phần **không âm và cộng được** như số request, bytes phân bổ, số log. Với chênh lệch lãi/lỗ, dòng vào/ra hoặc giá trị âm, cần xác định quy tắc và kiểm tra cách Grafana stack giá trị âm thay vì diễn giải là phần của một tổng 100% thông thường.

## 5. Chuẩn bị data frame: bảng wide và bảng long

### 5.1. Bảng wide: phù hợp trực tiếp với Bar chart danh mục

| service (string) | status_2xx (number) | status_3xx (number) | status_4xx (number) | status_5xx (number) |
|---|---:|---:|---:|---:|
| checkout | 190 | 10 | 30 | 20 |
| catalog | 280 | 10 | 8 | 2 |
| payment | 90 | 0 | 7 | 3 |

Trong Grafana Bar chart, `service` là **category field** trên trục danh mục, còn bốn cột `status_*` là các **numeric fields**. Mỗi field trở thành một thành phần có màu/legend. Đặt `Stacking Off` cho grouped; `Normal` hoặc `Percent` khi mục tiêu là xếp chồng.

Một bảng như vậy cũng nên được kiểm tra trong **Table/Inspect data** để đối chiếu kết quả khi đổi kiểu hiển thị. **Đổi Stacking không biến yêu cầu toán học đúng thành đúng nếu query vốn đã thiếu hoặc đếm trùng.**

### 5.2. Bảng long: cần pivot có chủ đích

Một số nguồn trả:

| service | status_class | requests |
|---|---|---:|
| checkout | 2xx | 190 |
| checkout | 3xx | 10 |
| checkout | 4xx | 30 |
| checkout | 5xx | 20 |
| catalog | 2xx | 280 |
| catalog | 3xx | 10 |
| catalog | 4xx | 8 |
| catalog | 5xx | 2 |

Đây là dạng **long**. Để tạo bốn thành phần trong một danh mục service có thể:

1. **Pivot ngay tại backend query** để có các field `status_2xx`, `status_3xx`, `status_4xx`, `status_5xx`.
2. Hoặc dùng transformation phù hợp, ví dụ **Grouping to matrix** (nếu phiên bản Grafana có hỗ trợ), chọn row = `service`, column = `status_class`, cell value = `requests`.

**Trước khi pivot**, phải có quy tắc cho trường hợp cùng cặp `service,status_class` xuất hiện nhiều hàng. Nếu chúng thuộc các pod khác nhau nhưng không đếm trùng, có thể `sum` theo cặp. Nếu nhiều hàng là những thời điểm khác nhau, phải xác định đang cần **giá trị hiện tại**, **tổng trong cửa sổ** hay **trung bình**. Pivot không tự chọn đáp án nghiệp vụ đúng.

### 5.3. Dữ liệu theo thời gian không tự là bảng category

Nếu result có `Time, service, status, value` với hàng trăm timestamp, Bar chart danh mục có thể tạo ra quá nhiều nhóm hoặc cần Reduce/Instant. Khi câu hỏi là “lỗi theo phút tăng lúc nào?”, hãy cân nhắc **Time series với Bars**, không phải so mọi timestamp như các danh mục service.

## 6. Khi nào chọn grouped bars?

Chọn grouped khi muốn **so thành phần với cùng điểm gốc**:

- So số `5xx` của checkout, catalog và payment.
- So số lỗi theo `error_type` của nhiều service trong cùng phạm vi.
- So request/s theo cùng status class tại nhiều cluster.
- So các giá trị độc lập của từng thành phần, khi tổng không phải mục tiêu phân tích.

Trong ví dụ, checkout có 20 responses 5xx, catalog chỉ có 2. Khi dùng grouped, cả hai cột 5xx đứng từ mốc 0 nên chênh lệch dễ đọc hơn. Nhưng nếu 2xx lớn hơn rất nhiều, cột 5xx có thể rất thấp so với trục. Thay vì tùy tiện cắt trục, có thể làm **một panel riêng cho 4xx/5xx**, đặt unit/legend rõ ràng và để tổng traffic ở panel khác.

**Giới hạn:** 20 service × 8 thành phần = **160 cột** có thể quá nhiều. Giảm số nhóm, dùng top N có quy tắc minh bạch, tách theo cluster hoặc dùng Table khi người xem cần tìm kiếm/đọc nhiều hàng.

## 7. Khi nào chọn stacked Normal?

Chọn stacked Normal khi muốn **so tổng và thành phần đóng góp**:

- Tổng request của từng service tách theo status class.
- Tổng số tác vụ theo các trạng thái **loại trừ nhau** như `queued/running/done` nếu hệ thống định nghĩa đúng.
- Tổng tài nguyên đã phân bổ theo nhóm workload khi không đếm trùng.

Những con số phải **cộng được**. Với ví dụ, chiều cao cột catalog là 300, checkout 250, payment 100. Nếu người xem cần **tổng** hơn là tỷ lệ, Normal hữu ích hơn Percent.

**Nhược điểm:** Các đoạn phía trên không có cùng gốc. Để so 5xx của nhiều service, có thể đưa 5xx xuống đáy theo thứ tự series, hoặc dùng thêm grouped/Time series riêng. Đổi thứ tự nhiều nơi cần giữ màu/legend nhất quán để tránh hiểu nhầm.

## 8. Khi nào chọn stacked Percent (100%)?

Chọn Percent khi muốn **so cơ cấu giữa các danh mục có quy mô khác nhau**:

- Tỷ trọng các nhóm status HTTP giữa service.
- Tỷ trọng các loại công việc trong từng queue khi các loại loại trừ nhau.
- Cơ cấu loại log INFO/WARN/ERROR giữa service, nếu tỷ trọng trên tập log được lưu chính là câu hỏi.

Trong ví dụ, checkout có **8% 5xx**, catalog khoảng **0,67%**, payment **3%**; mỗi cột vẫn cao bằng 100%.

**Nguy cơ quan trọng:** service A có 1 request lỗi trên 2 request (50%) và service B có 200 request lỗi trên 10.000 (2%). A có tỷ lệ cao hơn nhưng số lượng mẫu ít và tác động khác B. Xếp chồng 100% **không cho biết mẫu số**, nên khi dùng cần bổ sung total requests bằng Table, Stat hoặc tooltip phù hợp.

Một loại tỷ lệ 0–1 được tính riêng cho mỗi service **không nên tự động đem stack** với các tỷ lệ của các service khác và gọi đó là “100% tỷ lệ lỗi hệ thống”. Percent stacking chỉ có nghĩa khi các phần thuộc **cùng một mẫu số cho từng category**.

## 9. Thiết lập trong Grafana Bar chart

Tên menu có thể khác theo phiên bản Grafana, nhưng quy trình chung:

1. **Khám phá dữ liệu trong Explore:** xác minh source, query, nhãn, đơn vị, time range và các phần có thể cộng.
2. Tạo hoặc sửa **panel**; chọn visualization **Bar chart**.
3. Chuẩn bị **category field** (ví dụ `service`) và các **numeric fields** (2xx, 3xx, 4xx, 5xx). Nếu result đang long, pivot bằng query hoặc transformation.
4. Đặt **X-axis/category** phù hợp. Với thanh ngang, category sẽ hiển thị theo hướng tương ứng; không để field `Time` trở thành category nếu mục tiêu so theo service.
5. Chọn **Stacking = Off** để xem grouped bars. Ghi nhận các thành phần đứng cạnh nhau.
6. Đổi **Stacking = Normal** để xem cột có tổng và cơ cấu; đổi **Percent** khi muốn chuẩn hóa thành 100% (nếu phiên bản hỗ trợ).
7. Chọn **Orientation**: vertical cho nhãn ngắn, horizontal cho route/service dài; dùng **Group width/Bar width** nếu có để tránh các cột dính sát.
8. Đặt **unit trục giá trị** đúng với dữ liệu gốc (requests, requests/s, logs/5m...), màu nhất quán và legend dễ đọc. Với Percent stacking, biết rằng chiều cao được chuẩn hóa, không nhầm unit của giá trị truy vấn.
9. Chọn **Show values/Tooltip**, thứ tự category và ngưỡng nếu có lý do vận hành rõ. Nếu muốn thấy total trong Percent, đặt thêm Table/Stat.
10. Kiểm tra bằng **Table/Inspect data**; thử đổi service variable, time range và trường hợp thiếu một phần.
11. Lưu panel với description: nguồn, điểm đo, các lớp được đưa vào, tổng/tỷ trọng đo gì và dữ liệu thiếu xử lý thế nào.

```mermaid
flowchart LR
    E[Explore: kiểm tra query]
    D[Bảng category + fields số]
    C[Bar chart]
    M{Mục tiêu hiển thị}
    G[Off / Grouped]
    N[Normal / Stacked]
    P[Percent / 100%]
    E --> D --> C --> M
    M -->|So thành phần| G
    M -->|So tổng| N
    M -->|So tỷ trọng| P
```

### 9.1. Nhóm truy vấn khác nhóm cột

Đừng nhầm:

- SQL `GROUP BY service` hoặc PromQL `sum by(service,status_class)`: gom dữ liệu **ở nguồn**.
- Grafana `Stacking: Off`: hiển thị **các thành phần cạnh nhau**.
- Grafana `Stacking: Normal/Percent`: hiển thị **các thành phần xếp chồng**.

Một query đã tổng hợp `GROUP BY` đúng vẫn có thể trình bày grouped, Normal hoặc Percent trên **cùng dữ liệu**. Ngược lại, chọn stacked không làm những thành phần vốn khác đơn vị có thể cộng được.

### 9.2. Trục giá trị và màu sắc

Với cột số không âm, trục giá trị **bắt đầu 0** thường giúp đọc chiều cao trung thực. Nếu một nhóm 2xx áp đảo 5xx, cân nhắc tách panel thay vì cắt trục để làm 5xx trông lớn. Với Percent stacking, mỗi cột thường chạy từ 0% tới 100%.

Dùng cùng màu cho cùng status class qua các dashboard; ví dụ 5xx màu đỏ nếu chính sách phù hợp. **Màu cột không tự là alert rule**; muốn cảnh báo 5xx ratio cần cấu hình Grafana Alerting độc lập với query, thời gian, trạng thái No Data/Error và routing thích hợp.

## 10. Ví dụ SQL: tạo bảng wide bằng conditional aggregation

Giả sử PostgreSQL có bảng giả định `http_request_events`, mỗi hàng đại diện **một request duy nhất** với `created_at`, `service`, `status_class`. Query:

```sql
SELECT
  service,
  COUNT(*) FILTER (WHERE status_class = '2xx') AS status_2xx,
  COUNT(*) FILTER (WHERE status_class = '3xx') AS status_3xx,
  COUNT(*) FILTER (WHERE status_class = '4xx') AS status_4xx,
  COUNT(*) FILTER (WHERE status_class = '5xx') AS status_5xx
FROM http_request_events
WHERE $__timeFilter(created_at)
GROUP BY service
ORDER BY service;
```

Đây là ví dụ **PostgreSQL trong Grafana**, không phải SQL dùng được với Prometheus/Loki/Tempo. Macro `$__timeFilter(created_at)` lấy thời gian từ Grafana khi plugin hỗ trợ; cần kiểm tra timezone và kiểu timestamp. Tên bảng/cột giả định; tài khoản truy vấn nên chỉ có quyền đọc cần thiết.

Kết quả trả `service` và bốn cột số, phù hợp Bar chart. Chuyển Off ↔ Normal ↔ Percent mà **không phải sửa phép đếm gốc**. Nếu có status class ngoài 2xx–5xx, bốn cột này **không bằng tổng mọi request**; cần bổ sung nhóm phù hợp hoặc nêu rõ phần loại trừ.

### 10.1. Vì sao tổng hợp ở nguồn?

Nếu có hàng triệu event, không nên chuyển mọi dòng sang Grafana rồi transform chỉ để có bốn cột. SQL `COUNT(*)` theo service giúp giới hạn dữ liệu trả về, tránh panel nặng và dễ kiểm chứng công thức. Với biến service từ dashboard, sử dụng cơ chế macro/escaping đúng plugin, tránh nối trực tiếp dữ liệu người dùng thành SQL không kiểm soát.

## 11. Ví dụ Prometheus: nhóm status theo service

Giả sử `http_requests_total` là **counter** có nhãn `service`, `environment` và `status_class`. Nhãn `status_class` chỉ là **giả định**; nhiều hệ thống thực tế chỉ có nhãn `status` với mã như `200`, `404`, `500`.

Để so tốc độ HTTP responses tại một thời điểm theo từng service và status class:

```promql
sum by (service, status_class) (
  rate(
    http_requests_total{environment="prod"}[$__rate_interval]
  )
)
```

Đơn vị kết quả là **requests/second** theo cửa sổ rate. Trong Grafana:

1. Chọn **Instant query** nếu muốn Bar chart so các service tại thời điểm đánh giá (Instant của `rate` vẫn lấy mẫu trong cửa sổ).
2. Kiểm tra nhãn và series trong Explore; chuyển sang format Table hoặc transformations phù hợp.
3. Khi có dữ liệu long `service,status_class,value`, dùng **Grouping to matrix** nếu có để pivot thành bảng wide.
4. Dùng Bar chart với category `service` và fields theo status class; so ba chế độ Stacking.

**Không nhầm `rate()` với `increase()`:** `rate(counter[5m])` trả requests/s, còn `increase(counter[30m])` ước lượng **số request tăng trong 30 phút**. Không stack 2xx tính `increase[30m]` với 5xx tính `rate[5m]`, hoặc với raw counter tích lũy.

Nếu không có nhãn `status_class`, phải xây truy vấn theo nhãn thật (chẳng hạn các biểu thức lọc `status=~"2.."`, `status=~"3.."`...) rồi kết hợp/pivot theo service; không tự giả định Grafana tạo ra status class. Nếu một service chỉ có status 2xx, series 5xx có thể **vắng mặt**; cần xem đây là thiếu dữ liệu hay thật sự không phát sinh lỗi trước khi điền 0.

### 11.1. Không cộng tỷ lệ lỗi đã tính riêng

Một lỗi thường gặp là lấy `5xx_ratio` của checkout và catalog **stack** để thành “tỷ lệ lỗi của toàn hệ thống”. Hai tỷ lệ dùng mẫu số khác nhau, nên tổng hoặc trung bình đơn giản **không tạo tỷ lệ lỗi tổng**. Cần tính **tổng 5xx requests/s / tổng mọi requests/s** tại cùng điểm đo và population.

## 12. Ví dụ Loki và Tempo: giới hạn của cách nhóm/xếp chồng

### 12.1. Loki có thể tạo số log theo mức độ

Nếu Loki stream có label `service`, `environment` và log JSON có field `level`, một metric query minh họa:

```logql
sum by (service, level) (
  count_over_time(
    {environment="prod"}
      | json
      | level=~"info|warn|error"
    [5m]
  )
)
```

Kết quả là **số dòng log trong cửa sổ 5 phút** theo service/level, khi các labels thực tế và parser đúng. Sau khi chuẩn hóa/pivot thành bảng, có thể dùng grouped để so `ERROR` giữa các service, Normal để xem tổng INFO/WARN/ERROR, Percent để so tỷ trọng mức độ log.

Nhưng **tổng ở đây là tổng các dòng log được chọn**, không phải tổng HTTP requests. Một request có thể sinh nhiều dòng log, không sinh log nào hoặc log từ background jobs. Các logs có thể được drop, đến muộn hoặc ngoài retention. Vì thế không gọi tỷ lệ ERROR logs là **HTTP 5xx ratio**.

### 12.2. Tempo không tự tạo bảng thành phần requests

Tempo cung cấp trace với spans của từng request, start time, duration và quan hệ parent/child. Muốn biểu diễn “số request theo service/route” từ traces, cần **nguồn metrics được tạo thích hợp** với cách lấy mẫu, tập dữ liệu và điểm đo được định nghĩa. Không cộng những span duration của một trace rồi gọi thành “tổng request latency” giữa các service.

Khi người vận hành muốn điều tra dịch vụ có 5xx tăng, Bar chart có thể dẫn tới **Explore trên Loki** theo cùng service/time range, sau đó mở **Tempo Trace view** bằng trace ID từ log nếu có. Đây là **drilldown**, không phải lý do trộn log lines, request metrics và span counts vào một cột stacked.

## 13. Phân biệt Bar chart, Bar gauge và Time series dạng cột

| Kiểu panel | Trục/chủ thể chính | Khi nên dùng | Không nên nhầm |
|---|---|---|---|
| **Bar chart (grouped/stacked)** | Danh mục service, route, status | So thành phần/tổng/tỷ trọng của các category | Không tự biểu diễn diễn biến theo thời gian |
| **Bar gauge** | Giá trị của mỗi field so với min/max/ngưỡng | Tỷ lệ sử dụng CPU/disk/queue theo pod khi có capacity | Thanh là mức so thang, không phải phần của tổng |
| **Time series hiển thị Bars** | Timestamp | Request/s theo phút, số lỗi theo bucket thời gian | Trục thời gian khác trục danh mục |
| **Table** | Hàng–cột, có thể nhiều thuộc tính | Đọc số gốc, lọc, sắp xếp nhiều service | Có thể bổ trợ cho stacked Percent để xem mẫu số |
| **Stat** | Một giá trị hoặc ít giá trị | Tổng requests hoặc 5xx ratio tóm tắt | Không thể hiện cơ cấu nhiều thành phần |
| **Logs** | Dòng sự kiện và timestamp | Điều tra nội dung lỗi | Không phải metric numeric đã tổng hợp |
| **Trace view** | Cấu trúc span một trace | Xem request chậm ở dependency nào | Không phải tỉ trọng lỗi toàn hệ thống |

Với mục tiêu vận hành đa chiều, thường hợp lý khi kết hợp **stacked Normal hoặc Percent**, **Table/Stat** cho số tổng và **Time series** cho lịch sử. Không ép một panel trả lời mọi câu hỏi.

## 14. Lỗi thường gặp khi dựng nhóm cột hoặc xếp chồng

| Biểu hiện | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Grouped quá nhiều cột, không đọc được | Quá nhiều service × thành phần | Giới hạn top N có quy tắc, tách panel hoặc dùng Table |
| Stacked tổng cao bất thường | Hai nguồn đếm trùng request, hoặc thành phần chồng lặp | Kiểm tra population/điểm instrument và định nghĩa các lớp |
| Percent chart cột nào cũng 100% lỗi | Chỉ đưa một field `5xx` vào stacking | Thêm denominator/các phần đầy đủ hoặc tính error ratio riêng |
| Trông tỷ lệ như nhau nhưng số lỗi khác xa | Xếp chồng 100% giấu total traffic | Bổ sung số tổng ở Table/Stat |
| Màu 5xx đột nhiên biến mất | Series bị lọc, nhãn đổi hoặc không có dữ liệu | Kiểm tra Explore/Inspect, phân biệt 0 với null |
| Một service thiếu 3xx nhưng chart vẫn đủ màu | Pivot điền 0 hoặc query chưa tạo series | Xác minh ý nghĩa missing trước khi điền 0 |
| Stacked cộng bytes với requests/s | Khác đơn vị | Tách panel, không áp stacking |
| Query chạy nhưng cột là từng timestamp | Kết quả Range nhiều điểm chưa Reduce/pivot | Chọn Instant hoặc tổng hợp có chủ đích |
| CPU và error ratio cùng được xếp chồng | Cùng là % nhưng khác mẫu số | Không stack các tỷ lệ độc lập |
| Tooltip cho số 5xx nhưng nhãn là “%” | Chọn unit không khớp query | Đặt unit requests hoặc requests/s; Percent chỉ khi thật sự là tỷ trọng |
| So hai time range khác độ dài | Một bên count 5 phút, bên kia count 1 giờ | Đồng bộ cửa sổ hoặc chuyển cùng đơn vị rate |
| Màu đỏ bị hiểu là đã có alert | Color/threshold chỉ là hiển thị | Tạo alert rule riêng nếu cần thông báo |

### 14.1. Ba trạng thái không giống nhau

- **0 thật:** query có dữ liệu đủ và tính ra 0 cho thành phần, ví dụ không có 5xx trong tập được đo.
- **Null:** một ô/field không có giá trị hợp lệ; có thể do nguồn chưa ghi hoặc transformations.
- **No data:** query không trả hàng/series cho service trong phạm vi; có thể do filter, ingest, quyền hoặc retention.

Đừng thay null/No data bằng 0 chỉ để có đủ đoạn màu trong biểu đồ. Nếu bắt buộc điền 0 để pivot, phải chứng minh **thiếu lớp trạng thái đồng nghĩa 0 sự kiện** theo cách đo và nguồn dữ liệu.

## 15. Thực hành: ba cách trình bày cùng một bộ dữ liệu

**Bối cảnh:** đội vận hành muốn so trạng thái HTTP của checkout, catalog, payment ở `prod` sau triển khai. Họ có Prometheus với `http_requests_total`, Loki chứa log JSON và Tempo chứa traces. Dùng dữ liệu minh họa ở mục 2 trước để xác nhận cách đọc; chỉ dùng dữ liệu thật khi metric/labels đã được kiểm chứng.

### Phần A — Chuẩn bị dữ liệu

1. Trong Explore, chọn nguồn phù hợp, xác minh status class thực tế, đúng môi trường, tenant, time range và cách instrument.
2. Tạo bảng wide `service, status_2xx, status_3xx, status_4xx, status_5xx`. Có thể thực hiện bằng SQL `COUNT FILTER` hoặc query Prometheus + pivot sau khi chọn Instant.
3. Kiểm tra total checkout = 250, catalog = 300, payment = 100; so với tổng tính độc lập nếu nguồn có.
4. Xác minh cả bốn nhóm cùng là requests **trong cùng thời gian** hoặc requests/s ở cùng evaluation time.

### Phần B — So sánh hiển thị

5. Tạo Bar chart với `service` làm category, bốn numeric fields thành các series.
6. Chọn **Stacking Off**: chỉ ra checkout 5xx=20 lớn hơn catalog 5xx=2; nêu ưu/nhược điểm của nhóm cột.
7. Chọn **Normal**: xác định cột cao nhất (catalog=300) và vì sao tổng bằng tổng các đoạn.
8. Chọn **Percent**: tính checkout 5xx = 20/250 = 8%; catalog khoảng 0,67%; payment = 3%; nêu thông tin tổng bị mất.
9. Bổ sung Table hoặc Stat hiển thị tổng, giúp người xem không nhầm hai service có 100% cùng chiều cao là cùng traffic.

### Phần C — Kiểm thử ngoại lệ và drilldown

10. Bỏ field 3xx; giải thích vì sao Percent vẫn có thể hiển thị mỗi cột 100% nhưng không còn đại diện toàn bộ requests.
11. Thay `status_5xx` catalog từ 2 bằng **null**, rồi so với thay bằng **0**. Ghi lại khác biệt trong query, transformation và nhận định.
12. Thêm service mới chỉ có 2 requests, trong đó 1 trả 5xx (50%); so tác động/tỷ lệ với checkout 8% và giải thích vì sao cần mẫu số.
13. Thử dữ liệu của Prometheus theo **requests/s** thay cho count; cập nhật unit, không so thẳng count với rate.
14. Từ service có 5xx tăng, mở Explore và Time series trong khoảng tuyệt đối quanh spike; tìm Loki logs và mở trace ID trên Tempo khi được hỗ trợ. Giải thích vì sao log line counts không nhất thiết bằng số 5xx.
15. Lưu dashboard có title, mô tả, legend, time range, chi phí query và quyền đọc phù hợp; khi dùng provisioning, quản lý thay đổi qua cấu hình version control.

### Tiêu chí đạt

| Năng lực | Bằng chứng |
|---|---|
| Phân biệt kiểu | Grouped so từng phần, Normal so tổng/cơ cấu, Percent so tỷ trọng |
| Phép tính | Checkout=250, catalog=300, payment=100; checkout 5xx=8% |
| Chuẩn bị data | Biết category field, numeric fields và pivot long/wide |
| Tính hợp lệ | Cùng unit/time/population, phần không chồng lặp, mẫu số đúng |
| No data | Phân biệt null, 0 và service bị mất khỏi kết quả |
| Grafana UI | Biết chọn Stacking Off/Normal/Percent, kiểm tra bằng Table |
| Liên kết điều tra | Giữ service/time range khi chuyển sang Loki/Tempo |

## 16. Tự kiểm tra

1. Nếu chỉ cần so **5xx requests/s** giữa 12 service, grouped hay stacked phù hợp hơn? Vì sao?
2. Khi muốn thấy **tổng traffic** cùng cơ cấu 2xx/3xx/4xx/5xx theo service, chọn gì và điều kiện cộng là gì?
3. Checkout 20/250 lỗi 5xx, catalog 2/300. Dịch vụ nào có nhiều lỗi tuyệt đối, dịch vụ nào có tỷ trọng lỗi cao hơn?
4. Vì sao bỏ 3xx vẫn có thể cho cột Percent cao 100% nhưng không còn phản ánh toàn bộ responses?
5. Tại sao không được stack **CPU cores, memory bytes, error ratio** trong một cột?
6. Khi một ô trạng thái là null, có thể luôn điền 0 không?
7. Nếu trục ngang là **thời gian theo phút**, nên cân nhắc loại biểu đồ nào trước Bar chart danh mục?
8. Vì sao số log `ERROR` từ Loki không tự bằng số HTTP 5xx từ Prometheus?

**Gợi ý:** (1) grouped để cùng phần có chung gốc; (2) Normal khi các lớp loại trừ nhau và đầy đủ; (3) checkout ở cả hai phép so trong ví dụ, nhưng cần xét mẫu số; (4) Percent chuẩn hóa trên các phần còn lại; (5) khác unit/mẫu số; (6) không vì có thể mất telemetry; (7) Time series dạng Bars; (8) một request có thể có nhiều hoặc không có log lỗi.

## 17. Ghi nhớ

**Nhóm cột** giúp so sánh trực tiếp từng thành phần giữa các danh mục; **cột xếp chồng Normal** nhấn mạnh tổng và cơ cấu; **xếp chồng Percent** nhấn mạnh tỷ trọng nhưng che mất quy mô tuyệt đối. Trong Grafana, Stacking là **cấu hình hiển thị** khác với việc group/aggregate dữ liệu ở backend. Chỉ stack những thành phần cùng đơn vị, cùng khoảng thời gian, cùng population, không đếm trùng và đủ phạm vi. Với Prometheus, Loki và Tempo, phải hiểu dữ liệu metrics, logs và traces trước khi biến chúng thành cột; dùng Table, Time series và Explore để kiểm chứng, sau đó drilldown theo service và thời điểm khi cần phân tích sự cố.
