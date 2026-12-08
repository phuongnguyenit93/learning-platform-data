# Phân biệt chia sẻ liên kết, snapshot và xuất cấu hình JSON

Một dashboard Grafana có thể được **gửi bằng liên kết**, **chụp thành snapshot** hoặc **xuất thành cấu hình JSON**. Ba thao tác trông giống nhau ở chỗ đều giúp người khác tiếp cận dashboard, nhưng khác nhau căn bản về **dữ liệu được gửi, tính cập nhật, quyền truy cập, mức độ lộ thông tin và khả năng tái sử dụng**.

Ví dụ, đội trực hệ thống đang điều tra lỗi tăng trên dịch vụ `checkout`:
- Gửi **liên kết nội bộ** để đồng nghiệp đang có quyền mở dashboard và truy vấn dữ liệu mới nhất.
- Gửi **snapshot** để người nhận nhìn một bản ghi tình trạng tại thời điểm xảy ra sự cố; snapshot có thể truy cập công khai qua URL và chứa chính những số liệu đã chụp.
- **Xuất JSON** để bàn giao định nghĩa dashboard sang Grafana khác hoặc quản lý bằng Git/provisioning; JSON mô tả panel, query, variables, transformations chứ không mang theo toàn bộ lịch sử số liệu đo.

Bài nằm trong chương **Chia sẻ và phân quyền** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Người học thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích; sử dụng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để điều tra sự cố hệ thống. Nội dung tập trung vào cách chọn hình thức chia sẻ phù hợp và bảo vệ dữ liệu quan sát.

> **Nguyên tắc cốt lõi:** Chia sẻ **liên kết** là gửi *đường vào dashboard đang chạy*; chia sẻ **snapshot** là công bố *bản chụp dữ liệu đã quan sát*; xuất **JSON** là chuyển giao *cấu hình để dựng lại dashboard*. Không dùng ba hình thức thay thế nhau chỉ vì đều có nút “Share/Export”.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Giải thích sự khác nhau giữa internal link, snapshot và dashboard JSON.
2. Chọn hình thức phù hợp cho cộng tác trong incident, báo cáo tình trạng và di chuyển cấu hình.
3. Phân biệt **internal link**, **externally shared dashboard** và **snapshot**.
4. Xác định cách xác thực, folder/dashboard permissions và datasource permissions ảnh hưởng đến người mở liên kết.
5. Hiểu liên kết nội bộ dẫn đến dashboard **live** và có thể thay đổi theo time range, variables và query.
6. Hiểu snapshot giữ **dữ liệu được chụp tại một thời điểm**, không liên tục query Prometheus/Loki/Tempo.
7. Hiểu snapshot loại bớt query và panel links nhưng **vẫn có thể lộ giá trị, nhãn và thông tin hiển thị**.
8. Xuất Dashboard as code theo mô hình Classic hoặc V2 Resource khi phiên bản hỗ trợ.
9. Giải thích vì sao JSON chứa cấu hình/query nhưng **không tự cấp quyền, không kèm backend metrics/logs/traces**.
10. Import JSON vào Grafana khác, rà soát datasource UID, variables, folder, dashboard UID và plugin compatibility.
11. Dùng export/import và provisioning theo source of truth, tránh ghi đè dashboard không chủ ý.
12. Kiểm tra dữ liệu nhạy cảm trước khi snapshot/export hoặc chia sẻ ra ngoài tổ chức.
13. Dùng quyền Viewer để xác minh khả năng mở link và truy vấn datasource, không giả định link đồng nghĩa cấp quyền.
14. Chẩn đoán lỗi 403, 404, No data, snapshot hết hạn, JSON import thiếu datasource.
15. Thực hành theo quy trình chia sẻ an toàn và tiêu chí nghiệm thu.

## 2. So sánh nhanh ba phương thức

| Tiêu chí | Liên kết nội bộ | Snapshot | Xuất dashboard JSON |
|---|---|---|---|
| Mục đích | Cho người có quyền cùng xem dashboard | Chia sẻ tình trạng đã chụp | Chuyển/cất giữ **định nghĩa** dashboard |
| Dữ liệu trả về | Dashboard truy vấn backend khi mở/refresh | Dữ liệu hiển thị đã được ghi tại lúc tạo | Cấu hình panel, query, variables, layout |
| Có cập nhật live? | **Có**, theo query, range và refresh | **Không**, không tự truy vấn dữ liệu mới | **Không phải** bản dữ liệu; import rồi query lại |
| Người nhận | Người có xác thực và quyền tương ứng | Bất kỳ ai có link snapshot nếu xuất bản truy cập qua link | Người nhận file, nhưng cần Grafana để import/sử dụng |
| Cần quyền dashboard/datasource? | Có, theo RBAC và config | Thường không cần để xem bản snapshot đã được publish | Khi import/chạy dashboard trên instance đích có thể cần |
| Chứa query PromQL/LogQL/TraceQL? | Có trong cấu hình dashboard khi mở theo quyền | Grafana cố loại queries và panel links khỏi bản chụp | **Có thể có** đầy đủ truy vấn, labels, datasource references |
| Có mang theo số liệu lịch sử? | Không trong URL; dashboard query dữ liệu tại backend | **Có dữ liệu chụp**, không phải toàn bộ backend | **Không**; là định nghĩa, không phải export data warehouse |
| Rủi ro chính | Người nhận thiếu quyền; link/time range sai; live data nhạy cảm | Công bố trực tiếp giá trị/nhãn nhạy cảm cho người có URL | Rò lộ queries, cấu trúc hệ thống, URL/labels/metadata; ghi đè khi import |
| Có quản lý thời hạn? | Session/permissions và khả năng truy cập tùy hệ thống | Có tùy chọn expiry khi tạo snapshot | Không có TTL tự động; file tồn tại đến khi xóa |
| Có thể tương tác? | Có, tùy vai trò và cấu hình | Có thể tương tác với dữ liệu chụp trong giới hạn snapshot, không có live query | Chỉ sau khi import và nối datasource phù hợp |
| Dùng cho migration/GitOps | Không phù hợp | Không phù hợp | **Phù hợp**, nếu xử lý đúng schema/version |
| Để chia sẻ cho người ngoài không có tài khoản | Không phải theo cơ chế nội bộ thông thường | Có thể, nhưng cần duyệt dữ liệu và chính sách | Không phải cơ chế cấp quyền xem live data |

**Điểm phân biệt:** Snapshot thường trông giống dashboard đang hoạt động, nhưng bộ dữ liệu bên trong đã cố định. JSON có thể chứa rất nhiều chi tiết thiết kế nhưng không chứa kết quả đo được tại thời điểm incident. Liên kết nội bộ có thể mở đúng một dashboard với dữ liệu mới hơn bản mà người gửi đã nhìn thấy.

### 2.1. Ví dụ ba người nhận

| Người nhận | Nhu cầu | Phương thức phù hợp |
|---|---|---|
| Đồng nghiệp cùng team trực | Xem lỗi HTTP 5xx hiện tại, đổi filter, mở Explore | Internal link với quyền Viewer/Editor thích hợp |
| Bên ngoài tổ chức được phép xem **bằng chứng đã duyệt** | Xem hình trạng metrics trong cửa sổ sự cố, không truy vấn nguồn | Snapshot có thời hạn và đã rà soát nội dung |
| Nhóm nền tảng chuyển dashboard từ staging sang production | Dựng lại panels, variables, datasource bindings | JSON export/import hoặc provisioning |
| Reviewer bảo mật | Kiểm tra query/labels/permissions và source of truth | JSON đã kiểm tra và kênh chia sẻ nội bộ được bảo vệ |
| Đối tác cần dữ liệu live có kiểm soát | Xem dashboard được phê duyệt, không có tài khoản nội bộ | Cân nhắc externally shared dashboard riêng (không nhầm internal link/snapshot), với chính sách cụ thể |

## 3. Mô hình chia sẻ: dữ liệu nằm ở đâu?

```mermaid
flowchart TD
    A["Grafana dashboard hiện tại"] --> B["Share internally: URL"]
    A --> C["Share snapshot: captured view/data"]
    A --> D["Export as code: JSON/YAML definition"]
    B --> E["Người nhận đăng nhập/được cấp quyền"]
    E --> F["Grafana truy vấn Prometheus/Loki/Tempo khi mở"]
    C --> G["Người có snapshot URL xem dữ liệu đã chụp"]
    D --> H["Import / Git / Provisioning"]
    H --> I["Grafana đích + datasource/plugins/quyền"]
    I --> J["Query backend được kết nối tại đích"]
```

Mô hình thể hiện ba loại sản phẩm khác nhau:
- **URL nội bộ:** trỏ tới dashboard/panel trên Grafana instance, không tự mang quyền hay bộ dữ liệu.
- **Snapshot:** bản sao có dữ liệu hiển thị, thường là một tài nguyên công bố có URL và tuổi thọ riêng.
- **JSON cấu hình:** tài liệu mô tả cách Grafana xây dashboard và truy vấn nguồn; cần môi trường chạy để tái tạo trải nghiệm.

