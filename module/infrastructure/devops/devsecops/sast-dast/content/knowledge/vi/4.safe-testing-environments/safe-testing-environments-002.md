# Xây dựng môi trường kiểm thử cô lập có cấu hình đại diện

Trong DevSecOps, kiểm thử bảo mật không chỉ phụ thuộc vào chất lượng quy tắc quét mà còn phụ thuộc vào **nơi phép kiểm tra được thực hiện**. Một ứng dụng chạy cục bộ với xác thực bị tắt có thể cho kết quả khác hoàn toàn hệ thống thực tế có reverse proxy, JWT, nhiều tenant và chính sách phân quyền. Ngược lại, gửi request kiểm thử chủ động tới môi trường dùng dữ liệu thật có thể làm thay đổi bản ghi, kích hoạt email hoặc ảnh hưởng dịch vụ. Vì vậy, cần xây dựng một môi trường vừa **cô lập tác động**, vừa **đại diện cho những điều kiện bảo mật cần kiểm tra**.

Bài học thuộc chương **Môi trường an toàn** của module **DEVSECOPS_SAST_DAST**. Nội dung hướng dẫn thiết kế, dựng và xác minh một môi trường thử nghiệm dành cho **SAST (Semgrep, CodeQL)**, **DAST (OWASP ZAP)** và các phép kiểm thử API có ngữ cảnh, từ đó đưa những phép kiểm tra thích hợp vào CI/CD mà không phụ thuộc vào dữ liệu hoặc dịch vụ sản xuất.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích thế nào là **cô lập** và **cấu hình đại diện**, vì sao cần cân bằng cả hai.
2. Xác định ranh giới mạng, danh tính, dữ liệu, bí mật và phụ thuộc bên ngoài cần kiểm soát khi dựng phòng thử nghiệm bảo mật.
3. Thiết kế một mô hình triển khai tái tạo được bằng container hoặc hạ tầng tạm thời, với dữ liệu giả và các tài khoản có quyền khác nhau.
4. Chọn nơi chạy Semgrep/CodeQL, ZAP passive scan, ZAP active scan và kiểm thử phân quyền API.
5. Đặt tiêu chí kiểm chứng môi trường, thu thập bằng chứng, tránh cảnh báo sai và dọn dẹp sau mỗi lần chạy CI/CD.

## 2. Hai yêu cầu song hành: cô lập và đại diện

### 2.1. Cô lập để giới hạn phạm vi tác động

**Môi trường cô lập** là môi trường được tổ chức sao cho hoạt động quét, dữ liệu thử và sai sót của ứng dụng **không có đường tác động ngoài ý muốn** đến tài sản thật. Cô lập không chỉ là đổi tên máy chủ thành `staging`: cần xem xét đường mạng, credentials, cơ sở dữ liệu, tài khoản cloud, webhook, email, hàng đợi và các tài nguyên có thể bị thay đổi.

Những ranh giới quan trọng gồm:

- **Mạng:** scanner chỉ gửi request tới mục tiêu thử nghiệm đã duyệt; ứng dụng thử nghiệm không tùy ý gọi endpoint sản xuất hoặc mạng nội bộ không liên quan.
- **Dữ liệu:** sử dụng dữ liệu tổng hợp hoặc dữ liệu đã được xử lý, phê duyệt phù hợp; ưu tiên dữ liệu giả hoàn toàn và có thể đặt lại trạng thái.
- **Danh tính và bí mật:** dùng tài khoản, khóa ký, token, mật khẩu và quyền riêng cho môi trường kiểm thử; không dùng lại secret của production.
- **Phụ thuộc bên ngoài:** thanh toán, email, SMS, kho đối tượng, webhook, API bên thứ ba được thay bằng bản mô phỏng (*stub/mock*) hoặc sandbox riêng do nhà cung cấp cho phép.
- **Tài nguyên và thời gian:** giới hạn CPU, bộ nhớ, thời gian chạy, cường độ request; bảo đảm có thể dừng và hủy môi trường thử mà không ảnh hưởng dịch vụ khác.

Không nên mặc định rằng “Docker container”, “namespace riêng” hoặc “cùng mạng nội bộ” tự động có nghĩa là cô lập hoàn toàn. Ví dụ, một container vẫn có thể truy cập Internet nếu được cấp đường ra, nhìn thấy secret qua biến môi trường hoặc chạm vào host khi gắn Docker socket. **Ranh giới phải được cấu hình và kiểm chứng**.

### 2.2. Đại diện cho điều kiện khai thác có thật

**Cấu hình đại diện** không nhất thiết có cùng quy mô và mọi dữ liệu như production. Điều quan trọng là giữ lại **những thuộc tính có thể thay đổi kết luận của bài kiểm thử**:

| Khía cạnh | Thuộc tính nên đại diện | Nếu làm khác quá nhiều sẽ dẫn đến |
| --- | --- | --- |
| **Phiên bản phần mềm** | Mã nguồn/commit, thư viện, runtime, cấu trúc container, schema DB tương ứng bản cần kiểm thử | Quét một bản không chứa đường xử lý thực tế hoặc không tái hiện được lỗi |
| **Đường HTTP** | API route, reverse proxy, TLS, redirect, header, phương thức HTTP liên quan | Scanner thấy hành vi khác, hoặc không đi qua ranh giới dự kiến |
| **Xác thực** | Cùng loại session/token, kiểm tra chữ ký, thời hạn và cơ chế cấp danh tính | Đánh giá sai lỗi đăng nhập hoặc bỏ qua lớp bảo vệ quan trọng |
| **Phân quyền** | Vai trò, tenant, quyền sở hữu, chính sách từ chối mặc định, trạng thái tài nguyên | Không kiểm thử được BOLA/IDOR, BFLA hoặc cách ly tenant |
| **Dữ liệu và trạng thái** | Schema, ràng buộc, các kiểu bản ghi, trạng thái đơn hàng, quan hệ giữa chủ thể | Phép kiểm thử không kích hoạt đúng nhánh nghiệp vụ |
| **Cấu hình bảo mật** | Feature flag, cookie, CORS, security headers, cache, timeout, giới hạn kích thước và tốc độ | Tạo false positive hoặc false negative do khác cấu hình |
| **Phụ thuộc bên ngoài** | Hợp đồng API, kiểu response, lỗi, độ trễ, retry, idempotency trong stub/sandbox | Bỏ sót lỗi xử lý webhook, retry hoặc trạng thái giao dịch |
| **Quan sát và ghi nhận** | Log/audit, correlation ID, mức che dữ liệu, chỉ số và lỗi cần thiết | Không biết request thử đã tác động gì hay tại sao bị từ chối |

