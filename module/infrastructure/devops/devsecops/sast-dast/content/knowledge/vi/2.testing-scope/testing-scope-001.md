# Xác định ứng dụng, dịch vụ, kho mã và môi trường thuộc phạm vi

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Liệt kê các **ứng dụng, dịch vụ, kho mã, thành phần dùng chung và môi trường triển khai** cần xem xét trước khi kiểm thử bảo mật.
- Xác định đối tượng có thể kiểm tra bằng **SAST** (Static Application Security Testing) và đối tượng có thể kiểm tra bằng **DAST** (Dynamic Application Security Testing), giải thích những khoảng trống của mỗi kỹ thuật.
- Lập bản ghi phạm vi có chủ sở hữu, ranh giới cho phép, điều kiện truy cập, loại trừ và bằng chứng phê duyệt.
- Đối chiếu phiên bản mã được SAST phân tích với phiên bản ứng dụng thực sự đang chạy để tránh kết luận sai về mức bao phủ.
- Chuyển phạm vi đã thống nhất thành đầu vào kiểm soát được cho quy trình CI/CD sử dụng Semgrep, CodeQL hoặc OWASP ZAP.

## 1. Phạm vi kiểm thử bảo mật là gì?

Trong DevSecOps, **phạm vi kiểm thử** (testing scope) là tập hợp tài sản, phiên bản, môi trường, giao diện và hành vi kiểm thử đã được xác định rõ ràng. Một phạm vi tốt trả lời được năm câu hỏi:

1. **Kiểm tra cái gì?** Ứng dụng web, API, dịch vụ nội bộ, tác vụ nền, thư viện tự phát triển, kho mã hoặc thành phần khác.
2. **Kiểm tra ở đâu?** Kho mã/nhánh/commit nào dành cho SAST; hostname, cổng, đường dẫn và môi trường nào dành cho DAST.
3. **Kiểm tra bằng cách nào?** Phân tích tĩnh mã nguồn, kiểm tra động qua HTTP(S), kiểm thử có xác thực, quét thụ động hay kiểm tra chủ động đã được cho phép.
4. **Ai chịu trách nhiệm?** Nhóm phát triển, chủ ứng dụng, nhóm vận hành, người phê duyệt và đầu mối xử lý phát hiện.
5. **Giới hạn ra sao?** Tài sản nằm ngoài phạm vi, khoảng thời gian quét, tải cho phép, dữ liệu thử nghiệm và các thao tác bị cấm.

Đừng đồng nhất phạm vi với một tên ứng dụng hoặc một URL. Một sản phẩm thường chạy qua nhiều dịch vụ và sử dụng nhiều kho mã; ngược lại, một kho mã có thể chứa nhiều ứng dụng độc lập. URL của DAST cũng chỉ phản ánh phần bề mặt có thể truy cập được trong một môi trường và một vai trò đăng nhập cụ thể.

**Ví dụ:** Luồng đặt hàng gồm giao diện web, API giỏ hàng, API thanh toán, worker xử lý đơn, cơ sở dữ liệu và cổng thanh toán của bên thứ ba. Quét kho mã của API đặt hàng không tự động bao phủ frontend và worker. Quét trang chủ trên môi trường staging cũng không chứng minh đã kiểm tra các API chỉ dành cho nhân viên hoặc luồng thanh toán cần đăng nhập.

## 2. Nhận diện tài sản bằng bản đồ hệ thống

Trước khi chọn công cụ, hãy phác họa luồng xử lý thực tế từ người dùng đến các thành phần phía sau. Có thể bắt đầu từ tài liệu kiến trúc, danh sách ứng dụng do nhóm vận hành quản lý, cấu hình triển khai, kho mã, danh sách container, định nghĩa API và trao đổi với người sở hữu hệ thống. Thông tin tìm được phải được xác nhận với người chịu trách nhiệm vì sơ đồ có thể chậm cập nhật so với bản triển khai.

