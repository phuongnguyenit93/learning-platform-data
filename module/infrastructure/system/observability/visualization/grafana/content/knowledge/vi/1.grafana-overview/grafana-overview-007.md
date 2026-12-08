# Xác định tính năng theo phiên bản, ấn bản và plugin đang sử dụng

## 1. Bối cảnh và mục tiêu

Trong một hệ thống quan sát (observability), nhóm vận hành thường dùng Grafana để xem metrics từ Prometheus, logs từ Loki, traces từ Tempo và liên kết các tín hiệu khi phân tích sự cố. Tuy nhiên, cùng một hướng dẫn có thể hiển thị menu khác nhau trên hai môi trường: một nơi có chức năng tạo báo cáo, nơi khác không; một dashboard dùng được panel chuyên biệt, dashboard còn lại báo thiếu plugin; tài khoản quản trị thấy mục cài đặt mà tài khoản Viewer không thấy.

Nguyên nhân không nhất thiết là lỗi Grafana. **Khả năng sử dụng một tính năng phụ thuộc đồng thời vào phiên bản máy chủ, cách triển khai/ấn bản và quyền sử dụng, plugin, cấu hình, nguồn dữ liệu cùng quyền của người thao tác.** Vì vậy, trước khi thiết kế dashboard, cấu hình Explore hoặc triển khai một tính năng theo tài liệu, cần xác định trạng thái thực tế của hệ thống.

Sau bài này, người học có thể:

1. Phân biệt phiên bản Grafana, ấn bản/phương thức triển khai, quyền sử dụng và phiên bản plugin.
2. Thu thập bằng chứng để quyết định một tính năng có sẵn, có thể kích hoạt hay chưa được hỗ trợ.
3. Kiểm tra từng lớp phụ thuộc đối với metrics, logs, traces, panels, variables, transformations, alerting và các liên kết tín hiệu.
4. Lập bảng tương thích và mô tả chính xác nguyên nhân khi tính năng không xuất hiện hoặc không hoạt động.

## 2. Hiểu đúng các lớp quyết định tính năng

### 2.1. Phiên bản Grafana đang chạy

Phiên bản Grafana Server thường có dạng **major.minor.patch**, chẳng hạn **11.4.2** trong một ví dụ minh họa. Khi so sánh hai môi trường, cần ghi đủ cả ba số và, nếu có, thông tin build/commit. Phiên bản quyết định giao diện, tập API, chức năng có sẵn, giới hạn tương thích của plugin và cách cấu hình tính năng.

- **Major:** có thể bao gồm thay đổi lớn về giao diện, API hoặc hành vi cấu hình.
- **Minor:** có thể bổ sung khả năng mới hoặc điều chỉnh tính năng hiện hữu.
- **Patch:** chủ yếu sửa lỗi, bảo mật và tương thích; vẫn có thể tác động đến hành vi mà người dùng quan sát.
- **Prerelease hoặc build tùy biến:** cần ghi chính xác để tránh đối chiếu nhầm với bản phát hành ổn định.

**Lưu ý:** phiên bản của trình duyệt, plugin hoặc image đang lưu trong registry không chứng minh được phiên bản Grafana Server thực sự đang phục vụ người dùng. Trong cụm nhiều replica, kết quả cần gắn với đúng môi trường và thời điểm kiểm tra.

### 2.2. Ấn bản, phương thức triển khai và quyền sử dụng

Ba cách sử dụng thường gặp là **Grafana OSS** (mã nguồn mở, tự vận hành), **Grafana Enterprise** (bản tự vận hành có khả năng mở rộng theo giấy phép) và **Grafana Cloud** (dịch vụ được quản lý với quyền lợi phụ thuộc gói). Đây là những bối cảnh sản phẩm cần phân biệt khi tra cứu tài liệu.

| Bối cảnh | Cần xác minh | Hệ quả đối với việc xác định tính năng |
| --- | --- | --- |
| Grafana OSS, tự vận hành | Phiên bản server, các plugin và cấu hình được triển khai | Chức năng thuộc lõi OSS hoặc plugin tương thích có thể dùng trong phạm vi quyền được cấp. |
| Grafana Enterprise, tự vận hành | Phiên bản server, **trạng thái giấy phép**, entitlement và plugin | Chạy binary Enterprise không tự động đồng nghĩa với việc mọi tính năng trả phí đã khả dụng. |
| Grafana Cloud | Stack/instance, gói và quyền lợi hiện hành, quyền quản trị stack | Một số khả năng có thể do nền tảng quản lý, hạn chế cài plugin hoặc phụ thuộc gói dịch vụ. |