Ví dụ, có thể chỉ cần **hai tenant và năm bản ghi giả** để kiểm tra phân quyền đa tenant. Nhưng không thể xem bài kiểm thử đó là đại diện nếu staging **tắt kiểm tra tenant** hoặc mọi tài khoản đều là quản trị viên. Cấu hình đại diện cần giữ nguyên **ngữ nghĩa bảo mật** dù kích thước dữ liệu nhỏ hơn.

### 2.3. Các mức môi trường nên phân biệt

| Môi trường | Mục đích | Giới hạn thường gặp | Kiểm tra phù hợp |
| --- | --- | --- | --- |
| **Kiểm tra mã ở PR** | Phản hồi sớm khi sửa mã | Không cần ứng dụng đang chạy; có thể thiếu ngữ cảnh triển khai | Semgrep, CodeQL, kiểm thử đơn vị cho policy |
| **Lab cục bộ / CI tạm thời** | Tái hiện lỗi có thể lặp lại với dữ liệu giả | Có thể giản lược proxy/SSO hoặc hạ tầng cloud | Kiểm thử API, ZAP baseline, thử nghiệm chủ động có giới hạn |
| **Staging gần production** | Xác minh các đường triển khai và cấu hình bảo mật quan trọng | Cần quản trị tài khoản, tài nguyên và tác động tốt hơn | DAST, kiểm thử phân quyền, luồng đa bước, quan sát vận hành |
| **Production** | Hệ thống phục vụ người dùng thật | Rủi ro tác động trực tiếp đến dịch vụ/dữ liệu | Giám sát, kiểm tra cấu hình và hoạt động được duyệt, hạn chế tối đa thử nghiệm gây thay đổi |

Mục tiêu của bài này là dựng **lab/CI tạm thời** và cách bảo đảm nó có giá trị so với staging. Đối với những thay đổi cần độ trung thực cao hơn (ví dụ TLS, WAF, IAM, network policy cloud), dùng staging đã được bảo vệ và triển khai theo quy trình riêng.

## 3. Thiết kế mô hình trước khi triển khai

Giả sử ứng dụng bán hàng có `Order API`, cơ sở dữ liệu PostgreSQL, xác thực token, chức năng quản lý đơn hàng và webhook thanh toán. Mục tiêu là kiểm tra các rủi ro: SQL injection, truy cập đơn hàng của người khác, thiếu phân quyền API và chấp nhận webhook không hợp lệ.

### 3.1. Sơ đồ thành phần và ranh giới

```mermaid
flowchart TB
    subgraph CI[CI runner / máy phát triển được kiểm soát]
        SAST[Semgrep / CodeQL trên mã nguồn]
        ORCH[Orchestrator: tạo, seed, kiểm tra, dọn lab]
    end
    subgraph LAB[Mạng lab cô lập theo mỗi lần chạy]
        TEST[API test với tài khoản giả A / B / admin]
        ZAP[ZAP: quan sát và kiểm thử HTTP]
        APP[Order API - bản build cần kiểm chứng]
        DB[(PostgreSQL - dữ liệu tổng hợp)]
        MOCK[Mock payment / email / webhook]
        TEST -->|HTTP nội bộ| APP
        ZAP -->|HTTP nội bộ theo scope| APP
        APP -->|SQL| DB
        APP -->|API nội bộ| MOCK
    end
    ORCH -->|tạo và điều phối| LAB
    SAST -.->|kết quả ở cùng commit| ORCH
    PROD[(Dịch vụ và dữ liệu production)]
    LAB -.->|Không có đường truy cập được cấp| PROD
```

Đường nét đứt đến production **mô tả yêu cầu chính sách**, không phải tính năng tự động của sơ đồ. Nhóm phải kiểm tra mạng, tài khoản và cấu hình để bảo đảm request từ cả ZAP **và ứng dụng đích** không thể thoát tới hệ thống thật. Nếu tính năng cần gọi một nhà cung cấp bên ngoài, kết nối đó phải được tách thành sandbox/allowlist cụ thể; không để URL production lọt vào cấu hình lab.

### 3.2. Mô hình đe dọa cho chính môi trường kiểm thử

Phòng thử nghiệm cũng có bề mặt tấn công. Trước khi cấp quyền chạy active scan, ghi rõ:

| Tài sản cần bảo vệ | Kịch bản không mong muốn | Biện pháp thiết kế và phép kiểm tra |
| --- | --- | --- |
| Cơ sở dữ liệu production | Lab dùng nhầm `DATABASE_URL` thực | Dùng DB riêng với secret riêng; kiểm tra tên host/instance và cấm kết nối ngoài lab |
| Hệ thống thanh toán/email | Dữ liệu test tạo giao dịch hoặc gửi thông báo thật | Dùng mock/sandbox, giới hạn outbound, kiểm tra URL đích từ cấu hình chạy |
| Máy CI hoặc host | Container có quyền cao, gắn Docker socket hay thư mục nhạy cảm | Không mount socket/host secrets vào ứng dụng và scanner, chạy quyền tối thiểu |
| Khóa, token và dữ liệu kiểm thử | Secret bị ghi vào log hoặc báo cáo ZAP | Dùng secret ngắn hạn, che log, hạn chế đọc báo cáo, đặt chính sách lưu trữ |
| Các môi trường test khác | Scanner chạy nhầm container/project của người khác | Mỗi job có namespace/project/network và dữ liệu riêng, host đích được cố định |
| Tài nguyên CI | Quét quá mạnh gây cạn CPU/bộ nhớ hoặc treo job | Đặt timeout, giới hạn tài nguyên, lịch chạy, ngưỡng request và cơ chế dừng |

Một bài kiểm tra “không kết nối được production” phải thực hiện theo cách **không gửi tải thử nguy hiểm** đến production: đọc/kiểm chứng route, DNS, firewall rule, kiểm soát egress và thử kết nối không gây tác động tới đích kiểm soát riêng do nhóm sở hữu. Không kiểm tra khả năng cô lập bằng việc gửi payload tấn công tới máy thật.

## 4. Chuẩn bị cấu hình đại diện có thể tái tạo

### 4.1. Khóa phiên bản và ánh xạ cấu hình

Mỗi lần chạy cần biết **commit ứng dụng**, **artifact/container image**, **migration DB**, **quy tắc SAST**, **phiên bản ZAP** và **bộ test** nào đã được sử dụng. Dùng cùng artifact đã qua kiểm tra để triển khai staging khi quy trình phát hành cho phép, tránh build lại khác kết quả.

Tạo một danh sách các thuộc tính được giữ giống và những điểm khác có chủ đích:

```text
Thuộc tính         Production                 Security lab
Code/runtime       Bản phát hành đang xét      Cùng commit và runtime phù hợp
DB schema          Migration phiên bản N       Cùng migration N, ít dữ liệu giả
Authentication     Token/phiên có xác minh     Cùng kiểm tra, khóa & tài khoản test
Authorization      Vai trò/tenant thật         Cùng policy, chủ thể/tenant giả
Reverse proxy      TLS + header + routing      Proxy tương đương khi test yêu cầu
Payments/email     Nhà cung cấp thật           Mock/sandbox, không dùng tài khoản thật
Secrets            Secret production           Secret test độc lập, ngắn hạn
Network            Có dịch vụ bên ngoài        Outbound giới hạn hoặc bị chặn
```

Ví dụ, nếu một bài kiểm thử nhắm tới bảo vệ cookie (`Secure`, `SameSite`) hoặc việc chuyển tiếp header qua reverse proxy, lab **cần chạy qua HTTPS/proxy đại diện**. Không thể dùng kết quả quét trực tiếp `http://app:8080` để kết luận production đáp ứng những yêu cầu chỉ có ý nghĩa khi đi qua TLS/proxy.

### 4.2. Giữ cấu hình an toàn thay vì vô hiệu hóa bảo vệ

Những điều chỉnh dễ tạo kết luận sai gồm `AUTH_DISABLED=true`, `ALLOW_ALL_ROLES=true`, `SKIP_SIGNATURE_CHECK=true`, tắt tenant filter, hoặc sử dụng tài khoản `admin` cho mọi request. Tắt các kiểm soát này giúp phát triển nhanh nhưng phá hủy khả năng kiểm chứng chính hành vi bảo mật cần test.

Nếu test cần tạo danh tính giả, hãy dùng **identity provider chuyên cho test**, cặp khóa test hoặc fixture được cấp qua cơ chế xác thực **giống luồng thật**. Với external OAuth/OIDC, một nhà cung cấp giả lập có thể giúp kiểm tra issuer, audience, scopes và chữ ký, nhưng những giả định liên quan tới tích hợp thực vẫn cần kiểm chứng bổ sung trong staging gần production.

### 4.3. Dữ liệu tổng hợp có chủ đích

Một seed tối thiểu để kiểm tra quyền đơn hàng:

| Chủ thể | Tenant | Vai trò | Tài nguyên giả |
| --- | --- | --- | --- |
| `customer_a` | `tenant_1` | Customer | `order_a` thuộc A |
| `customer_b` | `tenant_1` | Customer | `order_b` thuộc B |
| `customer_c` | `tenant_2` | Customer | `order_c` thuộc C |
| `support_1` | `tenant_1` | Support trong phạm vi được phân công | Chỉ được xem những đơn được phân công |
| `finance_1` | `tenant_1` | Finance với quyền giới hạn | Được xử lý giao dịch giả theo chính sách |

Thêm đơn hàng ở các trạng thái `new`, `paid`, `shipped`, `cancelled`, giao dịch có webhook lặp và một tài nguyên không tồn tại. Bộ dữ liệu nhỏ nhưng có quan hệ sở hữu rõ giúp kiểm chứng **được phép / bị từ chối**, cùng tenant / khác tenant, trạng thái hợp lệ / không hợp lệ và hành vi chống xử lý lặp.

**Không chép nguyên dữ liệu production** chỉ để thấy “giống thật”. Thông tin cá nhân bị che một phần vẫn có thể là dữ liệu nhạy cảm; cần quy trình xử lý dữ liệu phù hợp. Với mục tiêu của bài này, ưu tiên dữ liệu giả sinh từ script fixture và xóa được sau test.

## 5. Ví dụ triển khai lab bằng Docker Compose

Ví dụ dưới đây minh họa cách đặt **ứng dụng, PostgreSQL và ZAP trên một mạng riêng**, không xuất bản cổng ứng dụng hoặc DB ra host. Đây là **khung mẫu cần điều chỉnh theo ứng dụng thực tế**: image ứng dụng, biến cấu hình DB, health check, dữ liệu seed và đường dẫn báo cáo phải khớp dự án. Chạy các bước trên máy/runner chuyên cho kiểm thử, không dùng máy chủ production.

