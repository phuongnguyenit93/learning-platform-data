# Loại bỏ component không cần thiết

Một hệ thống quản lý đơn hàng có API chính phục vụ khách hàng, nhưng vẫn chạy một bảng điều khiển quản trị cũ, một worker gửi email không còn được sử dụng và một công cụ chẩn đoán có thể gọi qua mạng. Dù các thành phần này hiếm khi được truy cập, chúng vẫn có thể chứa thư viện lỗi thời, secret, endpoint hoặc quyền truy cập dữ liệu. Kẻ tấn công không cần sử dụng chúng đúng mục đích; chỉ cần tìm được một đường vào còn mở.

**Loại bỏ component không cần thiết** là một kỹ thuật cốt lõi của **attack surface reduction (giảm bề mặt tấn công)**: xác định những thành phần không còn phục vụ nhu cầu đã được chấp thuận, sau đó gỡ bỏ chúng cùng các khả năng truy cập, quyền và phụ thuộc liên quan. Khi một khả năng nguy hiểm thực sự không còn tồn tại trong môi trường, không còn cần duy trì biện pháp bảo vệ riêng cho chính khả năng đó.

Trong học phần *Secure Design Principles*, kỹ thuật này kết hợp với **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **xử lý lỗi theo hướng bảo vệ hệ thống**, **xác định ranh giới tin cậy** và **đánh giá quyết định kiến trúc trước khi triển khai**. Mục tiêu không phải xóa càng nhiều càng tốt, mà là giữ lại **đúng các khả năng cần thiết** với phạm vi vận hành và rủi ro có thể kiểm soát.

## 1. Attack surface và component là gì?

**Attack surface (bề mặt tấn công)** là tập hợp các điểm, đường đi, chức năng, dữ liệu và khả năng mà một đối tượng có thể tương tác hoặc khai thác nhằm gây ra tác động không mong muốn cho hệ thống.

Trong thực tế, một thành phần có thể làm tăng bề mặt tấn công qua nhiều chiều:

- **Điểm vào:** endpoint HTTP, cổng mạng, giao diện quản trị, giao thức điều khiển, webhooks, message queue.
- **Khả năng thực thi:** API chạy lệnh, bộ xử lý tệp, plugin, shell, thư viện native, mã bên thứ ba.
- **Quyền truy cập:** identity, credential, token, quyền đọc/ghi/xóa dữ liệu, đặc quyền hệ điều hành hoặc IAM.
- **Đường dữ liệu:** tích hợp đối tác, job nền, cache, search index, bản sao, backup và khả năng xuất dữ liệu.
- **Phụ thuộc:** runtime package, thư viện, image, dịch vụ ngoài và cơ chế cập nhật có thể bị khai thác khi xảy ra lỗi.

**Component (thành phần)** có thể là một service, module ứng dụng, API, worker, plugin, dependency, container, host, cổng mạng hoặc tài nguyên hạ tầng. Để đánh giá, cần định nghĩa **đơn vị đang được xem xét** và **khả năng thành phần đó mang lại**. Xóa một thư viện không còn được gọi khác với xóa một service vẫn là nguồn xác thực dùng chung.

### Attack surface không chỉ là số lượng endpoint

Ví dụ hệ thống A có 100 endpoint đọc tài liệu công khai; hệ thống B có 10 endpoint, trong đó một endpoint cho phép thực thi lệnh quản trị từ Internet. Hệ thống B có ít endpoint hơn nhưng vẫn có thể có rủi ro lớn hơn.

Khi chọn thành phần cần loại bỏ, cần xem **khả năng tiếp cận, quyền, độ nhạy dữ liệu, kiểu đầu vào, mức độ độc lập và hậu quả khi bị khai thác**. Số lượng component là một tín hiệu kiểm kê, không phải thước đo an toàn đầy đủ.

## 2. Tại sao “không dùng” vẫn có thể nguy hiểm?

Một đường xử lý chưa từng được người dùng bấm vào trong vài tháng vẫn có thể hoạt động:

1. Một route cũ vẫn được đăng ký trong web server, dù menu giao diện đã bỏ.
2. Cổng debug vẫn lắng nghe trên interface mạng và được mở bởi security group.
3. Thư viện hoặc plugin cũ vẫn được đóng gói và có thể được tải lúc chạy.
4. Worker đã ngừng nhận tác vụ thường ngày nhưng vẫn có credential đọc dữ liệu.
5. Tài khoản tích hợp không còn trong luồng nghiệp vụ nhưng chưa bị thu hồi token.
6. Bản triển khai cũ, replica, môi trường staging hoặc một tenant ít dùng vẫn giữ service.
7. Một cron job chỉ chạy theo tháng/quý nên quan sát ngắn hạn cho thấy “không được sử dụng”.

Mọi component chạy được đều tạo ra một **nghĩa vụ vận hành**: cập nhật, giám sát, phân quyền, rà soát cấu hình, kiểm thử và xử lý sự cố. Component không cần thiết có thể trở thành điểm yếu lâu dài vì ít người chịu trách nhiệm bảo trì.