**Edition** mô tả họ sản phẩm; **license/plan** quyết định quyền sử dụng các khả năng cần cấp phép; **deployment** (tự vận hành hay Cloud) quyết định ai kiểm soát cài đặt và vận hành. Không suy luận một tính năng từ tên “Enterprise”, “Cloud” hoặc từ logo trên giao diện. Các quyền lợi thương mại có thể thay đổi theo thời gian nên phải đối chiếu tài liệu đúng thời điểm và thông tin của chính tổ chức.

Ví dụ, nếu tài liệu đề cập reporting hoặc phân quyền chi tiết đối với data source, hãy kiểm tra yêu cầu phiên bản, entitlement và quyền người dùng của **chức năng cụ thể đó**. Không kết luận rằng mọi Grafana Enterprise hoặc mọi gói Grafana Cloud đều cung cấp cấu hình giống nhau.

### 2.3. Plugin, data source và tích hợp là các khái niệm khác nhau

Grafana có những loại plugin phổ biến sau:

| Loại plugin | Vai trò | Ví dụ ứng dụng |
| --- | --- | --- |
| **Data source plugin** | Kết nối nguồn dữ liệu và cung cấp khả năng truy vấn | Truy vấn Prometheus, Loki, Tempo hoặc nguồn tương thích. |
| **Panel plugin** | Hiển thị dữ liệu trong một kiểu trực quan hóa | Một panel chuyên biệt do bên thứ ba cung cấp. |
| **App plugin** | Tổ chức trải nghiệm ứng dụng, trang hoặc quy trình tích hợp | Giao diện tích hợp với một hệ thống ngoài Grafana. |

Một số data source và panel được **đóng gói sẵn** cùng Grafana; những plugin khác cần được cài riêng. Plugin có thể tồn tại trong danh sách nhưng vẫn không sử dụng được vì bị vô hiệu hóa, không tương thích phiên bản, không đáp ứng yêu cầu ký số, thiếu cấu hình, thiếu quyền hoặc thiếu kết nối tới hệ thống phía sau.

Đặc biệt, **data source plugin ≠ data source instance**. Ví dụ, Grafana có plugin Loki chưa có nghĩa tổ chức đã tạo data source Loki, và một data source có tên “Loki” chưa chứng minh được Loki đang nhận logs hay truy vấn thành công. Tương tự, Tempo plugin chỉ hỗ trợ giao diện truy vấn; khả năng tìm traces còn phụ thuộc Tempo, dữ liệu gửi vào và cấu hình truy cập.

### 2.4. Những điều kiện khác phải kiểm tra

Ngoài ba lớp chính, một tính năng có thể yêu cầu:

- **Cấu hình hoặc feature toggle:** tính năng được hỗ trợ nhưng chưa bật, hoặc tên/cơ chế bật đã thay đổi giữa các bản.
- **Quyền truy cập:** vai trò Viewer, Editor, Admin và quyền chi tiết có thể giới hạn những thao tác nhìn thấy hoặc thực hiện; phân quyền có thể áp dụng theo tổ chức, folder, dashboard, data source hoặc tài nguyên khác.
- **Phụ thuộc phía sau:** phiên bản và khả năng của Prometheus, Loki, Tempo; endpoint; xác thực; kết nối mạng; dữ liệu thực tế; nhãn và trace ID.
- **Bối cảnh triển khai:** cấu hình qua provisioning, chính sách plugin, môi trường dev/staging/prod và trạng thái rollout.
- **Phụ thuộc trình duyệt/giao diện:** menu và tên tính năng có thể thay đổi sau nâng cấp dù bản chất chức năng còn tồn tại.

Có thể mô hình hóa điều kiện sử dụng như sau:

> Khả dụng thực tế = phiên bản hỗ trợ ∧ ấn bản/gói cho phép ∧ plugin tương thích/đang hoạt động ∧ cấu hình và nguồn dữ liệu hợp lệ ∧ người dùng có quyền ∧ thao tác kiểm chứng thành công.

Đây là **mô hình kiểm tra**, không phải công thức có thể suy ra chỉ bằng cách nhìn danh sách plugin.

## 3. Quy trình xác định tính năng theo bằng chứng

### Bước 1 — Xác định rõ chức năng cần kiểm tra

Tránh yêu cầu mơ hồ như “Grafana có hỗ trợ traces không?”. Hãy nêu hành động và điều kiện thành công:

- “Người dùng Editor có thể tìm trace của dịch vụ checkout bằng Explore và mở chi tiết các span không?”
- “Một panel Time series có hiển thị metric từ Prometheus và liên kết sang trace có trace ID tương ứng không?”
- “Admin có thể cấu hình data source qua provisioning và thấy nó hoạt động sau khi khởi động lại không?”
- “Người dùng Viewer có xem dashboard được chia sẻ mà không có quyền sửa không?”

Mỗi phát biểu trên cần bằng chứng khác nhau. Một trang tài liệu có ảnh chụp giao diện chưa đủ làm bằng chứng hệ thống hiện tại đáp ứng được thao tác.

### Bước 2 — Thu thập phiên bản từ hệ thống đang sử dụng

Ưu tiên xem mục thông tin phiên bản trên giao diện Grafana (thường có trong phần **Help/About** hoặc trang thông tin quản trị; đường dẫn cụ thể thay đổi theo bản). Khi có quyền và API khả dụng, có thể kiểm tra health endpoint:

~~~bash
curl --silent --show-error https://grafana.example.net/api/health
~~~

Phản hồi minh họa (giá trị chỉ để luyện đọc):

~~~json
{
  "database": "ok",
  "version": "11.4.2",
  "commit": "example-commit"
}
~~~

Trường **version** và **commit** giúp đối chiếu chính xác release. **database: ok** chỉ cho biết thành phần mà health endpoint kiểm tra đang ổn; nó **không chứng minh** Prometheus/Loki/Tempo hay plugin đã hoạt động.

Khi tự vận hành, người quản trị có thể kiểm tra thêm image đang chạy, package hoặc service. Tuy nhiên, **version của Grafana Server thực sự trả lời request** là bằng chứng mạnh hơn tag image dự kiến deploy. Với nhiều replica, ghi nhận kết quả ở các replica nếu nghi ngờ quá trình nâng cấp chưa hoàn tất.

### Bước 3 — Xác định ấn bản và quyền lợi đang có hiệu lực

Đối với môi trường tự vận hành, kiểm tra loại bản triển khai, trang thông tin license/administration (nếu có quyền), tài liệu vận hành và trạng thái giấy phép. Đối với Grafana Cloud, kiểm tra thông tin stack, gói dịch vụ và entitlement trong trang quản lý tương ứng.

Cần ghi riêng ba kết quả:

1. **Đang chạy sản phẩm gì?** Ví dụ: Grafana OSS tự vận hành.
2. **Được phép sử dụng gì?** Ví dụ: một tính năng có yêu cầu license hoặc gói mà môi trường hiện tại không có.
3. **Ai có thể thao tác?** Ví dụ: Editor được sửa dashboard thuộc folder được cấp quyền nhưng không được quản lý plugin.

Nếu không có quyền xem license/plan, ghi **“Chưa xác minh”**; không tự suy diễn từ việc menu xuất hiện hay biến mất.

### Bước 4 — Kiểm tra plugin theo từng trạng thái

Trên giao diện, tìm phần quản lý plugin/cấu hình kết nối phù hợp với phiên bản và quyền truy cập. Trong môi trường tự vận hành, quản trị viên cũng có thể dùng CLI đang được cài cùng Grafana:

~~~bash
grafana cli plugins ls
~~~

Lệnh này phục vụ kiểm tra plugin tại nơi chạy lệnh; **không phải** bằng chứng rằng plugin đã được tải thành công trên tất cả Grafana Server hoặc nằm trong đúng phiên bản của môi trường đang truy cập. Ở bản triển khai cũ, tên lệnh CLI có thể khác. Grafana Cloud thường không cho chạy lệnh cục bộ trên server dịch vụ.

