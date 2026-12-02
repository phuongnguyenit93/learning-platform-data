# Đánh giá tính khả dụng, gói sử dụng và tài liệu hiện hành trước triển khai

Một bản demo cho thấy có thể nối RUM với traces, giữ sessions lỗi và mở một dashboard điều tra rất thuận tiện. Khi đưa cùng thiết kế vào môi trường thật, đội triển khai có thể gặp những điều kiện khác: site đích chưa hỗ trợ một phần chức năng, organization chưa được bật tính năng, tài khoản đang dùng trial, SDK cũ thiếu tham số hoặc tài khoản tự động hóa không có quyền cần thiết.

Đánh giá trước triển khai giúp biến “Datadog có tính năng này” thành một kết luận cụ thể hơn: **tính năng dùng được trong đúng organization, trên đúng nền tảng và phiên bản, với gói sử dụng cùng chi phí đã hiểu, và đã được chứng minh bằng một phép thử phù hợp**. Kết luận đó cần có bằng chứng để người vận hành kiểm tra lại sau này.

Bài học trình bày quy trình đánh giá cho các khả năng quan sát hạ tầng và ứng dụng bằng metrics, logs, APM, dashboard và cảnh báo. Các tên dịch vụ và bảng kết quả tình huống là giả định; chúng không xác nhận entitlement, mức giá hoặc cấu hình của một tài khoản Datadog cụ thể.

## 1. Tính khả dụng gồm nhiều điều kiện độc lập

Một nút xuất hiện trong giao diện chưa chứng minh tính năng đã sẵn sàng cho production. Ngược lại, một người không nhìn thấy nút cũng chưa chứng minh sản phẩm không hỗ trợ tính năng đó.

| Chiều cần đánh giá | Câu hỏi cần trả lời | Bằng chứng phù hợp |
| --- | --- | --- |
| Sản phẩm | Khả năng nào giải quyết yêu cầu quan sát? | Tài liệu sản phẩm và kịch bản nghiệp vụ |
| Site | Khả năng có trên site sẽ nhận dữ liệu không? | Tài liệu chọn đúng site và xác nhận áp dụng |
| Organization | Tính năng đã được bật trong org đích chưa? | Cấu hình org, trạng thái kích hoạt, phép thử |
| Gói sử dụng | Plan, add-on, trial hoặc thỏa thuận nào cho phép sử dụng? | Plan & Usage, thông tin hợp đồng, xác nhận tài khoản |
| Quyền | Người và danh tính tự động hóa có thực hiện được thao tác cần thiết? | Role, scope, quyền trên tài nguyên và phép thử |
| Kỹ thuật | Agent, SDK, runtime, hệ điều hành và đường mạng có phù hợp? | Compatibility matrix, release notes, kết quả chạy thử |
| Dữ liệu | Dữ liệu cần có đã được gửi, định danh và giữ để truy vấn chưa? | Mẫu telemetry, query, cấu hình sampling và retention |
| Vận hành | Có owner, theo dõi usage và cách khôi phục khi cần? | Hồ sơ thay đổi, baseline và kết quả thử |

Đây là khung đánh giá nội bộ được đề xuất trong bài. Mỗi chiều cần có kết luận riêng; không gom tất cả thành một ô “Datadog hỗ trợ: Có”.

Ví dụ, APM nhận được traces không tự chứng minh một tính năng profiling hoặc debugging liên quan cũng dùng được. Cùng một tracer có thể đáp ứng việc gửi traces nhưng chưa đáp ứng điều kiện của khả năng bổ sung mà đội muốn sử dụng.

### 1.1. Tách “có thể dùng” và “đã dùng được”

Có thể mô tả mức bằng chứng theo ba bước:

1. **Có mô tả hỗ trợ**: tài liệu nêu tính năng trong bối cảnh phù hợp.
2. **Đã xác nhận điều kiện tài khoản và kỹ thuật**: site, org, plan, quyền và phiên bản được kiểm chứng.
3. **Đã thử đúng kịch bản**: dữ liệu đi qua đường dự kiến và người vận hành thực hiện được thao tác cần thiết.

Một phương án mới đạt bước 1 vẫn còn việc phải làm. Một thử nghiệm thành công bằng tài khoản administrator cũng chưa hoàn tất bước 3 nếu production sẽ chạy bằng danh tính CI với quyền khác.

## 2. Bắt đầu từ kết quả quan sát cần đạt

Trước khi chọn gói hay bật thêm sản phẩm, viết yêu cầu dưới dạng hành vi có thể kiểm tra:

> Khi `checkout-api` tăng độ trễ, người trực phải tìm được nhóm request chậm, mở trace đại diện, xem logs liên quan và biết phiên bản triển khai đang chạy.

Yêu cầu này cụ thể hơn “bật toàn bộ APM”. Nó cho phép đánh giá từng mắt xích cần có:

```mermaid
flowchart LR
    A[Nhận biết độ trễ tăng] --> B[Xác định service và môi trường]
    B --> C[Tìm trace đại diện]
    C --> D[Đọc logs liên quan]
    D --> E[Đối chiếu phiên bản triển khai]
    E --> F[Đưa ra giả thuyết có bằng chứng]
```

Từ đó, đội triển khai có thể lập bảng:

| Yêu cầu | Bắt buộc hay bổ sung | Điều cần chứng minh |
| --- | --- | --- |
| Metrics độ trễ theo service và env | Bắt buộc | Có series đúng phạm vi và đơn vị |
| Traces của request chậm | Bắt buộc | Tìm được mẫu phù hợp trong cửa sổ điều tra |
| Logs liên kết với trace | Bắt buộc | Có trường liên kết và truy vấn được dữ liệu |
| Phiên bản triển khai | Bắt buộc | Tag/version hiển thị nhất quán |
| Replay người dùng | Bổ sung trong tình huống này | Chỉ cần nếu giúp giải thích lỗi frontend |
| Một widget mới đang Preview | Bổ sung trong tình huống này | Có phương án đọc dữ liệu khác nếu chưa được bật |

Các mức bắt buộc trong bảng thuộc tình huống giả định. Với một hệ thống tập trung trải nghiệm frontend, replay có thể là yêu cầu quan trọng hơn. Quyết định cần theo mục tiêu điều tra của hệ thống, không theo độ mới của tính năng.

### 2.1. Xác định phương án thay thế theo chức năng

Nếu một widget chưa khả dụng, có thể dùng một truy vấn hoặc dashboard khác miễn vẫn trả lời cùng câu hỏi. Nếu traces chưa được thu thập thì chỉ thay widget không giải quyết được thiếu dữ liệu.

Phương án thay thế cần nêu rõ phần giữ được và phần còn thiếu. Ví dụ “dùng logs để tra request ID” có thể hỗ trợ điều tra, nhưng chưa tương đương flame graph hoặc quan hệ giữa spans. Không gọi hai phương án tương đương khi chưa thử cùng kịch bản.

## 3. Xác nhận site và organization đích

