# Phân biệt ẩn dữ liệu trong biểu đồ với ẩn hoặc vô hiệu hóa truy vấn

> **Chương:** Truy vấn panel  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Phạm vi học tập:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Trong một panel Grafana, câu nói **“ẩn đường này đi”** có ít nhất hai ý nghĩa khác nhau: không vẽ đường lên biểu đồ, hoặc ngừng thực hiện truy vấn tạo ra đường đó. Hai thao tác có thể tạo **hình ảnh giống nhau** nhưng ảnh hưởng khác nhau tới tải Prometheus/Loki, bộ dữ liệu được phép xem, transformations, expressions và khả năng điều tra sự cố.

Ví dụ, một panel chứa lưu lượng của hai service `checkout` và `payment`. Khi người trực ca chỉ muốn tập trung vào `checkout` trong vài phút, **ẩn series payment ở legend** thường đủ. Nhưng nếu query thứ hai đang quét rất nhiều logs trên Loki và không còn sử dụng, việc chỉ ẩn kết quả trên đồ thị **không bảo đảm** Loki ngừng xử lý query. Muốn tối ưu tài nguyên phải kiểm tra chính **query đang được thực thi**.

**Sau bài này, người học có thể:** phân biệt các lớp ẩn dữ liệu; thao tác với legend, series visibility, field overrides, transformations và query editor; kiểm tra query thực tế bằng Inspect/Query inspector; lựa chọn cách loại dữ liệu phù hợp mục tiêu hiển thị, hiệu năng và phân quyền; tránh phá vỡ expression hoặc panel phụ thuộc.

## 1. Ba lớp phải phân biệt: truy vấn, kết quả và hình vẽ

~~~mermaid
flowchart LR
    U["Dashboard: time range, variables"] --> QA["Query A"]
    U --> QB["Query B"]
    QA --> DS["Data source: Prometheus / Loki / ..."]
    QB --> DS
    DS --> R["Kết quả: data frames, fields, series"]
    R --> T["Transformations / expressions phù hợp"]
    T --> V["Visualization: Time series, Stat, Table..."]
    V --> L["Legend, series visibility, overrides"]
    L --> P["Phần thực sự nhìn thấy"]
~~~

Sơ đồ là mô hình tư duy, không phải mô tả cứng về thứ tự tính mọi expression: có expression chạy phía máy chủ và transformation chạy trên kết quả đã nhận. Nhưng mô hình làm rõ **nơi tác động** của từng thao tác:

1. **Lọc ở truy vấn/backend:** thay đổi điều kiện chọn dữ liệu gửi tới nguồn; nguồn có thể đọc/trả ít dữ liệu hơn.
2. **Ẩn hoặc bỏ kết quả query trước khi vẽ:** có thể do thao tác Hide trong query editor hoặc lọc query refId. Việc query còn được gửi hay không phụ thuộc **cơ chế** và phiên bản/plugin.
3. **Ẩn ở lớp hiển thị:** legend, series visibility hoặc override chỉ thay đổi phần hiển thị; query vẫn có thể chạy và trả đầy đủ dữ liệu.

Người học nên đặt câu hỏi trước mỗi thao tác: **“Tôi muốn bớt đường trên màn hình, bớt dữ liệu đi vào panel hay bớt công việc của backend?”** Chọn thao tác sau khi trả lời câu hỏi đó.

## 2. Bảng so sánh các kiểu “ẩn”

| Cách làm | Nơi thực hiện | Tác động tới hình vẽ | Có bảo đảm ngừng query nguồn? | Dùng khi |
|---|---|---|---|---|
| **Nhấp series trong legend / Series visibility** | Visualization | Ẩn/isolate một số series | **Không** | Tập trung phân tích tạm thời |
| **Field override: Hide in visualization** (nếu có) | Field options | Không vẽ trường/series được chọn | **Không** | Duy trì quy tắc hiển thị theo field |
| **Ẩn legend** | Legend options | Chỉ ẩn phần chú thích | **Không** | Tiết kiệm không gian; các đường vẫn hiện |
| **Transformation: Filter data by query refId** | Transformations | Loại kết quả query khỏi dữ liệu đưa tới visualization | **Không theo mặc định** | Dùng nhiều query nhưng chỉ hiện tập kết quả mong muốn |
| **Transformation: Filter fields/values** | Transformations | Bỏ field/dòng sau khi dữ liệu được nhận | **Không theo mặc định** | Chuẩn bị bảng/biểu đồ từ dữ liệu đã truy vấn |
| **Hide/Show query, Hide response** | Query editor | Ẩn kết quả query khỏi panel; việc có gửi query tùy phiên bản/plugin và phụ thuộc | **Phải kiểm chứng** | Tạm dừng hiển thị/thử nghiệm một query |
| **Disable query (nếu UI/plugin có)** | Query editor | Phụ thuộc ngữ nghĩa control và phiên bản | **Phải kiểm chứng** | Tạm ngừng một query theo tính năng hỗ trợ |
| **Xóa query** | Query editor | Query không còn trong cấu hình panel | **Có, nếu không còn bản sao hay phụ thuộc khác** | Loại bỏ truy vấn không còn cần thiết |
| **Sửa selector/bộ lọc trong query** | PromQL/LogQL/SQL... | Đổi tập dữ liệu được yêu cầu ngay từ nguồn | **Không tắt query**; thay đổi phạm vi thực thi | Giảm phạm vi và kích thước dữ liệu đúng mục tiêu |
| **Ẩn toàn panel trong dashboard** | Dashboard layout/rules | Không hiển thị panel trong một ngữ cảnh | **Không được mặc định suy ra** | Kiểm soát bố cục, không phải kiểm soát chi phí nguồn |