Tuy nhiên, **không có traffic không đồng nghĩa an toàn để xóa**. Một endpoint phục vụ phục hồi thảm họa, webhook theo mùa hoặc công việc tuân thủ định kỳ vẫn có thể thiết yếu. Quyết định xóa cần xác minh mục đích, phụ thuộc và tiêu chí vận hành.

## 3. Phân biệt xóa, tắt, cô lập và giảm quyền

Không phải lúc nào cũng có thể xóa ngay một component. Các biện pháp có mức tác dụng khác nhau:

| Biện pháp | Điều thay đổi | Rủi ro còn lại | Khi nào phù hợp |
| --- | --- | --- | --- |
| **Xóa hoàn toàn** | Bỏ code/artefact, deployment, endpoint, quyền và đường phụ thuộc của component | Sai sót trong gỡ bỏ, dữ liệu hoặc credential còn sót | Chức năng đã hết nhu cầu và phụ thuộc đã xử lý |
| **Không đóng gói** | Bỏ module/package khỏi bản phát hành hoặc runtime image | Có thể còn ở pipeline khác hoặc môi trường khác | Công cụ chỉ dùng phát triển, không cần trên production |
| **Tắt tính năng** | Giữ code nhưng vô hiệu hóa activation/route theo cấu hình | Sai cấu hình có thể bật lại; dependency vẫn tồn tại | Giai đoạn chuyển đổi hoặc nhu cầu có thể quay lại có kiểm soát |
| **Cô lập** | Chỉ cho phép truy cập từ mạng/danh tính riêng, sandbox | Component vẫn chạy và vẫn có thể bị khai thác trong vùng được phép | Cần giữ chức năng nhưng không cần công khai |
| **Giảm đặc quyền** | Giảm quyền DB/IAM, secret hoặc khả năng chạy lệnh | Lỗ hổng code vẫn còn; hậu quả có thể nhỏ hơn | Component còn cần cho nghiệp vụ |
| **Thay thế** | Dùng một cơ chế được kiểm soát để bỏ đường nguy hiểm cũ | Rủi ro của cơ chế mới và giai đoạn chuyển đổi | Chức năng vẫn cần nhưng implementation cũ tạo bề mặt lớn |

**Xóa có phạm vi** thường giảm bề mặt tấn công mạnh hơn việc chỉ chặn traffic. Nhưng khi chưa chắc component có thể xóa, việc cô lập, giảm quyền và lập kế hoạch gỡ bỏ giúp giảm rủi ro trong giai đoạn chuyển tiếp.

Ví dụ, gỡ biểu tượng của trang admin khỏi UI **không làm route admin biến mất**. Thậm chí khóa route qua gateway cũng chưa có nghĩa service nội bộ không thể truy cập route đó. Cần kiểm tra từ **khả năng ở runtime đến toàn bộ đường gọi**.

## 4. Kiểm kê thành phần và xác định chủ sở hữu

Để loại bỏ đúng component, trước hết phải biết nó **đang tồn tại ở đâu và ai chịu trách nhiệm**.

Một bảng kiểm kê tối thiểu:

| Thuộc tính | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Định danh | Tên component và artefact/deployment liên quan | `legacy-report-worker` |
| Loại | Service, route, package, agent, plugin, datastore, job | Worker theo lịch |
| Mục đích | Nhu cầu nghiệp vụ/kỹ thuật được phê duyệt | Gửi báo cáo cũ |
| Chủ sở hữu | Người/nhóm có thẩm quyền quyết định vòng đời | Đội báo cáo |
| Môi trường và phạm vi | Production, staging, tenant, region, host | Production, vùng A |
| Điểm vào/ra | API, queue, port, webhook, DNS, tích hợp | Queue `report.generate` |
| Danh tính và quyền | Service account, secret, DB/IAM, mạng | Đọc bảng báo cáo, ghi bucket |
| Dữ liệu sử dụng | Độ nhạy, chủ sở hữu, vòng đời | Dữ liệu khách hàng |
| Phụ thuộc | Caller, cron, batch, thư viện, hệ thống ngoài | Job theo quý |
| Bằng chứng sử dụng | Log, metric, inventory triển khai, người xác nhận | 0 call trong 90 ngày, chạy theo quý |
| Kế hoạch vòng đời | Giữ, thay thế, tắt, xóa; thời hạn quyết định | Tắt sau migration |

Không nên dựa vào một nguồn kiểm kê duy nhất. Đối chiếu **mã nguồn, manifest triển khai, runtime process, container image, cấu hình mạng, service registry, lịch job, cloud inventory và telemetry**. Với hệ thống động, còn phải xét plugin tải khi chạy và feature flag chỉ bật cho một số tenant.

### Sơ đồ ranh giới cần kiểm kê

```mermaid
flowchart LR
    U[Người dùng / đối tác] --> G[Gateway / Edge]
    G --> A[Service chính]
    G -.-> L[Legacy admin API]
    A --> Q[Queue]
    Q --> W[Worker cũ]
    A --> D[(Database)]
    L --> D
    W --> D
    W --> O[Object storage]
    W --> X[Đối tác ngoài]
```