Datadog có nhiều site độc lập; dữ liệu không tự chia sẻ giữa các site. Tài liệu cũng có site selector vì chức năng có thể khác theo site. [Tài liệu Getting Started with Datadog Sites](https://docs.datadoghq.com/getting_started/site/).

Vì vậy, trước khi sao chép cấu hình, cần ghi rõ:

- Site của organization sẽ nhận dữ liệu.
- Organization đang thao tác và môi trường thuộc organization nào.
- Endpoint cho từng đường gửi hoặc truy vấn dữ liệu.
- Site đã chọn trên trang tài liệu đang đọc.

Một người có quyền ở nhiều organizations dễ mở dashboard trong org này rồi tạo API credential hoặc triển khai Agent cho org khác. Tên service giống nhau không đủ để chứng minh đang làm việc trên cùng tập dữ liệu.

### 3.1. Phân biệt site parameter, ứng dụng web và API URL

Ví dụ minh họa cho EU1:

| Loại giá trị | Ví dụ |
| --- | --- |
| URL ứng dụng web | `https://app.datadoghq.eu` |
| Site parameter | `datadoghq.eu` |
| API URL trong cấu hình phù hợp | `https://api.datadoghq.eu/` |

Hai giá trị đầu nằm trong [bảng Datadog Sites](https://docs.datadoghq.com/getting_started/site/). API URL là cấu hình riêng của công cụ; ví dụ Datadog Terraform provider mô tả `api_url` cho EU và không dùng đường dẫn `/api/` làm giá trị base URL. [Tài liệu Datadog Terraform Provider](https://raw.githubusercontent.com/DataDog/terraform-provider-datadog/master/docs/index.md).

Không lấy URL trình duyệt chèn vào mọi trường endpoint. Từng Agent, SDK, API client hoặc provider cần giá trị theo tài liệu của thành phần đó.

Một đoạn cấu hình Agent chỉ minh họa site và định danh:

```yaml
site: datadoghq.eu
tags:
  - env:staging
  - service:checkout-api
  - version:release-candidate
```

Đây là đoạn cấu hình, chưa phải bộ cấu hình cài đặt đầy đủ. Khi áp dụng, giữ endpoint và credentials nhất quán với organization đích; lấy các trường còn lại từ hướng dẫn đúng phương thức triển khai.

### 3.2. Không suy quyền giữa các organizations

Quyền của người dùng ở parent organization không được mặc định giống quyền trong child organization. Datadog nêu roles không được chia sẻ giữa parent và child organizations. [Tài liệu Access Control](https://docs.datadoghq.com/account_management/rbac/).

Hãy kiểm tra bằng đúng danh tính và org sẽ dùng khi vận hành. Nếu một dashboard hoặc API chỉ hoạt động khi đổi về org của người quản trị, hồ sơ đánh giá chưa đủ để kết luận production dùng được.

## 4. Kiểm tra gói sử dụng và cách phát sinh usage

Tên gói tổng quát chưa trả lời hết việc một khả năng có được dùng hay không. Cần xác nhận sản phẩm, add-on nếu có, chiều tính usage và điều kiện riêng của tài khoản.

Trang [Pricing của Datadog](https://www.datadoghq.com/pricing/) là nguồn tham khảo công khai theo sản phẩm. Với quyết định triển khai, đối chiếu thêm thông tin tài khoản và thỏa thuận áp dụng thay vì gán nguyên giá hoặc quyền lợi từ một ví dụ công khai cho mọi organization.

### 4.1. Đặt câu hỏi theo từng khả năng cụ thể

| Khả năng dự kiến dùng | Câu hỏi về gói và usage |
| --- | --- |
| Thu thập hạ tầng | Những tài nguyên nào sẽ được đo theo sản phẩm đã chọn? |
| Logs | Ingestion, indexing, retention hoặc các chức năng bổ sung nào sẽ phát sinh? |
| APM | Thu thập traces, indexed spans và các khả năng đi kèm được tính thế nào? |
| Custom metrics | Tài khoản dùng mô hình usage nào; phần nào cần theo dõi? |
| RUM và Replay | Session ingestion, retention và replay thuộc mô hình nào? |
| Synthetic tests | Loại test, lịch chạy, ma trận thực thi và chiều tính usage nào áp dụng? |

Bảng này là danh sách câu hỏi để xác minh, không phải mô tả entitlement của một plan cụ thể. Cần điền câu trả lời từ sản phẩm và tài khoản đích.

Ví dụ, tài liệu hiện có mô hình Metric Name pricing cho custom metrics ở các tổ chức chọn sử dụng; mô hình này dựa trên tên metric và datapoints, loại trừ các SKU Timeseries theo cardinality. [Tài liệu Metric Name Pricing](https://docs.datadoghq.com/account_management/billing/metric_name_pricing/).

Hệ quả là một bảng dự toán chỉ dùng số timeseries có thể chưa phản ánh đúng mô hình của tài khoản. Trước triển khai, xác nhận đơn vị rồi mới xây phép đo và dự toán tương ứng.

### 4.2. Phân biệt trial với quyền sử dụng lâu dài

Plan & Usage có thông tin plan và quản lý self-service trials khi tài khoản có cung cấp. Trial có ngày kết thúc; tài liệu nêu usage sau trial có thể được tính phí. [Tài liệu Plan & Usage](https://docs.datadoghq.com/account_management/plan_and_usage/).

Một thử nghiệm thành công trong trial chứng minh khả năng kỹ thuật trong điều kiện thử nghiệm đó. Nó chưa chứng minh đội đã có phương án sử dụng sau ngày kết thúc.

Trong hồ sơ đánh giá, ghi riêng:

```text
Tính năng đã chạy thử: Có / Chưa
Trạng thái quyền sử dụng: Trial / Đã xác nhận / Còn cần xác minh
Ngày kết thúc trial nếu có:
Điều kiện tiếp tục sử dụng:
Owner kiểm tra usage và quyết định trước thời hạn:
```

Nếu chưa rõ điều kiện tiếp tục, có thể giới hạn thử nghiệm và đo usage trong phạm vi đã chọn; chưa chốt việc dựa hoàn toàn vào tính năng đó cho vận hành dài hạn.

### 4.3. Lập dự toán lượng dùng trước dự toán tiền

Ước lượng số hosts, log bytes, spans, sessions hoặc test executions theo câu hỏi triển khai. Chọn một baseline và các tình huống tăng tải. Nêu giả định về sampling, retention, giờ chạy và số nguồn dữ liệu.

Sau đó đối chiếu usage với mô hình tính của tài khoản. Nếu đơn giá hoặc allotment chưa được xác nhận, giữ cột tài chính ở trạng thái đang xác minh và vẫn hoàn tất phần kỹ thuật có thể đo được. Không dùng một con số ước lượng chưa đủ điều kiện như chi phí đã cam kết.

## 5. Đọc trạng thái phát hành theo đúng tính năng

Datadog dùng nhãn Preview cho khả năng truy cập sớm trước phát hành chính thức; tính năng còn trong quá trình phát triển và có thể chưa đầy đủ. [Định nghĩa Preview của Datadog](https://docs.datadoghq.com/glossary/#preview).

Không suy trạng thái của toàn bộ sản phẩm từ một thành phần. Một sản phẩm đã dùng rộng rãi vẫn có thể có một loại widget, API hoặc chế độ xử lý mới ở giai đoạn truy cập giới hạn.

| Thông tin gặp trong tài liệu | Việc cần xác minh trước triển khai |
| --- | --- |
| General Availability hoặc mô tả hỗ trợ chung | Site, plan, phiên bản và giới hạn cụ thể vẫn phải phù hợp |
| Preview hoặc Beta | Điều kiện đăng ký, org được bật, phạm vi chức năng, thay đổi dự kiến và cách thay thế |
| Limited Availability hoặc rollout theo giai đoạn | Organization đích đã được bật hay còn chờ; phạm vi nào đã có |
| Deprecated hoặc hướng dẫn migration | Cấu hình thay thế, thời hạn nếu có và việc chuyển dữ liệu hoặc tài nguyên |
| Chỉ có ví dụ trên một tab nền tảng | Ví dụ có áp dụng cho runtime và phương thức cài đặt của mình không |

Bảng này hướng dẫn cách đặt câu hỏi; điều kiện thực tế phải lấy từ trang của tính năng đó. Không tự gán một cam kết hỗ trợ hoặc ngày mở rộng khả dụng chỉ từ tên nhãn.

### 5.1. Kiểm tra đăng ký Preview khác với bật được trong org

Việc có đường dẫn đăng ký không chứng minh org đã được cấp quyền truy cập. Hồ sơ cần ghi trạng thái hiện tại, org nào được bật và người có thể xác nhận.

Nếu tính năng chỉ bổ sung sự thuận tiện, đội có thể tiếp tục phương án đã hoạt động trong lúc chờ. Nếu nó là mắt xích bắt buộc của cơ chế phát hiện sự cố, cần hoàn tất bằng chứng về khả dụng trước khi dựa vào nó.

Cũng cần phân biệt Preview của một tính năng với Preview của quyền RBAC. Một số permissions được hiển thị trước khi bắt đầu được enforce; tài liệu quyền có thông tin về quá trình này. [Tài liệu Datadog Role Permissions](https://docs.datadoghq.com/account_management/rbac/permissions/).

Một phép thử chạy được hôm nay có thể chưa chứng minh danh tính đã được cấp đủ quyền cho thời điểm enforce. Khi tài liệu nêu mốc chuyển trạng thái, đưa mốc đó vào việc xem lại cấu hình.

## 6. Kiểm chứng quyền và danh tính vận hành

Lập danh sách thao tác cần thực hiện thay vì chỉ hỏi “có tài khoản Datadog chưa?”:

| Vai trò trong triển khai | Thao tác điển hình cần kiểm tra |
| --- | --- |
| Thành phần thu thập | Gửi đúng loại telemetry về đúng organization |
| Công cụ CI hoặc Terraform | Đọc, tạo hoặc cập nhật đúng loại tài nguyên |
| Người trực | Đọc metrics/logs/traces, mở tài nguyên điều tra |
| Người quản trị cấu hình | Điều chỉnh sampling, retention hoặc settings nằm trong phạm vi được giao |
| Người theo dõi usage | Đọc số sử dụng và nguồn dữ liệu quản trị phù hợp |

Không dùng quyền administrator trong demo để kết luận mọi nhóm trên đều hoạt động. Kiểm tra bằng danh tính sẽ sử dụng thực tế, trên đúng tài nguyên và thao tác.

Datadog phân biệt quyền theo role và kiểm soát trên các tài nguyên cụ thể như dashboards hoặc notebooks. [Tài liệu Access Control](https://docs.datadoghq.com/account_management/rbac/). Vì thế, có permission ở cấp tài khoản chưa đủ giải thích mọi trường hợp không truy cập được một tài nguyên bị giới hạn riêng.

### 6.1. Chọn cơ chế xác thực theo thành phần hiện hành

API keys, application keys, client tokens và access tokens phục vụ các ngữ cảnh khác nhau. Tài liệu Datadog hiện khuyến nghị Personal Access Token hoặc Service Access Token cho các tích hợp mới; ứng dụng browser/mobile dùng client token để gửi dữ liệu thay vì nhúng API key phía client. [Tài liệu API and Application Keys](https://docs.datadoghq.com/account_management/api-app-keys/).

Khi triển khai một công cụ cụ thể, đối chiếu thêm cơ chế mà phiên bản công cụ đó hỗ trợ. Không thay tên biến credential dựa vào một ví dụ của công cụ khác rồi coi đó là migration hoàn tất.

Ghi trong hồ sơ:

```text
Danh tính vận hành:
Organization:
Loại thành phần: Agent / SDK / API client / Terraform / người dùng
Cơ chế xác thực được công cụ hỗ trợ:
Quyền hoặc scopes cần thiết:
Thao tác đọc đã thử:
Thao tác ghi cần dùng và kết quả thử trong phạm vi được phép:
Nguồn quản lý credential và người chịu trách nhiệm:
```

Hồ sơ không cần chứa giá trị bí mật. Tên nguồn quản lý cùng phạm vi quyền đủ để vận hành và đối chiếu mà không sao chép credential vào biên bản.

### 6.2. Đừng chẩn đoán mọi lỗi là thiếu gói

Khi gặp lỗi truy cập hoặc không thấy dữ liệu, xem xét nhiều khả năng:

- Sai site hoặc organization.
- Sai loại credential, credential không phù hợp hoặc scope chưa đủ.
- Quyền trên tài nguyên cụ thể khác với quyền tài khoản.
- Tính năng chưa được bật hoặc tài khoản chưa có điều kiện sử dụng.
- Truy vấn đúng cú pháp nhưng sai service, env hoặc cửa sổ thời gian.
- Dữ liệu chưa được gửi, chưa đủ độ trễ hoặc đã bị sampling/retention loại khỏi tập cần tìm.

Mã HTTP hoặc thông báo lỗi là đầu mối cần đọc theo endpoint, không phải bằng chứng duy nhất về entitlement. Lưu request ID nếu có, endpoint, thời điểm và kết quả đã loại bỏ nguyên nhân; các thông tin này giúp việc xác minh với đội quản trị hoặc hỗ trợ có câu hỏi cụ thể.

## 7. Đối chiếu phiên bản và phụ thuộc kỹ thuật

Đánh giá theo cả chuỗi triển khai:

```text
Hệ điều hành / kiến trúc / runtime
          ↓
Agent / Cluster Agent / Collector nếu sử dụng
          ↓
Tracer / Browser hoặc Mobile SDK / integration
          ↓
Đường gửi dữ liệu và endpoint
          ↓
Sản phẩm và tính năng cần dùng
          ↓
API client / Terraform provider / công cụ vận hành
```

Đây là mô hình phụ thuộc để rà soát; một triển khai không nhất thiết có đủ mọi thành phần trong chuỗi. Điền những thành phần thật sự tồn tại.

### 7.1. Tạo ma trận tương thích cho môi trường đích

| Thành phần | Giá trị thực tế cần ghi | Cần đối chiếu ở đâu |
| --- | --- | --- |
| OS và kiến trúc CPU | Phiên bản, x86_64/ARM64 hoặc loại khác | Supported Platforms và hướng dẫn cài đúng nền tảng |
| Runtime/framework | JDK, .NET, Node.js, Python hoặc framework cụ thể | Compatibility của tracer/integration và tính năng |
| Agent | Phiên bản đang cài, cách cài, cấu hình có hiệu lực | Trang yêu cầu tính năng và release notes |
| SDK hoặc tracer | Phiên bản đã đóng gói và đang chạy | Compatibility, upgrade guide, release notes |
| Kubernetes/container nếu có | Phiên bản nền tảng, chart/operator, runtime | Tài liệu của phương thức triển khai |
| API client/provider | Phiên bản đã khóa | Schema và tài liệu đúng release |
| Tính năng bổ sung | Điều kiện riêng của khả năng cần dùng | Trang setup/requirements của tính năng đó |

Datadog công bố Supported Platforms theo hệ điều hành, kiến trúc và phiên bản Agent. Việc một gói cài được không thay thế kiểm tra nền tảng có được hỗ trợ theo bảng đó hay không. [Tài liệu Agent Supported Platforms](https://docs.datadoghq.com/agent/supported_platforms/).

Một phiên bản Agent đủ cho metrics cơ bản chưa tự chứng minh đủ cho mọi khả năng chuyên sâu. Tìm yêu cầu riêng của tính năng, bao gồm thư viện, quyền runtime hoặc chế độ triển khai khi tài liệu có nêu.

### 7.2. Đọc release notes và upgrade guide trước khi chọn phiên bản

Các nguồn release chính thức có thể dùng để bắt đầu tra cứu gồm [Datadog Agent Releases](https://github.com/DataDog/datadog-agent/releases), [Java Tracer Releases](https://github.com/DataDog/dd-trace-java/releases) và [Browser SDK Releases](https://github.com/DataDog/browser-sdk/releases).

Sau khi xác định release định dùng, lưu liên kết đúng tag hoặc release đó trong hồ sơ thay vì chỉ lưu trang “latest”. Kiểm tra thay đổi cấu hình, giá trị mặc định, lỗi đã biết và yêu cầu migration có liên quan đến đường triển khai của mình.

Không chọn một số phiên bản cố định chỉ vì nó xuất hiện trong bài hướng dẫn cũ. Cũng không thay toàn bộ thành “latest” mà bỏ qua khả năng tái hiện. Chọn phiên bản sau khi đọc yêu cầu và thử nghiệm, rồi khóa nó trong gói triển khai để các môi trường dùng cùng đầu vào đã kiểm chứng.

### 7.3. Tách phiên bản API khỏi phiên bản client

Datadog có các API v1 và v2; tài liệu client yêu cầu chọn phần API phù hợp với endpoint đang dùng. [Tài liệu API Reference](https://docs.datadoghq.com/api/latest/).

“Dùng client mới” không đồng nghĩa mọi endpoint đều chuyển sang v2. Đọc đúng đường dẫn, schema, trường bắt buộc, phương thức xác thực và quyền của từng thao tác. Nếu tài liệu hiện hành có trường mới nhưng client/provider đã khóa chưa hỗ trợ, cần xác nhận lộ trình cập nhật hoặc phương án tương thích trước khi viết toàn bộ automation dựa trên trường đó.

### 7.4. Với Terraform, kiểm tra đúng phiên bản provider và phạm vi validate

Tài liệu của nhánh phát triển hoặc đường dẫn `latest` giúp tìm chức năng nhưng chưa chứng minh release đang cài đã có resource hay field tương ứng. Đối chiếu phiên bản được chọn và tài liệu cùng release.

Terraform dùng dependency lock file để ghi lựa chọn provider; lock file hiện không khóa phiên bản remote modules theo cùng cơ chế. Vì vậy, cần quản lý cả constraints/provider lock lẫn phiên bản module phù hợp. [Tài liệu Terraform Dependency Lock File](https://developer.hashicorp.com/terraform/language/files/dependency-lock).

Trong một workspace thử nghiệm đã chuẩn bị đúng cấu hình, có thể kiểm tra cấu trúc bằng:

```shell
terraform init -backend=false
terraform validate
```

`terraform validate` kiểm tra cú pháp và tính nhất quán nội bộ; nó không xác minh dịch vụ từ xa hay provider APIs. [Tài liệu terraform validate](https://developer.hashicorp.com/terraform/cli/commands/validate).

Do đó, validate thành công chưa chứng minh organization có entitlement, credential đủ quyền hoặc backend chấp nhận tài nguyên. Cần một phép thử có phạm vi phù hợp ở bước đánh giá thực tế. Các lệnh trên là ví dụ trong quy trình triển khai, không thay thế việc kiểm tra trạng thái tài khoản.

## 8. Kiểm tra đường dữ liệu và điều kiện vận hành

Một tính năng được hỗ trợ và đã có gói sử dụng vẫn có thể không hoạt động nếu dữ liệu không đến đúng nơi.

Datadog nêu traffic Agent được khởi tạo từ Agent tới Datadog; đích gửi phụ thuộc dịch vụ và site. Trang Network Traffic cho phép chọn site để đọc destinations tương ứng. [Tài liệu Agent Network Traffic](https://docs.datadoghq.com/agent/configuration/network/).

Rà soát theo luồng thật:

1. Thành phần thu thập chạy ở đâu: host, pod, sidecar, gateway hay thiết bị người dùng?
2. Nó dùng endpoint nào cho loại dữ liệu cần gửi?
3. DNS, proxy và kết nối từ chính môi trường đó có hoạt động không?
4. Dữ liệu được chấp nhận hay còn lỗi gửi, retry hoặc drop?
5. Dữ liệu có tag service/env/version như thiết kế không?
6. Nó có được giữ trong tập dữ liệu mà người trực cần truy vấn không?

Một phép thử từ máy laptop không chứng minh pod production đi qua proxy thành công. Một kết nối tới endpoint metrics cũng không tự chứng minh đường ingest logs hoặc traces đã hoạt động.

### 8.1. Chứng minh đường điều tra, không chỉ chứng minh ingest

Tạo một tình huống thử có kiểm soát: một request chậm hoặc một lỗi thử trong môi trường được chọn. Kiểm tra người vận hành mở được metric liên quan, trace đại diện và log cần thiết trong cùng cửa sổ thời gian.

Với các khả năng cần correlation, xác nhận dữ liệu liên kết thực sự có và được truy vấn trên đúng phạm vi. Nếu có telemetry ở từng sản phẩm nhưng không nối được hành trình điều tra đã yêu cầu, ghi kết quả là còn thiếu mắt xích.

### 8.2. Đưa retention và usage vào thử nghiệm

Một pilot ít traffic có thể chạy tốt nhưng chưa phản ánh lượng dữ liệu ở giờ cao điểm. Đo baseline cho các chiều sử dụng sẽ phát sinh và chỉ ra cách theo dõi khi mở rộng.

Finalized usage là lượng sử dụng đã xử lý theo giờ, có thể khác lượng tính phí theo hợp đồng. Nguồn Usage cần quyền `usage_read` và dữ liệu có độ trễ theo sản phẩm. [Tài liệu Finalized Usage Metrics](https://docs.datadoghq.com/account_management/billing/usage_metrics/finalized_usage_metrics/).

Bằng chứng “đã gửi được dữ liệu” và “đã hiểu usage để vận hành” cần được ghi riêng. Nếu số finalized chưa đủ độ trễ, lên lịch đối chiếu lại; không điền giá trị thiếu thành 0 để kết thúc đánh giá.

## 9. Đọc tài liệu hiện hành theo một quy trình có thể lặp lại

Tài liệu, gói sản phẩm, phiên bản client và trạng thái tài khoản có thể thay đổi độc lập. Một đường dẫn đúng vẫn cần được đọc trong đúng ngữ cảnh vào thời điểm đánh giá.

### 9.1. Tách nguồn theo câu hỏi mà nó trả lời

| Câu hỏi | Nguồn ưu tiên để kiểm tra | Giới hạn của bằng chứng |
| --- | --- | --- |
| Tính năng yêu cầu gì? | Setup, requirements, compatibility của sản phẩm | Chưa chứng minh org đã được bật |
| Có trên site đích không? | Tài liệu chọn đúng site và thông tin khả dụng | Chưa chứng minh plan hoặc quyền người dùng |
| Org đang có điều kiện sử dụng nào? | Plan & Usage, thông tin tài khoản và thỏa thuận áp dụng | Chưa chứng minh runtime đã tương thích |
| Phiên bản định dùng hỗ trợ gì? | Release notes, upgrade guide, tài liệu đúng tag | Chưa chứng minh cấu hình triển khai đúng |
| API/resource có trường nào? | API Reference và schema của client/provider đã chọn | Chưa chứng minh thao tác được phép trong org |
| Đường dữ liệu đã hoạt động chưa? | Kết quả pilot, query và telemetry thực nhận | Chỉ chứng minh phạm vi và thời điểm đã thử |
| Người trực dùng được chưa? | Thực hiện kịch bản với đúng danh tính | Chưa thay thế kiểm tra usage khi mở rộng |

Blog, video và bài hướng dẫn có thể giúp hiểu ý tưởng hoặc tìm tên tính năng. Với yêu cầu phiên bản, điều kiện tài khoản và cấu hình triển khai, lần theo tài liệu nguồn hiện hành rồi kiểm chứng trong môi trường đích.

Không chỉ đọc đoạn kết quả tìm kiếm. Mở trang để xem requirements, notes, tab nền tảng, site selector và phần limitations. Một đoạn giới thiệu có thể không hiển thị điều kiện nằm cuối trang.

### 9.2. Ghi ngữ cảnh tài liệu cùng liên kết

Một ghi chú “theo docs” khó kiểm tra lại. Mỗi bằng chứng quan trọng nên có các trường sau:

```yaml
capability: "Khả năng quan sát cần đánh giá"
question: "Điều kiện cụ thể đang kiểm chứng"
site: "Site đích"
organization: "Tên hoặc ID org phù hợp với hồ sơ nội bộ"
platform: "OS, runtime, phương thức cài đặt"
component_version: "Phiên bản dự kiến triển khai"
document_url: "URL trang chính thức hoặc release/tag"
document_section: "Requirements / Setup / Limitations / Migration"
checked_at: "YYYY-MM-DD"
conclusion: "Đã xác minh / Có điều kiện / Chưa xác minh / Không phù hợp"
evidence: "Kết quả đọc tài liệu và phép thử liên quan"
owner: "Đội hoặc người chịu trách nhiệm"
review_trigger: "Thay đổi nào khiến kết luận cần xem lại"
```

Đây là mẫu hồ sơ đánh giá nội bộ, không phải schema cấu hình của Datadog. Nó không chứa giá trị credentials hoặc thay thế cấu hình sản phẩm.

Ngày đọc tài liệu giúp biết kết luận mới hay cũ, nhưng không biến kết luận thành đúng mãi mãi. Quan trọng hơn là ghi điều kiện áp dụng và tác nhân cần xem lại.

### 9.3. Khi tài liệu và môi trường chưa khớp

Nếu tài liệu có tính năng nhưng org chưa thấy, kiểm tra lần lượt site, org, plan, activation, quyền và phiên bản trước khi sửa dữ liệu hay nâng quyền rộng hơn.

Nếu giao diện có tùy chọn mà tài liệu phiên bản cũ không đề cập, tìm release notes hoặc trang setup mới. Nếu API và client có schema khác nhau, ghi endpoint cùng phiên bản client đang dùng và tìm tài liệu khớp release.

Khi vẫn chưa rõ, đặt câu hỏi có phạm vi:

> Với organization này, trên site này, dùng thành phần và phiên bản này, tính năng cần thao tác như mô tả có được hỗ trợ và cần điều kiện kích hoạt nào?

Câu hỏi cụ thể giúp người quản trị tài khoản hoặc đội hỗ trợ xác nhận phần còn thiếu. Không biến sự im lặng hoặc chưa có thông tin thành kết luận đã hỗ trợ.

## 10. Tình huống: đánh giá RUM without Limits trước rollout

Giả sử một đội vận hành `shop-web` đang dùng Browser RUM và muốn ưu tiên giữ sessions lỗi hoặc chậm. Đội đọc tài liệu về RUM without Limits rồi dự kiến tăng session sampling, thêm retention filters và giữ replay để điều tra checkout.

Tài liệu mô tả RUM without Limits tách ingestion khỏi indexing, đồng thời có hướng dẫn xác nhận khả năng sử dụng và migration. Việc tăng session sampling có thể ảnh hưởng replay và APM ingestion nên cần xem lại các tỷ lệ liên quan. [Tài liệu RUM without Limits](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/).

### 10.1. Từ đề xuất thành các điều kiện kiểm chứng

| Chiều đánh giá | Bằng chứng cần có trong tình huống |
| --- | --- |
| Mục tiêu | Có đủ sessions lỗi/chậm cho người trực điều tra checkout |
| Site và org | Xác định org đích, chọn đúng site trong tài liệu, kiểm tra khả dụng |
| Gói và kích hoạt | Mô hình RUM hiện tại, trial nếu có và trạng thái tính năng của org |
| SDK | Phiên bản đang chạy, yêu cầu migration và cấu hình có hiệu lực |
| Replay | Tỷ lệ trước/sau và điều kiện bắt đầu ghi |
| Tracing | Cấu hình correlation, sampling liên quan và baseline APM |
| Retention | Các nhóm cần giữ, thứ tự điều kiện và kết quả thử |
| Vận hành | Dashboard usage, owner và cách quay lại cấu hình trước |

Tất cả kết quả tiếp theo là giả định minh họa quy trình, không phản ánh một organization thật.

### 10.2. Ví dụ kết quả đánh giá

Đội đã xác nhận site/org, đã đối chiếu SDK và chạy được dữ liệu RUM cơ bản. Tuy nhiên, trạng thái sử dụng tính năng sau trial chưa được xác nhận; danh tính dùng để quản lý retention trong production cũng chưa được thử.

Kết luận phù hợp là:

- Đường RUM cơ bản đã có bằng chứng hoạt động trong phạm vi pilot.
- Migration sang mô hình retention mới còn hai điều kiện mở.
- Chưa áp dụng thay đổi sampling cho toàn bộ production.
- Tiếp tục hoàn thiện bằng chứng về quyền sử dụng và danh tính quản lý; giữ cấu hình đang vận hành trong thời gian đó.

Không gọi toàn bộ phương án là “không thể triển khai” khi phần cơ bản vẫn dùng được. Cũng không đánh dấu migration đã sẵn sàng chỉ vì một administrator nhìn thấy trang Retention Filters.

### 10.3. Hoàn tất phép thử khi các điều kiện đã rõ

Trong phạm vi được chọn, tạo sessions thử bình thường, lỗi và chậm; kiểm tra những sessions cần giữ xuất hiện như thiết kế. Mở replay đại diện nếu có, nối tới trace khi đó là yêu cầu bắt buộc, và đọc usage ở các chiều liên quan.

So với baseline trước thay đổi để tìm tác động ngoài dự kiến. Nếu RUM đạt mục tiêu nhưng APM ingest tăng vượt giả định, ghi điều kiện cần điều chỉnh; không chỉ nhìn kết quả retention rồi bỏ qua đường tracing được kết nối.

Kết quả cuối cùng phải giải thích được “sẵn sàng cho phạm vi nào”. Pilot trên một ứng dụng chưa chứng minh mọi ứng dụng mobile cũ hoặc mọi organization khác đã đủ điều kiện tương tự.

## 11. Ra quyết định và bàn giao triển khai

Dùng trạng thái nội bộ có ý nghĩa rõ ràng cho từng khả năng:

| Trạng thái | Ý nghĩa trong hồ sơ đánh giá |
| --- | --- |
| Đã xác minh | Có bằng chứng cho những điều kiện bắt buộc trong phạm vi đã ghi |
| Có điều kiện | Biết còn điều kiện cụ thể; có owner và cách hoàn tất trước khi phụ thuộc vào nó |
| Chưa xác minh | Chưa đủ thông tin hoặc chưa thử phần bắt buộc |
| Không phù hợp | Bằng chứng hiện tại cho thấy phương án không đáp ứng yêu cầu hoặc giới hạn của phạm vi đích |

Các nhãn trên do đội triển khai định nghĩa; không phải trạng thái mặc định của Datadog. Trạng thái chung nên dựa trên các yêu cầu bắt buộc, không dựa vào tỷ lệ số ô đã kiểm tra.

Nếu 9 điều kiện bổ sung đạt nhưng một điều kiện bắt buộc chưa đạt, không lấy “90% hoàn tất” làm lý do dựa vào khả năng đó cho production. Ngược lại, một phần bổ sung chưa khả dụng có thể được để ngoài rollout nếu phương án cơ bản vẫn đáp ứng mục tiêu đã thống nhất.

### 11.1. Hồ sơ quyết định ngắn, nhưng đủ để kiểm tra lại

Một bản bàn giao có thể theo mẫu:

```text
Mục tiêu quan sát và phạm vi triển khai:
Site / organization / môi trường:
Các khả năng bắt buộc:
Các khả năng bổ sung được đưa vào hoặc để lại:
Plan, trial hoặc điều kiện sử dụng đã xác nhận:
Thành phần và phiên bản đã chọn:
Danh tính và quyền đã thử:
Liên kết requirements, release notes và tài liệu đúng ngữ cảnh:
Kết quả pilot theo từng câu hỏi bắt buộc:
Baseline usage và tác động dự kiến khi mở rộng:
Điều kiện còn mở, owner và thời điểm cần hoàn tất:
Cách giám sát sau triển khai:
Cách khôi phục cấu hình nếu kết quả không đạt:
Kết luận: phạm vi nào sẵn sàng, phạm vi nào chưa:
Ngày đánh giá và điều kiện cần xem lại:
```

Không cần chép toàn bộ tài liệu vào hồ sơ. Giữ liên kết cùng kết luận ngắn, cấu hình có thể tái hiện và bằng chứng của phép thử quan trọng. Phân biệt rõ thông tin do tài liệu nêu, thông tin tài khoản xác nhận và suy luận từ kết quả pilot.

### 11.2. Xác định tiêu chí kiểm tra sau rollout

Một rollout đạt yêu cầu cần đồng thời xác nhận:

1. Telemetry đến đúng site/org với định danh cần thiết.
2. Những kịch bản lỗi hoặc chậm quan trọng có thể được điều tra.
3. Người trực và automation thực hiện được thao tác bằng danh tính đã chọn.
4. Sampling, retention và các liên kết giữa sản phẩm có hiệu lực như dự kiến.
5. Usage được theo dõi bằng đúng nguồn, đơn vị và phạm vi.
6. Các phần đã có điều kiện từ pilot được xử lý hoặc vẫn nằm ngoài phạm vi phụ thuộc.

Bằng chứng nên được lấy từ hệ thống sau rollout thay vì chỉ tái sử dụng ảnh demo. Nếu không đạt, dùng thông tin đã ghi để xác định thay đổi cần điều chỉnh hoặc khôi phục.

### 11.3. Khi nào cần đánh giá lại?

Không cần rà soát mọi thứ từ đầu sau mỗi thay đổi nhỏ. Xác định các tác nhân có thể làm kết luận cũ mất hiệu lực:

- Chuyển site, organization hoặc cách phân chia môi trường.
- Đổi plan, kết thúc trial hoặc thay điều kiện sử dụng.
- Nâng Agent, SDK, tracer, runtime, provider hoặc module.
- Tính năng chuyển giai đoạn phát hành, API/field bị deprecate hoặc quyền bắt đầu được enforce.
- Thay danh tính vận hành, scopes hoặc hạn chế truy cập tài nguyên.
- Đổi sampling, retention, routing hoặc kết nối sang một sản phẩm khác.
- Mở rộng tải hay số nguồn dữ liệu khiến giả định volume cũ không còn phù hợp.

Gắn owner với các tác nhân này. Ví dụ đội nền tảng theo dõi nâng Agent, đội ứng dụng theo dõi SDK/runtime, người quản trị tài khoản theo dõi plan/trial. Kết luận có thể được cập nhật theo phần thay đổi thay vì để toàn bộ hồ sơ nhanh chóng trở nên cũ.

## 12. Bài thực hành

Chọn một khả năng dự định dùng trong Datadog: một đường điều tra APM–Logs, một loại retention, một integration hoặc một tài nguyên quản lý qua Terraform. Nếu chưa có tài khoản, thực hành phần tài liệu và đánh dấu các điều kiện tài khoản là chưa xác minh.

### 12.1. Lập bảng đánh giá một trang

1. Viết một tình huống lỗi hoặc độ trễ mà khả năng đó phải giúp điều tra.
2. Xác định tính năng bắt buộc và phần bổ sung.
3. Ghi site, org và nền tảng đích; không giả định từ ví dụ công khai.
4. Mở tài liệu chính thức, chọn site/tab phù hợp và lấy requirements.
5. Đối chiếu plan hoặc trạng thái trial nếu có thông tin; phần chưa có giữ nguyên là chưa xác minh.
6. Ghi phiên bản thành phần thực tế và release dự kiến dùng.
7. Liệt kê thao tác của người trực và automation để kiểm tra quyền.
8. Thiết kế phép thử nhỏ chứng minh được đường dữ liệu và đường điều tra.
9. Chọn chiều usage cần theo dõi khi mở rộng.
10. Kết luận phạm vi sẵn sàng, điều kiện còn mở và owner xử lý.

Không cần bật trial, đổi gói hoặc triển khai production để hoàn thành phần đánh giá tài liệu. Nếu có môi trường thử được phép, bổ sung kết quả thực nghiệm vào đúng các ô tương ứng.

### 12.2. Câu hỏi tự kiểm tra kết quả

Một người khác đọc hồ sơ cần trả lời được:

- Tài liệu đang nói về đúng site, nền tảng và phiên bản chưa?
- Quyền sử dụng đã được xác nhận hay chỉ đang dựa vào trial/demo?
- Phiên bản được chọn có thể tái hiện từ gói triển khai không?
- Cấu hình và phép thử dùng đúng danh tính sẽ vận hành chưa?
- Điều gì đã được chứng minh bằng dữ liệu thật, điều gì vẫn là giả định?
- Khi điều kiện thay đổi, ai biết cần kiểm tra lại phần nào?

Kết quả tốt là một quyết định có phạm vi và bằng chứng rõ ràng. Nó giúp đội triển khai biết có thể sử dụng khả năng nào ngay, cần hoàn tất điều kiện nào trước, và sẽ theo dõi hiệu quả cùng usage ra sao khi hệ thống đi vào vận hành.