**Hai điểm dễ nhầm:**

- **Ẩn một series** (ví dụ kết quả có nhãn `service="payment"`) khác **ẩn một query** (ví dụ toàn bộ query B với nhiều series). Một query có thể tạo ra hàng trăm series.
- **Ẩn query** khác **xóa query**. Lựa chọn ẩn thường giữ cấu hình để bật lại; xóa làm mất cấu hình trong phiên bản panel đang sửa, dù lịch sử dashboard có thể cho phép khôi phục một bản trước đó.

### Lưu ý về phiên bản Grafana

Giao diện và ngữ nghĩa của nút Hide/Disable đã thay đổi:

- Tài liệu Grafana hiện hành mô tả thao tác **Hide query** là ẩn query và không gửi query ẩn tới data source trong luồng được hỗ trợ.
- Hướng dẫn phát triển plugin khi chuyển **Grafana 10 → 11** nêu rõ `hide: true` có thể vẫn được thực thi nếu plugin không dùng `filterQuery` để loại nó; phản hồi chỉ bị bỏ khỏi panel. Vì vậy có hệ thống chỉ ẩn **response**, chưa ngừng công việc backend.
- Query còn là **đầu vào của expression** hoặc được plugin xử lý theo đường đặc biệt có thể có hành vi phụ thuộc. Việc bấm icon hình con mắt chưa đủ để kết luận backend không nhận query.
- Một số phiên bản cũ gọi nút là **Disable query**, nhưng tên gọi trên UI không thay thế việc kiểm tra request thực tế.

Trong bài lab, hãy **ghi lại phiên bản Grafana và loại/phiên bản data source plugin**, sau đó đo bằng Query inspector và phía backend. Không suy từ một nhãn nút rằng mọi phiên bản có cùng semantics.

## 3. Ví dụ xuyên suốt: panel có hai query và nhiều series

Giả sử một ứng dụng phát counter Prometheus `http_requests_total` với các nhãn `service`, `env`, `status`. Đây là **hợp đồng metric giả định cho bài tập**, không phải tên có sẵn trong mọi hệ thống. Dùng những tên và nhãn thực đã kiểm chứng trên data source của bạn.

Một panel **`HTTP throughput & errors`** trong dashboard `Service overview` có hai query:

**Query A — Lưu lượng theo service:**

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      env="staging",
      service=~"checkout|payment"
    }[5m]
  )
)
~~~

**Query B — Lưu lượng HTTP 5xx theo service:**

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      env="staging",
      service=~"checkout|payment",
      status=~"5.."
    }[5m]
  )
)
~~~

Đặt query refId là **A** và **B**, chọn visualization **Time series**, đơn vị **requests/second**. Query A có thể tạo hai series (checkout và payment); query B cũng có thể tạo hai series nếu mỗi service có chuỗi 5xx. Số series thực tế còn tùy dữ liệu có tồn tại.

Kết quả giả định:

| Query refId | Series | Giá trị lúc 10:00 | Giá trị lúc 10:01 |
|---|---|---:|---:|
| A | checkout | 120 requests/s | 135 requests/s |
| A | payment | 80 requests/s | 76 requests/s |
| B | checkout | 3 requests/s | 4 requests/s |
| B | payment | 1 requests/s | 1 requests/s |

Như vậy panel có **hai query**, nhưng có thể có **bốn đường**. Điều này giải thích tại sao ẩn một đường trong legend không đồng nghĩa tắt một query.

**Yêu cầu trước khi thao tác:** mở **Explore → Prometheus**, chạy query A/B trong time range có dữ liệu; đối chiếu `service` và `status`; lưu panel nguồn. Nếu dùng những metric tên khác hoặc một môi trường không có 5xx, cần điều chỉnh ví dụ và nêu rõ sự khác biệt giữa **không có series** với **giá trị lỗi bằng 0**.

## 4. Ẩn series trong legend: chỉ đổi góc nhìn