Khi có quyền API, có thể xem danh sách plugin và data source qua các endpoint Grafana HTTP API:

~~~bash
# Thực hiện trong phiên làm việc được cấp quyền phù hợp.
curl --silent --show-error \
  --header "Authorization: Bearer $GRAFANA_TOKEN" \
  https://grafana.example.net/api/plugins

curl --silent --show-error \
  --header "Authorization: Bearer $GRAFANA_TOKEN" \
  https://grafana.example.net/api/datasources
~~~

**Không dán token hoặc toàn bộ phản hồi chứa thông tin nội bộ vào báo cáo công khai.** API có thể trả về lỗi **401** nếu thiếu/xác thực sai và **403** khi danh tính đã xác thực nhưng không đủ quyền. Kết quả trả về còn phụ thuộc organization, service account và phạm vi quyền hiện hành.

Với **mỗi plugin liên quan**, hãy kiểm tra đủ:

| Kiểm tra | Câu hỏi cần trả lời |
| --- | --- |
| ID và loại plugin | Có đúng data source/panel/app plugin mà tính năng yêu cầu không? |
| Phiên bản plugin | Có tương thích với phiên bản Grafana Server đang chạy không? |
| Nguồn cài đặt | Plugin tích hợp sẵn, cài từ catalog hay plugin nội bộ? |
| Trạng thái tải | Plugin có được server nhận diện, kích hoạt và hiển thị không? Có lỗi ký số hoặc khởi động không? |
| Cấu hình | Data source, URL, xác thực, backend/plugin app đã được cấu hình chưa? |
| Quyền sử dụng | Tính năng/plugin có yêu cầu license/gói hoặc quyền cụ thể không? |
| Kiểm chứng | Truy vấn hoặc panel thử nghiệm có thực sự hoạt động không? |

**Installed → Loaded → Configured → Authorized → Working** là các trạng thái khác nhau. Phải xác minh theo đúng thứ tự, tránh kết luận “hỗ trợ” ngay khi thấy plugin trong catalog.

### Bước 5 — Đối chiếu tài liệu đúng phiên bản

Đối với chức năng đang điều tra, mở tài liệu chính thức cho **phiên bản hoặc nhánh phát hành phù hợp** rồi kiểm tra:

- Tính năng được giới thiệu từ phiên bản nào; có bị đổi tên, thay thế hoặc loại bỏ không?
- Điều kiện về edition, license, Cloud plan và role là gì?
- Plugin cần phiên bản tối thiểu/tối đa nào, có cần backend hay chữ ký hợp lệ không?
- Tính năng có yêu cầu bật cấu hình, feature toggle hoặc tích hợp ngoài không?
- Có lưu ý về phiên bản Prometheus/Loki/Tempo, query language hoặc cách provision không?

Từ khóa **latest** trong đường dẫn tài liệu luôn có thể trỏ tới bản mới hơn phiên bản đang chạy; không dùng tài liệu của bản mới để khẳng định một bản cũ đã hỗ trợ tính năng. Ưu tiên release notes, tài liệu versioned, trang yêu cầu plugin và hướng dẫn edition/plan của nhà cung cấp. Nếu tài liệu và giao diện khác nhau, ghi lại bằng chứng và kiểm tra thay đổi theo bản trước khi đưa ra kết luận.

### Bước 6 — Thử nghiệm tối thiểu trong đúng quyền và môi trường

Một tính năng được xem là **đã xác minh hoạt động** khi người dùng mục tiêu thực hiện được thao tác thực tế. Ví dụ: mở Explore, chọn đúng data source, chạy query dự kiến, thấy kết quả và mở được liên kết metrics → traces trong thời gian có dữ liệu mẫu.

Nên ghi kết quả theo các mức:

| Trạng thái đánh giá | Ý nghĩa |
| --- | --- |
| **SUPPORTED** | Tài liệu và điều kiện tương thích cho thấy tính năng được hỗ trợ; chưa nhất thiết đã cấu hình. |
| **AVAILABLE** | Tính năng hiện diện và các điều kiện cơ bản phù hợp; chưa xác minh trọn luồng. |
| **VERIFIED** | Đã kiểm thử luồng nghiệp vụ bằng tài khoản/nguồn dữ liệu mục tiêu và thành công. |
| **BLOCKED** | Đã xác định điều kiện cản trở, chẳng hạn thiếu quyền, sai version, license hoặc endpoint. |
| **UNKNOWN** | Thiếu bằng chứng; cần chỉ rõ còn thiếu thông tin nào. |