Khi giải thích cho người mới, câu hỏi kiểm tra hiệu quả là: **“Sau khi gửi, người nhận có thể thấy các điểm dữ liệu mới phát sinh 10 phút sau không?”** Với internal link (và nguồn/refresh còn hoạt động), thường có. Với snapshot, không. Với JSON file đứng một mình, không; dashboard được import có thể truy vấn dữ liệu mới nếu được cấu hình đúng.

## 4. Chia sẻ liên kết nội bộ (internal link)

### 4.1. Cách thực hiện trong giao diện Grafana

Trên Grafana phiên bản mới, quy trình tổng quát:

1. Mở dashboard cần chia sẻ.
2. **Save** những chỉnh sửa cần lưu trước khi tạo link.
3. Chọn **Share → Share internally** ở toolbar (hoặc Share link theo version).
4. Kiểm tra **Lock time range**: chuyển relative range hiện tại sang absolute range nếu muốn đồng nghiệp xem đúng giai đoạn incident.
5. Có thể bật/tắt **Shorten link**.
6. Chọn theme nếu giao diện hỗ trợ.
7. Copy link và gửi trong kênh nội bộ được chấp thuận.
8. Mở thử bằng một tài khoản có quyền Viewer để xác minh.

Không cần cấp Editor cho người nhận nếu họ chỉ cần xem. Nếu họ cần chỉnh dashboard, quản trị viên phải xét folder/dashboard permissions riêng.

### 4.2. Link là URL, không phải giấy phép truy cập

Ví dụ URL minh họa:

```text
https://grafana.example.invalid/d/checkout-red/checkout?orgId=1&from=1733396400000&to=1733400000000&var-environment=production&var-service=checkout
```

Đây là **mẫu URL**, domain `example.invalid` không truy cập được. Dashboard UID, slug, tổ chức, biến, mốc thời gian và URL thực phụ thuộc instance. Không tự sử dụng timestamp minh họa để điều tra một incident thật.

Người nhận thường phải:
- Truy cập được mạng/SSO hoặc Grafana instance.
- Đăng nhập nếu instance yêu cầu.
- Có quyền View dashboard/folder và quyền query datasource theo mô hình RBAC thực tế.
- Thuộc đúng organization/tenant khi có multi-tenancy.

Nếu thiếu quyền, họ có thể thấy 403, không tìm thấy dashboard hoặc panel No data. **Gửi link không cấp quyền mới.**

### 4.3. Relative time khác absolute time

Link có thể lưu time range theo hai cách:
- **Relative:** `from=now-1h` và `to=now`, mỗi lần mở cho một giờ gần nhất tại thời điểm người nhận.
- **Absolute:** `from`/`to` là timestamp cụ thể (thường epoch milliseconds), người nhận thấy cùng cửa sổ incident dù mở sau nhiều ngày.

Ví dụ khi bạn gửi link lúc 10:00 với relative `Last 1 hour`, người nhận mở lúc 15:00 sẽ có thể thấy khoảng 14:00–15:00, không phải 09:00–10:00. Với phân tích sự cố cần bằng chứng tái lập, bật Lock time range hoặc truyền mốc thời gian tuyệt đối.

Time range trong URL không đóng băng **dữ liệu**: nếu metrics/logs/traces được backfill, downsample hoặc hết retention, kết quả về cùng time range có thể thay đổi.

### 4.4. Variables đi cùng link

Dashboard có thể dùng:
- `var-service=checkout`
- `var-environment=production`
- `var-region=ap-southeast-1`

Khi copy link, kiểm tra người nhận được đúng variable values và không phải biến mặc định của dashboard. Với multi-value, Grafana có quy ước truyền nhiều giá trị qua URL; kiểm tra URL mà UI thực tế sinh ra thay vì tự ghép chuỗi không được encode.

Không để tokens, mật khẩu, request body, trace IDs chứa dữ liệu nhạy cảm hoặc thông tin cá nhân trong URL; URL có thể xuất hiện trong lịch sử trình duyệt, log của proxy và công cụ chat.

### 4.5. Liên kết một panel thay vì toàn dashboard

Nếu chỉ cần chỉ ra p95 latency bất thường:
1. Mở action menu của panel.
2. Chọn **Share link** hoặc **Share internally** tùy version.
3. Chọn có khóa time range hay không.
4. Sao chép panel link.
5. Người nhận có quyền truy cập dashboard và datasource tương ứng.

Liên kết panel thường đưa người nhận tới panel trong ngữ cảnh dashboard, không tạo một tài nguyên data export mới. Nếu cần bằng chứng bất biến, internal panel link vẫn không thay snapshot.

### 4.6. Khi nào nên dùng link?

Chọn link khi cần **cộng tác trực tiếp**:
- Người trực cùng xem lỗi 5xx đang tăng.
- Người phân tích muốn đổi service/route filters.
- Đồng nghiệp cần mở Explore để kiểm tra PromQL/LogQL/TraceQL.
- Cần xem dữ liệu mới hoặc liên kết metrics → logs → traces.

Trước khi chia sẻ, xác nhận **người nhận có quyền**, **time range**, **variables**, **dashboard đã Save**, **nguồn còn retention** và **thông tin không vượt mức người nhận được phép xem**.

## 5. Externally shared dashboard không phải internal link hay snapshot

Grafana còn hỗ trợ **Share externally** (trước đây thường gọi **Public dashboards**), phụ thuộc phiên bản, edition, quyền và tính năng được bật. Đây là hình thức **chia sẻ dashboard read-only ra ngoài tổ chức** theo cấu hình riêng.

Phân biệt rõ:
- **Internal link:** yêu cầu quyền xem trong Grafana instance; gửi link không cho phép người ngoài tự truy cập.
- **Snapshot:** dữ liệu được chụp và cố định; không query backend live.
- **Externally shared dashboard:** người có external URL có thể xem dashboard được chia sẻ, backend vẫn có thể thực thi **queries đã lưu** của dashboard theo cơ chế chia sẻ; đây không phải snapshot.
- **JSON export:** định nghĩa dashboard để import, không phải kênh truy cập live.

### 5.1. Rủi ro khi chia sẻ ra ngoài

Externally shared dashboards có thể:
- Công khai dữ liệu mà mọi người có URL đều thấy.
- Cho người nhận thay đổi time range nếu cấu hình bật; dữ liệu các khoảng cũ/mới có thể lộ.
- Tăng tải truy vấn lên backend vì lượt xem/refresh.
- Có annotations hoặc labels chứa thông tin không nên chia sẻ.
- Không cho chạy tùy ý mọi query qua cơ chế public view, nhưng **các queries lưu trong dashboard vẫn truy cập dữ liệu**.

Đừng bật Share externally trên dashboard production chứa nhãn nội bộ, log lines, service names nhạy cảm hoặc dữ liệu người dùng chỉ vì người nhận chưa có tài khoản. Cần rà soát nội dung, data source policy, phê duyệt người sở hữu, khả năng pause/revoke và monitoring usage.

### 5.2. Quyền mở Share externally

Khả năng tạo external share không mặc định thuộc mọi Viewer/Editor. Tùy cấu hình Grafana và RBAC, cần vai trò/permission thích hợp (chẳng hạn quyền quản trị hoặc permission quản lý public dashboards). Với lựa chọn chia sẻ cho **specific people**, hỗ trợ và trạng thái tính năng có thể khác theo Cloud/Enterprise và phiên bản. Kiểm tra mục đang có trong UI/tài liệu phiên bản trước khi hướng dẫn người nhận.

**Quy tắc:** Không gọi “Share link” chung chung khi mục tiêu liên quan tới dữ liệu nội bộ hoặc bên ngoài; phải xác định **internal, external hay snapshot**.

## 6. Snapshot: bản chụp có dữ liệu nhưng không sống

### 6.1. Snapshot thực sự chứa gì?

Snapshot của dashboard/panel mang **dữ liệu đã được hiển thị** tại thời điểm tạo và giữ khả năng xem/tương tác giới hạn trên những dữ liệu đó. Nó không tiếp tục query Prometheus/Loki/Tempo để tự cập nhật. Grafana cố **loại bỏ truy vấn và panel links** khỏi snapshot nhằm giảm lộ cấu hình nhạy cảm.

Nhưng snapshot **không phải bản ẩn danh/an toàn tuyệt đối**. Nó vẫn có thể chứa:
- Giá trị metrics, thời điểm spike, series names, labels như service/cluster/pod.
- Legends, bảng và các field đang hiển thị.
- Text panels, annotations hoặc title có chi tiết nội bộ, tùy nội dung được chụp.
- Dấu vết cấu trúc hệ thống và thói quen vận hành suy ra từ dữ liệu nhìn thấy.

Người có URL snapshot có thể xem dữ liệu công bố mà không cần quyền xem dashboard gốc. Vì vậy snapshot có thể **bỏ query nhưng vẫn làm lộ dữ liệu thực**.

### 6.2. Snapshot không phải screenshot ảnh PNG

| Thuật ngữ | Đặc điểm |
|---|---|
| Snapshot Grafana | Bản chụp dữ liệu và trạng thái panel, có thể cho tương tác giới hạn trong snapshot |
| Screenshot/PNG | Ảnh raster, không có data frame để tương tác |
| PDF/report | Bản trình bày/báo cáo được kết xuất, tính năng có thể tùy edition |
| Internal link | Mở dashboard live với quyền truy cập |
| Dashboard JSON | Cấu hình có thể import/provision, không phải data snapshot |