Ở panel Time series, legend liệt kê tên các series. Khi người học nhấp tên một series, Grafana hỗ trợ thao tác **isolate series** (chỉ hiện series được chọn) và cách mở lại các series khác. Theo giao diện, có thể giữ `Ctrl` (Windows/Linux) hoặc `Command` (macOS) để bổ sung nhiều series trở lại; thao tác chính xác tùy bản.

Thực hành:

1. Mở panel hiển thị kết quả A và B; chờ cả các series có dữ liệu.
2. Nhấp tên series `checkout` hoặc mục tương ứng trong legend để tập trung vào một đường/nhóm muốn xem.
3. Quan sát hình vẽ thay đổi. Quay lại các tên còn lại để xem thêm hoặc khôi phục tất cả.
4. Mở **Query inspector** và đối chiếu query A/B: phần lọc/isolate trên legend **không sửa PromQL trong query editor**.
5. Nếu muốn giữ cách trình bày cho người xem khác, kiểm tra thao tác **Save dashboard** và thay đổi override được tạo trong phiên bản hiện dùng.

Lưu ý khi **A và B đều trả series có cùng tên `checkout`**: hiển thị legend thiếu refId hoặc nhãn phân biệt có thể gây nhầm query. Hãy đặt **legend/display name rõ**, ví dụ `Traffic · {{service}}` và `5xx · {{service}}` nếu trình chỉnh sửa Prometheus hỗ trợ định dạng này, hoặc dùng field overrides phù hợp để đặt tên rõ.

### Series visibility theo tên hoặc label

Trong phiên bản hỗ trợ **Series visibility** của Time series, có thể bật bộ lọc hiện series trong phần Legend, rồi lọc theo:

- **Tên series** (By name): chỉ hiện những tên được chọn.
- **Nhãn** (By labels): chỉ hiện series có nhãn khớp các giá trị được chọn.

Ví dụ chỉ xem `service="checkout"` để điều tra đường checkout trong biểu đồ nhiều service. Đây là **bộ lọc trình bày**; query Prometheus `service=~"checkout|payment"` vẫn có thể được gửi như trước và trả dữ liệu payment.

Nếu mục tiêu là **giảm khối lượng dữ liệu lấy từ Prometheus**, hãy sửa selector thành `service="checkout"` hoặc dùng dashboard variable trong query. Dùng bộ lọc legend chỉ để người đọc tập trung một lát; không ghi chú rằng nó đã tối ưu query.

### Ẩn legend khác ẩn series

Tùy chọn **Legend → Visibility = off** chỉ khiến bảng chú giải biến mất, còn tất cả đường đang được vẽ vẫn xuất hiện. Tránh nghĩ rằng tắt legend giúp giảm số series hoặc số query.

## 5. Field override: ẩn đường nhưng vẫn giữ dữ liệu nguồn

Trong panel editor, **Overrides** có thể áp dụng cấu hình riêng cho một field/series. Tùy visualization và phiên bản, có thể có lựa chọn **Hide in visualization / Hide series** hoặc điều khiển ẩn trong biểu đồ, legend, tooltip.

Ví dụ: dashboard của đội vận hành luôn chỉ muốn vẽ checkout trong biểu đồ tổng quan, nhưng vẫn cần series payment trong phần phân tích khác.

1. Mở panel editor → **Overrides**.
2. Thêm override theo field name, nhãn hoặc regex có thể nhận diện ổn định series payment.
3. Chọn tùy chọn ẩn trong visualization nếu có; kiểm tra legend/tooltip có giữ hay ẩn tương ứng.
4. Lưu dashboard, tải lại và xác nhận kết quả hiển thị như mong muốn.

**Override chủ yếu thay đổi cách trình bày**. Nếu query A vẫn chọn payment ở nguồn, việc ẩn payment qua override không giảm lượng series được truy vấn. Nếu một series bị ẩn trên biểu đồ nhưng vẫn hiện trong tooltip/legend, hãy kiểm tra chính những tùy chọn ẩn **Viz / Legend / Tooltip** thay vì tưởng lỗi query.

Đây cũng không phải cơ chế phân quyền: người có quyền xem dữ liệu có thể tiếp cận các trường bị ẩn qua công cụ phù hợp. Việc che tên khách hàng hoặc token bằng override không làm dữ liệu nguồn trở nên an toàn.

## 6. Transformation: loại kết quả khỏi panel sau khi truy vấn

Các phép transformation như **Filter data by query refId**, **Filter fields by name** và **Filter data by values** xử lý kết quả query thành hình dạng dữ liệu thích hợp cho visualization.

Ví dụ panel có query A và B nhưng chỉ muốn hiện A:

1. Mở panel editor → **Transformations**.
2. Thêm **Filter data by query refId**.
3. Chọn hiển thị **A**, ẩn **B** trong transformation.
4. Kiểm tra panel chỉ còn các series của A.
5. Trở lại **Queries** để xác nhận cấu hình A/B vẫn tồn tại và hoạt động; dùng inspector để xem dữ liệu trước/sau transformation khi phiên bản có hỗ trợ.

Theo mô hình thông thường, **transformation chạy sau khi dữ liệu đã được truy vấn**, nên **ẩn B bằng Filter data by query refId không đồng nghĩa ngừng thực thi query B tại data source**. Nếu B đang tốn tài nguyên, cần kiểm tra query editor và cấu hình nguồn, không chỉ transformation.

| Transformation | Nó thường ẩn/bỏ gì? | Khi dùng đúng |
|---|---|---|
| **Filter data by query refId** | Kết quả từ các query A/B/C | Giữ một query làm nguồn dữ liệu cho panel, bỏ query khác ở đầu ra |
| **Filter fields by name** | Các field không cần hiển thị | Bảng có nhiều cột nhưng chỉ cần timestamp, service, value |
| **Filter data by values** | Dòng/điểm có trường không thỏa điều kiện | Thu hẹp bảng sau query |
| **Organize fields** | Ẩn, đổi tên, sắp xếp field | Chuẩn hóa bảng cho người dùng |

Transformations cũng có thể làm thay đổi **phép tính downstream**. Ví dụ một Stat tính `Sum` của dữ liệu sau khi lọc B sẽ khác Stat tính tổng cả A và B. Vì vậy cần xác định transformation là bước hiển thị, hay là một phần **định nghĩa chỉ số được tính** trong panel.

**Cảnh báo:** Khi dùng Loki để lấy 100.000 dòng log rồi dùng transformation lọc còn 100 dòng, **nguồn vẫn có thể đã chịu chi phí đọc/trả 100.000 dòng**. Với logs nhiều dữ liệu, ưu tiên giới hạn bằng LogQL từ nguồn và phạm vi thời gian phù hợp.

## 7. Hide/Disable query trong query editor

Khi muốn tạm bỏ một query nguyên vẹn (ví dụ query B không còn được dùng ở panel), người học có thể dùng **Hide query / Hide response** trong khu vực **Queries**. Tùy phiên bản, thao tác xuất hiện qua icon hình con mắt, menu từng query hoặc thẻ query trong sidebar. Giao diện mới có thể hiện trạng thái **hidden** hoặc **disabled** cho các phần tử trong pipeline.

### Thực hành có kiểm chứng

1. Ghi lại phiên bản Grafana đang dùng, data source và tên panel; mở **Query inspector** ở trạng thái A/B đều bật.
2. Kiểm tra cả A và B có kết quả trong khoảng thời gian chọn. Ghi nhận request/response hoặc query thực hiện tại backend nếu có công cụ.
3. Trong query editor, chọn **Hide** cho query B, giữ A hoạt động, rồi **Run queries/Refresh**.
4. Xem liệu panel không còn kết quả B; nếu UI có trạng thái hidden/disabled, ghi lại chính xác tên và vị trí nút.
5. Mở Query inspector và, nếu cần, logs/metrics truy vấn của data source hoặc network request để kiểm tra **B còn được gửi/thực thi hay không**.
6. Bật lại query B rồi chạy lại, đối chiếu hình vẽ và dữ liệu.
7. Lưu dashboard nếu muốn giữ trạng thái đã chọn, kiểm chứng sau tải lại.

### Giải thích kết quả

| Quan sát | Kết luận được phép rút ra |
|---|---|
| Không còn đường B trên biểu đồ | **Chỉ** chứng minh B không xuất hiện trong kết quả vẽ |
| Không còn dữ liệu frame B sau khi Hide | B đã bị loại khỏi đường đi tới visualization |
| Request gửi tới datasource không còn query B; backend cũng không thực thi B | Với **phiên bản/plugin/đường thực thi đang đo**, Hide đã ngăn chạy B |
| B không hiện nhưng backend vẫn thấy B | Hành vi thực tế là **ẩn response**, chưa ngừng xử lý nguồn |
| Expression C lỗi sau khi ẩn A hoặc B | Expression phụ thuộc query đầu vào bị thiếu/không được tính theo cấu hình hiện tại |

**Đừng dùng câu tuyệt đối “Hide luôn ngừng query” cho mọi Grafana.** Tài liệu hiện hành và hướng dẫn phát triển plugin ở các phiên bản cũ khác nhau về thời điểm và cơ chế lọc query; phép đo trên phiên bản thực hành là cách xác nhận chính xác.

### Vô hiệu hóa khác với xóa query

Trong một số UI, “disable” có thể chỉ là một trạng thái của query/expression/transformation; hãy kiểm tra tooltip hoặc tài liệu **đúng phiên bản** để hiểu nghĩa. Xóa query qua **Remove/Delete** làm mất nó khỏi cấu hình hiện tại; muốn khôi phục có thể cần Undo hoặc phiên bản dashboard đã lưu trước đó.