~~~mermaid
flowchart LR
    U[Người dùng thử nghiệm] --> FE[Frontend web]
    FE --> GW[API gateway]
    GW --> API[Checkout API]
    API --> DB[(CSDL staging)]
    API --> Q[Hàng đợi]
    Q --> W[Order worker]
    API --> PAY[Cổng thanh toán sandbox]
~~~

Với từng nút trong sơ đồ, cần phân biệt **tài sản do tổ chức kiểm soát** với **dịch vụ bên thứ ba**. Chẳng hạn, nhóm có thể sở hữu mã nguồn Checkout API và Order worker, nhưng không sở hữu mã nguồn hay hạ tầng của nhà cung cấp thanh toán. Việc API nội bộ gọi đến nhà cung cấp không tạo quyền quét hệ thống của nhà cung cấp.

### 2.1. Phân loại các đối tượng cần đưa vào danh mục

| Loại tài sản | Ví dụ | Thông tin cần xác định | Liên hệ với SAST/DAST |
|---|---|---|---|
| Ứng dụng giao diện | Web checkout, trang quản trị | Repo frontend, nhánh, domain, đường dẫn, vai trò người dùng | SAST mã frontend; DAST giao diện đang chạy |
| API hoặc microservice | Checkout API, Identity API | Repo, đường dẫn triển khai, API specification, host/cổng, cơ chế xác thực | SAST phần xử lý; DAST các endpoint được phép gọi |
| Dịch vụ nền | Worker đọc hàng đợi, cron job | Repo, image, luồng đầu vào, quyền kết nối | Thường có phạm vi SAST; DAST HTTP có thể không phù hợp nếu không có giao diện HTTP |
| Thư viện dùng chung | Gói kiểm tra quyền, package nội bộ | Repo/package, phiên bản và dịch vụ sử dụng | SAST trực tiếp hoặc qua dự án tiêu thụ; cần tránh bỏ sót và trùng lặp |
| Ứng dụng bên thứ ba | Cổng thanh toán, SaaS quản lý danh tính | Điểm tích hợp, dữ liệu trao đổi, phạm vi hợp đồng | Chỉ kiểm tra mã tích hợp của mình; không quét đích bên thứ ba khi chưa được phép |
| Hệ thống dữ liệu | Database, cache, object storage | Chủ sở hữu, môi trường, loại dữ liệu, ranh giới mạng | Có thể liên quan đến kiểm thử ứng dụng; không tự xem là mục tiêu DAST HTTP |
| Hạ tầng và cấu hình | IaC, manifest Kubernetes, cấu hình gateway | Repo, phiên bản, pipeline triển khai | Xác định rõ công cụ kiểm tra cấu hình hoặc secret scanning riêng nếu áp dụng; không gộp tất cả vào SAST/DAST |

Một tài sản có thể nằm trong phạm vi **quản lý rủi ro** nhưng không phải là **đích quét trực tiếp**. Ví dụ, database của staging cần được ghi nhận để kiểm soát ảnh hưởng của DAST, song công cụ ZAP không phải công cụ quét database. Hãy ghi rõ vai trò của tài sản để tránh mở rộng quyền kiểm thử ngoài ý định.

### 2.2. Đặt định danh ổn định

Không dùng mỗi tên hiển thị làm khóa nhận diện. Tên “checkout” có thể là tên repo, service, API route hoặc môi trường. Gán mã riêng cho từng đối tượng, ví dụ:

- APP-CHECKOUT: sản phẩm đặt hàng.
- SVC-CHECKOUT-API: dịch vụ backend.
- SVC-ORDER-WORKER: worker xử lý đơn.
- REPO-CHECKOUT: kho mã chứa backend và worker.
- ENV-STAGING-CHECKOUT: môi trường staging.

Ghi thêm quan hệ **ứng dụng → dịch vụ → kho mã/đường dẫn → bản dựng → môi trường → endpoint**. Quan hệ này cho phép đối chiếu “mã đã quét” với “dịch vụ đã kiểm thử động” và truy vết người chịu trách nhiệm khi có cảnh báo.

## 3. Xác định kho mã thuộc phạm vi SAST

