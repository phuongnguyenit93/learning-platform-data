# Kiểm tra giới hạn sử dụng và điều kiện giấy phép của edition

> **Chương:** Sản phẩm và phiên bản  
> **Phạm vi:** Sonatype Nexus Repository 3, các edition Community (CE), Pro, Pro+ và Enterprise; triển khai self-hosted và những khác biệt thiết yếu của Cloud.  
> **Mốc đối chiếu:** 30/11/2026. Sonatype có thể cập nhật tính năng, giá và điều khoản theo phiên bản/hợp đồng; khi quyết định mua hoặc thay đổi kiến trúc, phải kiểm tra lại tài liệu chính thức và entitlement trên hệ thống thực tế.

## 1. Mục tiêu và bối cảnh

Trong chuỗi **DevOps delivery automation**, Sonatype Nexus Repository lưu trữ và phân phối artifact cho Maven, npm, Docker/OCI và nhiều định dạng khác. Hệ thống CI/CD có thể cần Nexus để tải dependency từ **proxy**, xuất bản bản build vào **hosted**, và tiêu thụ qua **group repository**. Khi số lượng artifact và lượt truy cập tăng, lựa chọn edition ảnh hưởng trực tiếp đến khả năng publish, khôi phục dịch vụ, mở rộng và bảo vệ nguồn cung phần mềm.

Sau bài học, người học có thể:

1. Phân biệt **hạn mức kỹ thuật của Community Edition**, **quyền tính năng theo edition** và **điều khoản của giấy phép thương mại**.
2. Đọc đúng số liệu `components`, `requests per day`, `peak components` và `monthly requests`, tránh suy đoán từ dung lượng ổ đĩa hoặc số job CI.
3. Kiểm tra edition, trạng thái license, ngày hết hạn và quyền sử dụng bằng giao diện hoặc API.
4. Nhận diện rủi ro vượt giới hạn, lập kế hoạch tăng trưởng và chọn biện pháp phù hợp mà không làm mất các artifact cần bảo toàn.

**Nguyên tắc vận hành:** câu hỏi “Nexus đang chạy được tính năng này không?” khác câu hỏi “tổ chức đã được cấp quyền dùng tính năng này trong phạm vi hợp đồng chưa?”. Phải trả lời cả hai.

## 2. Phân biệt edition, license và entitlement

Ba khái niệm thường bị trộn lẫn:

| Khái niệm | Cần kiểm tra | Ví dụ |
|---|---|---|
| **Edition** | Gói khả năng sản phẩm ở phiên bản đang chạy | CE, Pro, Pro+, Enterprise |
| **Usage limit / meter** | Các chỉ số đo mức sử dụng và ngưỡng áp dụng | Tổng component, HTTP request 24 giờ, request/tháng, peak component/tháng |
| **License / entitlement** | Quyền sử dụng, tính năng, hiệu lực và quy mô được cấp | File `.lic` còn hạn; Pro+ có quyền Repository Firewall; giới hạn usage trong hợp đồng |

### 2.1. So sánh theo nhu cầu thực tế

| Khía cạnh | Community Edition | Pro | Pro+ | Enterprise |
|---|---|---|---|---|
| Phù hợp với | Cá nhân, nhóm nhỏ | CI/CD sản xuất cần độ sẵn sàng và quản trị cao | Cần kiểm soát rủi ro dependency ngay khi đi vào repository | Phân phối artifact trên quy mô nhiều khu vực/toàn doanh nghiệp |
| Mô hình | Self-hosted miễn phí | Self-hosted hoặc các mô hình dịch vụ được Sonatype hỗ trợ | Như Pro | Theo gói Enterprise |
| Ngưỡng vận hành CE | **40.000 components** và **100.000 requests/ngày** | Không áp ngưỡng chặn thêm component kiểu CE; kiểm tra định mức usage trong gói thương mại | Tương tự Pro và quyền bổ sung | Theo hợp đồng/entitlement |
| HA, clustering, SSO/SAML/OIDC, cloud blob storage | Không thuộc CE | Có | Có | Có |
| Quarantine mã độc / policy gates qua Repository Firewall | Không thuộc CE | Cần entitlement Firewall riêng nếu muốn sử dụng | Được bao gồm theo điều kiện phiên bản và cấu hình | Được bao gồm theo điều kiện gói |
| CDN phân phối artifact | Không | Không | Không | Có |
| Hỗ trợ thương mại | Kênh cộng đồng | Theo gói | Theo gói | Theo gói |