```yaml
# compose.security-lab.yml (minh họa cấu trúc môi trường)
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: lab
      POSTGRES_USER: lab
      POSTGRES_PASSWORD: ${LAB_DB_PASSWORD:?Provide a lab-only password}
    tmpfs:
      - /var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U lab -d lab"]
      interval: 5s
      timeout: 3s
      retries: 12
    networks: [security_lab]

  app:
    image: ${APP_IMAGE:?Provide the application image for this commit}
    environment:
      APP_ENV: security-test
      DB_HOST: db
      DB_NAME: lab
      DB_USER: lab
      DB_PASSWORD: ${LAB_DB_PASSWORD:?Provide a lab-only password}
    depends_on:
      db:
        condition: service_healthy
    # Không khai báo ports: chỉ các container trong lab gọi trực tiếp.
    networks: [security_lab]

  zap:
    image: ghcr.io/zaproxy/zaproxy:stable
    profiles: [scan]
    command:
      - zap-baseline.py
      - -t
      - http://app:8080
      - -J
      - /zap/wrk/zap-baseline.json
    volumes:
      - ./scan-reports:/zap/wrk
    depends_on: [app]
    networks: [security_lab]

networks:
  security_lab:
    internal: true
```

Trong Compose này, `security_lab` với `internal: true` giúp cô lập mạng container khỏi các mạng bên ngoài theo cơ chế hỗ trợ của Docker. **Không nên xem đây là ranh giới bảo mật đầy đủ trong mọi môi trường**: cần kiểm tra các mạng khác được gắn vào container, quyền của Docker daemon/CI, host mount, secret và quy tắc firewall. Cũng cần giới hạn phạm vi DNS, kết nối ra bên ngoài và quyền mạng ở tầng runner hoặc hạ tầng nếu yêu cầu cô lập chặt chẽ.

Image `postgres:16-alpine` và `ghcr.io/zaproxy/zaproxy:stable` là ví dụ dễ đọc; trong pipeline tái lập nghiêm ngặt, hãy **pin phiên bản hoặc digest đã được đánh giá** và ghi phiên bản vào báo cáo. `APP_IMAGE` phải tham chiếu artifact gắn với commit/bản build cần kiểm thử. Không dùng một image tùy ý chỉ vì có cùng tên ứng dụng.

### 5.1. Các điểm phải điều chỉnh trước khi chạy

1. **Ứng dụng có thực sự nghe cổng 8080 không?** `http://app:8080` chỉ là địa chỉ mẫu. Nếu ứng dụng lắng nghe cổng khác hoặc bắt buộc HTTPS, đổi target và cấu hình proxy/cert tương ứng.
2. **Ứng dụng nhận biến DB như thế nào?** `DB_HOST`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` là tên minh họa, không phải chuẩn chung. Dùng đúng cơ chế cấu hình của ứng dụng.
3. **Ứng dụng đã sẵn sàng khi ZAP bắt đầu chưa?** `depends_on` với `app` không tự chờ ứng dụng sẵn sàng xử lý HTTP. Bổ sung health check/readiness phù hợp hoặc bước chờ có timeout trước khi chạy quét.
4. **Schema và fixture đã có chưa?** Khởi tạo migrations và seed dữ liệu giả bằng tác vụ có thể lặp lại, trước khi gửi request của scanner.
5. **Báo cáo có ghi ra được không?** Chuẩn bị thư mục `scan-reports` có quyền ghi thích hợp, cấu hình bảo vệ artifact và che thông tin nhạy cảm trong report.
6. **Cần kiểm thử giao thức TLS, SSO hoặc reverse proxy không?** Nếu có, thêm thành phần tương ứng **trong lab** và quét qua đúng điểm vào đã định nghĩa.

Một phiên chạy thường gồm các bước theo thứ tự:

```text
1. Tạo project/network/namespace riêng cho lần CI hiện tại
2. Đặt secret chỉ dùng trong lab và chọn image theo commit
3. Khởi động DB và ứng dụng; áp dụng migration và seed dữ liệu giả
4. Chờ readiness, xác nhận không có đường ra/đích ngoài phạm vi
5. Chạy API tests có xác thực, phân quyền và trạng thái
6. Chạy ZAP passive/baseline; active scan riêng khi được cho phép
7. Thu kết quả có phiên bản và kiểm tra các finding cần xác minh
8. Hủy tài nguyên tạm, xóa dữ liệu/secret test theo chính sách
```

Lưu ý: `zap-baseline.py` là lựa chọn minh họa cho **baseline scan chủ yếu sử dụng spider và phân tích thụ động**, không tương đương active scan đầy đủ. Đường dẫn, tham số và khả năng của image cần xác nhận theo phiên bản ZAP đã pin. Khi muốn kiểm tra chủ động, dùng **một job riêng** với phạm vi URL, phương thức, cường độ và thời gian chạy được duyệt; không đổi đơn giản sang active scan mà không xem xét tác động.

### 5.2. Khởi động và kết thúc một phiên chạy thử

Giả sử đã có image ứng dụng hợp lệ, fixture và biến môi trường test phù hợp; lệnh minh họa dưới đây dùng Compose file ở trên:

```bash
# Chạy tại thư mục chứa compose.security-lab.yml.
docker compose -f compose.security-lab.yml config --quiet
docker compose -f compose.security-lab.yml up -d db app

# Sau khi job readiness, migration và seed fixture hoàn tất:
docker compose -f compose.security-lab.yml --profile scan run --rm zap