**SAST phân tích mã hoặc biểu diễn của mã mà công cụ hỗ trợ; nó không cần khởi chạy ứng dụng để khám phá lỗi.** Vì vậy, phạm vi SAST nên được khai báo dựa trên đơn vị mã nguồn có thể nhận dạng và tái tạo.

Với mỗi repo, tối thiểu phải ghi:

- URL hoặc định danh repo, chủ sở hữu, nhánh hay commit cần phân tích; với lần kiểm tra phát hành, ưu tiên cố định commit SHA.
- Ứng dụng/dịch vụ sở hữu các thư mục trong repo; đặc biệt chú ý monorepo có nhiều sản phẩm.
- Ngôn ngữ, framework, công cụ build và quy trình sinh mã; kiểm tra xem Semgrep/CodeQL hỗ trợ cách phân tích mong muốn hay không.
- Thư mục đưa vào/quy tắc loại trừ, ví dụ thư mục sinh tự động, gói phụ thuộc tải về hoặc bản build; loại trừ cần có lý do rõ ràng.
- Kịch bản chạy trong CI, quyền truy cập repo, điều kiện quét pull request và nhánh phát hành.
- Phiên bản thư viện dùng chung, submodule hoặc mã được lấy từ repo khác nếu tham gia vào ứng dụng.

**Ví dụ monorepo:** Một repo chứa apps/storefront, apps/checkout-api, services/order-worker và packages/auth-common. Nếu nhiệm vụ là kiểm thử API checkout, có thể xác định apps/checkout-api cùng phần packages/auth-common mà API thực sự sử dụng. Không nên dùng việc quét toàn bộ repo để thay thế thao tác xác định dịch vụ: kết quả có thể bao gồm nhiều ứng dụng không thuộc đợt kiểm thử và khiến khó phân công xử lý.

Các lựa chọn cần ghi nhận riêng:

| Câu hỏi | Cách xử lý |
|---|---|
| Mã nằm trong nhiều repo? | Liệt kê tất cả repo tham gia luồng xử lý, kể cả thư viện nội bộ được quản lý riêng. |
| Một repo chứa nhiều service? | Gắn repo với danh sách đường dẫn, service và nhóm phụ trách tương ứng. |
| CI đang quét nhánh main nhưng staging chạy release/1.5? | Ghi rõ khác biệt, yêu cầu quét đúng commit dùng để triển khai hoặc đánh dấu khoảng trống. |
| Có mã sinh tự động? | Xác định mã gốc và mã sinh có được thực thi hay không trước khi quyết định loại trừ. |
| CodeQL cần quá trình build? | Cấu hình trích xuất theo ngôn ngữ; với ngôn ngữ biên dịch có thể cần lệnh build và dependency tương ứng. |
| Không có quyền đọc mã của bên thứ ba? | Chỉ đưa mã mà tổ chức có quyền truy cập/kiểm thử vào SAST; ghi nhận phụ thuộc ở mục quản lý rủi ro khác. |

**Giới hạn quan trọng:** Không thể kết luận một ứng dụng “đã SAST đầy đủ” chỉ vì pipeline của một repo báo xanh. Pipeline có thể bỏ qua thư mục, phân tích sai commit, thiếu thành phần được phát hành hoặc không hỗ trợ một ngôn ngữ. Kết quả cần gắn với đúng tập mã và cấu hình đã phân tích.

## 4. Xác định ứng dụng và môi trường thuộc phạm vi DAST

**DAST tương tác với ứng dụng đang chạy thông qua giao diện mà công cụ truy cập được.** Với OWASP ZAP, điểm bắt đầu thường là một hay nhiều URL HTTP(S), nhưng phạm vi thực tế còn phụ thuộc định tuyến, phiên đăng nhập, quyền tài khoản thử nghiệm, API schema và khả năng khám phá đường dẫn.

Một bản ghi DAST cần nêu rõ:

1. **Môi trường:** local, integration, staging, pre-production hay production; người sở hữu và thời điểm môi trường hoạt động.
2. **Địa chỉ đích:** scheme, FQDN, cổng, base path, endpoint hoặc API specification. Nếu frontend gọi API ở host khác, phải khai báo host API riêng.
3. **Ranh giới cho phép:** host, path, phương thức hoặc chức năng được phép; danh sách đích cấm, subdomain ngoài phạm vi và cách xử lý redirect.
4. **Xác thực:** vai trò tài khoản thử nghiệm, cơ chế đăng nhập, tuổi thọ session, yêu cầu MFA và cách cấp bí mật qua secret manager.
5. **Quyền tác động:** chỉ thu thập/crawl, passive scan, active scan đã duyệt, tốc độ yêu cầu, khung giờ và giới hạn dữ liệu.
6. **Khả năng quan sát:** người trực sự cố, log ứng dụng, dashboard, rollback hoặc khôi phục dữ liệu khi scan làm ảnh hưởng hệ thống.

Không nên giả định DAST có thể quét tất cả API chỉ từ URL trang chủ. Endpoint không có liên kết UI, API yêu cầu role cao, request cần token đặc biệt hoặc các luồng WebSocket/gRPC có thể cần công cụ, cấu hình hay kế hoạch bổ sung. Việc truy cập được một endpoint cũng không có nghĩa đã kiểm tra mọi trạng thái nghiệp vụ của nó.

### 4.1. Chọn môi trường và chính sách tác động

| Môi trường | Giá trị | Điều kiện cần chú ý |
|---|---|---|
| Local/integration | Phát hiện sớm, cô lập thay đổi | Dữ liệu giả lập, endpoint ổn định, ít phụ thuộc ngoài |
| Staging/pre-production | Gần kiến trúc và cấu hình phát hành; thường là lựa chọn ưu tiên cho DAST chủ động | Tài khoản test, dữ liệu tổng hợp, bản triển khai được xác nhận, giám sát ảnh hưởng |
| Production | Phản ánh bề mặt công khai thực tế | Phải có phê duyệt cụ thể về đích, kiểu quét, tốc độ và thời điểm; tránh hoạt động chủ động gây thay đổi dữ liệu khi chưa được cho phép |

Một lần chạy ZAP Baseline có thể thực hiện spider/crawl rồi phân tích thụ động các phản hồi; **spider vẫn gửi request tới ứng dụng**. Do đó, ngay cả cấu hình chỉ dùng passive scan cũng cần quyền truy cập và giới hạn tác động. Active scan có thể gửi payload bất thường hoặc kích hoạt hành vi của hệ thống; không mặc định bật trên production.

Ví dụ các thao tác cần cân nhắc loại trừ hoặc thay thế bằng sandbox: tạo đơn hàng thật, thu tiền, gửi email/SMS bên ngoài, xóa dữ liệu, gọi webhook đối tác, phát sinh chi phí tài nguyên. Thao tác có tác dụng phụ cần dữ liệu riêng, giới hạn rõ và cơ chế dọn dẹp.

## 5. Lập ma trận phạm vi SAST/DAST

Giả sử nhóm sở hữu hệ thống checkout ở ví dụ đầu bài. Ma trận sau dùng để chốt từng tài sản và tránh kết luận “một công cụ bao phủ toàn hệ thống”.