Sonatype giới thiệu **Pro+ từ Nexus Repository 3.97.0** và **Enterprise từ 3.98.0**. Một số tính năng Enterprise vẫn được ghi là *coming soon*; không được suy diễn rằng chỉ cần có edition Enterprise là mọi chức năng trên roadmap đã triển khai. Xác thực khả năng cụ thể bằng [Nexus Repository Editions and Feature Availability](https://help.sonatype.com/en/nexus-repository-tiers-and-feature-availability.html) và [Feature Matrix](https://help.sonatype.com/en/nexus-repository-feature-matrix.html).

**Lưu ý về Pro:** “không có hard limit 40k/100k của CE” **không đồng nghĩa** “được sử dụng vô hạn theo hợp đồng”. Gói Pro định giá theo usage có thể quy định **requests/tháng** và **total/peak components** được cấp; xem trang Licensing và hợp đồng để biết số của chính tổ chức mình. Không thay một hạn mức CE bằng con số mẫu trên trang giá.

### 2.2. Edition khác với phiên bản phần mềm

- **Version** (ví dụ `3.96.x`, `3.97.x`, `3.98.x`) quyết định một chức năng đã xuất hiện và được hỗ trợ trong binary hay chưa.
- **Edition** quyết định tính năng nào được phép sử dụng trong phiên bản đó.
- **License** kích hoạt entitlement thương mại trên self-hosted. Cài binary mới hơn không tự cấp Pro/Pro+.
- Trên bản self-hosted không có license hợp lệ để kích hoạt quyền thương mại, hệ thống vận hành theo CE; tuy nhiên **license thương mại đã cài nhưng hết hạn** là tình huống khác, có rủi ro ngừng hoạt động (xem mục 6).

Trong môi trường self-hosted, Sonatype dùng file `.lic` cho Pro/Pro+/Enterprise. Trên Nexus Repository Cloud, Sonatype cấp quyền theo subscription và không yêu cầu quản trị viên upload `.lic` qua giao diện như self-hosted. Không áp cơ học cách tính dung lượng/egress của Cloud sang CE tự triển khai.

## 3. Giới hạn sử dụng của Community Edition

Theo tài liệu Sonatype hiện hành, CE dành cho đội nhỏ có hai ngưỡng:

- **Tối đa 40.000 components** trên instance.
- **Tối đa 100.000 HTTP requests/ngày** tới các endpoint repository. Chỉ số *Requests Per Day* của CE biểu diễn các yêu cầu trong **24 giờ gần nhất**, tính lại theo giờ.

Khi instance **vượt một trong hai ngưỡng**, Nexus Repository CE **ngăn thêm component mới** cho đến khi mức sử dụng **xuống dưới cả hai ngưỡng**. Không được mô tả sai thành “Nexus xóa artifact” hay “mọi request đều bị chặn”: tài liệu chỉ xác nhận hành vi chặn việc thêm component mới. Điều này có thể khiến pipeline **publish** không hoàn tất và việc nạp component mới từ proxy bị ảnh hưởng. Cần xác minh hành vi thực tế trên môi trường đang chạy.

Số liệu có độ trễ: các metric thông thường có thể mất **tới khoảng một giờ** để cập nhật; chỉ số requests/tháng cập nhật **một lần/ngày**. Sau cleanup, không nên thử publish liên tục trong khi metric chưa cập nhật.

### 3.1. “Component” không phải “file” hay “GB”

Nexus đếm **bản ghi component trong repository**, có quan hệ với *asset* (file) theo từng định dạng:

| Định dạng | Cách hiểu component | Lỗi đếm phổ biến |
|---|---|---|
| **Maven** | Một tọa độ `groupId:artifactId:version` | Một version chứa `.pom`, `.jar`, sources và checksum, không mặc nhiên là từng file một component |
| **npm** | Một package + version, thường là một gói `.tgz` | Nhiều lần tải cùng version không tự tạo thêm version mới trong cùng nơi lưu |
| **Docker/OCI** | Một manifest được lưu thành component; tag tham chiếu manifest, layer là asset | Đếm mọi tag hoặc layer thành một component sẽ sai; hai tag trỏ chung một manifest có thể chỉ là một component |
| **Raw** | Mỗi file là một component | Khác Maven vì không nhóm nhiều asset theo GAV |
| **PyPI** | Phụ thuộc tên, version, qualifier/extension | Cùng tên và version nhưng bản phân phối/extension khác có thể cần xét riêng |

Ví dụ: ứng dụng Java xuất bản `com.acme:billing-api:1.4.0` cùng JAR, POM và sources; đó là **một Maven component** theo tọa độ GAV. Nếu Docker image có ba tag trỏ đến ba manifest khác nhau, Nexus tính **ba components**, dù các image chia sẻ nhiều layer. Không lấy `du -sh` blob store để suy ra số component.

Phải tính lượng component **thực sự hiện diện** trong các repository của instance, bao gồm nội dung proxy được cache. Group repository là lớp tập hợp các repository thành viên; tránh cộng trùng số bản ghi chỉ vì artifact được truy cập qua nhiều URL nhóm.

### 3.2. “Request” không phải “một lần build”

Nexus đo các HTTP request tới đường dẫn dạng `/repository/*`. Các thao tác có thể làm tăng số request:

- Maven resolve metadata, POM, JAR, checksum, SNAPSHOT.
- npm tải metadata, tarball, kiểm tra version, cài dependency qua proxy.
- Docker pull truy vấn manifest và nhiều layer với `GET`/`HEAD`; một lệnh `docker pull` có thể tạo hàng chục HTTP request.
- CI/CD publish package, đồng bộ metadata hoặc truy xuất từ các repository endpoint.

Không lấy “150 pipeline chạy mỗi ngày” nhân với một request rồi kết luận còn nhiều quota. Đo **số request thực tế** của Nexus bằng Usage Center hoặc metrics. Phân biệt số request 24 giờ của CE và tổng request **theo tháng UTC** dùng khi tính hợp đồng usage-based.

### 3.3. Ví dụ phân loại trạng thái

| Tình huống giả định | Total components | Requests/24 giờ | Kết luận |
|---|---:|---:|---|
| A: nhóm nhỏ | 24.000 | 45.000 | Còn dư địa so với hai ngưỡng CE |
| B: nhiều phiên bản build cũ | 42.000 | 70.000 | Vượt ngưỡng components → không thêm component mới khi chưa trở lại dưới ngưỡng |
| C: đợt build Docker dồn dập | 29.000 | 112.000 | Vượt ngưỡng request → không thêm component mới khi chưa trở lại dưới ngưỡng |
| D: gần giới hạn | 38.000 | 94.000 | Chưa vượt, nhưng rủi ro khi release nhiều pipeline cùng lúc |

Các con số trên chỉ để luyện đọc metric, không phải ảnh chụp một instance có thật.

## 4. Kiểm tra trực tiếp trong giao diện quản trị

Áp dụng cho người có quyền quản trị/quan sát tương ứng. Tên mục có thể khác giữa giao diện cổ điển và **Nexus One UI**.

**Bước 1 — Xác nhận phiên bản và mô hình triển khai.** Ghi lại phiên bản Nexus Repository, self-hosted hay Cloud, topology một node/HA, database và yêu cầu về HA, SSO, blob storage, replication, Firewall. Đối chiếu Feature Matrix theo phiên bản.

**Bước 2 — Xem edition và license.** Trong self-hosted, mở **Settings → Licensing** (một số màn hình đặt trong **Settings → System → Licensing**). Ghi nhận:

- Edition/license type và những tính năng được cấp.
- Ngày hiệu lực, ngày hết hạn, tình trạng còn hợp lệ.
- Chỉ số/request và component entitlement nếu license usage-based hiển thị.
- Chủ thể/đơn vị nhận license; kiểm tra với hợp đồng, không gửi nội dung nhạy cảm của file license vào ticket công khai.

**Bước 3 — Xem Usage Center/Usage Metrics.** Đăng nhập quản trị, vào **Usage Center** và lấy **Total Components**, **Requests Per Day** trên CE. Với license thương mại có sử dụng định mức, mở tab **Historical Usage/Usage** của trang Licensing để kiểm tra **Total Requests theo tháng** và **Peak Components**. Tài liệu Sonatype ghi nhận thống kê lịch sử từ nhánh **3.80.x trở đi**; dữ liệu lịch sử chỉ bắt đầu được thu thập sau khi nâng cấp và dần tích lũy, không tự truy hồi đủ 12 tháng trước nâng cấp.

**Bước 4 — So sánh với ngưỡng phù hợp.** CE: đối chiếu số component hiện tại và request 24 giờ với 40.000/100.000. Pro/Pro+/Enterprise: đối chiếu các số liệu tiêu thụ với entitlement/điều khoản thương mại của chính instance/subscription. Với Cloud: sử dụng số liệu và đơn vị đo được quy định trong gói Cloud.

**Bước 5 — Lưu bằng chứng.** Ghi ngày giờ và múi giờ, edition, phiên bản, loại số đo, thời điểm lấy số liệu, ngưỡng áp dụng, mức dự phòng, người đánh giá và quyết định hành động. Không đánh đồng metric *last 24 hours* với “ngày lịch UTC”.

## 5. Kiểm tra bằng REST API và metrics

Trong vận hành tự động, các API giúp đưa thông tin license và sử dụng vào báo cáo, cảnh báo hoặc bước kiểm tra trước một đợt phát hành. Các lệnh dưới đây **chỉ đọc** và giả định máy thực thi có `curl`, `jq`, HTTPS hợp lệ cùng tài khoản được phân quyền. Biến môi trường nên được cấp từ secret store; không ghi mật khẩu trong script hoặc log CI.

### 5.1. Đọc thông tin giấy phép self-hosted

API chính thức:

```http
GET /service/rest/v1/system/license
Accept: application/json
```

Ví dụ shell:

```bash
# Các biến NEXUS_URL, NEXUS_USER, NEXUS_PASSWORD được cấp sẵn.
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --header 'Accept: application/json' \
  "$NEXUS_URL/service/rest/v1/system/license" |
jq '{
  licenseType,
  effectiveDate,
  expirationDate,
  maxRepoComponents,
  maxRepoRequests,
  features
}'
```

Các field như `expirationDate`, `licenseType`, `maxRepoComponents` và `maxRepoRequests` là thông tin **license được cấp**, không thay thế cho số đo tiêu thụ hiện tại. Không mặc định giá trị `0`, `null` hoặc field thiếu trong response có nghĩa “vô hạn”: cần kiểm tra tài liệu API của bản đang chạy và entitlement thực tế. Nếu API không trả kết quả, kiểm tra URL, quyền truy cập, HTTP status và edition trước khi kết luận không có license.

**Không tự động gọi** `POST /service/rest/v1/system/license` hoặc `DELETE /service/rest/v1/system/license` như một “bước kiểm tra”: chúng thay đổi giấy phép đang chạy.

### 5.2. Đọc snapshot sử dụng

Theo hướng dẫn Sonatype, API metric:

```http
GET /service/metrics/data
```

Ví dụ:

```bash
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  "$NEXUS_URL/service/metrics/data" |
jq '{
  total_components_now:
    .gauges["nexus.analytics.component_total_count"].value,
  requests_today_utc:
    .gauges["nexus.analytics.content_request_count"].value.day
}'
```

Endpoint này yêu cầu quyền `nexus:metrics:read`. Dùng `total_components_now` để quan sát tổng component tại thời điểm lấy mẫu. `requests_today_utc` trong ví dụ là **bộ đếm ngày UTC** theo endpoint, không mặc nhiên trùng với **rolling 24-hour** được hiển thị cho CE. Nếu cần xác nhận chính xác tình trạng vượt quota CE, ưu tiên metric **Requests Per Day** trên Usage Center của bản đang chạy.

Đối với license usage-based, lưu **peak components theo từng tháng** và **total requests theo từng tháng UTC**; trang Historical Usage của các phiên bản mới thuận tiện hơn việc tự cộng log. Khi tự thu thập số liệu, cần lưu mẫu đều đặn, kiểm tra không trùng lặp/mất ngày và xác nhận timezone.

### 5.3. Gợi ý kiểm tra định kỳ trong CI/CD

Một công việc kiểm tra độc lập trước release có thể chạy theo luồng:

```mermaid
flowchart TD
    A[Thu thập edition, version, license] --> B[Đọc Usage Center / API]
    B --> C{Đúng đơn vị đo và ngưỡng?}
    C -->|Không| D[Đối chiếu tài liệu, hợp đồng và API]
    C -->|Có| E{Gần hoặc vượt ngưỡng?}
    E -->|Có| F[Đánh giá tăng trưởng, cleanup hoặc nâng gói]
    E -->|Không| G[Tiếp tục theo dõi định kỳ]
    F --> H[Kiểm tra lại sau hành động]
```

Không nên tự động xóa artifact trên production chỉ vì cảnh báo quota: một version cũ có thể là bản đang chạy hoặc điểm khôi phục sự cố.

## 6. Kiểm tra điều kiện giấy phép và quyền tính năng

### 6.1. Các câu hỏi bắt buộc khi dùng edition thương mại

Đọc license hiển thị trong Nexus cùng **EULA**, đơn đặt hàng/subscription và tài liệu entitlement liên quan:

1. License có hiệu lực **trên môi trường triển khai nào**, cho tổ chức nào và đến ngày nào?
2. Gói đã mua là **Pro, Pro+ hay Enterprise**, và các tính năng như HA, SSO, content replication, cloud blob storage hoặc Firewall có nằm trong entitlement không?
3. Hợp đồng đo/báo cáo usage theo **request/tháng**, **peak/total components** hay các đơn vị khác? Định mức cụ thể là bao nhiêu, quy trình mua thêm năng lực ra sao?
4. Có cần kiểm tra riêng license, version hoặc thành phần bổ sung không? Ví dụ **Pro+ self-hosted từ 3.97.0** muốn dùng Repository Firewall cần **Nexus Repository 3.97+**, **IQ Server 208+**, file license phù hợp được cài trên **cả Nexus và IQ Server**, cùng kết nối/chính sách đã cấu hình.
5. Lịch gia hạn, người phụ trách, kênh nhận cảnh báo hết hạn và quy trình thay thế license đã được thống nhất chưa?

**Phân biệt “license compliance” của package với license Nexus.** Tính năng policy về giấy phép dependency (ví dụ ngăn package có giấy phép OSS không phù hợp) thuộc bộ kiểm soát chuỗi cung ứng của Pro+/Firewall. Nó không thay việc tổ chức phải tuân thủ EULA và entitlement của sản phẩm Nexus Repository.

Kho mã nguồn công khai `sonatype/nexus-public` công bố giấy phép **Eclipse Public License 1.0** cho phần mã đó. Đây không phải căn cứ để suy ra mọi binary, plugin thương mại, entitlement hoặc dịch vụ Sonatype đều cùng điều khoản. Khi cần xác định nghĩa vụ pháp lý, kiểm tra license của **đúng bản phân phối và thành phần** đang sử dụng, cùng EULA/hợp đồng thương mại.

### 6.2. Điều gì xảy ra khi license thương mại hết hạn?

Tài liệu Sonatype về **Expired Licenses** nêu rằng khi license hết hạn, Nexus Repository bị vô hiệu hóa ngoại trừ chức năng **cài license mới** hoặc **tạo support zip**. Vì vậy:

- Kiểm tra ngày hết hạn trước những kỳ phát hành quan trọng.
- Cấu hình **License Expiry Notification** và danh sách người nhận; theo dõi Status Check.
- Thử trước quy trình gia hạn trên môi trường phù hợp, lưu file `.lic` an toàn và có bản sao phục hồi.
- Nếu chạy **cluster**, bảo đảm tất cả node có license hợp lệ; thực hiện cập nhật theo hướng dẫn HA cho phiên bản đang dùng.
- Với container/Kubernetes, bảo vệ tính bền vững của dữ liệu license và cấu hình khi pod khởi động lại; không để license chỉ tồn tại ở tầng filesystem tạm.

Không giả định license hết hạn sẽ tự chuyển về CE và pipeline vẫn hoạt động bình thường.

### 6.3. Nâng edition và kiểm chứng sau thay đổi

Với self-hosted, cài license hợp lệ có thể kích hoạt quyền edition trên binary hiện có mà **không cần cài lại binary**, nhưng tính năng yêu cầu phiên bản mới vẫn cần nâng cấp đúng lộ trình. Sau khi cài license qua giao diện Sonatype hướng dẫn **khởi động lại** để license có hiệu lực; sau đó đọc lại trang Licensing, trạng thái service và kiểm thử quyền tính năng cần dùng.

Với Pro+ trên bản Nexus **trước 3.97.0**, entitlement Pro+ không tự làm Repository Firewall hoạt động; cần nâng phiên bản hỗ trợ và cài IQ Server phù hợp. Không chạy upgrade/provision quyền truy cập sản xuất khi chưa có phương án sao lưu, kiểm thử và lịch thay đổi.

## 7. Tình huống thực hành: đánh giá một Nexus cho ba đội CI/CD

Giả sử tổ chức có:

- 9 dự án Maven deploy bản `SNAPSHOT` liên tục.
- 5 dịch vụ Node.js xuất bản package npm nội bộ.
- 18 microservice Docker xây lại image khi có merge hoặc release.
- Một số `proxy` Maven/npm/Docker cache dependency ngoài; `group repository` là điểm truy cập chung của developer.

Báo cáo thu được (giả định):

| Chỉ số | Tuần 1 | Tuần 4 | Ý nghĩa |
|---|---:|---:|---|
| Total components | 27.500 | 37.600 | Tăng 10.100 component; CE đã đạt 94% ngưỡng component |
| Requests Per Day cao nhất | 63.000 | 96.500 | Đạt 96,5% ngưỡng request của CE |
| Những thay đổi sắp tới | — | Tăng số build Docker trước release | Nguy cơ vượt ngưỡng request trong các đợt build đồng thời |

**Cách đánh giá:**

1. **Xác minh metric:** dữ liệu thực sự từ instance hay chỉ là số ước tính trong pipeline? Request là rolling 24 giờ hay ngày UTC? Component có bị cộng trùng các group repository không?
2. **Xác định nguồn tăng:** snapshot Maven cũ, image Docker không còn được tham chiếu, npm prerelease hay proxy cache nở nhanh; phân tích theo loại repository và chiến lược retention.
3. **Đặt yêu cầu giữ lại:** version đang chạy, release để rollback, artifact có nghĩa vụ kiểm toán và các image còn cần deploy phải được bảo toàn.
4. **Giảm mức sử dụng nếu phù hợp:** giảm build trùng lặp, dùng cache build hiệu quả, xem xét xóa thành phần không còn cần thiết theo quy trình có backup. Khả năng dùng cleanup policy và tiêu chí cụ thể phải kiểm tra theo **edition + version**; một số lựa chọn cleanup nâng cao cần Pro/PostgreSQL.
5. **Đánh giá nâng edition:** nếu số lượng component/traffic tiếp tục tăng, có nhu cầu HA, SSO hoặc Firewall, thu thập 30–90 ngày số liệu để chọn gói thương mại và quy mô entitlement. Đừng chờ đến lúc publish bị chặn mới khởi động quy trình mua/gia hạn.

Đối với CE, một ngưỡng **cảnh báo nội bộ** như 75–85% có thể giúp chuẩn bị trước, nhưng đó là lựa chọn vận hành của đội, **không phải** hard limit mới do Sonatype quy định.

## 8. Xử lý sự cố theo dấu hiệu

| Dấu hiệu | Kiểm tra trước | Hành động hợp lý |
|---|---|---|
| Publish Maven/npm hoặc push Docker không thêm được component mới | CE có vượt 40k component hoặc 100k request/24 giờ không? Log trả lỗi gì? | Xác minh cả hai metric; giảm usage an toàn hoặc nâng entitlement; đo lại sau khi metric cập nhật |
| Usage còn cao sau khi xóa một vài artifact | Đã giảm số bản ghi component thực tế chưa? Màn hình có độ trễ không? | Chờ chu kỳ cập nhật; xác minh đúng repository/asset; phân biệt giảm component với thu hồi dung lượng blob |
| Docker pull một image tạo quá nhiều requests | Manifest, metadata và layer có bị tải kiểm tra nhiều lần không? | Quan sát request log/metrics, đo bằng traffic thực tế, tối ưu tần suất CI và cache |
| Tab sử dụng lịch sử trống | Bản Nexus bao nhiêu? Đã nâng lên 3.80+ từ khi nào? | Xác minh giai đoạn thu thập; dùng số liệu hiện có và bổ sung monitoring, không tự tạo lịch sử giả |
| Tính năng SAML, HA, cloud blob storage không xuất hiện | Edition, phiên bản, entitlement và license hợp lệ? | Đối chiếu Feature Matrix và license đã cài; thực hiện nâng cấp/cấp quyền hợp lệ |
| Pro+ chưa dùng được Firewall | Nexus ≥ 3.97? IQ Server ≥ 208? License cả hai nơi? Repository đã cấu hình bảo vệ? | Hoàn thành đủ điều kiện tích hợp và thử ở repository kiểm thử |
| License sắp hoặc đã hết hạn | `expirationDate`, notification, EULA và hợp đồng gia hạn | Gia hạn, cài license đúng quy trình, xác minh sau khởi động; nếu hết hạn ưu tiên phục hồi dịch vụ |

**Một khác biệt quan trọng:** cleanup có thể giảm số component đang hiển thị nhưng blob đã bị đánh dấu xóa có thể vẫn chiếm ổ đĩa cho tới bước compact. Mặt khác, compact nhằm thu hồi storage **không phải** cách “reset quota request”. Với artifact phục vụ rollback hoặc tuân thủ lưu giữ, chỉ xóa sau khi đã kiểm tra phụ thuộc và chính sách retention.

## 9. Mẫu biên bản kiểm tra edition dùng trong vận hành

Có thể sao chép mẫu sau vào ticket thay đổi hoặc runbook:

```text
Hệ thống/URL (nội bộ): ______________________________
Ngày kiểm tra, múi giờ: _____________________________
Người xác nhận: ____________________________________
Nexus version / deployment: _________________________
Edition hiện tại: ___________________________________
License type / expiry / entitlement: _________________
Total components (điểm thời gian): __________________
Requests Per Day (24h, CE nếu áp dụng): ______________
Peak components / Total requests tháng (nếu áp dụng): _
Ngưỡng CE hoặc giới hạn thương mại tương ứng: ________
Yêu cầu tính năng (HA, SSO, Firewall...): _____________
Đối chiếu Feature Matrix / EULA / hợp đồng: __________
Rủi ro cho lịch release/rollback: ____________________
Quyết định, owner, hạn xử lý: ________________________
Ngày giờ kiểm tra lại: ______________________________
```

**Tiêu chí đạt:** đã xác định đúng edition/version, đo đúng usage theo đơn vị, xác minh entitlement và thời hạn license, hiểu ảnh hưởng nếu vượt ngưỡng và có người chịu trách nhiệm theo dõi. Không thể tuyên bố “tuân thủ giấy phép” chỉ từ việc service đang chạy và trả HTTP 200.

## 10. Câu hỏi tự kiểm tra

1. CE có 31.000 components nhưng 110.000 requests trong 24 giờ gần nhất. Tại sao publish có thể gặp vấn đề dù số component chưa đến 40.000?
2. Một Maven component có POM, JAR và sources JAR. Vì sao không nên đếm đó là ba components?
3. Hai Docker tag cùng trỏ một manifest khác với hai tag trỏ hai manifest như thế nào về component count?
4. Vì sao con số `requests_today_utc` của Metrics API không đủ để thay thế chỉ số `Requests Per Day` của CE?
5. Một instance Pro có giấy phép còn hạn nhưng chỉ được cấp quy mô usage theo hợp đồng. Có thể kết luận “không bị giới hạn gì” không?
6. Pro+ được cài trên Nexus 3.96 và chưa có IQ Server; vì sao không thể dùng ngay Repository Firewall?
7. Khi license thương mại hết hạn, vì sao không được xây dựng kế hoạch khôi phục dựa trên giả định tự chuyển sang CE?
8. Có nên xóa toàn bộ Docker image cũ ngay khi đạt 90% quota không? Cần những bằng chứng gì trước khi ra quyết định?

## 11. Tài liệu chính thức để đối chiếu

Các đường dẫn sau là nguồn để **kiểm tra tại thời điểm triển khai**, đặc biệt khi edition hoặc chính sách licensing thay đổi:

1. [Nexus Repository Editions and Feature Availability](https://help.sonatype.com/en/nexus-repository-tiers-and-feature-availability.html) — edition, tính năng, ngưỡng CE, điều kiện Pro+ và Enterprise.
2. [Nexus Repository Feature Matrix](https://help.sonatype.com/en/nexus-repository-feature-matrix.html) — quyền theo tính năng.
3. [Usage Center](https://help.sonatype.com/en/usage-center.html) — CE: 40.000 components, 100.000 requests/ngày, tác động khi vượt ngưỡng, độ trễ cập nhật.
4. [Usage Metrics](https://help.sonatype.com/en/usage-metrics.html) — định nghĩa request, thời gian và metric theo edition.
5. [How Components are Defined within Nexus Repository](https://help.sonatype.com/en/nexus-repository-component-definitions.html) — Maven/npm/Docker/Raw và các định dạng khác.
6. [Usage-Based Consumption Guide for Self-Hosted Deployments](https://help.sonatype.com/en/usage-based-consumption-guide-for-self-hosted.html) — monthly requests, peak components, giao diện lịch sử và Metrics API.
7. [License Management](https://help.sonatype.com/en/license-management.html) và [Licensing API](https://help.sonatype.com/en/licensing-api.html) — đọc, cài và gia hạn license; tình trạng hết hạn.
8. [Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html) — chính sách dọn dẹp và giới hạn tính năng/phiên bản.
9. [2026 Self-Hosted Nexus Repository Release Notes](https://help.sonatype.com/en/nexus-repository-2026-release-notes.html) — xác minh khi nâng phiên bản.
10. [Sonatype Nexus Repository source license (EPL-1.0)](https://github.com/sonatype/nexus-public/blob/main/LICENSE.txt) — giấy phép của kho mã nguồn công khai, cần phân biệt với entitlement thương mại.

> **Ghi nhớ khi áp dụng:** đo usage bằng nguồn dữ liệu thực tế của instance, xác nhận edition và license theo entitlement, rồi mới quyết định giữ CE, tối ưu retention hoặc nâng lên Pro/Pro+/Enterprise.