Những đường gạch chấm thể hiện một đường vào cần xác minh còn hoạt động hay không. Mục tiêu của kiểm kê là thấy rằng xóa `legacy admin API` hoặc `worker` có thể đòi xử lý **route, queue, credential, bucket, dependency và caller** cùng lúc, không chỉ xóa một thư mục mã nguồn.

## 5. Tìm ứng viên loại bỏ bằng cách nào?

Một component có thể là ứng viên khi:

- Không còn mục đích nghiệp vụ, không có chủ sở hữu hoặc chỉ tồn tại vì thử nghiệm đã kết thúc.
- Chức năng đã được thay bằng API/service khác và mọi caller hợp lệ đã chuyển sang.
- Có khả năng nguy hiểm không cần thiết như debug endpoint, shell, remote management, upload định dạng hiếm, plugin tùy ý.
- Package hoặc module được đóng gói nhưng không có đường dùng hợp lệ trong phạm vi production.
- Service chỉ phục vụ một giao thức/phiên bản cũ đã được khách hàng ngừng sử dụng.
- Image chứa công cụ build, bộ gỡ lỗi hoặc dependency dev mà runtime không cần.
- Tài khoản, token hoặc secret thuộc tích hợp đã đóng nhưng còn hiệu lực.
- Một datastore tạm thời giữ bản sao dữ liệu không còn yêu cầu lưu trữ.

Phân biệt **“có vẻ không dùng”** với **“đã có bằng chứng không cần”**. Các câu hỏi trước khi quyết định:

1. Ai xác nhận nghiệp vụ và ai chịu trách nhiệm vận hành?
2. Component có thể được gọi bởi timer, webhook, sự kiện, tenant ít hoạt động, tác vụ khẩn cấp hoặc quy trình khôi phục không?
3. Có caller nào không được đo bởi metric chính, ví dụ client cũ, ứng dụng đối tác, script quản trị hoặc job trực tiếp?
4. Dữ liệu/trạng thái mà component sở hữu có phải di chuyển, lưu giữ theo chính sách hay tiêu hủy an toàn không?
5. Có thành phần bảo mật nào phụ thuộc vào nó (xác thực, audit, backup, giám sát, cấp secret, phê duyệt) không?
6. Sau khi xóa, chức năng cần thiết có chuyển sang đường ít an toàn hơn không?

**Không nên xóa một thành phần chỉ vì số lượng lỗ hổng của nó nhiều** nếu nó đang là lớp bảo vệ bắt buộc. Ví dụ, bỏ hệ thống xác thực hoặc ghi audit mà chưa có phương án thay thế có thể **làm tăng rủi ro tổng thể**.

## 6. Ví dụ 1: loại bỏ API quản trị cũ

Giả sử ứng dụng có hai cơ chế quản trị:

- Admin Console mới dùng xác thực mạnh, phân quyền theo tài nguyên, audit và cơ chế phê duyệt.
- `/internal/admin-legacy` từ phiên bản trước, có chức năng xuất toàn bộ dữ liệu và chạy thao tác bảo trì. Giao diện đã bị bỏ nhưng service vẫn đăng ký route.

Một giải pháp tạm thời có thể là hạn chế route ở gateway. Tuy nhiên, đường truy cập trực tiếp qua mạng nội bộ hoặc quyền runtime vẫn có thể tồn tại. Nếu chức năng cũ đã được thay thế đầy đủ, cần **gỡ bỏ khả năng thực thi**.

### Thiết kế trước và sau

```mermaid
flowchart LR
    subgraph Before[Trước]
      I1[Client / mạng nội bộ] --> G1[Gateway]
      G1 --> N1[Admin Console mới]
      G1 --> O1[Admin API cũ]
      O1 --> D1[(Database)]
      N1 --> D1
    end
    subgraph After[Sau]
      I2[Client được phép] --> G2[Gateway]
      G2 --> N2[Admin Console mới]
      N2 --> D2[(Database quyền giới hạn)]
    end
```

Sơ đồ sau chỉ là mục tiêu logic. Cần xác minh không còn component cũ ở **bản build, container image, cấu hình routing, ingress, host, registry và điểm gọi nội bộ**.

### Những việc phải thay đổi cùng nhau

1. Xác nhận tác vụ quản trị nào trước đây dùng API cũ; bảo đảm chúng đã có cách xử lý được phê duyệt ở API mới.
2. Ghi nhận mức sử dụng theo route và theo danh tính, đối chiếu với chủ sở hữu và lịch tác vụ. Không dùng mỗi metric “0 request” để kết luận.
3. Chuyển caller và tài liệu vận hành sang API được hỗ trợ; thông báo ngừng giao thức khi cần.
4. Gỡ đăng ký route/handler và mã tạo khả năng quản trị cũ khỏi bản phát hành production.
5. Xóa rule gateway, DNS, load balancer, firewall exception và service discovery không còn cần.
6. Thu hồi service account, API key, DB role hoặc token chỉ phục vụ component cũ; hạn chế các quyền được chia sẻ nếu không thể thu hồi ngay.
7. Xóa package/runtime dependency không còn dùng sau khi đã xác nhận dependency graph.
8. Kiểm tra lại cả đường gọi trực tiếp và đường qua gateway; endpoint cũ phải **không còn thực thi được chức năng**, trong khi chức năng quản trị hợp lệ vẫn hoạt động.