# Dọn container, network và volume thuộc project lab của job này.
docker compose -f compose.security-lab.yml down --volumes --remove-orphans
```

Các lệnh trên **không tự cung cấp secret, image, migrations, fixture hoặc readiness**; chúng chỉ mô tả thứ tự vận hành. Thực tế cần thêm bước dựng dữ liệu, kiểm tra trạng thái và đảm bảo `down` được gọi **ngay cả khi test thất bại** (chẳng hạn `finally` trong script CI). Cần đặt **Compose project name riêng cho từng job** để tránh xung đột giữa các lần chạy song song; trước khi dọn, kiểm tra project đang trỏ đúng tài nguyên của lab.

Trong môi trường có giao thức TLS, dùng chứng chỉ test được cấp và tin cậy trong lab; không mặc định tắt xác minh TLS rồi coi bài kiểm thử chứng thực đường truyền là hợp lệ. Nếu bắt buộc cần một exception trong thử nghiệm riêng, phải ghi rõ phép thử nào **không còn đại diện** cho môi trường thật.

## 6. Kiểm soát mạng, bí mật và quyền cho scanner

### 6.1. Giới hạn đúng mục tiêu

Danh sách đích được quét phải được khai báo rõ: ví dụ chỉ `http://app:8080` trong namespace của lab, không thêm wildcard domain sản xuất hoặc mạng riêng của tổ chức. Khi ứng dụng có redirect, link API hoặc sitemap, cần bảo đảm scanner **không đi theo đường dẫn ra ngoài phạm vi**. Chế độ spider và active scan đều cần scope và policy tương ứng.

Để kiểm soát bề mặt mạng:

- Không xuất bản cổng DB hoặc API ra mọi interface host nếu test runner nội bộ đã truy cập được qua mạng container.
- Không gắn scanner vào mạng dùng cho production, không dùng VPN/credentials tổ chức làm đường truy cập ngầm đến tài nguyên khác.
- Nếu cần mở cổng cho người kiểm thử thủ công, chỉ giới hạn trên loopback hoặc cổng vào được bảo vệ; đóng ngay sau phiên kiểm thử.
- Giới hạn outbound của **cả scanner lẫn ứng dụng**. Một lỗi SSRF trong ứng dụng thử nghiệm vẫn có thể gửi request ra ngoài dù chính ZAP chỉ gọi một URL nội bộ.
- Với cloud/Kubernetes, thêm namespace, network policy, security group/egress policy, service account riêng; không coi namespace đơn lẻ là cơ chế cách ly mạng.

### 6.2. Danh tính và secret tách biệt

Tài khoản quét cần đủ quyền để bao phủ luồng mục tiêu nhưng không có quyền tác động dữ liệu thật. Ví dụ: một tài khoản khách A, khách B và nhân viên thử nghiệm có quyền giới hạn trên tenant giả. Với kiểm thử BOLA, **phải dùng ít nhất hai chủ thể** và tài nguyên có chủ sở hữu đã biết; nếu scanner luôn chạy bằng `admin`, nó có thể bỏ qua đúng đường phân quyền cần đo.

Các nguyên tắc vận hành là: secret được cấp qua CI secret manager, không commit vào `.env` dùng chung; secret chỉ hợp lệ trong lab; cấp quyền tối thiểu và thu hồi sau phiên; log/report phải che cookie, `Authorization`, khóa API, PII và webhook signature. Nên hạn chế người có quyền xem artifact quét vì chúng có thể chứa URL, tham số, cấu trúc API và dữ liệu response có giá trị đối với kẻ tấn công.

### 6.3. Sandbox cho phụ thuộc bên ngoài

Một ứng dụng dùng dịch vụ thanh toán không nên thay `PAYMENT_API_URL` bằng endpoint production và gắn thẻ “test” vào đơn hàng. Hãy mô phỏng kết quả hợp lệ, chữ ký sai, timeout, retry và sự kiện trùng; hoặc sử dụng **sandbox chính thức** nếu môi trường đó được cho phép và đã có tài khoản tách biệt.

Mock cần giữ **hợp đồng giao tiếp quan trọng cho bảo mật**: payload, thuật toán kiểm chứng chữ ký, header, độ trễ và quy tắc idempotency. Nếu mock bỏ qua chữ ký nhưng production yêu cầu chữ ký, bài kiểm thử ở lab không được dùng để khẳng định cơ chế xác thực webhook đã an toàn. Ngược lại, nếu mục đích chỉ là kiểm tra luồng phân quyền của Order API, một mock thanh toán đơn giản có thể là đủ miễn đã ghi rõ phạm vi.

## 7. Lựa chọn và chạy SAST/DAST trong môi trường phù hợp

**SAST** kiểm tra mã nguồn hoặc biểu diễn phân tích của chương trình; thường chạy ngay khi có pull request mà **không phải khởi động ứng dụng**. **DAST** gửi hoặc quan sát request đối với ứng dụng đang chạy; vì vậy độ đúng của kết quả phụ thuộc mạnh vào môi trường, dữ liệu, trạng thái, đường mạng và danh tính.

| Phép kiểm tra | Nơi nên chạy | Tiền điều kiện | Tác động cần quản lý |
| --- | --- | --- | --- |
| **Semgrep** | CI của pull request, máy phát triển | Có repository/commit, quy tắc và cấu hình liên quan | Chủ yếu đọc mã; quản lý quyền xem mã và kết quả |
| **CodeQL** | CI phân tích mã/build phù hợp | Ngôn ngữ và cách xây dựng database phân tích đúng | Tài nguyên CPU/thời gian, quyền đọc mã và artifact |
| **ZAP passive/baseline** | Lab hoặc staging được phép | Ứng dụng chạy và có URL/luồng HTTP phù hợp | Spider/request khám phá có thể chạm endpoint có hiệu ứng phụ; cần scope |
| **ZAP active scan** | Lab/staging riêng có dữ liệu giả | Phạm vi, cường độ, cửa sổ chạy, tài khoản và dừng khẩn đã được thiết lập | Có thể gửi input làm thay đổi trạng thái, tạo tải hoặc kích hoạt quy trình phụ |
| **Kiểm thử API phân quyền** | Lab/staging có fixture nhiều danh tính | Tài khoản A/B/tenant, quyền và tài nguyên có thật trong dữ liệu giả | Theo dõi dữ liệu trước/sau; reset fixture |
| **Kiểm thử hiệu năng/chịu tải** | Môi trường chuyên biệt với giới hạn tài nguyên | Kịch bản tải và ngưỡng dừng được duyệt | Tài nguyên, tính sẵn sàng; không gộp vào active scan thông thường |