Không đánh đồng **SUPPORTED** với **VERIFIED** khi báo cáo mức sẵn sàng triển khai dashboard.

## 4. Sơ đồ quyết định khi chức năng không xuất hiện hoặc không chạy

~~~mermaid
flowchart TD
    A[Chọn thao tác cụ thể cần kiểm tra] --> B{Đúng instance và version?}
    B -- Không rõ --> B1[Thu thập version và môi trường]
    B -- Có --> C{Version hỗ trợ theo tài liệu?}
    C -- Không --> C1[Ghi BLOCKED: version]
    C -- Có --> D{Edition, license hoặc plan cho phép?}
    D -- Không --> D1[Ghi BLOCKED: entitlement]
    D -- Có --> E{Plugin cần thiết tương thích và được tải?}
    E -- Không --> E1[Kiểm tra plugin và lỗi tải]
    E -- Có --> F{Đủ quyền và cấu hình?}
    F -- Không --> F1[Kiểm tra role, toggle và provisioning]
    F -- Có --> G{Nguồn dữ liệu và thao tác thử chạy được?}
    G -- Không --> G1[Kiểm tra query, backend, mạng và dữ liệu]
    G -- Có --> H[VERIFIED: lưu bằng chứng]
~~~

Sơ đồ là trình tự chẩn đoán. Không phải tính năng nào cũng cần plugin riêng; nếu dùng chức năng lõi, ở bước plugin hãy xác minh thành phần tích hợp sẵn và chuyển sang các điều kiện tiếp theo.

## 5. Áp dụng cho metrics, logs, traces và dashboard

### 5.1. Metrics với Prometheus

Với metrics, cần phân biệt **có Prometheus data source plugin** với **đã kết nối được Prometheus**. Trong Explore, chọn data source Prometheus và thử query tối thiểu:

~~~promql
up
~~~

Nếu có dữ liệu hợp lệ, tiếp tục thử một metric thực tế của dịch vụ. Ví dụ minh họa sau chỉ chạy khi hệ thống thực sự xuất metric **http_requests_total** và có nhãn tương ứng:

~~~promql
sum by (status) (rate(http_requests_total{job="api"}[5m]))
~~~

Nếu bảng hoặc đồ thị rỗng, kiểm tra khoảng thời gian, labels, scrape targets và quyền truy vấn trước khi suy ra plugin không hỗ trợ. Với dashboards, xác minh khả năng tạo panel, time series, query editor và quyền lưu dashboard trong folder mục tiêu.

### 5.2. Logs với Loki

Trong Explore, chọn Loki data source và thử một selector phù hợp với nhãn đang có. Ví dụ, nếu nhãn **service_name** thực sự tồn tại:

~~~logql
{service_name="checkout"} |= "error"
~~~

Truy vấn không có kết quả có thể do tên nhãn, khoảng thời gian, dữ liệu chưa được ingest, quyền Loki hoặc cấu hình kết nối. Không kết luận “Grafana không có tính năng logs” chỉ vì query mẫu không trả bản ghi.

Nếu muốn mở trace từ một dòng log, cần kiểm tra chuỗi điều kiện: log có trace ID → cấu hình liên kết trường/derived fields hoặc cơ chế correlation phù hợp → đích Tempo đúng → Tempo chứa trace tương ứng → người dùng có quyền truy cập. **Plugin Loki và Tempo hiện diện** mới chỉ là phần đầu của chuỗi.

### 5.3. Traces với Tempo

Với traces, chọn data source Tempo và kiểm tra chức năng tìm kiếm/truy vấn mà **phiên bản Grafana và Tempo của môi trường đang dùng** hỗ trợ. Ví dụ TraceQL sau tìm dữ liệu thuộc service checkout khi attribute tương ứng đã được ghi:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Ngoài việc query thành công, hãy xác minh có thể mở chi tiết trace, xem spans/timeline và chuyển tới logs hoặc metrics nếu thiết kế yêu cầu. Nếu không tìm thấy trace, kiểm tra pipeline thu thập traces, service name, retention, time range và các quyền truy vấn. Hành vi của giao diện tìm kiếm có thể khác nhau theo phiên bản Grafana/Tempo.