**Lưu ý:** trả `404` từ một handler “disabled” có thể là giai đoạn chuyển đổi, nhưng không chứng minh code và các quyền cũ đã bị loại bỏ. Nếu handler, credential và deployment cũ vẫn tồn tại, nghĩa vụ bảo mật vẫn còn.

## 7. Ví dụ 2: image runtime chứa công cụ không cần thiết

Một ứng dụng web chỉ cần chạy mã JavaScript đã biên dịch, nhưng container production lại chứa toàn bộ compiler, test runner, công cụ tải mã nguồn và thư viện chỉ dùng ở bước build. Chúng làm image lớn hơn, tăng số package phải cập nhật và có thể tạo thêm khả năng cho kẻ tấn công sau khi tiến trình bị chiếm quyền.

Thiết kế thường dùng **tách giai đoạn build và runtime**:

```dockerfile
# Ví dụ cấu trúc multi-stage, cần điều chỉnh theo ứng dụng thật.
FROM node:22-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM node:22-alpine AS runtime
WORKDIR /app
ENV NODE_ENV=production
COPY package*.json ./
RUN npm ci --omit=dev
COPY --from=build /app/dist ./dist
USER node
CMD ["node", "dist/server.js"]
```

**Ý nghĩa bảo mật** của cách tách trên:

- Chỉ đưa output cần chạy và dependency production vào runtime.
- Không tự sao chép source, test, cache, credential build hoặc công cụ phát triển sang image cuối.
- Chạy bằng user không có đặc quyền root mặc định, nếu ứng dụng có thể hoạt động với quyền đó.
- Có thể tiếp tục thu hẹp base image và file hệ thống theo nhu cầu thực tế.

**Giới hạn của ví dụ:** đây là Dockerfile mang tính minh họa, chưa chứng minh production image an toàn. Cần kiểm tra `dist`, thư viện native, cấu hình, CA certificates, chạy được với quyền non-root, nguồn base image và tính tái lập. Trong bản build thực tế, cần pin phiên bản/image digest thích hợp, quản lý cập nhật dependency và quét artefact cuối cùng. Không xóa tùy tiện các package hệ thống đang cần cho TLS, timezone hoặc xử lý tệp.

Cũng không nên coi việc xóa package khỏi image là đủ nếu production vẫn mount công cụ/secret vào container hoặc cho container đặc quyền host quá rộng. **Component runtime** phải được đánh giá cùng quyền và môi trường.

## 8. Ví dụ 3: ngừng worker và tích hợp bên ngoài

Một worker tạo báo cáo mỗi tuần đã được thay bằng dịch vụ mới, nhưng phiên bản cũ vẫn có cron, queue consumer, API key của đối tác, quyền đọc dữ liệu và bucket xuất kết quả.

Xóa file mã nguồn của worker không tự xóa:

- Lịch chạy trong orchestrator hoặc scheduler.
- Consumer đang hoạt động ở môi trường khác.
- Queue, dead-letter queue hoặc các message chưa xử lý.
- Secret và access token còn hiệu lực ở đối tác.
- Quyền DB và object storage.
- Dữ liệu xuất trước đây có yêu cầu lưu giữ/xóa.
- Dashboard, alert hoặc automation liên quan.

Trình tự cần dựa trên tính nhất quán của công việc:

```text
Xác minh dịch vụ thay thế đáp ứng nhiệm vụ
    ↓
Kiểm kê producer, consumer, cron và message đang chờ
    ↓
Ngừng phát sinh công việc mới vào worker cũ
    ↓
Cho công việc đang chạy hoàn tất / chuyển giao / hủy có kiểm soát
    ↓
Tắt consumer, xác nhận không còn job cần chạy
    ↓
Gỡ deployment và đường kết nối cũ
    ↓
Thu hồi credential, quyền truy cập và xử lý dữ liệu tồn dư
    ↓
Xác minh đường mới, giám sát lỗi và đóng decommission
```

Nếu message chứa giao dịch có tác dụng phụ, cần lưu ý **idempotency**, replay, trạng thái xử lý và đối soát trước khi dọn queue. Xóa queue khi còn tác vụ cần xử lý có thể gây mất dữ liệu hoặc làm sai kết quả nghiệp vụ. Ngược lại, giữ consumer cũ vô thời hạn có thể tạo một đường ghi ngoài chính sách mới.

## 9. Component nào không nên xóa chỉ vì “ít được gọi”?

Một số thành phần hoạt động hiếm nhưng mang tính sống còn:

| Thành phần | Vì sao ít được sử dụng? | Điều phải xác minh trước khi gỡ |
| --- | --- | --- |
| Công cụ khôi phục dữ liệu | Chỉ dùng khi sự cố | Quy trình DR/restore thay thế đã có và đã được kiểm thử? |
| Tác vụ đối soát cuối kỳ | Chạy theo tháng/quý | Lịch tài chính, bằng chứng nghiệp vụ, dữ liệu chưa đối soát |
| Cơ chế thu hồi khóa hoặc credential | Chỉ dùng khi luân phiên/khẩn cấp | Khả năng thu hồi bí mật sau sự cố còn hoạt động? |
| Hệ thống audit | Người dùng cuối không gọi trực tiếp | Luồng sự kiện pháp lý/điều tra đã có phương án tương đương? |
| Công cụ triển khai khẩn cấp | Hiếm khi chạy | Có quy trình phục hồi được phê duyệt, giới hạn quyền và audit? |
| Endpoint callback đối tác | Đối tác gọi theo sự kiện | Hợp đồng, đích callback, trạng thái tích hợp và kế hoạch chuyển đổi |
| Bộ chuyển đổi dữ liệu lịch sử | Chỉ dùng trong migration | Dữ liệu cũ đã xử lý hoàn tất và yêu cầu lưu giữ còn không? |

Loại bỏ một cơ chế phục hồi hoặc kiểm toán có thể làm tăng rủi ro **tính sẵn sàng, toàn vẹn hoặc khả năng điều tra**. Trong đánh giá kiến trúc, phải nhìn **ảnh hưởng đến toàn bộ hệ thống**, không chỉ số component giảm đi.

## 10. Quy trình decommission an toàn trước khi triển khai thay đổi

Một quy trình gỡ bỏ cần đủ rõ để có thể review, thử nghiệm và khôi phục nếu phát hiện phụ thuộc bỏ sót.

### Bước 1 — Xác định phạm vi và bất biến

Ghi rõ component nào được loại bỏ, vì sao không còn cần và **những chức năng nào phải tiếp tục hoạt động**.

Ví dụ:

> Gỡ `legacy-export-worker` khỏi production; báo cáo mới chạy qua `report-service`; không mất job hợp lệ đang chờ, không còn service account của worker cũ có quyền đọc kho dữ liệu và không còn endpoint dùng worker cũ.

Nêu ranh giới áp dụng: môi trường, region, tenant, phiên bản API và đường dữ liệu. Không tuyên bố “đã xóa toàn hệ thống” khi staging hoặc vùng dự phòng vẫn còn chạy.

### Bước 2 — Lập dependency map theo chiều vào và ra

**Inbound dependency:** ai gọi component? Người dùng, API, webhook, cron, queue, automation, CLI, đối tác, job phục hồi?

**Outbound dependency:** component gọi đâu? Database, object storage, cache, secret manager, IAM, đối tác ngoài, mạng nội bộ?

**Hidden dependency:** feature flag, reflection/dynamic import, plugin loader, cấu hình runtime, job hiếm khi chạy, client cũ, script vận hành hoặc thứ tự khởi động?

Có thể dùng sơ đồ:

```mermaid
flowchart TD
    C[Caller và lịch chạy] --> L[Component dự kiến xóa]
    L --> S[(Kho dữ liệu/trạng thái)]
    L --> I[Identity và secret]
    L --> Q[Queue / các event]
    L --> E[Endpoint / đối tác]
    L --> M[Metric, alert, audit]
    R[Component thay thế] -.-> S
```

Người review cần biết **đường nào được di chuyển, đường nào bị chặn và dữ liệu/quyền nào được thu hồi**.

### Bước 3 — Đánh giá tác động và lựa chọn phương án

Đặt cạnh nhau các lựa chọn: giữ và bảo trì, cô lập, giảm quyền, thay bằng service khác hoặc xóa. Đánh giá theo:

- Mục đích nghiệp vụ còn giá trị?
- Tác động tới bảo mật (điểm vào, quyền, dependency, dữ liệu)?
- Khả năng gián đoạn và khôi phục?
- Chi phí duy trì so với chi phí chuyển đổi?
- Khả năng kiểm thử, giám sát và chủ sở hữu?
- Nghĩa vụ lưu giữ dữ liệu, audit, hợp đồng và vận hành?

Với thành phần không có mục đích hợp lệ, thường ưu tiên gỡ bỏ khi đã đủ bằng chứng. Với thành phần cần thiết nhưng quá rộng quyền, **thu hẹp phạm vi** có thể tốt hơn xóa.

### Bước 4 — Chuẩn bị thay đổi có thể kiểm soát

Tạo một ADR hoặc kế hoạch decommission ghi rõ:

1. Thành phần và phiên bản/môi trường phải gỡ.
2. Chủ sở hữu và lý do xóa.
3. Bằng chứng không còn phụ thuộc hợp lệ.
4. Những thay đổi ở code, build, deployment, ingress, IAM, secrets, data và tích hợp.
5. Kế hoạch chuyển caller, xử lý message và di chuyển dữ liệu.
6. Điểm kiểm tra, dấu hiệu phải dừng và chiến lược phục hồi.
7. Bài test/metric chứng minh chức năng thay thế và trạng thái sau gỡ.

Rollback cần được thiết kế thực tế: **có thể phục hồi chức năng hợp lệ nhưng không mở lại bề mặt nguy hiểm một cách vô điều kiện**. Ví dụ nếu token cũ đã thu hồi, rollback code có thể cần cấp credential mới với quyền hạn chế sau kiểm tra, thay vì giữ secret cũ tồn tại.