Nếu yêu cầu cung cấp **bằng chứng bất biến** cho một incident, snapshot có thể phù hợp hơn link; nếu yêu cầu xem lần lượt log lines và trace mới phát sinh, snapshot không phù hợp.

### 6.3. Tạo snapshot theo UI

Quy trình thường gặp:
1. Mở dashboard cần chụp.
2. Save chỉnh sửa cần có trong bản chia sẻ.
3. Chọn đúng time range **tuyệt đối** và variables.
4. Kiểm tra các panels, legend/table/text có dữ liệu nhạy cảm không.
5. Chọn **Share → Share snapshot**.
6. Đặt snapshot name đủ mô tả, không lộ bí mật.
7. Chọn **Expiration** thích hợp, ví dụ một giờ, một ngày, một tuần hoặc never nếu policy cho phép.
8. Chọn publish lên instance nội bộ hoặc dịch vụ snapshot ngoài nếu có tùy chọn/được phép.
9. Copy link, mở thử bằng cách phù hợp và gửi qua kênh được phê duyệt.
10. Ghi owner, mục đích và cách xóa/revoke khi hết nhu cầu.

Một số môi trường (đặc biệt Grafana Cloud) có thể tắt tùy chọn publish ra `snapshots.raintank.io` mặc định; plugin/custom panels có thể không hỗ trợ publish tới dịch vụ snapshot ngoài. Nếu UI không có nút, kiểm tra edition, quyền và cấu hình thay vì giả định tất cả deployment đều giống nhau.

### 6.4. Expiration và xóa snapshot

Expiration là **thời hạn của bản snapshot**, không phải TTL của dữ liệu Prometheus/Loki/Tempo gốc. Một snapshot đã lưu có thể vẫn xem được dữ liệu chụp sau khi dữ liệu gốc hết retention, cho tới khi snapshot hết hạn/bị xóa.

Trong Grafana, có thể quản lý snapshots từ **Dashboards → Snapshots** theo version, xem đúng URL rồi xóa bản không còn cần. Nếu dữ liệu đã bị sao chép/chụp màn hình bởi người khác trước khi xóa, thao tác revoke/delete **không thể thu hồi mọi bản sao ngoài hệ thống**.

### 6.5. Bảo vệ trước khi publish

Trước khi chụp snapshot:
- Đổi time range sang đúng incident window, tránh để lộ toàn bộ tháng/quý.
- Hạn chế service/tenant/region và loại bỏ panels không liên quan.
- Kiểm tra legend labels, log messages, trace attributes, Text panel và annotations.
- Thử tạo trên dữ liệu giả/sandbox nếu bài lab.
- Xác định người nhận có thực sự cần bản dữ liệu hay chỉ cần báo cáo đã biên tập.
- Không chọn `Never` trừ khi có yêu cầu và được phê duyệt.
- Giữ record nơi publish, expiry và người chịu trách nhiệm.

**Không gửi snapshot công khai của production logs/traces thô khi chứa PII, tokens, session identifiers hoặc nội dung nhạy cảm.**

## 7. Xuất cấu hình dashboard dưới dạng JSON

### 7.1. JSON là “công thức dựng dashboard”, không phải “bản chụp dữ liệu”

Grafana biểu diễn dashboard bằng một mô hình cấu hình. JSON export có thể mô tả:
- `title`, `uid`, dashboard tags, timezone và các thuộc tính metadata.
- Panels: vị trí, kích thước, loại visualization, field options, thresholds và overrides.
- Targets/queries: PromQL, LogQL, TraceQL hoặc query tương ứng datasource.
- Datasource references: tên/UID/type tùy schema.
- Variables/templating và giá trị mặc định.
- Transformations, annotations, data links, dashboard links, refresh settings.

File JSON **không sao chép Prometheus TSDB, Loki logs hay Tempo traces**. Sau khi import, Grafana đích phải có nguồn dữ liệu tương thích và quyền truy vấn thì panel mới có số liệu.

Một JSON export có thể chứa thông tin vận hành nhạy cảm dù không chứa raw metrics: route nội bộ, service names, câu truy vấn, cluster/namespace, danh sách label values, URLs trong data links và các giá trị được đặt cố định trong Text panels/variables. **Không giả định JSON export tự động xóa hết secrets; luôn rà soát file.**

### 7.2. Export as code trong Grafana phiên bản mới

Các bước tổng quát:
1. Mở dashboard mong muốn.
2. Save những chỉnh sửa cần đưa vào file xuất.
3. Trên toolbar chọn **Export → Export as code** (hoặc đường dẫn JSON model/Export tương ứng phiên bản).
4. Chọn **Model**: `Classic` hoặc `V2 Resource` nếu UI hỗ trợ.
5. Với `V2 Resource`, có thể có định dạng `JSON` hoặc `YAML`.
6. Nếu cần chuyển sang Grafana instance khác, cân nhắc bật **Share dashboard with another instance** để loại bớt instance-specific details theo cơ chế UI.
7. Download file hoặc Copy to clipboard.
8. Lưu vào nơi phù hợp, review security và ghi version/schema/datasource assumptions.

Không phải mọi Grafana version có đúng nút/cấu hình vừa liệt kê. Một số phiên bản cũ gọi thao tác này là **Export JSON** trong Dashboard settings hoặc JSON Model. Nên căn cứ UI hiện có và hướng dẫn của phiên bản thật.

### 7.3. Classic và V2 Resource khác nhau

| Mô hình | Đặc trưng | Khi nào chọn |
|---|---|---|
| **Classic** | Dashboard JSON kiểu truyền thống, thường có `panels`, `templating`, `schemaVersion` | Tương thích với công cụ/Grafana cũ hoặc cộng đồng khi cần Classic |
| **V2 Resource** | Mô hình resource mới với cấu trúc kiểu Kubernetes, hỗ trợ các tính năng/layout mới | Khi instance/toolchain hỗ trợ và dự án dùng dashboard-as-code mới |
| **V1 Resource** | Dạng Kubernetes wrapper bọc Classic model, hiện diện trong một số API/version | Khi tích hợp hệ thống có ràng buộc API/schema tương ứng |

Các schema **không thể xem là cùng một hình dạng JSON**. Không xóa tùy tiện fields để “dịch” V2 sang Classic hoặc ngược lại. Với migration/công cụ GitOps, chọn model theo Grafana version, API và provisioning workflow của team.

### 7.4. Ví dụ skeleton Classic JSON

Ví dụ tối giản để nhận diện khái niệm, **không phải file production hoàn chỉnh**:

```json
{
  "id": null,
  "uid": "checkout-red",
  "title": "Checkout RED",
  "schemaVersion": 40,
  "version": 1,
  "panels": [
    {
      "id": 1,
      "type": "timeseries",
      "title": "HTTP requests per second",
      "datasource": {
        "type": "prometheus",
        "uid": "prom-main"
      },
      "targets": [
        {
          "refId": "A",
          "expr": "sum(rate(http_server_requests_total{service=\"checkout\"}[5m]))"
        }
      ],
      "gridPos": {
        "x": 0,
        "y": 0,
        "w": 12,
        "h": 8
      }
    }
  ],
  "templating": {
    "list": []
  }
}
```

Những điểm cần đọc:
- `uid` là định danh dashboard dùng trong URL; nếu giữ nguyên trên instance đích có dashboard trùng UID, phải xem rủi ro update/overwrite.
- `datasource.uid` là reference tới nguồn trên instance đích; `prom-main` chỉ là ví dụ, không tự tạo Prometheus datasource.
- `targets[].expr` chứa query: file xuất **tiết lộ** điều Grafana truy vấn.
- `panels` và `gridPos` mô tả loại panel và vị trí, không chứa time series thực tế.
- `id` là trường internal numeric ID trong Classic; quy ước import có thể yêu cầu xử lý.
- `schemaVersion` là metadata phiên bản schema; không phải bảo đảm mọi tính năng mới chạy trên Grafana cũ.

Không sao chép skeleton này rồi giả định import sẽ có panel đầy đủ options trên mọi version. Cách đáng tin là export từ Grafana thực tế, kiểm tra file xuất, rồi import thử trong môi trường đích.

### 7.5. Một ví dụ V2 Resource ở mức cấu trúc

Mô hình V2 khác Classic và có thể bao gồm Kubernetes-style fields:

```json
{
  "apiVersion": "dashboard.grafana.app/v2",
  "kind": "Dashboard",
  "metadata": {
    "name": "checkout-red"
  },
  "spec": {
    "title": "Checkout RED"
  }
}
```

Đây là ví dụ **minh họa ý tưởng cấu trúc**, không khẳng định là một manifest V2 đủ hợp lệ để import. Phiên bản chính xác của `apiVersion` và toàn bộ cấu trúc `spec` phải lấy từ schema/tài liệu và file Export as code của Grafana thực đang chạy.

### 7.6. “Export JSON” khác “Export CSV / raw data”