| Tài sản | Phạm vi SAST | Phạm vi DAST | Giới hạn/giải thích |
|---|---|---|---|
| Frontend checkout | Repo frontend, commit đang triển khai | Giao diện staging và các luồng đăng nhập đã duyệt | Cần account và dữ liệu thử nghiệm cho bước đặt hàng |
| Checkout API | Repo backend và thư viện auth nội bộ | Base path /api/checkout/** ở host staging | Chỉ quét các endpoint ghi nhận trong danh sách cho phép |
| Order worker | Mã worker và thư viện nội bộ | Không có endpoint HTTP trực tiếp | Kiểm thử tích hợp/luồng thông điệp có phương án riêng |
| Database staging | Không phải mã ứng dụng | Không là đích quét trực tiếp của ZAP | Theo dõi ảnh hưởng của request và chuẩn bị dữ liệu khôi phục |
| Cổng thanh toán sandbox | Mã connector do nhóm viết | Chỉ luồng tích hợp qua API của mình nếu được duyệt | Không trực tiếp spider/quét domain nhà cung cấp |
| Gateway chung | Repo cấu hình nếu được giao kiểm tra | Chỉ host/path thuộc checkout | Không tự mở rộng quét sang dịch vụ khác trên cùng gateway |

**SAST và DAST bổ sung cho nhau:**

- SAST có thể phát hiện mẫu mã nguy hiểm trong nhánh ít được sử dụng hoặc code chưa chạy trên staging; công cụ không tự chứng minh lỗ hổng khai thác được trong cấu hình đang triển khai.
- DAST quan sát phản hồi thực tế của ứng dụng và một số vấn đề cấu hình runtime; công cụ có thể bỏ sót mã không đi qua các request đã khám phá hoặc các chức năng thiếu quyền đăng nhập.
- Nếu chỉ có quyền truy cập mã nguồn, có thể tiến hành SAST nhưng chưa thể tuyên bố đã DAST.
- Nếu chỉ có endpoint được cho phép và không có mã nguồn, có thể thực hiện DAST nhưng phải ghi rõ khoảng trống SAST.

## 6. Quy trình chốt phạm vi trước khi chạy công cụ

### Bước 1 — Xác nhận mục tiêu và người phê duyệt

Xác định đợt kiểm thử phục vụ pull request, phát hành, đánh giá định kỳ hay xử lý sự cố; lấy danh sách chủ sản phẩm, chủ hạ tầng và đầu mối AppSec. Với DAST, cần xác nhận quyền kiểm thử **đúng hệ thống và đúng loại tác động**; quyền đọc URL không tương đương quyền gửi payload quét.

### Bước 2 — Thu thập và đối chiếu danh mục tài sản

Vẽ sơ đồ luồng dữ liệu; liệt kê web, API, worker, thư viện, host, route và phụ thuộc. Đối chiếu danh mục với repo, thông tin triển khai và chủ dịch vụ. Đánh dấu tài sản chưa xác minh là **chưa rõ**, không tự coi là ngoài phạm vi.

### Bước 3 — Gắn kho mã với bản triển khai

Đối với mỗi dịch vụ đang chạy, ghi quan hệ sau:

~~~text
service ID
  -> repo + thư mục
  -> commit SHA / release tag
  -> build artifact / container image digest
  -> môi trường + deployment
  -> hostname / route / phiên bản API
~~~

Ví dụ: nếu SAST quét commit A nhưng staging chạy image tạo từ commit B, hai kết quả đang nói về **hai phiên bản khác nhau**. Cần quét lại đúng mã của B hoặc ghi rõ khác biệt và giới hạn kết luận.

### Bước 4 — Chốt bề mặt DAST và tài khoản

Liệt kê từng FQDN, cổng, đường dẫn, vai trò đăng nhập, điểm vào API và quy tắc redirect. Với OpenAPI, hãy đối chiếu đặc tả với phiên bản dịch vụ đang chạy; đặc tả có thể thiếu endpoint hoặc chứa endpoint không còn tồn tại. Kiểm tra tài khoản thử nghiệm chỉ có quyền cần thiết, dữ liệu không nhạy cảm và không vô tình nối tới hệ thống đối tác thật.

### Bước 5 — Phân loại trong phạm vi, ngoài phạm vi và chưa sẵn sàng

Trạng thái nên có lý do thay vì chỉ dấu tích:

- **IN_SCOPE:** đủ quyền, thông tin đích, công cụ và điều kiện cần thiết.
- **OUT_OF_SCOPE:** được loại trừ có chủ đích, có lý do và người duyệt.
- **BLOCKED:** thuộc mục tiêu nhưng còn thiếu quyền, tài khoản, môi trường hoặc phiên bản xác nhận.
- **NOT_APPLICABLE:** kỹ thuật không phù hợp, ví dụ DAST HTTP trực tiếp đối với worker chỉ tiêu thụ message.

Không dùng OUT_OF_SCOPE để che đi trường hợp thiếu điều kiện kiểm tra. Những khoảng trống BLOCKED là một phần của báo cáo rủi ro và cần người xử lý.

### Bước 6 — Thống nhất giới hạn an toàn

Ghi số request tối đa/giây, thời điểm chạy, cơ chế giám sát, các endpoint cấm, cách xử lý dữ liệu test và điều kiện dừng khi xuất hiện lỗi 5xx tăng bất thường hoặc tác động ngoài dự kiến. Với mọi đích bên thứ ba, cần xác minh giấy phép/phạm vi cho phép trước khi quét trực tiếp.

### Bước 7 — Lưu phạm vi có phiên bản và chuyển cho CI/CD

Đặt bản ghi phạm vi dưới kiểm soát phiên bản hoặc trong hệ thống quản lý thay đổi có truy vết người duyệt. Khi có repo mới, dịch vụ mới, đổi host, thêm role hoặc nâng cấp release, rà soát ma trận trước đợt kiểm thử tiếp theo.

## 7. Ví dụ hồ sơ phạm vi có thể kiểm tra bằng máy

Đây là **ví dụ minh họa**, không phải cấu hình mặc định có thể áp dụng cho mọi hệ thống. Các domain example.test chỉ là địa chỉ giả định. Một tổ chức có thể dùng YAML làm bản khai và viết bước kiểm tra để sinh tham số cho Semgrep, CodeQL và ZAP.

~~~yaml
scope_id: checkout-staging-2026-12
application_id: APP-CHECKOUT
owner: team-checkout
security_reviewer: appsec-team
approval_reference: SEC-CHANGE-123
scope_version: 1

sast:
  - service: SVC-CHECKOUT-API
    repository: https://git.example.test/shop/commerce
    commit: "<SHA-cua-ban-trien-khai>"
    include:
      - "apps/checkout-api/**"
      - "packages/auth-common/**"
    exclude:
      - "**/dist/**"
      - "**/generated/**"
    tool_candidates:
      - semgrep
      - codeql

dast:
  - service: SVC-CHECKOUT-API
    environment: staging
    deployed_commit: "<SHA-cua-ban-trien-khai>"
    base_url: https://checkout-staging.example.test
    allowed_hosts:
      - checkout-staging.example.test
    allowed_paths:
      - "/api/checkout/**"
    excluded_paths:
      - "/api/checkout/real-charge"
      - "/admin/**"
    auth_role: qa-checkout
    auth_secret_ref: vault/qa/checkout
    test_data: synthetic
    scan_mode: baseline-with-approved-crawl
    max_requests_per_second: 2
    test_window: "Theo lich duoc phe duyet"

excluded_targets:
  - target: payments.partner.example.test
    reason: "Ha tang cua nha cung cap; khong co quyen quet truc tiep"
~~~

Trong triển khai thực tế, cần có bộ kiểm tra cấu hình trước khi chạy: xác nhận host trong allowlist; không cho redirect mở rộng ra ngoài host; bảo đảm secret được nạp vào runner bằng cơ chế an toàn, không ghi token vào repo hoặc artifact; so sánh commit SAST với commit của deployment. Nếu trường cần thiết thiếu hoặc không khớp, pipeline phải báo **không đủ điều kiện bao phủ** thay vì âm thầm bỏ qua.

### Ánh xạ phạm vi sang công cụ

| Công cụ | Dữ liệu lấy từ phạm vi | Kiểm tra khi chạy |
|---|---|---|
| Semgrep | Repo/commit, đường dẫn include/exclude, ngôn ngữ, rule set | Kết quả thuộc các thư mục được duyệt; có danh sách file được phân tích và cấu hình rule |
| CodeQL | Repo/commit, ngôn ngữ, cách tạo database/build, query suite | Database chứa đúng source revision; bước build/extraction thành công |
| OWASP ZAP | Base URL, host/path cho phép, tài khoản test, cấu hình context, giới hạn quét | Crawler không vượt allowlist; xác thực còn hiệu lực; báo cáo xác định URL/role/môi trường |

Ví dụ cho một lần SAST ở bản checkout API đã được checkout đúng commit:

~~~bash
semgrep scan --config auto \
  --include "apps/checkout-api/**" \
  --include "packages/auth-common/**" \
  --exclude "**/dist/**" \
  .
~~~

Đây chỉ là cách minh họa giới hạn đường dẫn cho Semgrep. Cần kiểm tra danh sách file thực sự được phân tích, quy tắc áp dụng và trạng thái exit của job; phạm vi gồm nhiều ngôn ngữ có thể cần cấu hình bổ sung. Với CodeQL, phải tạo database cho đúng phiên bản source và dùng cách build/extraction phù hợp từng ngôn ngữ.

Đối với ZAP, cấu hình context/allowlist và xác thực cần được kiểm tra trước khi khởi chạy spider hay active scan. Một URL mục tiêu ở tham số dòng lệnh **không tự giới hạn** mọi URL mà crawler có thể lần theo hoặc request mà trình duyệt ứng dụng sinh ra. Hãy xác nhận chính sách trong pipeline và kiểm tra danh sách URL của báo cáo sau khi chạy.

## 8. Đo mức bao phủ và phát hiện khoảng trống

Lưu trữ hai loại bằng chứng tách biệt:

- **Bằng chứng SAST:** repo, commit, đường dẫn phân tích, ngôn ngữ/quy tắc, thời điểm chạy, số file thực sự đưa vào phân tích, báo cáo và trạng thái job.
- **Bằng chứng DAST:** ứng dụng/môi trường, hostname, phiên bản triển khai, các endpoint thực sự truy cập, vai trò đăng nhập, loại quét, thời điểm chạy, báo cáo và các giới hạn đã áp dụng.

Có thể theo dõi mức bao phủ theo đơn vị tài sản:

~~~text
SAST coverage = số thành phần mã đủ điều kiện đã quét thành công
                / tổng số thành phần mã đủ điều kiện trong phạm vi

DAST coverage = số endpoint/luồng ưu tiên đã kiểm thử theo kế hoạch
                / tổng số endpoint/luồng ưu tiên đã được phê duyệt
~~~

Phải ghi rõ cách đếm thành phần và endpoint. Phần trăm bao phủ chỉ là chỉ báo **công việc đã thực hiện**, không chứng minh không còn lỗ hổng. Số phát hiện ít cũng không có nghĩa phạm vi đầy đủ: một DAST chạy ở vai trò khách có thể không hề chạm tới API quản trị.

**Ví dụ khoảng trống:** Kiểm kê có 12 endpoint quan trọng nhưng ZAP chỉ gửi request đến 7 endpoint, trong đó ba endpoint yêu cầu quyền admin chưa có tài khoản. Báo cáo đúng phải nêu “7/12 endpoint đã kiểm tra; ba endpoint bị chặn bởi quyền xác thực; hai endpoint chưa được khám phá/kiểm tra”, kèm hướng xử lý. Không nên báo “DAST hoàn tất” chỉ vì công cụ kết thúc với exit code thành công.

Khi đọc kết quả, gắn mỗi cảnh báo với asset ID, repo/commit hoặc URL/môi trường/role tương ứng. Một số cảnh báo có thể là **false positive** do response giả, redirect đăng nhập, mock service hoặc logic xác thực không được công cụ hiểu. Việc xác minh bằng request/response, mã nguồn liên quan và log runtime cần được tiến hành trước khi kết luận; cảnh báo sai phải có bằng chứng, không được loại bỏ chỉ vì nằm ở endpoint khó kiểm tra.

## 9. Những sai sót thường gặp khi chốt phạm vi

| Sai sót | Hệ quả | Cách phòng tránh |
|---|---|---|
| Chỉ đưa URL trang chủ vào danh sách | Bỏ sót API độc lập, endpoint ẩn và khu vực yêu cầu đăng nhập | Đối chiếu sơ đồ dịch vụ, OpenAPI và route thực tế |
| Chỉ quét repo chính | Bỏ qua shared library, worker hoặc microservice ở repo khác | Duy trì quan hệ ứng dụng–dịch vụ–repo |
| Không cố định phiên bản | Kết quả SAST và DAST không so sánh được | Ghi commit SHA, artifact/image digest và bản triển khai |
| Để crawler tự đi theo mọi liên kết | Có thể truy cập hệ thống hoặc domain ngoài phạm vi | Dùng allowlist, context và kiểm tra redirect |
| Thiếu tài khoản có quyền phù hợp | Báo cáo có vẻ thành công nhưng bỏ sót chức năng | Thiết kế vai trò test và xác minh phiên đăng nhập |
| Quét trên môi trường dùng dữ liệu thật mà không giới hạn tác động | Có thể sửa dữ liệu, phát sinh giao dịch hoặc ảnh hưởng dịch vụ | Ưu tiên staging, dữ liệu giả lập, giới hạn tải và duyệt riêng hành vi chủ động |
| Gắn nhãn “ngoài phạm vi” cho mục chưa truy cập được | Che khuất rủi ro chưa được kiểm tra | Dùng BLOCKED và chỉ rõ điều kiện còn thiếu |
| Loại trừ thư mục hoặc endpoint mà không có lý do | Tạo điểm mù lặp lại qua các lần chạy | Có chủ sở hữu, lý do, người duyệt và kỳ rà soát |

## 10. Bài thực hành: lập phạm vi cho dịch vụ đặt hàng

**Bối cảnh:** Một nhóm chuẩn bị phát hành checkout phiên bản mới. Nhóm có quyền với repo commerce, môi trường staging riêng và tài khoản QA; cổng thanh toán là dịch vụ bên thứ ba. Mục tiêu là chuẩn bị SAST cho code phát hành và DAST cho các luồng tạo đơn hàng thử nghiệm.

Hãy xây dựng bảng phạm vi gồm ít nhất frontend, checkout API, order worker, shared auth package, API gateway, cổng thanh toán sandbox và database staging. Với mỗi thành phần, xác định:

1. Ai sở hữu, repo/đường dẫn nào cung cấp mã, và commit nào đang được staging triển khai?
2. SAST có thể phân tích thành phần nào? Có repo/phụ thuộc hoặc ngôn ngữ nào chưa được quét?
3. DAST có thể truy cập endpoint nào, qua host/path và vai trò thử nghiệm nào? Thành phần nào không có HTTP endpoint?
4. Endpoint nào không được quét trực tiếp, dữ liệu nào chỉ được giả lập, và ai phê duyệt?
5. Bằng chứng nào sẽ được lưu trong CI/CD để chứng minh lần chạy tuân thủ phạm vi?

**Tiêu chí hoàn thành:** Bảng của bạn phải phân biệt rõ IN_SCOPE, OUT_OF_SCOPE, BLOCKED và NOT_APPLICABLE; có ánh xạ giữa code và bản đang chạy; không đưa dịch vụ của đối tác vào danh sách DAST trực tiếp khi chưa được phép. Sau đó thử giả lập hai thay đổi: (a) thêm repo worker mới, (b) đổi host API staging. Xác định trường nào trong hồ sơ phạm vi và cấu hình pipeline phải cập nhật trước lần kiểm thử kế tiếp.

## Tổng kết

Xác định phạm vi là bước biến mục tiêu “kiểm thử bảo mật ứng dụng” thành tập tài sản, phiên bản và hành động có thể kiểm chứng. Với **SAST**, cần chỉ rõ kho mã, thư mục, commit, ngôn ngữ và cấu hình phân tích. Với **DAST**, cần chỉ rõ môi trường đang chạy, host/path, quyền truy cập, hành vi được phép và giới hạn tác động. Ánh xạ hai phía qua service ID và bản triển khai giúp nhóm đọc kết quả Semgrep, CodeQL và ZAP đúng ngữ cảnh, phát hiện khoảng trống và tích hợp các phép kiểm tra vào CI/CD một cách có trách nhiệm.