### Bước 5 — Thực hiện theo thứ tự phù hợp phụ thuộc

Một chuỗi thường gặp là:

- Triển khai đường thay thế và kiểm tra tương thích.
- Chuyển caller, cấu hình mới và tài liệu vận hành.
- Ngừng nhận công việc mới ở component cũ, xử lý trạng thái đang chờ.
- Chặn đường sử dụng không hợp lệ và xóa route/feature/API cũ.
- Gỡ deployment/artefact/package khỏi runtime, xóa hạ tầng không dùng.
- Thu hồi IAM role, token, secret, network rule, webhook và tích hợp độc quyền cho component cũ.
- Xử lý dữ liệu tồn dư theo chính sách; cập nhật sơ đồ và tài liệu liên quan.
- Theo dõi tín hiệu sau gỡ, xác minh lại khả năng tiếp cận và quyền.

Thứ tự cụ thể phải theo mô hình hệ thống: có thể tạm chặn public ingress trước nếu đang có nguy cơ khai thác, nhưng không xóa dữ liệu/trạng thái một cách vội vàng khi chưa xác định được tác động.

### Bước 6 — Đánh giá rủi ro còn lại

Sau khi xóa, có thể vẫn còn **điểm tương đương**: một endpoint mới có khả năng nguy hiểm giống endpoint cũ, một credential còn quyền rộng hoặc package vẫn nằm trong image khác. Gỡ component chỉ có ý nghĩa khi khả năng tấn công được loại bỏ hoặc hạn chế ở **toàn bộ phạm vi đã công bố**.

## 11. Kiểm thử: chứng minh thành phần thực sự không còn hoạt động

Một kiểm tra tốt gồm cả **negative evidence** (không thể sử dụng đường cũ) và **positive evidence** (chức năng cần thiết vẫn chạy bình thường).

| Lớp kiểm tra | Kiểm tra cần thực hiện | Bằng chứng mong đợi |
| --- | --- | --- |
| Source/build | Route, module, package, artefact có còn đi vào bản build không? | Build graph và image thực tế không còn component cũ |
| Runtime | Process, container, cron, queue consumer có còn chạy? | Runtime inventory không còn phiên bản/instance cũ |
| Network | Cổng, ingress, DNS, service discovery, ACL có còn đường đến? | Đường cũ không còn truy cập khả năng đã loại bỏ |
| API | Client cũ gọi route đã xóa thì sao? | Không thực hiện hành động cũ; trả lỗi phù hợp |
| IAM/secret | Credential của component cũ còn hiệu lực? | Đã thu hồi/giới hạn và có log thay đổi |
| Data/storage | Bảng, bucket, object, queue cũ đã xử lý đúng vòng đời? | Không còn dữ liệu tồn dư ngoài yêu cầu; chức năng phục hồi vẫn khả dụng |
| Nghiệp vụ | Caller mới, batch, đối tác, mùa vụ có hoạt động không? | Kiểm thử tích hợp và xác nhận chủ sở hữu |
| Quan sát | Có lỗi mới, queue backlog, request tới endpoint cũ? | Metric và alert phát hiện regression/bypass |
| Bảo mật | Có đường khác mang khả năng nguy hiểm tương tự? | Threat model và kiểm tra cấu hình sau thay đổi được cập nhật |

### Tiêu chí chấp nhận mẫu

```gherkin
Scenario: Endpoint quản trị cũ không còn khả năng thực thi
  Given legacy admin API đã được loại bỏ khỏi bản phát hành production
  When một client thử gọi endpoint cũ qua gateway hoặc đường nội bộ
  Then không có thao tác quản trị cũ nào được thực hiện
  And các sự kiện truy cập bất thường được ghi nhận theo chính sách

Scenario: Credential của worker cũ đã thu hồi
  Given worker báo cáo cũ đã được decommission
  When credential trước đây của worker được thử với API dữ liệu
  Then hệ thống từ chối
  And các service hợp lệ khác vẫn thực hiện được nhiệm vụ của mình

Scenario: Chức năng thay thế vẫn hoạt động
  Given tất cả caller hợp lệ đã được chuyển sang service báo cáo mới
  When đến lịch tạo báo cáo tuần hoặc có yêu cầu hợp lệ
  Then hệ thống tạo báo cáo đúng dữ liệu và quyền
  And không có job hợp lệ bị mất hoặc chạy trùng do chuyển đổi

Scenario: Không còn công cụ build trong image cuối
  Given image production được tạo qua pipeline mới
  When kiểm tra danh mục package và file bên trong image đã xuất bản
  Then các công cụ chỉ dành cho phát triển không nằm trong phạm vi runtime
  And ứng dụng vẫn khởi động, xử lý request và TLS bình thường
```

**Lưu ý:** một cuộc quét mạng không thấy cổng mở chưa đủ để khẳng định component đã bị xóa; cổng có thể chỉ không truy cập được từ vị trí quét. Cần kết hợp chứng cứ từ mã, image, hạ tầng, IAM và thử nghiệm đúng các ranh giới tin cậy.

## 12. Đánh đổi và những lỗi triển khai phổ biến

### 12.1. Chỉ xóa code mà để lại quyền