Nếu người nhận cần **số liệu**:
- Dùng export dữ liệu ở panel/Inspect Data (CSV hoặc định dạng hỗ trợ), API/query backend, báo cáo hoặc snapshot theo chính sách.
- JSON dashboard export chỉ chứa cấu hình.
- CSV/metrics extract lại là dữ liệu và có thể nhạy cảm; cần kiểm tra quyền và mục đích.

Không gửi dashboard JSON và nói rằng nó chứa dữ liệu latency sự cố; khi import trên một Grafana chưa kết nối Prometheus, panel sẽ No data.

## 8. Import JSON vào một Grafana khác

### 8.1. Các bước Import dashboard

Trong Grafana đích:
1. Bảo đảm đã có quyền tạo/import dashboard vào folder thích hợp.
2. Mở **Dashboards → New → Import dashboard** (tên UI tùy version).
3. Upload file JSON hoặc paste JSON.
4. Đợi Grafana parse file và đọc title, UID, inputs/datasource references.
5. Chọn **folder**, title/UID nếu cần; chọn datasource tương ứng khi UI yêu cầu.
6. Kiểm tra nguy cơ trùng UID với dashboard đang có.
7. Import trong môi trường test trước nếu dashboard quan trọng.
8. Mở dashboard mới, xem các panels và query results.
9. Kiểm tra variables, transformations, annotations, data links, permission và refresh.
10. Save/reload, xác nhận kết quả cuối.

Import không tự tạo quyền truy vấn nguồn hoặc tái tạo các cấu hình datasource, credentials, plugins và recording rules mà file đang tham chiếu. Nếu thiếu, phải cấu hình riêng theo quy trình được phép.

### 8.2. Datasource name, type và UID

Một dashboard có thể chứa:
- Prometheus datasource UID `prom-main` cho metrics.
- Loki datasource UID `loki-logs` cho logs.
- Tempo datasource UID `tempo-traces` cho traces.

Trên Grafana đích, các UID này có thể là `prom-prod-2`, `logs-main` hoặc `tracing-main`. Khi import:
- Map datasource theo **type, mục đích, tenant và environment**, không chỉ theo tên gần giống.
- Test query ở từng loại panel.
- Kiểm tra correlations/linking giữa metrics, logs và traces.
- Không gắn dashboard production vào staging datasource chỉ để hết No data.
- Ghi mapping trong tài liệu bàn giao hoặc cấu hình provisioning.

### 8.3. Variables, transforms và plugins

JSON có thể import được nhưng panel vẫn lỗi hoặc sai nghĩa nếu:
- Variable query dựa trên label không có ở backend đích.
- Custom datasource plugin chưa được cài hoặc khác version.
- Transformation reference field name cũ.
- PromQL/LogQL/TraceQL dùng metric/field names không tồn tại.
- Data links trỏ dashboard UID hoặc external domain của instance nguồn.
- Layout/visualization options không được phiên bản đích hỗ trợ.

Import thành công về kỹ thuật **không đồng nghĩa dashboard đã hợp lệ về số liệu**. Thử cùng một service/time range với query backend ở môi trường đích.

### 8.4. UID và rủi ro ghi đè

`uid` giúp URL dashboard ổn định qua triển khai nếu chủ ý giữ như nhau. Nhưng khi import vào instance đã có cùng UID, có thể xảy ra xung đột, yêu cầu xác nhận hoặc overwrite tùy workflow. Quy tắc:
- **Muốn cập nhật dashboard đã quản lý:** giữ UID theo source of truth, review diff và có quy trình release.
- **Muốn tạo bản copy thử nghiệm:** đổi UID/tên/folder tương ứng, không vô tình thay dashboard production.
- **Muốn chuyển instance:** bảo đảm UID không đụng dashboard khác hoặc đã có kế hoạch replace.

Không dựa duy nhất vào `title` để định danh dashboard. Hai dashboards có thể có tên giống nhau, trong khi UID mới là định danh quan trọng trong URLs và API.

## 9. JSON export và provisioning / GitOps

Chia sẻ JSON là bước đầu của một quy trình **dashboard-as-code** có thể lặp lại.

### 9.1. Source of truth

Một quy trình an toàn:
1. Export dashboard từ Grafana test hoặc chỉnh source đã quản lý.
2. Review JSON: panels, queries, secrets, default variables, links, UID/schema.
3. Commit vào repository phù hợp, gắn version và pull request.
4. Được review bởi dashboard owner và người phụ trách nguồn dữ liệu.
5. Deploy bằng provisioning/Terraform/API/Git Sync tùy tổ chức.
6. Kiểm tra Grafana đích với đúng datasource, quyền và time range.
7. Kiểm tra readback sau deploy, không chỉ dựa exit code của pipeline.

Không coi file JSON trong chat là source of truth nếu dashboard đang được quản lý qua một repository riêng.

### 9.2. Provisioned dashboard và chỉnh sửa UI

Với file provisioning:
- Dashboard được dựng từ định nghĩa file/source.
- Nếu `allowUiUpdates` tắt, UI có thể không cho Save thay đổi.
- Nếu `allowUiUpdates` bật, có thể lưu chỉnh sửa UI vào Grafana database, nhưng **không tự ghi ngược** vào provisioning source.
- Lần tiếp theo source file thay đổi, Grafana có thể ghi đè bản UI đã chỉnh.

Vì vậy một dashboard vừa import để xem thử và một dashboard được provision làm production source of truth có lifecycle khác nhau. Hãy đưa thay đổi quay về source đúng trước khi phát hành.

### 9.3. Không nhầm Export với backup hoàn chỉnh

Dashboard JSON **không thay thế** backup toàn bộ Grafana:
- Không sao lưu datasource credentials, secureJsonData hoặc tổ chức/permission policies.
- Không sao lưu toàn bộ alerting contact points, service accounts, Teams, plugin binaries hay database config.
- Không chứa Prometheus/Loki/Tempo historical data.
- Không bảo đảm đúng retention/tenant/backends ở nơi đích.

Nếu mục tiêu là disaster recovery, cần backup/provisioning kế hoạch cho nhiều thành phần, không chỉ gửi một JSON file.

### 9.4. Quản lý khác biệt giữa Classic và V2

Trong cùng workflow, ghi rõ:
- Grafana source version và target version.
- Schema/model được export.
- Tool/API nhận Classic hay V2.
- Plugins tối thiểu.
- Datasource mapping.
- Quy tắc giữ/đổi UID.
- Mức độ chấp nhận thay đổi UI/layout sau import.

Không đổi format chỉ để file “đẹp hơn” nếu pipeline triển khai không hỗ trợ.

## 10. Phân quyền: người có link chưa chắc có dữ liệu

### 10.1. Vai trò và lớp kiểm soát

Đối với internal link, quyền có thể nằm ở nhiều lớp:

| Lớp | Ví dụ kiểm soát | Câu hỏi cần kiểm tra |
|---|---|---|
| Authentication | SSO/local login | Người nhận đã đăng nhập đúng organization chưa? |
| Organization role | Viewer, Editor, Admin | Vai trò hiện tại cho phép làm gì? |
| Folder permissions | View/Edit/Admin được kế thừa | Có quyền xem folder chứa dashboard không? |
| Dashboard permissions | Quyền riêng nếu được hỗ trợ/cấu hình | Có hạn chế hoặc cấp thêm quyền nào? |
| Datasource permissions | Quyền query nguồn trong Cloud/Enterprise/RBAC setup | Người nhận có query được Prometheus/Loki/Tempo không? |
| Backend tenancy | Header/tenant/service account | Query có vào đúng tenant/environment không? |
| Network/access policy | VPN, IP allowlist, proxy | Link có thể truy cập từ mạng người nhận không? |

Trong nhiều setup, Viewer có thể **xem dashboards** và query datasources nhưng **không có quyền chỉnh sửa hoặc mở Explore** mặc định. Đừng viết hướng dẫn “Viewer vào Explore” mà không kiểm chứng roles/permissions; cũng đừng cấp Editor chỉ để họ xem dashboard.

### 10.2. Folder inheritance

Quyền folder thường áp dụng xuống dashboards và subfolders. Một quyền cao hơn được kế thừa không nhất thiết bị hạ bằng permission cụ thể thấp hơn. Vì vậy muốn hạn chế chia sẻ tới một dashboard:
- Kiểm tra cả role, folder và dashboard permissions.
- Thử bằng một user thực có quyền đúng như đối tượng nhận.
- Với dữ liệu nhạy cảm, cân nhắc đặt dashboards vào folder/access boundary phù hợp từ đầu.

Không chuyển dashboard từ folder đã quản lý sang folder mở rộng chỉ vì gặp lỗi 403 khi chia sẻ link.

### 10.3. Quyền xem dashboard khác quyền xem dữ liệu thô

Một Viewer có thể nhìn panel summary nhưng không nên tự động có quyền query tùy ý vào mọi datasource nhạy cảm. Mô hình quyền cụ thể phụ thuộc Grafana edition và backend integration. Đừng dùng dashboard share để đi vòng qua data source permissions/tenant boundaries.