### 5.4. Liên kết metrics → logs → traces

Khả năng điều hướng giữa tín hiệu là kết quả của **nhiều cấu hình kết hợp**, không phải một nút “bật observability”. Các điều kiện thường gặp:

| Luồng | Cần xác minh | Một nguyên nhân không hoạt động |
| --- | --- | --- |
| Metrics → traces | Metric có exemplar/trace ID khi cần; Prometheus và Tempo có cấu hình liên kết tương ứng | Metric có giá trị nhưng không có exemplar hoặc trace ID. |
| Logs → traces | Logs chứa trace ID; liên kết/derived field trỏ tới data source Tempo đúng | Trace ID nằm ở field khác với biểu thức trích xuất. |
| Traces → logs | Tempo/Grafana có cấu hình liên kết đến Loki và mapping nhãn/field | Service name hoặc time range không khớp giữa trace và logs. |
| Dashboard → Explore | Data source, thời gian, variables và quyền truy cập được truyền đúng | Người dùng không được phép truy vấn data source đích. |

Cần kiểm thử bằng **một trace và một log đã biết tồn tại**, ghi trace ID giả lập hoặc đã khử nhạy cảm trong báo cáo. Một liên kết hiển thị đẹp nhưng mở trang rỗng chưa phải kiểm chứng thành công.

### 5.5. Panels, variables và transformations

Các chức năng trực quan hóa lõi phụ thuộc phiên bản và quyền sửa dashboard; panel chuyên biệt còn phụ thuộc panel plugin. Hãy kiểm tra:

- **Panel:** kiểu panel xuất hiện trong trình chỉnh sửa chưa; cấu hình và dữ liệu đầu vào có tương thích không?
- **Variables:** kiểu biến/query và cú pháp do data source hỗ trợ; giá trị preview có hợp lệ không; người dùng có quyền truy vấn không?
- **Transformations:** phép biến đổi đang có ở phiên bản này và thứ tự áp dụng; dữ liệu có đủ field và đúng type không?
- **Provisioning:** file cấu hình đúng cú pháp, được mount/nạp vào instance đang chạy, thay đổi xuất hiện sau reload/khởi động phù hợp; nguồn cấu hình nào đang quản lý tài nguyên?

Ví dụ định nghĩa data source dạng provisioning tối thiểu (minh họa tự vận hành, hostname chỉ dùng khi Grafana truy cập được trong cùng mạng):

~~~yaml
apiVersion: 1
datasources:
  - name: Prometheus
    uid: prometheus-main
    type: prometheus
    url: http://prometheus:9090
    isDefault: true
~~~

File hợp lệ chưa đủ để kết luận provisioning thành công. Phải xác minh data source xuất hiện trong **đúng instance/organization**, kiểm tra kết nối và query thực tế. Với nguồn cấu hình được quản lý bằng Git/Helm, cũng phải bảo đảm thay đổi đã rollout.

### 5.6. Alerting, báo cáo và phân quyền

Khi xác định một tính năng alerting, reporting hoặc quản trị, cần kiểm tra thêm quyền của tài khoản và điều kiện thương mại của **từng chức năng**. Ví dụ, một data source có thể truy vấn trong Explore nhưng chưa đáp ứng yêu cầu của cách đánh giá alert rule đang áp dụng; người dùng xem được dashboard nhưng không được tạo alert hoặc báo cáo. Đối với tính năng chỉ có ở một số edition/plan, **không thể khắc phục việc thiếu entitlement bằng cách cài thêm plugin thông thường**.

## 6. Bảng tương thích và báo cáo khuyến nghị

Bảng sau là **tình huống giả định để minh họa cách ghi chép**, không mô tả một bản Grafana hay gói thương mại cụ thể:

| Môi trường | Chức năng cần kiểm tra | Bằng chứng thu được | Kết luận |
| --- | --- | --- | --- |
| Dev / Grafana OSS | Explore truy vấn Prometheus | Server version đã ghi; data source truy vấn **up** có kết quả | **VERIFIED** cho query này |
| Staging / Grafana OSS | Panel plugin X | Tài liệu plugin yêu cầu version mới hơn server đang chạy | **BLOCKED: compatibility** |
| Prod / Grafana Enterprise | Chức năng có yêu cầu license | Plugin có trong catalog nhưng chưa xác minh license | **UNKNOWN** |
| Grafana Cloud stack A | Mở logs → traces | Loki và Tempo query được; liên kết mở trace đã biết | **VERIFIED** cho luồng kiểm thử |

Nên lập một **hồ sơ tính năng** cho mỗi yêu cầu và lưu ở nơi nhóm vận hành cùng xem được:

~~~text
Tính năng: [tên hành động cụ thể]
Môi trường / URL / organization: [...]
Thời điểm kiểm tra: [...]
Grafana Server version / commit: [...]
Triển khai / edition: [...]
License hoặc Cloud plan (nếu liên quan): [đã xác minh / chưa xác minh]
Plugin ID / loại / version / trạng thái: [...]
Data source UID / loại / trạng thái kết nối: [...]
Backend và phiên bản (nếu cần): [...]
Role / quyền tài khoản kiểm thử: [...]
Feature toggle / cấu hình liên quan: [...]
Tài liệu đối chiếu và nhánh phiên bản: [...]
Phép thử tối thiểu / kết quả: [...]
Kết luận: SUPPORTED | AVAILABLE | VERIFIED | BLOCKED | UNKNOWN
Nguyên nhân hoặc bằng chứng còn thiếu: [...]
~~~

Không đưa token, mật khẩu, dữ liệu khách hàng hay toàn bộ response API nhạy cảm vào hồ sơ. Nếu kết luận là BLOCKED, cần chỉ ra **lớp gây chặn** và đường xử lý cụ thể, ví dụ nâng Grafana lên phiên bản tương thích, cài plugin hợp lệ, cấp quyền, cấu hình data source hoặc sửa truy vấn.

## 7. Bài thực hành: điều tra bốn hiện tượng thường gặp

### Tình huống A — Có plugin nhưng không xem được logs

Một Grafana instance có Loki trong danh sách plugin. Người học mở Explore, chọn data source tên Loki, nhưng truy vấn luôn báo lỗi kết nối.

**Nhiệm vụ:** xác định các bằng chứng cần thu thập trước khi kết luận Grafana không hỗ trợ logs.

**Hướng giải:** ghi server version, plugin và trạng thái data source; kiểm tra URL, xác thực, quyền, mạng và log lỗi của data source; thử truy vấn nhãn phù hợp. Lỗi kết nối là bằng chứng cho vấn đề phía data source/backend hoặc quyền; việc nhìn thấy plugin không xác nhận tính năng đã hoạt động.

### Tình huống B — Hướng dẫn có nút, tài khoản hiện tại không thấy

Hai nhân viên cùng mở một dashboard. Admin thấy một thao tác quản trị, Viewer không thấy. Cả hai cùng truy cập một instance và cùng phiên bản.

**Nhiệm vụ:** phân biệt nguyên nhân do version, edition hay role.

**Hướng giải:** vì instance và version giống nhau, ưu tiên so sánh quyền người dùng, folder/dashboard/data source permissions và chính sách tổ chức. Vẫn xác minh yêu cầu của tính năng trong tài liệu; menu ẩn do quyền khác với tính năng hoàn toàn không có trong phiên bản.

### Tình huống C — Dashboard nhập vào báo thiếu panel

Dashboard JSON được xuất từ staging và nhập vào production. Một panel được thay bằng thông báo plugin không khả dụng.

**Nhiệm vụ:** đề xuất các bước chẩn đoán theo thứ tự.

**Hướng giải:** lấy ID panel plugin được tham chiếu; kiểm tra plugin có cài và tải trên production không; đối chiếu plugin version với Grafana version; kiểm tra chữ ký/chính sách/giấy phép nếu áp dụng; kiểm tra plugin xuất hiện trong trình chỉnh sửa; cuối cùng thử panel với dữ liệu thật. Không thay panel bằng loại khác trước khi biết tính năng gốc có thể khôi phục hay không.