Một IAM role, API key hoặc credential cũ vẫn tồn tại sau khi service bị gỡ. Kẻ tấn công có thể dùng nó qua đường khác. Cần rà soát quyền thuộc riêng component và quyền được chia sẻ; sau đó thu hồi hoặc thu hẹp phù hợp.

### 12.2. Chỉ đóng endpoint ở edge

Ingress không còn trỏ tới endpoint, nhưng service có thể được gọi qua mạng nội bộ, queue hoặc cổng debug. Cần xác minh đường trực tiếp, loại bỏ deployment/route và giới hạn network policy.

### 12.3. Tin tuyệt đối vào số liệu sử dụng ngắn hạn

Không thấy request trong 30 ngày nhưng job chỉ chạy mỗi quý, hoặc client đối tác hiếm khi gửi webhook. Cần đối chiếu lịch nghiệp vụ, hợp đồng, các client và chủ sở hữu, không suy luận từ thống kê một chiều.

### 12.4. Gỡ dependency mà không xét tính năng động

Static analysis không phát hiện mọi dynamic import, reflection, native plugin hoặc thư viện tùy tenant. Cần kiểm tra test tích hợp, cấu hình triển khai và các luồng runtime có liên quan.

### 12.5. Gỡ lớp bảo vệ để “đơn giản hóa”

Bỏ auth proxy, audit trail, backup hoặc secret rotation vì ít người dùng sẽ tạo khoảng trống bảo mật hoặc khả năng phục hồi. Nên **thay bằng phương án được kiểm chứng** trước khi loại bỏ nếu component đang đóng vai trò bảo vệ bắt buộc.

### 12.6. Dữ liệu tồn dư và tài nguyên bị quên

Một object storage bucket cũ vẫn công khai; log chứa token; DNS trỏ đến địa chỉ đã giải phóng có thể gây nguy cơ tiếp quản subdomain nếu cấu hình tồn dư. Cần xử lý toàn bộ artefact, dữ liệu, DNS, credential và chính sách lưu giữ sau decommission.

### 12.7. Thay bằng component khác nhưng quyền vẫn quá rộng

Service mới có ít endpoint hơn nhưng dùng credential admin và một API xuất dữ liệu toàn cục. Diện tích code có thể giảm mà rủi ro vẫn cao. Đánh giá **khả năng thực tế của đường mới**, không chỉ tên hoặc số lượng service.

### 12.8. Xóa vội làm gián đoạn an toàn hệ thống

Gỡ worker xử lý tác vụ đang chờ, xóa backup chưa được thay thế hoặc thu hồi credential dùng chung khiến các chức năng hợp lệ ngừng hoạt động. Cần xác minh dependency, phân tách danh tính và chuẩn bị lộ trình có kiểm soát.

## 13. Đo lường sau khi giảm bề mặt tấn công

Không nên đặt mục tiêu đơn giản “giảm 50% số package” nếu không gắn với rủi ro và chức năng. Có thể theo dõi:

| Chỉ báo | Diễn giải | Giới hạn |
| --- | --- | --- |
| Số endpoint, cổng và service public còn hoạt động | Mức độ tiếp cận bên ngoài | Một endpoint có đặc quyền lớn vẫn nguy hiểm |
| Số service, package và image đang được duy trì | Khối lượng bảo trì và rủi ro phụ thuộc | Ít component chưa chắc ít lỗ hổng |
| Số credential và quyền không còn chủ sở hữu | Bề mặt truy cập tồn dư | Cần kiểm tra quyền thực tế và các đường cấp lại |
| Số component cũ bị decommission có xác minh | Tiến độ thu hẹp bề mặt | Phải kiểm tra khả năng cũ không tái xuất hiện |
| Các đường độc lập đến dữ liệu nhạy cảm | Mức độ cô lập dữ liệu và giới hạn caller | Cần mô hình luồng dữ liệu chính xác |
| Tình trạng kiểm thử khôi phục và nghiệp vụ | Chất lượng chuyển đổi | Bài test có thể chưa bao phủ tác vụ hiếm |
| Lỗ hổng/runtime dependency trong artefact cuối | Phần rủi ro còn lại của chuỗi cung ứng | Scanner không tìm được tất cả lỗi hoặc đường khai thác |

Một kết luận có kiểm chứng nên cụ thể: **“Đã xóa legacy admin API ở tất cả bản triển khai production, đóng ingress, thu hồi credential riêng, kiểm tra không còn caller hợp lệ và xác nhận chức năng tương ứng hoạt động trên Admin Console mới.”** Kết luận này mạnh hơn câu “hệ thống đã an toàn tuyệt đối”.

## 14. Tình huống thực hành

### Tình huống A — Debug endpoint

Service production có endpoint `/debug/exec` không hiển thị trong giao diện. Developer đề xuất chỉ thêm kiểm tra IP nội bộ.

*Gợi ý:* hỏi chức năng có thực sự cần ở production không. Nếu không, loại bỏ đường thực thi khỏi build và runtime; gỡ endpoint, port, secret hoặc quyền liên quan. Nếu có nhu cầu chẩn đoán, thiết kế đường vận hành riêng với xác thực, quyền tối thiểu và audit, tránh duy trì thực thi lệnh tùy ý.