Nếu dữ liệu logs chứa PII hoặc traces có span attributes nhạy cảm:
- Kiểm tra query data source access.
- Hạn chế scope các panels.
- Dùng transformations/filters phục vụ trình bày nhưng **không coi chúng là data-access security boundary**.
- Thiết lập quyền tại datasource/backend theo khả năng nền tảng.

### 10.4. Permission 403 và panel No data

Khi người nhận mở link:
- Nếu dashboard 403: kiểm tra folder/dashboard access và organization.
- Nếu dashboard mở nhưng panel query lỗi: kiểm tra datasource quyền/tenant và lỗi query.
- Nếu dashboard không tìm thấy: kiểm tra UID, host, organization và khả năng dashboard đã xóa/chuyển.
- Nếu người xem thấy empty result nhưng người tạo thấy data: so time range, variables, quyền/query scope và tenancy.

Không nhầm một query permission error với “không có metrics”.

## 11. Kiểm tra dữ liệu nhạy cảm trước khi chia sẻ

### 11.1. Dữ liệu và metadata có thể nhạy cảm

Trong observability, thông tin nhạy cảm không chỉ là mật khẩu:
- Tên service/cluster/host, namespace và internal routes.
- Cấu trúc call graph, dependencies và deployment topology.
- Error messages, SQL statements, stack traces, customer identifiers.
- Log messages/trace attributes có PII, tokens, URLs chứa access parameters.
- Chi tiết về incident, error budget, SLO và công suất hệ thống.
- Query labels/regex hoặc dashboard notes tiết lộ kiến trúc bảo mật.

**Snapshot** chủ yếu lộ phần dữ liệu đã chụp; **JSON** chủ yếu lộ cấu hình/queries và text cố định; **internal link** lộ dữ liệu mà người có quyền thực tế xem được theo thời gian.

### 11.2. Checklist theo định dạng

| Định dạng | Trước khi gửi cần rà soát |
|---|---|
| Internal link | Người nhận, folder/datasource permissions, service/tenant/time range, channel |
| Snapshot | Giá trị/nhãn đã hiển thị, logs/traces thô, nơi publish, expiry, khả năng revoke |
| JSON | Query literals, datasource references, hard-coded URLs, variables/defaults, UID, Text panel |
| External shared dashboard | Public read-only live data, thời gian xem, annotation exposure, query load, revoke |
| CSV/PDF/PNG | Dữ liệu được render/export, fields, thông tin cá nhân, nơi lưu và retention |

Không gắn nhãn “đã được bảo mật” chỉ vì Grafana snapshot loại query. Nếu người nhận có thể xem customer ID trong log line hoặc series label, dữ liệu vẫn đã được chia sẻ.

### 11.3. Redaction phải làm trước khi publish

Với dataset nhạy cảm:
- Dùng dashboard sandbox hoặc nguồn đã anonymize trước.
- Loại bỏ panels/fields/labels không cần thiết.
- Kiểm tra cả legends, tooltip, table rows, annotations và Text panel.
- Tránh trace/log exemplars có liên kết tới IDs bí mật.
- Nếu cần xuất JSON, chạy review dữ liệu tĩnh và query literals theo quy trình nội bộ.
- Chỉ gửi qua kênh được phép, áp dụng least privilege và retention theo chính sách.

Đừng tạo snapshot production rồi mới hy vọng việc xóa sẽ thu hồi mọi bản đã tải/copy trước đó.

## 12. Time range, variable và tính tái lập bằng chứng

### 12.1. Ba định nghĩa “cùng dashboard”

Có ít nhất ba cách hiểu:
- **Cùng cấu hình:** JSON giống nhau.
- **Cùng đường dẫn:** link tới cùng UID/panel nhưng runtime data có thể khác.
- **Cùng hiện trạng được chụp:** snapshot cố định kết quả tại lúc tạo.

Trong incident review, cần ghi rõ người nhận đang xem loại nào.

### 12.2. Tạo link tái lập hơn

Khi gửi internal link để điều tra:
1. Chọn **absolute time range** thay vì relative nếu cần so cùng cửa sổ.
2. Ghi timezone hoặc dùng UTC cho biên bản.
3. Chọn đúng service/environment/region/route.
4. Save các sửa đổi dashboard trước khi copy.
5. Mở thử bằng Viewer.
6. Ghi chú rằng dữ liệu có thể được backfill hoặc hết retention.

Link có absolute range **không bảo đảm dữ liệu không thay đổi**. Nó chỉ khóa phạm vi thời gian của truy vấn.

### 12.3. Snapshot có khả năng “đóng băng”

Snapshot có thể giữ bộ dữ liệu phục vụ một bản tóm tắt incident ngay cả khi query backend sau đó thay đổi. Nhưng tính bất biến thực tế còn phụ thuộc cách snapshot được xuất bản, expiry, quản lý/xóa và các thành phần có được snapshot chính xác không. Để lưu bằng chứng được quản trị nghiêm ngặt, cần chính sách lưu trữ/bằng chứng riêng; không xem một public snapshot link là hệ thống lưu trữ kiểm toán đầy đủ.

### 12.4. JSON giúp tái lập thiết kế, không tái lập dữ liệu

Git history của JSON cho biết dashboard query/panels thay đổi thế nào. Nó không đủ chứng minh lúc 10:05 p95 thực là 1.2 giây. Muốn lưu bằng chứng metric, cần hình thức lưu dữ liệu hoặc báo cáo có time range, nguồn và provenance phù hợp.

## 13. Chọn đúng cách chia sẻ theo mục tiêu

Trước khi bấm Share, hỏi **“Người nhận cần làm gì với dashboard?”**.

```mermaid
flowchart TD
    A["Cần chia sẻ dashboard"] --> B{"Cần dữ liệu live?"}
    B -->|Có| C{"Người nhận có quyền nội bộ?"}
    C -->|Có| D["Internal link + time range + variables"]
    C -->|Không| E{"Có phê duyệt external live access?"}
    E -->|Có| F["Externally shared dashboard"]
    E -->|Không| G["Không công bố; xin quyền/chọn dữ liệu đã duyệt"]
    B -->|Không| H{"Cần dựng lại dashboard?"}
    H -->|Có| I["Export as code: JSON/V2 YAML"]
    H -->|Không| J{"Cần bản chụp có dữ liệu?"}
    J -->|Có| K["Snapshot đã rà soát + expiry"]
    J -->|Không| L["Báo cáo/ảnh đã kiểm duyệt"]
```

| Nhu cầu | Nên chọn | Không thay bằng |
|---|---|---|
| Đồng nghiệp cùng điều tra lỗi 5xx hiện tại | Internal link có quyền | Snapshot cũ |
| Muốn đổi query/service và mở Explore | Internal link + RBAC phù hợp | Snapshot |
| Cần tình trạng tại thời điểm incident để review | Snapshot được phê duyệt | Relative-time internal link |
| Di chuyển dashboard giữa hai instances | Export JSON/import | Snapshot |
| Review query/layout trong Git | JSON/as-code | Short link |
| Người ngoài cần live read-only và được phê duyệt | Externally shared dashboard nếu hỗ trợ | Internal link không cấp quyền |
| Sao lưu metrics/logs/traces nhiều tháng | Data backup/exports riêng | Dashboard JSON |
| Dữ liệu còn nhạy cảm, chưa được kiểm duyệt | Chưa chia sẻ công khai | Snapshot hay external live |

## 14. Đặc thù khi chia sẻ metrics, logs và traces

### 14.1. Prometheus metrics

Dashboard RED có thể chứa RPS, error percentage, p95 latency:

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      service="checkout",
      environment="production"
    }[5m]
  )
)
```

- **Link:** cho người có quyền xem và truy vấn dữ liệu tương ứng time range.
- **Snapshot:** đóng băng các values/series labels đã hiển thị trong cửa sổ chụp.
- **JSON:** chứa PromQL và panel layout, không chứa lịch sử samples.

Ngay cả query thuần metrics cũng có thể lộ service names, môi trường và naming conventions. Khi gửi JSON ra ngoài tổ chức cần review query literals.

### 14.2. Loki logs

```logql
{service_name="checkout", environment="production"}
| json
| level="ERROR"
```

- Internal link chỉ an toàn khi người nhận được quyền xem dữ liệu tương ứng, đúng tenant.
- Snapshot Logs panel có thể giữ các log messages/fields đã render, có thể chứa customer IDs, URLs hoặc stack traces.
- JSON chứa LogQL, selectors, variables, links và Text panels chứ không xuất toàn bộ log storage.

Nếu cần gửi một lỗi cho đối tác, ưu tiên báo cáo/log excerpt đã được làm sạch và duyệt, không mặc định snapshot nguyên dashboard Logs.

### 14.3. Tempo traces

```traceql
{ resource.service.name = "checkout" && span:status = error }
```

- Internal link có thể cho phép mở trace, span details và correlations khi người nhận có quyền.
- Snapshot có dữ liệu hiển thị cố định; không nên hứa mọi trace drill-down/live query tiếp tục hoạt động.
- JSON có thể chứa TraceQL, datasource UID, data-link templates nhưng không có trace storage.

Trace IDs, SQL statements, exception details và span attributes có thể nhạy cảm. Không đặt trace cụ thể hoặc token vào URL công khai.

### 14.4. Data links và correlations

Prometheus exemplars có thể mở Tempo traces, Loki log lines có thể chứa trace ID, Tempo spans có thể link về Loki logs, và dashboard links có thể mang `var-service`. Những tương tác này:
- Hoạt động trên **link nội bộ** nếu permissions và cấu hình đúng.
- **Không được bảo đảm** trên snapshot vì Grafana loại các panel links và không query live.
- Có thể bị hỏng sau khi **import JSON** nếu datasource UID, dashboard UID, domain hoặc plugin khác.

Thử từng link trong Grafana đích; không chỉ kiểm tra panel nhìn giống bản nguồn.

## 15. Quy trình rà soát trước khi gửi

### 15.1. Các bước chung

1. Ghi rõ mục tiêu, người nhận và môi trường (internal/external).
2. Save dashboard đã chỉnh.
3. Chọn time range, timezone, service, environment và tenant.
4. Rà soát metrics legends, logs, trace attributes, annotations và Text panels.
5. Chọn internal link, snapshot, external share hoặc JSON theo nhu cầu.
6. Xác minh quyền hoặc nơi xuất bản; nếu snapshot, chọn expiry/owner.
7. Thử mở bằng tài khoản có quyền tương ứng.
8. Ghi thông tin kiểm thử và kênh gửi.
9. Gửi qua kênh được phép.
10. Xác định kế hoạch revoke/xóa hoặc cập nhật.

### 15.2. Mẫu ghi chú gửi internal link

```text
Dashboard: Checkout RED / production
Mục đích: kiểm tra lỗi HTTP 5xx và p95 latency
Phạm vi: service=checkout, environment=production
Thời gian: <UTC start> — <UTC end>
Link: <internal-dashboard-url>
Người nhận: <team được phép>