### 7.1. Phối hợp theo thứ tự có giá trị

Một lần CI có thể bắt đầu với Semgrep/CodeQL để tìm chỗ nối SQL từ đầu vào không tin cậy, kiểm tra chính sách và secrets trong mã. Sau đó build cùng commit, triển khai vào lab, kiểm thử chức năng và quyền với fixture trước; ZAP baseline rà request/response; những finding cần kiểm chứng được đưa vào bước active scan có giới hạn hoặc rà soát thủ công ở staging.

Ví dụ, nếu Semgrep báo một lệnh gọi SQL có thể chèn chuỗi không an toàn nhưng ZAP không thấy dấu hiệu khi thử một endpoint, điều đó **không tự chứng minh cảnh báo sai**: route có thể chưa được bao phủ, thiếu phiên đăng nhập hoặc luồng chỉ xuất hiện khi có trạng thái dữ liệu cụ thể. Ngược lại, một lỗi `500` khi ZAP quét không tự khẳng định SQL injection nếu chưa chứng minh nguyên nhân và tác động.

### 7.2. Không đánh đổi cấu hình đại diện để tăng số lượng finding

Các thay đổi như tắt WAF, tắt xác thực, bỏ CSRF, cho phép tất cả origin hay dùng tài khoản DB nhiều quyền có thể khiến scanner dễ tiếp cận hơn nhưng **làm sai bối cảnh khai thác**. Có thể cấu hình một **luồng quét riêng** khi cần so sánh phản ứng ứng dụng trước và sau lớp bảo vệ, nhưng phải ghi rõ hai kết quả tương ứng **hai cấu hình khác nhau**. Không gộp chúng thành một kết luận “production có thể khai thác” khi chưa xác minh.

## 8. Xác nhận môi trường đã sẵn sàng trước khi quét

Một bài quét có ý nghĩa bắt đầu bằng **kiểm thử môi trường**. Tối thiểu cần phân biệt kết quả **PASS**, **FAIL** và **NOT TESTED** cho các điều kiện sau:

| Check ID | Cách xác minh an toàn | Kỳ vọng |
| --- | --- | --- |
| `ENV-01` | Ghi phiên bản ứng dụng, commit, image digest, migration và phiên bản scanner | Tái hiện được cùng cấu hình và dữ liệu |
| `ENV-02` | Kiểm tra route mạng, DNS và egress policy trong job lab | Không có route/quyền tới tài sản production; URL scanner thuộc allowlist |
| `ENV-03` | Kiểm tra secret nguồn cấu hình và quyền của tài khoản lab | Không có secret production; chỉ quyền tối thiểu |
| `ENV-04` | Kiểm tra migration, số tenant/role và các bản ghi fixture | A, B và tenant khác nhau có dữ liệu xác định |
| `ENV-05` | Đăng nhập và gọi endpoint bằng tài khoản hợp lệ và không hợp lệ | Xác thực thật sự được bật, token sai/hết hạn không được chấp nhận |
| `ENV-06` | A đọc tài nguyên A; B cố đọc tài nguyên A | Test dương tính thành công, test âm tính từ chối đúng chính sách |
| `ENV-07` | Gửi một sự kiện mock webhook hợp lệ và một sự kiện sai chữ ký | Hành vi phù hợp chính sách; không có giao dịch thật |
| `ENV-08` | Kiểm tra sẵn sàng của ứng dụng, DB và báo cáo đầu ra | Service health/readiness đạt, runner ghi được artifact |
| `ENV-09` | Kiểm tra cơ chế dừng và kết thúc job, cleanup sau lỗi | Hủy lab đúng project; không giữ lại dữ liệu hoặc secret trái chính sách |

Không bắt đầu active scan nếu chưa hoàn thành các điều kiện **ranh giới môi trường, đích được phép và dữ liệu giả**. Nếu `ENV-06` không thể chạy vì thiếu tài khoản B, kết luận đúng là **thiếu bao phủ kiểm thử phân quyền**, không phải “không có lỗ hổng”.

### 8.1. Phân biệt lỗi môi trường với finding bảo mật

| Hiện tượng | Nguyên nhân cần điều tra | Cách tránh kết luận sai |
| --- | --- | --- |
| ZAP nhận liên tục `401` | Token hết hạn, cấu hình đăng nhập sai, ứng dụng thật sự từ chối | Xác minh một request được cho phép bằng tài khoản kiểm thử trước khi đánh giá bao phủ |
| Nhiều response `403` | Chính sách phân quyền đúng, WAF, proxy hoặc thiếu quyền scanner | So sánh request và chính sách kỳ vọng, không tự coi `403` là lỗ hổng |
| ZAP không thấy endpoint nội bộ | API không có trong crawl, yêu cầu token/trạng thái, OpenAPI chưa import | Cung cấp danh sách API và kịch bản truy cập được phép; đo bao phủ |
| SAST báo SQL injection nhưng DAST không tái hiện | Đoạn mã không triển khai, dữ liệu không đi đến sink, route chưa được test | Truy luồng source→sink, xác minh commit và điều kiện chạy |
| Scanner báo thiếu header bảo mật | Lab đang quét trực tiếp app, production dùng reverse proxy thêm header | Nếu kiểm tra header, quét qua lớp proxy tương đương hoặc ghi rõ giới hạn |
| Kiểm thử phân quyền trả `404` cho mọi tài khoản | Fixture sai, ID không tồn tại, migration lỗi | Kiểm chứng người có quyền có thể đọc chính tài nguyên đó |
| Test webhook “thành công” dù mock không kiểm tra chữ ký | Mock quá đơn giản, khác hợp đồng thật | Bổ sung mô hình chữ ký hoặc chuyển kết luận thành `NOT TESTED` |