### Tình huống D — Liên kết từ log sang trace mở trang trống

Explore Loki hiển thị trace ID, liên kết đã xuất hiện, nhưng khi bấm sang Tempo không tìm được trace.

**Nhiệm vụ:** phân định vấn đề thuộc Grafana hay pipeline dữ liệu.

**Hướng giải:** thử mở trực tiếp trace ID trong Tempo bằng tài khoản đích; xác nhận trace đã được ingest và chưa hết retention; kiểm tra data source UID, URL, định dạng ID và time range được chuyển; so sánh cấu hình derived fields/correlation với dữ liệu log. Nếu Tempo không có trace thì sửa pipeline/retention trước; nếu trace tồn tại nhưng liên kết sai thì sửa cấu hình liên kết.

## 8. Những ngộ nhận cần tránh

1. **“Version mới hơn chắc chắn có mọi tính năng.”** Version chỉ là một lớp; còn edition, entitlement, toggle, quyền, plugin và backend.
2. **“Có tên plugin trong catalog là đã cài thành công.”** Catalog thể hiện khả năng tìm/cài, chưa phản ánh trạng thái nạp và vận hành thực tế.
3. **“Có plugin Prometheus/Loki/Tempo là đã có dữ liệu.”** Cần một data source instance hợp lệ và dữ liệu thực sự được thu thập.
4. **“Admin chạy được thì Viewer cũng chạy được.”** Quyền có thể áp dụng riêng cho chức năng, folder, dashboard và data source.
5. **“Không thấy menu nghĩa là phiên bản không hỗ trợ.”** Có thể menu đã đổi vị trí/tên, người dùng thiếu quyền hoặc cấu hình chưa bật.
6. **“Tài liệu latest khớp với mọi bản Grafana.”** Phải đối chiếu đúng nhánh phiên bản và yêu cầu tương thích của plugin.
7. **“Một query trả rỗng chứng minh tính năng hỏng.”** Query, labels, khoảng thời gian và backend đều có thể làm kết quả rỗng.

## 9. Tự kiểm tra trước khi triển khai dashboard hoặc tích hợp

Với **một chức năng Grafana cụ thể**, hãy tự trả lời:

- Đã ghi đúng **instance**, môi trường, thời điểm và **Grafana Server version** chưa?
- Đã xác định edition/Cloud plan và license khi tính năng có yêu cầu chưa?
- Đã tìm đúng plugin ID, loại, phiên bản và kiểm tra tương thích chưa?
- Data source được tạo trong đúng organization và có truy vấn thành công không?
- Các cấu hình, feature toggle, quyền và phụ thuộc backend đã được kiểm tra chưa?
- Đã thử thao tác bằng **vai trò người dùng thực tế** và có bằng chứng rõ ràng chưa?
- Kết luận là SUPPORTED, AVAILABLE, VERIFIED, BLOCKED hay UNKNOWN? Có nêu phần chưa được xác minh không?

Chỉ đánh dấu **VERIFIED** sau khi chức năng đáp ứng bài kiểm tra thực tế. Cách làm này giúp thiết kế dashboard Grafana, Explore, variables, transformations, liên kết metrics/logs/traces, phân quyền và provisioning phù hợp môi trường đang vận hành, đồng thời giảm lỗi khi chuyển dashboard giữa dev, staging và production.

### Nguồn tham chiếu chính thức để đối chiếu theo thời điểm

- Tài liệu Grafana và chọn nhánh phiên bản: https://grafana.com/docs/grafana/latest/
- Catalog và yêu cầu tương thích của từng plugin: https://grafana.com/grafana/plugins/
- Hướng dẫn Grafana Cloud, gói và stack: https://grafana.com/docs/grafana-cloud/
- Grafana HTTP API và quyền truy cập: https://grafana.com/docs/grafana/latest/developers/http_api/

Các liên kết trên phục vụ **tra cứu và xác minh bổ sung**; nội dung, đường dẫn giao diện, khả năng của các gói và các phiên bản hỗ trợ có thể thay đổi. Khi đưa ra quyết định triển khai, ghi lại trang tài liệu và nhánh phiên bản thực sự đã đối chiếu.