Lưu ý: cần quyền dashboard/datasource. Link mở dashboard live;
dữ liệu của cùng time range có thể thay đổi do backfill/retention.
```

Các trường giữa dấu ngoặc nhọn cần thay bằng thông tin đã xác minh; đây là mẫu chứ không phải URL có hiệu lực.

### 15.3. Phiếu snapshot an toàn

```text
Snapshot: Checkout incident — latency
Thời gian và timezone: <absolute range>
Nơi publish: <local hoặc dịch vụ snapshot được phép>
Expiration: <thời hạn cụ thể>
Dữ liệu đã loại: <nhãn/fields/panels nhạy cảm>
Người duyệt: <owner>
Người nhận: <nhóm>
Link: <snapshot-url>

Lưu ý: dữ liệu đã đóng băng; không phản ánh tình trạng hiện tại.
```

### 15.4. Phiếu JSON handoff

```text
Artifact: checkout-red.dashboard.json
Model: Classic / V2 Resource
Grafana nguồn/đích: <versions>
UID: <uid>
Chiến lược UID: giữ để update / đổi để copy
Datasources: Prometheus=<map>, Loki=<map>, Tempo=<map>
Plugins: <requirements>
Variables/links cần cập nhật: <danh sách>
Secret/PII review: <status>
Import test: <PASS/FAIL/NOT TESTED>
Owner và source-of-truth: <repo/team>
```

Không ghi PASS khi chưa thực sự import hoặc chưa thử Viewer.

## 16. Xác minh hành vi sau khi chia sẻ

### 16.1. Internal link qua Viewer

1. Dùng tài khoản Viewer test có quyền folder/dashboard tương tự người nhận.
2. Mở đúng link bằng phiên đăng nhập riêng và đúng organization.
3. So title, absolute time range và variables.
4. Kiểm tra panels query được, không có 403/No data do permissions.
5. Kiểm tra links/correlations mà Viewer được phép mở.
6. Ghi riêng trường hợp Viewer không có quyền Explore; không tự cấp Editor.
7. Nếu không có tài khoản test, đánh dấu NOT TESTED.

Thử với Admin không chứng minh Viewer mở được.

### 16.2. Snapshot trên dataset sandbox

1. Chỉ dùng dashboard/dataset đã được phép trong lab.
2. Ghi giá trị metrics và time range trước khi chụp.
3. Tạo snapshot với expiry ngắn, ghi nơi publish.
4. Nếu policy cho phép, kiểm tra truy cập từ phiên không đăng nhập để biết phạm vi công bố.
5. So labels, values, texts và việc loại query/panel links.
6. Thay đổi dữ liệu dashboard gốc; refresh snapshot và xác nhận không tự cập nhật.
7. Xóa snapshot sau lab, kiểm tra đường dẫn theo môi trường.
8. Ghi rõ thao tác xóa không thu hồi bản sao đã tải/chụp.

Không publish snapshot production ra ngoài để thử nghiệm.

### 16.3. JSON round-trip

1. Export JSON từ dashboard sandbox.
2. Mở file và review UID, query, datasource refs, variables và URLs.
3. Kiểm tra secrets/PII trước khi gửi.
4. Import sang Grafana test/folder sandbox, đổi UID nếu cần tránh collision.
5. Map đúng datasources và plugin requirements.
6. So panel types, positions, transformations, options và query results.
7. Kiểm tra Loki/Tempo links, annotations và variables.
8. Save/reload.
9. Nếu có provisioning, đưa thay đổi về source of truth và thử readback.
10. Ghi PASS/FAIL/NOT TESTED cho từng bước.

**Import thành công không đồng nghĩa dashboard đúng số liệu.**

### 16.4. Khi dashboard thay đổi sau chia sẻ

Giả sử lúc 10:00 dashboard có 5 panels; lúc 11:00 người dùng thêm panel thứ sáu và Save:
- **Internal link:** khi mở lại, thường hiển thị cấu hình mới 6 panels.
- **Snapshot tạo lúc 10:00:** vẫn dựa trên 5 panels đã chụp.
- **JSON export lúc 10:00:** vẫn là cấu hình 5 panels cho tới khi xuất file mới.
- **JSON đã import:** không tự đồng bộ theo dashboard nguồn nếu không có một pipeline update/provisioning riêng.

Đây là cách đơn giản để giải thích ba lifecycle hoàn toàn khác nhau.

## 17. Troubleshooting khi chia sẻ không như mong đợi

| Hiện tượng | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| Internal link trả 403 | Chưa có quyền folder/dashboard hoặc org sai | Kiểm tra effective permissions bằng Viewer |
| Dashboard link trả 404 | Host/UID sai, dashboard đã chuyển/xóa | Mở dashboard gốc, copy link mới |
| Link truy cập được nhưng panel không có dữ liệu | Datasource query permissions, tenant hoặc filters | Xem Query inspector/quyền nguồn |
| Người nhận thấy số liệu khác người gửi | Relative time, variables, timezone hoặc backfill | Dùng absolute range, so URL/filters |
| Link rút gọn không mở | Short URL không còn tồn tại/khác instance | Dùng direct link được xác minh |
| Link tới trace/log không mở được | Datasource/correlation permissions hoặc retention | Kiểm tra Tempo/Loki rights, trace ID |
| Snapshot không cập nhật sau refresh | Bản chụp là dữ liệu cố định | Tạo snapshot mới nếu được phê duyệt |
| Snapshot hết hạn | Expiration đến hạn | Tạo lại sau review, không tự đặt Never |
| Không có lựa chọn publish snapshot | Quyền, cấu hình Cloud hoặc plugin/custom panel | Kiểm tra deployment/version |
| Snapshot mất panel link | Query và panel links được loại khỏi bản chụp | Dùng internal link nếu cần drill-down |
| Snapshot đã lộ labels nhạy cảm | Chưa rà soát dữ liệu render | Thu hồi/xóa, báo owner theo policy |
| External share gây tải query tăng | Nhiều người xem/refresh live | Đánh giá caching/rate limits và quyền |
| JSON import nhưng dashboard trống | Datasource UID/type/tenant không khớp | Map nguồn, test query ở đích |
| JSON import báo plugin missing | Custom panel/datasource không có | Kiểm tra plugin compatibility |
| JSON bị yêu cầu đổi UID | Dashboard UID đã tồn tại | Đổi UID cho bản copy, review replace |
| Import xong dashboard cũ bị thay | UID collision hoặc overwrite workflow | Kiểm tra backup/source of truth, khôi phục có kiểm soát |
| Panel mất/khác layout | Schema Classic/V2 hoặc version khác | Kiểm tra export model và target support |
| Variable options rỗng | Metric labels/query ở backend đích khác | Preview values và sửa metric contract |
| Data link trỏ instance nguồn | Hard-coded URL còn trong JSON | Review links, thay domain/UID |
| Provisioning ghi đè UI | File source được triển khai lại | Chỉnh source of truth, redeploy |
| Viewer không thể mở Explore | Vai trò không có quyền Explore | Dùng dashboards/runbook và owner được phép |
| Người nhận tưởng JSON chứa metrics | Nhầm definition với measured data | Giải thích JSON cần import + datasource |
| Link panel mở nhầm thời gian | Relative range, panel override hoặc URL sai | Kiểm tra từ–đến và timezone |

### 17.1. Điều tra lỗi 403 theo thứ tự

1. Xác định đó là **internal link** hay **external link**.
2. Kiểm tra URL host, org, UID và user đăng nhập.
3. Xem role và effective folder/dashboard permissions.
4. Nếu dashboard mở nhưng query lỗi, xem datasource permissions/tenant.
5. Kiểm tra network/VPN/SSO session.
6. Không cấp quyền Admin rộng chỉ để “thử cho nhanh”.
7. Ghi nguyên nhân đã xác minh rồi sửa theo least privilege.

### 17.2. Điều tra JSON import không có dữ liệu

1. Xác định file/model đã import đúng.
2. Mở panel Edit, xem datasource type/UID.
3. Chạy PromQL/LogQL/TraceQL trong môi trường đích với quyền thích hợp.
4. Kiểm tra metric names, labels, tenant và retention.
5. Kiểm tra variables, transformations, plugin versions.
6. Cập nhật mapping trong source of truth.
7. Save/reload rồi kiểm tra bằng Viewer.

Không kết luận JSON bị lỗi chỉ vì Prometheus đích chưa có cùng metric names như nguồn.

### 17.3. Nếu snapshot bị gửi nhầm

1. Ngừng chia sẻ link và đánh giá dữ liệu/nhãn đã lộ.
2. Thu hồi/xóa snapshot ở nơi publish khi có thể.
3. Báo owner/security team theo quy trình đã được phê duyệt.
4. Xác định kênh và phạm vi đã phát tán URL, khả năng có bản sao.
5. Nếu vẫn cần chia sẻ, tạo dashboard/dataset đã được làm sạch và review lại.
6. Cập nhật checklist/expiry policy và ghi incident theo quy định.

Xóa snapshot hạn chế truy cập tiếp; **không bảo đảm thu hồi dữ liệu đã bị sao chép**.

## 18. Case study: cùng một dashboard cho ba nhiệm vụ

Giả sử Checkout RED dashboard có:

| Chỉ số | Giá trị tại 10:30 UTC |
|---|---:|
| Request rate | 210 req/s |
| HTTP 5xx ratio | 3,8% |
| p95 latency | 1,6 s |
| Top route | POST /checkout |
| Datasources | Prometheus, Loki, Tempo |

**Dữ liệu trên là giả lập**, không phải giá trị lấy từ hệ thống thật.

### 18.1. Tình huống A — Đội SRE cần điều tra live

Người trực gửi **internal link** đã:
- Save dashboard.
- Chọn absolute range 10:00–10:30 UTC ngày điều tra.
- Chọn service=checkout, environment=production.
- Kiểm tra Viewer có quyền folder và Prometheus datasource.
- Giữ links sang Loki/Tempo để người có quyền mở chi tiết.

Người nhận có thể thay time range để xem dữ liệu mới và khám phá vì sao p95 tăng. Nếu họ mở hôm sau, cùng absolute range vẫn chỉ ra cửa sổ cũ, nhưng dữ liệu có thể đã thay đổi do backfill/retention.

### 18.2. Tình huống B — Cần minh họa incident đã duyệt

Bên nhận không cần live queries, chỉ cần bản chụp tình trạng. Team tạo **snapshot** trên một dashboard đã loại log lines thô và trace attributes nhạy cảm, chọn expiry ngắn, ghi owner.

Người nhận có URL xem số liệu chụp ở 10:30, không được đảm bảo quyền điều tra queries mới. Khi traffic cải thiện lúc 11:00, snapshot vẫn giữ số liệu đã chụp, nên phải ghi rõ timestamp trong thông điệp.

### 18.3. Tình huống C — Team platform muốn tái sử dụng dashboard

Team xuất **dashboard JSON**, review query/UID/links, commit vào repository và import vào Grafana staging. Các panels hiện nhưng không có metrics do datasource UID không tồn tại; team map sang Prometheus đích và kiểm tra metric naming. Sau khi kết nối đúng, các panels truy vấn metrics của **staging**, không phải số liệu đã chụp lúc incident production.

### 18.4. Kết luận ba trường hợp

- **Internal link:** cộng tác với dữ liệu live, ràng buộc quyền.
- **Snapshot:** bằng chứng dữ liệu đã chụp, cần kiểm duyệt và expiry.
- **JSON:** tái lập cấu hình và workflow deploy, phải map nguồn dữ liệu/permissions.

Không có hình thức nào “tự tốt nhất” cho mọi mục đích.

## 19. Bài thực hành: chia sẻ và chuyển giao dashboard an toàn

### 19.1. Điều kiện lab

Cần môi trường **Grafana sandbox/test**, một dashboard thử nghiệm và datasource Prometheus (Loki/Tempo nếu có), quyền phù hợp để thực hiện từng bước. Bài lab không yêu cầu xuất bản dữ liệu production công khai hoặc thay permissions production.

Nếu môi trường không cho tạo snapshots, import dashboards hoặc thử bằng Viewer, ghi **NOT TESTED**, không tự kích hoạt tính năng chưa được phê duyệt.

### Phần A — Khảo sát quyền và dashboard

1. Mở dashboard test, ghi UID/title/folder.
2. Xác định datasource nào đang dùng.
3. Kiểm tra biến service, environment, region, route.
4. Xác nhận dashboard đã Save.
5. Ghi role của tài khoản hiện tại và một tài khoản Viewer test nếu có.
6. Xem folder permissions theo quyền được cấp, không tự thay role.
7. Phân biệt quyền dashboard và datasource.

### Phần B — Chia sẻ internal link

1. Chọn absolute range có dữ liệu.
2. Chọn service/environment test.
3. Mở Share internally, quan sát Lock time range/Shorten link.
4. Copy direct/internal link.
5. Mở bằng Viewer test.
6. So title, selected variables và thời gian.
7. Kiểm tra các panels trả dữ liệu, links mở đúng khi có quyền.
8. Nếu Viewer bị 403, ghi role/folder scope để điều tra; không cấp Admin tùy tiện.
9. Mở lại lúc khác để thấy khác biệt của relative vs absolute ranges.

### Phần C — Snapshot chỉ trên dữ liệu được phép

1. Chọn dashboard chỉ chứa metric values/labels giả hoặc đã duyệt.
2. Ghi current time range và vài giá trị.
3. Kiểm tra Text panels, annotations, legends, tables.
4. Chọn Share snapshot nếu tính năng được bật và có quyền.
5. Chọn expiry ngắn, nơi publish được cho phép.
6. Mở snapshot và ghi những gì còn/không còn.
7. So với dashboard gốc sau khi dữ liệu test thay đổi.
8. Kiểm tra snapshot không tự query live.
9. Xóa snapshot sau lab theo policy.
10. Không thử với log/traces production chứa thông tin cá nhân.

### Phần D — Xuất JSON và import round-trip

1. Mở Export as code.
2. Chọn Classic hoặc V2 theo hỗ trợ và mục tiêu, ghi lựa chọn.
3. Download JSON/YAML được cho phép.
4. Review fields: UID, panels, queries, datasource refs, variables, links.
5. Kiểm tra không có literal secrets/PII.
6. Import vào folder test/instance test bằng đúng model.
7. Đổi UID nếu cần tạo bản copy không ảnh hưởng dashboard gốc.
8. Map Prometheus/Loki/Tempo datasource references.
9. Mở từng panel, kiểm tra queries, transformations, threshold, data links.
10. Save/reload, so với cấu hình trước export và ghi khác biệt.

### Phần E — Phân quyền và nguồn dữ liệu

1. Thử internal link với người có quyền và không có quyền folder.
2. Phân biệt 403 trên dashboard và query error trên datasource.
3. Thử ít nhất một data link mở Loki hoặc Tempo nếu lab có datasource.
4. Xác định Viewer có quyền Explore hay không theo policy thực.
5. Ghi hướng dẫn cần owner khi người dùng không có quyền.
6. Không thay RBAC production để hoàn thành lab.

### Phần F — Quyết định tình huống

Cho ba yêu cầu:
- “SRE muốn xem lỗi đang diễn ra và chọn route.”
- “Nhóm kiểm toán được phép xem trạng thái lúc incident, không cần live data.”
- “Team khác muốn dựng lại panels và queries trên môi trường của họ.”

Với mỗi yêu cầu, ghi **phương thức**, **người nhận**, **dữ liệu được chuyển**, **rủi ro**, **quyền cần**, **cách xác minh** và **cách thu hồi/cập nhật**. Câu trả lời phù hợp lần lượt thường là internal link, snapshot đã phê duyệt và JSON export/import.

## 20. Tiêu chí nghiệm thu

| Mã | Điều kiện đạt |
|---|---|
| **AC-01** | Giải thích chính xác internal link, snapshot và dashboard JSON |
| **AC-02** | Phân biệt live queries, dữ liệu đã chụp và định nghĩa dashboard |
| **AC-03** | Biết JSON export không chứa lịch sử metrics/logs/traces |
| **AC-04** | Không nhầm internal link với externally shared dashboard |
| **AC-05** | Phân biệt folder/dashboard access và datasource query permission |
| **AC-06** | Hiểu internal link không tự cấp quyền |
| **AC-07** | Chia sẻ đúng absolute time range và selected variables |
| **AC-08** | Giải thích relative time dẫn tới dữ liệu khác khi người nhận mở sau |
| **AC-09** | Kiểm tra internal link bằng Viewer, không chỉ Admin |
| **AC-10** | Biết snapshot thường truy cập được bởi ai có link đã publish |
| **AC-11** | Hiểu snapshot không tiếp tục query backend lấy dữ liệu mới |
| **AC-12** | Biết snapshot loại query/links nhưng vẫn có thể lộ data/labels |
| **AC-13** | Đặt nơi publish, expiry, owner và quy trình revoke cho snapshot |
| **AC-14** | Không tạo public snapshot production nhạy cảm trong lab |
| **AC-15** | Chọn Classic hoặc V2 Resource theo target/toolchain thực tế |
| **AC-16** | Đọc được UID, query, datasource refs, variables và links trong JSON |
| **AC-17** | Xử lý UID collision và rủi ro overwrite khi import |
| **AC-18** | Map datasources Prometheus/Loki/Tempo ở Grafana đích |
| **AC-19** | Kiểm tra panel queries, plugins, transformations, links sau import |
| **AC-20** | Biết export JSON không sao lưu credentials, data storage và quyền |
| **AC-21** | Hiểu provisioning source có thể ghi đè UI edits |
| **AC-22** | Phân biệt quyền View với quyền Edit/Admin |
| **AC-23** | Rà soát bí mật/PII/metadata trước khi chia sẻ |
| **AC-24** | Chẩn đoán 403, 404, No data, snapshot expired và JSON import errors |
| **AC-25** | Ghi rõ PASS/FAIL/NOT TESTED cho các bước lab được phép |

## 21. Checklist chia sẻ an toàn

### 21.1. Internal link

- [ ] Dashboard đã Save trước khi copy link.
- [ ] Người nhận, organization và tenant được xác minh.
- [ ] Folder/dashboard và datasource permissions phù hợp.
- [ ] Time range được khóa absolute nếu cần so incident lịch sử.
- [ ] Variables service/environment/region/route chọn đúng.
- [ ] URL không có credentials, tokens hoặc PII.
- [ ] Link đã thử bằng Viewer hoặc ghi NOT TESTED.
- [ ] Người nhận biết dashboard vẫn query live data.

### 21.2. Snapshot

- [ ] Snapshot thực sự cần thiết, không chỉ vì người nhận thiếu quyền.
- [ ] Dataset/panels đã được rà soát về logs, traces, labels và text.
- [ ] Không có secrets, PII hoặc topology không được phép chia sẻ.
- [ ] Nơi publish được phê duyệt.
- [ ] Chọn expiration phù hợp và ghi owner.
- [ ] Đã xác nhận snapshot không tiếp tục query live.
- [ ] Có kế hoạch xóa/revoke, hiểu giới hạn của việc thu hồi bản sao.
- [ ] Không dùng sản phẩm production nhạy cảm cho bài lab.

### 21.3. JSON export/import

- [ ] Chọn Classic/V2 đúng theo version và tooling.
- [ ] Rà soát query literals, default variables, Text panel content, URLs.
- [ ] Không chứa credentials/PII hoặc metadata không được phép.
- [ ] UID được giữ/đổi có chủ đích.
- [ ] Có bảng datasource UID/type/tenant mapping.
- [ ] Các plugins, transformations và data links tương thích.
- [ ] Import test/readback đã đạt hoặc đánh dấu NOT TESTED.
- [ ] Permissions ở folder/datasources đích được kiểm tra.
- [ ] File được lưu trong repository/kênh được phép.
- [ ] Source of truth và provisioning được xác minh sau deploy.

## 22. Câu hỏi tự kiểm tra

1. Gửi internal link khác với cấp quyền View như thế nào?
2. Internal link có mang theo dữ liệu metrics đã query không?
3. Vì sao cần Save dashboard trước khi chia sẻ?
4. Lock time range thay đổi trải nghiệm người nhận thế nào?
5. Relative time `now-1h` khác absolute time khi link được mở ngày hôm sau ra sao?
6. Vì sao cùng URL có thể hiển thị dữ liệu khác nhau sau backfill?
7. Folder permissions và dashboard permissions liên quan thế nào?
8. Viewer có mặc định được quyền Edit/Explore không?
9. Datasource query permission khác dashboard View như thế nào?
10. Externally shared live dashboard khác internal link ra sao?
11. Externally shared dashboard khác snapshot như thế nào?
12. Snapshot có chứa query PromQL/LogQL/TraceQL hay không?
13. Vì sao snapshot bỏ query vẫn có nguy cơ rò rỉ?
14. Ai có thể xem snapshot đã publish khi có URL?
15. Snapshot expiry khác retention của Prometheus/Loki/Tempo thế nào?
16. Vì sao xóa snapshot không thể bảo đảm thu hồi các bản sao trước đó?
17. Khi nào nên gửi snapshot thay vì hình ảnh/báo cáo đã biên tập?
18. Export as code tạo loại artifact nào?
19. JSON có chứa dữ liệu lịch sử từ Tempo không?
20. JSON có thể làm lộ những metadata và query literals nào?
21. Classic dashboard JSON khác V2 Resource thế nào?
22. Vì sao import JSON có thể thành công nhưng panel vẫn No data?
23. Datasource UID và dashboard UID khác nhau ở vai trò nào?
24. Nguy cơ của dashboard UID trùng khi import là gì?
25. Vì sao nên thử import trên sandbox/test trước?
26. Vì sao UI changes của dashboard provisioned có thể bị mất?
27. Data links sang Loki/Tempo có luôn hoạt động sau migration không?
28. Vì sao cần review Logs/Traces panels trước khi tạo snapshot?
29. Lỗi 403 khi mở internal link nên kiểm tra từ lớp nào?
30. Có nên cấp Admin rộng chỉ để sửa lỗi mở link không? Vì sao?
31. SRE muốn xem lỗi checkout live nên chọn phương thức nào?
32. Đối tác chỉ cần hiện trạng đã được duyệt trong cửa sổ incident nên chọn gì?
33. Team platform muốn tái sử dụng query/layout nên nhận gì?
34. Phiếu bàn giao JSON cần chứa thông tin gì?
35. Điều kiện nào chứng minh JSON import đã được kiểm thử chứ không chỉ “đã bấm Import”?

## 23. Tổng kết

**Một dashboard, ba loại sản phẩm khác nhau.**

- **Internal link:** gửi đường dẫn tới dashboard **live**, dựa trên xác thực, folder/dashboard/datasource permissions, time range và variables. Không tự cấp quyền.
- **Snapshot:** chia sẻ **dữ liệu đã chụp**, không cập nhật live. Dù Grafana loại queries và panel links, values, legends, labels và Text/annotations có thể tiết lộ thông tin. Phải review, đặt expiry và owner.
- **JSON export:** gửi **cấu hình** gồm panels, queries, variables, links để import/provision. Không chứa lịch sử metrics/logs/traces hoặc tự tạo datasource permissions.

**Externally shared dashboard** là trường hợp thứ tư cần phân biệt: live read-only view ra ngoài tổ chức theo quyền và chính sách deployment, không phải internal link hay snapshot.

Trong incident, ưu tiên internal link có absolute time range cho người có quyền; dùng snapshot đã duyệt cho bằng chứng tình trạng cố định; dùng JSON/as-code cho di chuyển dashboard và GitOps. Mọi lựa chọn đều yêu cầu bảo vệ dữ liệu và kiểm tra người nhận thực sự thấy đúng thứ được phép.

## Tài liệu tham khảo chính thức

- [Grafana Docs — Share dashboards and panels](https://grafana.com/docs/grafana/latest/visualizations/dashboards/share-dashboards-panels/): Internal links, snapshots, Export as code, panel links.
- [Grafana Docs — Externally shared dashboards](https://grafana.com/docs/grafana/latest/visualizations/dashboards/share-dashboards-panels/shared-dashboards/): Live external share, read-only mode, quản lý pause/revoke.
- [Grafana Docs — Import dashboards](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/import-dashboards/): Upload JSON, chọn folder/UID, datasource mapping.
- [Grafana Docs — Dashboard JSON model](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/view-dashboard-json-model/): Classic, V1 Resource và V2 Resource models.
- [Grafana Docs — Provision Grafana](https://grafana.com/docs/grafana/latest/administration/provisioning/): Dashboard/source provisioning và cảnh báo UI changes bị ghi đè.
- [Grafana Docs — Folder access control](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/folder-access-control/): Folder permissions, inheritance, View/Edit/Admin.
- [Grafana Docs — Manage dashboard permissions](https://grafana.com/docs/grafana/latest/administration/user-management/manage-dashboard-permissions/): Phân quyền dashboard/folder.
- [Grafana Docs — Roles and permissions](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/): Roles và RBAC.
- [Grafana Docs — Data source management](https://grafana.com/docs/grafana/latest/administration/data-source-management/): Datasource query permissions.
- [Grafana Docs — Dashboard settings](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/modify-dashboard-settings/): Metadata, links và JSON model.
- [Grafana Labs — Redesigned dashboard sharing](https://grafana.com/whats-new/2024-09-25-redesigned-sharing-experience-in-dashboards/): Vì sao menu Share/Export khác theo Grafana version.