## 9. Tích hợp CI/CD theo vòng đời của môi trường

Mục tiêu không phải tạo một staging vĩnh viễn rồi quên cập nhật. Với mỗi pull request hoặc lần chuẩn bị phát hành, pipeline cần biết **khi nào dựng lab, khi nào quét và khi nào dọn**:

```mermaid
flowchart TD
    PR[Pull request: commit xác định] --> SCAN[SAST: Semgrep / CodeQL]
    SCAN --> BUILD[Build artifact và khóa cấu hình test]
    BUILD --> LAB[Tạo lab/network/secret tạm]
    LAB --> SEED[Migrate DB, seed fixture, chuẩn bị tài khoản]
    SEED --> GATE{Isolation + readiness + auth check PASS?}
    GATE -->|Không| STOP[Đánh dấu ENV FAIL; không active scan]
    GATE -->|Có| TEST[API test và ZAP passive/baseline]
    TEST --> ACTIVE{Có phạm vi và quyền chạy active scan?}
    ACTIVE -->|Có| DAST[ZAP active scan có giới hạn]
    ACTIVE -->|Không| REPORT[Tổng hợp kết quả và khoảng trống bao phủ]
    DAST --> REPORT
    REPORT --> CLEAN[Che dữ liệu, lưu artifact, hủy lab]
    STOP --> CLEAN
```

**Thực hành vận hành:**

1. Gán cho mỗi lần chạy một định danh và project/namespace riêng để tránh dùng chung DB, secret hay network.
2. Pin image và ruleset, chạy migrations/fixture có thể lặp lại. Đặt timeout cho bước seed, readiness và scan; job không đạt readiness phải thất bại rõ ràng.
3. Chạy **khẳng định chức năng và phân quyền tối thiểu** trước DAST để biết ứng dụng thực sự hoạt động trong cấu hình đại diện.
4. Tách ZAP passive/baseline khỏi active scan; chỉ active scan khi có phạm vi và các giới hạn đã duyệt.
5. Đính kèm log và report đã che dữ liệu cùng metadata commit/build, URL lab, danh sách endpoint, tài khoản/role giả và thời gian test.
6. Luôn chạy cleanup khi thành công, lỗi hoặc bị hủy; ghi nhận nếu cleanup thất bại, có cơ chế hết hạn và xử lý tài nguyên bị bỏ quên.

Có thể đặt cổng chất lượng chặn khi **cấu hình cô lập sai**, **test quyền trọng yếu thất bại** hoặc **finding nguy hiểm đã được xác nhận**. Cảnh báo SAST/DAST chưa xác minh nên đi vào quy trình phân loại với bằng chứng và chủ sở hữu. Không sử dụng duy nhất tổng số alert của ZAP để kết luận một bản phát hành an toàn hay không.

### 9.1. Dữ liệu tối thiểu trong báo cáo

```text
Run ID: PR-123-security-lab
Commit / build / schema: <commit> / <image digest> / <migration>
Environment: CI isolated lab, project namespace xác định
Target scope: http://app:8080 + các endpoint API cho phép
External dependencies: mock payment, fake email, no production routes
Test identities: A / B / C / support (tài khoản giả, không lưu token)
Scanners: Semgrep rule set, CodeQL database/query set, ZAP version/policy
Isolation / readiness: PASS | FAIL | NOT TESTED (kèm bằng chứng)
Coverage: endpoint, vai trò, trạng thái, passive/active scan đã chạy
Findings: severity, confidence, affected path, evidence, owner, triage
Disposition: confirmed | suspected | false positive | accepted risk
Retest: commit sửa lỗi, lần chạy lại, test hồi quy liên quan
Cleanup: đã hủy lab/secret/fixture theo chính sách
```

**Phân biệt ba loại bằng chứng:** kết quả scanner cho biết công cụ đã thấy gì; kết quả test API cho biết chính sách ứng dụng đã hoạt động ra sao; biên bản kiểm tra isolation cho biết phép thử diễn ra **trong phạm vi an toàn nào**. Một finding chỉ có ý nghĩa khi đi kèm bối cảnh môi trường và điều kiện quan sát được.

## 10. Bài tập thực hành: thiết kế security lab cho API đa tenant

Một nhóm xây dựng ứng dụng quản lý tài liệu có các chức năng `GET /documents/{id}`, `POST /documents`, `PATCH /documents/{id}`. Dữ liệu thuộc hai tenant; nhân viên có quyền xem tài liệu trong dự án được phân công. Production dùng HTTPS qua reverse proxy, JWT và cơ sở dữ liệu PostgreSQL. CI có thể chạy container nhưng **không được dùng dữ liệu hoặc tài khoản sản xuất**.

**Yêu cầu:** đề xuất thiết kế lab đủ để kiểm tra (1) đọc tài liệu vượt quyền, (2) đầu vào tìm kiếm có nguy cơ SQL injection, (3) cấu hình header web và (4) chỉ cho phép cập nhật thuộc tính được phân quyền. Xác định loại test, fixture, mức đại diện và điều kiện dừng.

### 10.1. Lời giải tham khảo