### Tình huống B — Thư viện có cảnh báo lỗ hổng

Một dependency phát sinh cảnh báo bảo mật, nhưng repository hiện không import trực tiếp package đó.

*Gợi ý:* kiểm tra dependency tree, các import gián tiếp/dynamic và artefact runtime. Nếu không còn dùng, gỡ khỏi dependency graph và xác nhận bản build cuối không chứa nó. Nếu vẫn được gọi qua package khác, cần cập nhật/thay thế đúng đường phụ thuộc, không chỉ xóa dòng trong manifest.

### Tình huống C — Job theo quý

Một worker không có traffic trong 90 ngày. Nhóm hạ tầng muốn gỡ để giảm chi phí.

*Gợi ý:* hỏi owner, lịch nghiệp vụ, quy trình đối soát, hàng đợi, bằng chứng chạy theo mùa và service thay thế. Đừng đánh đồng “không có traffic thường xuyên” với “không còn giá trị”.

### Tình huống D — Admin Console đã thay thế

Endpoint quản trị cũ vẫn chạy sau khi UI mới hoàn thành. Đội bảo mật thêm WAF rule và tuyên bố đã loại bỏ rủi ro.

*Gợi ý:* WAF là một lớp hỗ trợ; phải tìm caller, cắt chuyển, gỡ route và deployment cũ, đóng cổng nội bộ, thu hồi quyền, kiểm tra khả năng thực thi cũ không còn.

### Tình huống E — Xóa component bảo vệ

Một agent gửi audit log ít được truy cập, nhưng làm tăng footprint image. Nhóm muốn xóa mà chưa có kênh audit khác.

*Gợi ý:* xác định nghĩa vụ truy vết, rủi ro và chủ sở hữu. Không nên loại bỏ lớp bảo vệ bắt buộc trước khi có cơ chế thay thế đáp ứng bất biến; có thể tối ưu cách triển khai hoặc giảm đặc quyền của agent.

## 15. Checklist rà soát kiến trúc trước khi xóa component

1. Component có mục đích nghiệp vụ/kỹ thuật cụ thể, chủ sở hữu và phạm vi triển khai rõ ràng không?
2. Đã xác định mọi **caller inbound** gồm người dùng, tenant cũ, webhook, cron, queue, job và tác vụ khẩn cấp chưa?
3. Đã xác định mọi **phụ thuộc outbound** gồm DB, cache, object storage, network egress, secret và đối tác chưa?
4. Việc loại bỏ có làm mất chức năng bảo mật như xác thực, audit, khôi phục hoặc thu hồi quyền không?
5. Có thể loại bỏ hoàn toàn hay cần giai đoạn tắt/cô lập/giảm quyền trước?
6. Kế hoạch có gỡ cả **source, build, image, runtime, routing, DNS, IAM, credential và dữ liệu tồn dư** không?
7. Những quyền hoặc credential dùng chung có cần tách trước khi thu hồi để không làm gián đoạn service khác không?
8. Message/job đang chờ và dữ liệu cần di chuyển, lưu giữ hoặc xóa theo chính sách đã được xử lý chưa?
9. Khi bước chuyển đổi lỗi, cơ chế rollback có phục hồi nghiệp vụ mà vẫn giữ bảo vệ bắt buộc không?
10. Có **negative test** xác minh đường cũ không còn hoạt động và **positive test** xác minh đường hợp lệ vẫn hoạt động không?
11. Đã thử khả năng gọi trực tiếp qua mạng nội bộ, worker hoặc các đường bỏ qua edge chưa?
12. Người chịu trách nhiệm đã cập nhật threat model, ADR, tài liệu vận hành và giám sát sau thay đổi chưa?

## Ghi nhớ

- **Loại bỏ component không cần thiết** giảm những điểm vào, quyền và khả năng thực thi mà hệ thống phải bảo vệ.
- **Xóa khỏi giao diện, chặn ở gateway hoặc tắt cờ tính năng** khác với **gỡ khả năng nguy hiểm khỏi runtime cùng các phụ thuộc và quyền liên quan**.
- Quyết định loại bỏ cần dựa trên **mục đích, chủ sở hữu, phụ thuộc, dữ liệu, ranh giới tin cậy và bằng chứng sử dụng**, không chỉ số lượng traffic.
- Phải bảo vệ các chức năng thiết yếu như **xác thực, audit, backup và phục hồi**; không xóa lớp bảo vệ mà chưa có phương án thay thế được kiểm chứng.
- Sau gỡ bỏ, cần xác minh **đường cũ không còn thực thi** và **đường mới vẫn đáp ứng nghiệp vụ**, đồng thời thu hồi quyền, secret và xử lý dữ liệu tồn dư.

Khi thiết kế hoặc review hệ thống, hãy hỏi: **“Nếu component này biến mất hoàn toàn, chức năng hợp lệ nào bị mất, và khả năng tấn công nào cũng biến mất?”** Câu trả lời giúp phân biệt một lần dọn mã nguồn thông thường với một quyết định **giảm attack surface thực chất**.