Nếu query B chắc chắn không còn cần ở panel, **xóa query** giúp cấu hình dễ đọc và loại bỏ đường truy vấn đó. Trước khi xóa, xác minh không còn expression, transformation, annotation, alert hoặc tham chiếu khác phụ thuộc vào refId B.

## 8. Expressions: vì sao ẩn query đầu vào có thể làm hỏng kết quả

Grafana hỗ trợ expressions trong các cấu hình thích hợp; expressions có thể tham chiếu kết quả query bằng **refId** A, B. Ví dụ tính phần trăm lỗi từ hai query:

**Query A — 5xx requests/s:**

~~~promql
sum(rate(http_requests_total{service="checkout",status=~"5.."}[5m]))
~~~

**Query B — total requests/s:**

~~~promql
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

**Expression C — tỷ lệ 5xx theo phần trăm (ví dụ Math expression):**

~~~text
($A / $B) * 100
~~~

Giả sử A = 4 requests/s và B = 200 requests/s, thì C = 2 (%). Nếu mẫu số bằng 0 hoặc không có dữ liệu, C có thể thiếu/không hữu hạn; panel phải thể hiện đúng tình huống đó.

### Đọc sơ đồ phụ thuộc

~~~mermaid
flowchart TB
    DA["Query A: 5xx/s"] --> C["Expression C: (A / B) × 100"]
    DB["Query B: total/s"] --> C
    C --> V["Stat: HTTP 5xx (%)"]
~~~

Hãy phân biệt:

- **Ẩn kết quả A/B khỏi biểu đồ**, nhưng vẫn cần chúng làm **đầu vào tính C**: một số đường thực thi hỗ trợ điều này; phải kiểm tra khả năng thực tế của plugin, phiên bản và loại expression.
- **Vô hiệu hóa việc thực thi A/B**: có thể làm C không tính được. Một expression phụ thuộc không thể tạo ra kết quả đúng nếu đầu vào thực sự không còn sẵn.
- **Dùng transformation để loại A/B sau khi expression C đã có:** cần kiểm tra thứ tự xử lý và cấu trúc data frame; không cho rằng mọi bộ lọc đều bảo toàn được C.

**Hướng thực hành an toàn:** cấu hình A, B, C để C chạy đúng trước; sau đó thử tính năng ẩn phù hợp với phiên bản và kiểm chứng C vẫn chính xác. Nếu không được, giữ A/B ở pipeline và sử dụng cách hiển thị được hỗ trợ, hoặc tính tỷ lệ trực tiếp bằng một query PromQL chuyên biệt:

~~~promql
100 *
sum(rate(http_requests_total{service="checkout",status=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

Query trực tiếp này trả giá trị theo thang **0–100**; chọn unit percent phù hợp. Không thay thế nó bằng phép đổi đơn vị trên panel nếu query gốc vẫn là requests/s.

Khi một query là nguồn cho **Dashboard data source** của panel khác, hoặc được tham chiếu trong phần logic dùng chung, cũng phải kiểm tra các phụ thuộc trước khi tắt/xóa.

## 9. Khi nào cần sửa query thay vì chỉ ẩn đường?

**Ẩn series payment trong legend** là lựa chọn đúng khi muốn nhìn riêng checkout ngay lúc điều tra; nhưng nếu mục tiêu dài hạn là **chỉ truy vấn checkout**, sửa PromQL:

Trước:

~~~promql
sum by (service) (
  rate(http_requests_total{env="staging",service=~"checkout|payment"}[5m])
)
~~~

Sau:

~~~promql
sum(
  rate(http_requests_total{env="staging",service="checkout"}[5m])
)
~~~

Query mới chọn riêng checkout tại Prometheus, nhờ đó tập kết quả ít series hơn trong trường hợp metric có dữ liệu tương ứng. Tuy nhiên **query vẫn chạy**; việc tiết kiệm tài nguyên bao nhiêu phụ thuộc tổ chức dữ liệu và backend.

### Dùng dashboard variable thay vì hard-code

Nếu muốn người xem chọn service, định nghĩa variable `service` có giá trị hợp lệ rồi truy vấn:

~~~promql
sum by (service) (
  rate(http_requests_total{env="staging",service=~"$service"}[$__rate_interval])
)
~~~

Khi chọn nhiều service, có thể hiển thị nhiều series; khi chọn một service, chỉ query phạm vi phù hợp. Cần xác nhận cú pháp nội suy của variable, bộ giá trị nhãn và tùy chọn All/Multi-value trong hệ thực.

**Đây là thao tác thay đổi truy vấn nguồn**, khác với chọn "chỉ xem checkout" ở legend. Variable không phải hệ thống phân quyền; quyền xem dữ liệu nhạy cảm phải được kiểm soát ở Grafana/backend.

### Với Loki: lọc tại nguồn trước khi vẽ

Nếu người vận hành muốn chỉ xem lỗi checkout, nên dùng:

~~~logql
{service="checkout",env="staging"} |= "error"
~~~

hoặc, khi log JSON có trường `level`:

~~~logql
{service="checkout",env="staging"} | json | level="error"
~~~

Các biểu thức này giả định nhãn stream và cấu trúc log phù hợp. Việc lấy toàn bộ logs của mọi service rồi ẩn các dòng không cần ở Table có thể vẫn khiến Loki xử lý và truyền dữ liệu dư thừa. Khi nguồn hỗ trợ, thu hẹp query và time range là cách phù hợp hơn để giảm tải.

### Với Tempo: ẩn dấu vết không thay đổi trace ingestion

Một trace/waterfall hiển thị nhiều spans. Việc ẩn một nhóm spans trong giao diện không đồng nghĩa ứng dụng ngừng phát traces hay Tempo ngừng lưu trữ chúng. Nếu muốn giảm dữ liệu traces, phải làm việc với sampling, cấu hình collector/ingestion và quyền truy cập phù hợp; đó là **một quyết định riêng**, không phải hiệu ứng của Hide trên panel.

## 10. Kiểm tra thực tế bằng Inspect và số liệu nguồn

Một lần nhấp icon Hide chỉ thay đổi hình vẽ; muốn biết query có còn thực thi, cần **đối chiếu trước/sau trong cùng điều kiện**.

### Quy trình đo

1. **Cố định thời gian và biến:** dùng khoảng thời gian tuyệt đối khi cần so sánh, giữ cùng `service`/`env`, tạm dừng auto-refresh.
2. **Trạng thái gốc:** bật A và B. Dùng **Query inspector / Inspect queries** để ghi query, refId, request/response nếu được cung cấp. Có thể dùng công cụ quan sát request ở backend.
3. **Ẩn ở legend:** thay đổi series visibility mà **không sửa query**. Đo lại request tương ứng khi chủ động refresh; xác nhận khác biệt là ở cách hiển thị.
4. **Lọc bằng transformation:** ẩn dữ liệu B khỏi panel. Refresh và so sánh request/query backend; xác nhận việc transformation có giảm tải nguồn hay không.
5. **Hide query B ở query editor:** refresh, theo dõi request và log/query metrics tại nguồn. Đánh dấu thực tế B **có/không** được thực thi.
6. **Sửa bộ lọc của query B hoặc xóa B** ở một bản sao dashboard để so sánh. Lưu cấu hình mong muốn sau khi đã kiểm chứng.
7. **Khôi phục trạng thái ban đầu** và xác nhận panel đúng, expressions vẫn hoạt động.

### Đọc số liệu đúng mức

| Nguồn quan sát | Có thể chứng minh | Giới hạn |
|---|---|---|
| **Hình vẽ panel** | Series có được vẽ hay không | Không cho biết backend có thực thi query |
| **Query inspector** | Query, response hoặc chi tiết request do plugin/Grafana cung cấp | Tên tab và mức chi tiết khác theo phiên bản; request có thể được batch |
| **Network tab của trình duyệt** | Có HTTP request từ browser tới Grafana/proxy | Một request có thể chứa nhiều query; caching/server query có thể che chi tiết |
| **Logs/metrics của Prometheus/Loki/backend** | Query nào thực sự tới nguồn, tần suất, chi phí nếu backend có đo | Cần quyền truy cập và cách gắn request/correlation phù hợp |
| **Panel data / Table view** | Những frame/series panel còn nhận hoặc hiển thị | Có thể là sau lớp lọc/transform; không đủ kết luận nguồn chưa chạy |

Không nên viết “giảm đúng 50% tải” chỉ vì panel từ hai query còn một đường. Một query có thể tạo nhiều series; một HTTP request có thể gói nhiều query; cache, retry, batching và expressions khiến phép đếm trực quan không tương đương số lần backend thực thi.

Đối với các query đắt, nên ghi các chỉ số như thời gian query, lượng series/dòng, bytes trả về và mức tải nguồn trước/sau, nếu hệ thống quan sát được. Đây là cách quyết định có nên tối ưu bằng tắt query, sửa bộ lọc hay áp dụng recording rule/query aggregation ở nguồn.

## 11. Phân biệt ẩn, No data, lỗi và không được phép xem

Các tình huống dưới đây có thể **trông giống** nhau ở panel nhưng có ý nghĩa khác:

| Tình huống | Biểu hiện | Cách nhận diện |
|---|---|---|
| Series bị ẩn ở legend | Không thấy đường nhưng query vẫn có dữ liệu | Khôi phục series visibility, kiểm tra legend/overrides |
| Query bị Hide trong editor | Không thấy frame/đường của query đó | Kiểm tra trạng thái query A/B, tooltip và query inspector |
| Transformation loại field/series | Không thấy dữ liệu sau xử lý | Tắt từng transformation, so sánh kết quả trước/sau |
| Query trả **No data** | Không có series/dòng phù hợp | Thử query đơn giản trong Explore, xem time range/label |
| Query trả **0** | Có điểm dữ liệu hợp lệ giá trị 0 | Đọc Table/data frame, phân biệt với null |
| Query lỗi | Có thông báo lỗi data source/timeout/parse | Kiểm tra Query inspector và logs |
| Không có quyền truy cập | Lỗi permission/unauthorized hoặc thiếu dữ liệu do chính sách | Xác nhận quyền folder, data source, backend; không khắc phục bằng cách bỏ filter |
| Panel bị ẩn khỏi dashboard | Panel không hiện ở view mode | Xem rules/layout của dashboard; không suy ra query không chạy |

**Ẩn không phải bảo mật.** Field override, legend và transformations không ngăn dữ liệu nhạy cảm được truy vấn hoặc nằm trong kết quả mà người có quyền truy cập kỹ thuật có thể nhìn thấy. Phải đặt chính sách truy cập ở **data source, quyền Grafana, backend và mô hình tenant** phù hợp.

**Ẩn cũng không phải mất dữ liệu.** Nếu không còn thấy error series, vẫn cần xác nhận liệu metric/log có thực sự không xuất hiện hay chỉ bị ẩn bởi thao tác gần nhất. Nếu incident đang diễn ra, ưu tiên xác thực trong Explore trước khi tuyên bố hệ thống không có lỗi.

## 12. Quy tắc chọn thao tác theo mục đích

| Mục đích thực tế | Thao tác phù hợp nhất | Kiểm tra sau khi làm |
|---|---|---|
| Tôi chỉ muốn tập trung checkout vài phút | **Legend isolate / Series visibility** | Khôi phục được các series khác |
| Tôi muốn dashboard mặc định chỉ vẽ một series nhưng còn dữ liệu khác trong panel | **Field override** | Không làm sai Stat/threshold, hiểu rằng query vẫn chạy |
| Tôi muốn tạo bảng chỉ có vài cột | **Organize fields / Filter fields** | Đúng dữ liệu sau transformation |
| Tôi muốn bớt một query khỏi kết quả nhưng giữ cấu hình thử nghiệm | **Hide query**, với chú ý phiên bản/plugin | Query có còn thực thi ở backend không? |
| Tôi muốn giảm quét logs/series thật sự | **Sửa bộ lọc LogQL/PromQL, time range, aggregation** | Nguồn trả ít dữ liệu hơn, query đúng nghĩa |
| Tôi không cần một query nữa | **Xóa query** sau khi kiểm tra phụ thuộc | Không còn expression/panel tham chiếu bị lỗi |
| Tôi cần tính C từ A/B nhưng chỉ hiện C | **Bảo toàn đầu vào C và cấu hình hiển thị được hỗ trợ** | C vẫn tính đúng, A/B có còn được thực thi theo yêu cầu |
| Tôi muốn người khác không đọc được dữ liệu nhạy cảm | **Phân quyền và lọc truy cập ở backend/data source** | Người dùng không được phép không thể truy vấn dữ liệu |

Một cách tư duy thực dụng: **đổi thứ người xem nhìn thấy** bằng các công cụ visualization; **đổi thứ hệ thống đi lấy** bằng query/pipeline và kiểm chứng việc thực thi; **đổi quyền xem** bằng cơ chế bảo mật được thiết kế cho mục đích đó.

## 13. Bài thực hành tổng hợp: “Ẩn được nhưng đã tắt chưa?”

**Bối cảnh:** Đội vận hành có dashboard theo dõi checkout và payment bằng Prometheus. Một panel hiển thị lưu lượng chung, một panel khác hiển thị logs lỗi trên Loki. Khi điều tra một incident, người trực ca muốn tạm bỏ payment khỏi hình vẽ, sau đó giảm chi phí query Loki khi không sử dụng.

### Phần A — Kiểm tra query và series

1. Dựng panel Time series với **query A** và **B** ở mục 3; xác nhận metric/nhãn thật trên hệ thống thực hành. Dùng dữ liệu staging hoặc dữ liệu mẫu, tránh đụng hệ production.
2. Ghi số **query** và số **series** hiện có; chỉ ra vì sao hai con số không nhất thiết bằng nhau.
3. Chọn ẩn payment bằng legend hoặc Series visibility, ghi ảnh/trạng thái panel.
4. Mở Query inspector và kiểm tra PromQL A/B còn như ban đầu hay không. Giải thích vì sao đường biến mất chưa chứng minh backend đã giảm công việc.

### Phần B — Thử transformation và Hide query

5. Khôi phục series, áp dụng **Filter data by query refId** để loại B khỏi hình vẽ; so sánh với kết quả trong Explore.
6. Bỏ transformation, dùng nút **Hide query** cho B trong query editor; ghi chính xác tên control và phiên bản Grafana/plugin.
7. Chủ động refresh, dùng Query inspector và/hoặc metrics/log nguồn kiểm tra **B có được thực thi hay không**. Nếu vẫn thực thi, giải thích sự khác biệt giữa ẩn response và tắt query ở môi trường này.
8. Bật lại B, xác nhận kết quả ban đầu được khôi phục.

### Phần C — Kiểm tra phụ thuộc và cải thiện query

9. Tạo ví dụ **expression C** theo mục 8, xác nhận C chạy đúng với A/B; thử ẩn đầu vào từng query, ghi lại điều gì xảy ra. Khôi phục trạng thái giúp C tính đúng.
10. Thử thay selector ở query A để chỉ lấy checkout và so sánh số series. Giải thích điểm khác với ẩn payment ở legend.
11. Với một truy vấn Loki có dữ liệu, so sánh lọc logs từ nguồn và chỉ lọc dòng trong transformation Table. Ghi nhận rằng query nguồn mới là nơi tối ưu phạm vi quét.
12. Kiểm tra trường hợp người xem không có quyền: mô tả vì sao ẩn field trên panel không phải giải pháp thay quyền truy cập.

### Bảng bằng chứng

| Bằng chứng cần nộp | Tiêu chí đạt |
|---|---|
| Ảnh/ghi chép query A và B | Hai query có refId rõ; đếm series đúng từ kết quả |
| Legend/Series visibility | Có thể ẩn/khôi phục series mà không sửa query |
| Transformation theo refId | B bị loại khỏi visualization, cấu hình query B vẫn tồn tại |
| Query editor sau khi Hide | Ghi đúng trạng thái và phiên bản dùng |
| Inspector hoặc quan sát backend | Có kết luận **có căn cứ** query B còn chạy hay đã ngừng |
| Expression C | Giải thích được phụ thuộc và cách tránh làm hỏng kết quả |
| Query đã sửa selector | Dữ liệu trả về đúng phạm vi checkout |
| Ghi chú bảo mật | Không coi ẩn series/field là kiểm soát truy cập |

### Câu hỏi tự đánh giá

1. Hai query A/B trả về tổng cộng tám series; nhấp tên một series ở legend có làm tắt query A hay B không? Vì sao?
2. **Ẩn legend** và **ẩn một series trong legend** khác nhau ở điểm nào?
3. Vì sao **Filter data by query refId** thường không tiết kiệm lượng dữ liệu đã được backend truy vấn?
4. Khi tài liệu một phiên bản nói Hide không gửi query, nhưng log backend vẫn thấy query, cần điều tra những biến nào?
5. Query B là đầu vào của expression C. Nếu muốn chỉ hiện C, vì sao không nên vô hiệu hóa B tùy tiện?
6. Khi muốn giảm lượng logs quét từ Loki, vì sao lọc ở LogQL thường thích hợp hơn ẩn trường trong Table?
7. Nếu panel không còn đường lỗi 5xx, những nguyên nhân nào cần loại trừ trước khi kết luận “không có lỗi”?
8. Làm thế nào chứng minh tối ưu đã giúp backend thay vì chỉ khiến dashboard trông gọn hơn?

## 14. Ghi nhớ trước khi chỉnh panel quan sát sự cố

**Một đường không được vẽ chưa chắc là một query không được thực hiện.** Legend, series visibility và field overrides tập trung vào cách nhìn; transformations thay đổi dữ liệu đi đến visualization; Hide/Disable trong query editor phải được kiểm chứng theo phiên bản và plugin; xóa/sửa query tác động trực tiếp đến cấu hình truy vấn và có thể ảnh hưởng các phần phụ thuộc.

Thiết kế dashboard Grafana tốt phải giữ **tính đúng của metrics, logs, traces**, giúp người vận hành tập trung vào sự cố mà không làm biến mất bằng chứng, đồng thời giảm tải nguồn bằng những thay đổi query được đo đạc. Khi nghi ngờ, trở lại **Explore và Query inspector**, kiểm tra từ query tới data frame rồi mới kết luận từ hình vẽ.

### Tài liệu tham khảo chính thức

- [Grafana — Query and transform data, Manage queries](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/).
- [Grafana — Configure a legend, isolate series và Series visibility](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-legend/).
- [Grafana — Transform data, Filter data by query refId](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/transform-data/).
- [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-overrides/).
- [Grafana Plugin Tools — Migration 10.x to 11.x: query filtering và hide response](https://grafana.com/developers/plugin-tools/migration-guides/update-from-grafana-versions/migrate-10_x-to-11_x).