**Kiến trúc:** Order API được thay bằng Document API đúng commit; DB có schema production tương ứng nhưng dùng dữ liệu giả; proxy HTTPS test có cấu hình header phù hợp; JWT ký bằng khóa test; ZAP và runner API cùng mạng lab; mạng và secret bị tách khỏi production.

| Đe dọa | Fixture và test | Kỹ thuật phù hợp | Bằng chứng mong đợi |
| --- | --- | --- | --- |
| Đọc tài liệu người khác / tenant khác | A sở hữu `DOC-A`, B cùng tenant, C khác tenant; cả ba gọi `GET DOC-A` | API test nhiều phiên; SAST rà policy; DAST theo phiên có ngữ cảnh | A được phép, B/C bị từ chối và không nhận nội dung |
| SQL injection ở tham số tìm kiếm | Tìm đường dữ liệu HTTP → SQL, thử input an toàn trên staging | Semgrep/CodeQL trước; ZAP hoặc kiểm thử API xác nhận runtime | Truy vấn tham số, không có hành vi diễn giải input thành SQL trái phép |
| Header/cookie sai | Proxy TLS test cấu hình đại diện, xem response tại điểm vào HTTPS | ZAP passive và kiểm tra HTTP thủ công | Chính sách header/cookie đúng theo yêu cầu thực tế qua proxy |
| Sửa thuộc tính nhạy cảm | A sửa `title` và cố thêm trường `ownerId`, `tenantId`, `isPublic` trái quyền | API test âm tính; SAST rà mass assignment | Chỉ trường hợp lệ thay đổi, thuộc tính bảo vệ không bị ghi trái phép |

**Điều kiện dừng:** phát hiện URL/secret production trong lab; scanner bị redirect ra ngoài scope; thiếu kiểm soát outbound; quá giới hạn tài nguyên; dữ liệu thật xuất hiện; proxy/ứng dụng không đạt readiness; hoặc fixture bị mất khiến kết quả không còn xác minh được. Sau khi khắc phục điều kiện môi trường, chạy lại test để phân biệt lỗi thực với lỗi thiết lập.

### 10.2. Câu hỏi tự kiểm tra

1. **Vì sao môi trường cô lập chưa chắc đại diện?** Một lab có thể không ra Internet nhưng lại tắt xác thực, không có tenant hoặc dùng schema khác; kết quả phân quyền và DAST khi đó không phản ánh cấu hình cần kiểm tra.
2. **Vì sao môi trường đại diện chưa chắc an toàn?** Một staging gần production có thể vẫn dùng webhook hoặc secret thật, có đường truy cập production và dữ liệu nhạy cảm; active scan có thể gây tác động ngoài ý muốn.
3. **Vì sao Semgrep không cần môi trường DAST?** Semgrep phân tích mã và quy tắc tại commit; ZAP cần ứng dụng đang chạy và các điều kiện HTTP, phiên, trạng thái thích hợp.
4. **ZAP baseline không báo alert thì có nghĩa là bảo đảm không có SQL injection/BOLA không?** Không; phụ thuộc vào phạm vi khám phá, khả năng quan sát, loại kiểm tra và ngữ cảnh nghiệp vụ.
5. **Cách xác minh một test `403` không phải do ID sai?** Trước tiên dùng chủ sở hữu đọc thành công cùng tài nguyên giả, sau đó dùng chủ thể không có quyền để đối chiếu.

## 11. Checklist trước khi phê duyệt một môi trường thử bảo mật

- [ ] Mục tiêu, commit, phiên bản và **phạm vi endpoint** đã được xác định, có người chịu trách nhiệm.
- [ ] Có **mạng, quyền, tài khoản và secret riêng**, không có đường truy cập production không được phép.
- [ ] Dữ liệu là **fixture tổng hợp**, có chủ sở hữu, tenant, vai trò và các trạng thái nghiệp vụ cần kiểm tra.
- [ ] Cấu hình xác thực, phân quyền, schema, feature flag, proxy/TLS và header **giữ đúng những ngữ nghĩa bảo mật đang đánh giá**.
- [ ] Mọi phụ thuộc ngoài lab được mock/sandbox hoặc giới hạn đích theo chính sách đã duyệt.
- [ ] Scanner và ứng dụng được hạn chế egress; không gắn socket/volume/secret host quá phạm vi cần thiết.
- [ ] Đã qua **readiness** và đối chứng test cho phép/từ chối trước active scan.
- [ ] Có scope, thời gian, giới hạn tài nguyên và phương án dừng cho các phép kiểm tra chủ động.
- [ ] Semgrep, CodeQL, ZAP, test API và dữ liệu fixture gắn với cùng bản build cần xác minh.
- [ ] Kết quả quét được lưu có metadata, che thông tin nhạy cảm và ghi rõ các phần chưa bao phủ.
- [ ] Có quy trình phân loại false positive, xác minh lỗ hổng và chạy kiểm thử hồi quy.
- [ ] Có dọn dẹp tự động khi test thành công/thất bại và cơ chế phát hiện tài nguyên bị bỏ quên.

**Ghi nhớ:** một môi trường kiểm thử bảo mật tốt phải trả lời đồng thời hai câu hỏi: **“Có giới hạn được tác động của phép thử trong phạm vi đã cho phép không?”** và **“Điều kiện đang kiểm chứng có đại diện cho hệ thống cần bảo vệ không?”**. SAST giúp phát hiện vấn đề từ mã nguồn ngay trong CI; DAST và kiểm thử API cần ứng dụng hoạt động cùng dữ liệu, danh tính và chính sách phù hợp. Chỉ khi đạt cả hai yêu cầu, kết quả Semgrep, CodeQL, ZAP mới là bằng chứng có ích để ra quyết định bảo mật và phát hành.
