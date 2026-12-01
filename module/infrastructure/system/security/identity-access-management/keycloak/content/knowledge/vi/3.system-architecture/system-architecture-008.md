# Triển khai một máy, container và Kubernetes

Keycloak có thể chạy như một tiến trình trên máy chủ, một container hoặc một workload trong Kubernetes. Các hình thức này thay đổi cách đóng gói, khởi động và khôi phục tiến trình; chúng không tự thay thế thiết kế cơ sở dữ liệu, HTTPS, phân quyền quản trị hay kế hoạch phục hồi.

Bài học này thuộc chương **Kiến trúc hệ thống**, trình bày cách lựa chọn và đọc một mô hình triển khai Keycloak. Nội dung tập trung vào hạ tầng danh tính dùng chung, áp dụng cho ứng dụng tích hợp OIDC/SAML ở mọi nền tảng.

## 1. Kết quả cần đạt

Người học cần có khả năng:

- Phân biệt mô hình một máy với hình thức đóng gói bằng container và cơ chế điều phối bằng Kubernetes.
- Tách môi trường thử nghiệm khỏi cấu hình production.
- Xác định dữ liệu nào phải tồn tại qua việc thay tiến trình, container hoặc Pod.
- Cấu hình nhất quán hostname, HTTPS, reverse proxy và đường kết nối cơ sở dữ liệu.
- Giải thích nhiệm vụ của startup, readiness và liveness probe.
- Chỉ ra các thành phần vẫn có thể là điểm lỗi đơn dù Keycloak đã có nhiều replica.
- Chuẩn bị nâng cấp và khôi phục dựa trên phiên bản, image và dữ liệu tương thích.

Các ví dụ dưới đây là mẫu kiến trúc có điều kiện áp dụng rõ ràng. Giá trị trong dấu `<...>` cần được thay bằng phiên bản, image hoặc địa chỉ đã kiểm thử của môi trường; không phải thông số có thể sao chép nguyên để đưa lên production.

## 2. Ba cách triển khai không phải ba mức an toàn tự động

“Một máy”, “container” và “Kubernetes” mô tả những chiều khác nhau:

- **Một máy:** phạm vi hạ tầng; có thể chạy trực tiếp hoặc bằng container.
- **Container:** cách đóng gói và cô lập tiến trình; có thể chạy trên một hoặc nhiều máy.
- **Kubernetes:** nền tảng điều phối workload; có thể chạy một hoặc nhiều replica trên một hoặc nhiều node.

Vì vậy, một container trên một VM vẫn phụ thuộc VM đó. Một Pod trong cụm Kubernetes cũng có thể chỉ có một replica. Ngược lại, triển khai nhiều máy không bắt buộc phải dùng Kubernetes.

| Tiêu chí | Tiến trình trên một máy | Container trên máy chủ | Kubernetes |
|---|---|---|---|
| Đóng gói | Bản phân phối và cấu hình máy | Image và cấu hình runtime | Image, workload, Service và chính sách cụm |
| Khởi động lại | Service manager | Container runtime hoặc công cụ quản lý | Controller và kubelet |
| Khả năng lặp lại | Phụ thuộc mức tự động hóa máy | Dễ tái tạo image nhất quán hơn | Có khai báo trạng thái mong muốn |
| Độ phức tạp vận hành | Thấp hơn khi quy mô nhỏ | Thêm mạng, image và volume | Thêm điều phối, ingress, scheduling và RBAC |
| Tự bảo đảm HA? | Không | Không | Không |

Chọn mô hình dựa trên năng lực vận hành, yêu cầu sẵn sàng và hệ sinh thái sẵn có. Không đưa hệ thống lên Kubernetes chỉ để có tên công nghệ trong sơ đồ; cũng không giữ trên một máy nếu thời gian ngừng dịch vụ dự kiến vượt yêu cầu kinh doanh.

## 3. Thành phần cần có ở mọi mô hình

```mermaid
flowchart LR
    U[Trình duyệt và ứng dụng] -->|HTTPS công khai| P[Reverse proxy / Load balancer]
    P -->|HTTP nội bộ hoặc HTTPS| K[Keycloak]
    K --> D[(Cơ sở dữ liệu bền vững)]
    K --> I[IdP / LDAP / SMTP nếu có]
    M[Giám sát nội bộ] --> H[Management endpoint]
    H --- K
    A[Quản trị viên qua đường được kiểm soát] --> P
```

Sơ đồ không yêu cầu luôn phải có reverse proxy. Keycloak có thể phục vụ HTTPS trực tiếp nếu thiết kế chọn cách đó. Khi có proxy, phải xác định chỗ kết thúc TLS và các địa chỉ được tin cậy.

### 3.1. Danh tính công khai của dịch vụ

Ví dụ URL công khai:

```text
https://sso.example.com
```

Issuer của realm `acme` thường là:

```text
https://sso.example.com/realms/acme
```

Hostname này là một phần của hợp đồng với ứng dụng, không chỉ là tên tiện nhớ của máy chủ. Đổi máy, container hoặc Pod không nên kéo theo đổi issuer tùy ý.

Ứng dụng có thể đang tin issuer cũ, callback đã đăng ký có thể phụ thuộc hostname và email hành động có thể chứa URL do Keycloak tạo. Vì vậy, DNS, chứng thư và cấu hình hostname phải đi cùng kế hoạch triển khai.

### 3.2. Dữ liệu bền vững và thành phần có thể tái tạo

| Nhóm | Ví dụ | Yêu cầu thiết kế |
|---|---|---|
| Dữ liệu vận hành của Keycloak | Cấu hình realm, người dùng, client và trạng thái lưu theo cấu hình | Cơ sở dữ liệu và quy trình backup/restore phù hợp |
| Image hoặc bản phân phối | Phiên bản Keycloak, theme, phần mở rộng được phép | Tái tạo được từ nguồn kiểm soát |
| Cấu hình môi trường | Hostname, DB host, cổng và tham số proxy | Khai báo và quản lý thay đổi |
| Secret | Mật khẩu DB, credential bootstrap, private key nếu sử dụng | Hạn chế quyền đọc, cấp phát và xoay vòng |
| Log và chỉ số | Sự kiện và dữ liệu vận hành | Thu thập ngoài vòng đời tiến trình |

Chi tiết lưu phiên và cache phụ thuộc phiên bản, chế độ và cấu hình. Không mặc định rằng mọi trạng thái chỉ nằm trong RAM, cũng không mặc định rằng sao chép thư mục container sẽ sao lưu đầy đủ dữ liệu danh tính.

Không dựa vào filesystem có thể mất của container hoặc Pod làm nơi duy nhất giữ dữ liệu cần khôi phục. Cũng không suy ra rằng gắn một volume vào container Keycloak đã tự giải quyết độ bền của cơ sở dữ liệu bên ngoài.

## 4. Môi trường development và production

Keycloak có chế độ phát triển giúp khởi động nhanh cho thử nghiệm. Ví dụ container lab có thể dùng `start-dev`. Production cần cấu hình rõ cơ sở dữ liệu, hostname, HTTPS hoặc TLS termination và các yêu cầu vận hành phù hợp. [Hướng dẫn cấu hình production](https://www.keycloak.org/server/configuration-production).

### 4.1. Ví dụ lab bằng container

Giả sử biến môi trường `KC_BOOTSTRAP_ADMIN_PASSWORD` đã được cấp một giá trị dành riêng cho lab qua cơ chế phù hợp. Lệnh PowerShell minh họa:

```powershell
docker run --rm --name keycloak-lab `
  -p 127.0.0.1:8080:8080 `
  --env KC_BOOTSTRAP_ADMIN_USERNAME=lab-admin `
  --env KC_BOOTSTRAP_ADMIN_PASSWORD `
  quay.io/keycloak/keycloak:<VERSION_DA_KIEM_THU> start-dev
```

Điểm cần đọc trong ví dụ:

- Cổng chỉ được công bố trên loopback của máy chạy Docker.
- Image phải được ghim vào phiên bản đã chọn, thay vì để thay đổi ngầm theo một tag chuyển động.
- `--rm` phù hợp với ý định thử nghiệm có thể hủy; trạng thái chỉ nằm trong container có thể mất khi container bị xóa.
- Credential lab không được dùng lại làm credential production.

Truy cập từ máy chạy container qua `http://localhost:8080`. Đây là môi trường học luồng và thử cấu hình, không phải mô hình công bố dịch vụ danh tính ra Internet.

### 4.2. Production không chỉ là đổi tên lệnh

Chuyển từ `start-dev` sang `start` là một phần của việc chọn chế độ chạy. Những việc còn lại gồm:

1. Chọn DB được hỗ trợ và cấu hình dữ liệu bền vững.
2. Xác định URL công khai và HTTPS.
3. Kiểm soát đường quản trị, secret và tài khoản khởi tạo.
4. Chuẩn bị health check, log, cảnh báo và tài nguyên.
5. Kiểm thử khởi động lại, phục hồi dữ liệu và nâng cấp.

Một ứng dụng vẫn đăng nhập được trong lần thử đầu không chứng minh năm nhóm yêu cầu trên đã được đáp ứng.

## 5. Triển khai trực tiếp trên một máy

Mô hình ví dụ:

```text
Internet → HTTPS proxy trên VM → Keycloak trên VM → DB bên ngoài
```

Có thể dùng mô hình này khi quy mô và thời gian ngừng cho phép, đội vận hành quen quản lý máy chủ và đã có cơ chế backup, giám sát phù hợp.

### 5.1. Phân tách tiến trình và cấu hình

Tổ chức bản phân phối theo phiên bản, cấu hình môi trường và secret theo các khu vực quản lý riêng. Chạy bằng tài khoản hệ điều hành có quyền cần thiết, không dùng tài khoản quản trị hệ điều hành cho mọi thao tác.

Service manager chịu trách nhiệm khởi động, dừng có kiểm soát và phục hồi tiến trình theo chính sách. Thiết lập giới hạn tài nguyên và quyền đọc file phù hợp. Nếu service manager liên tục khởi động lại một tiến trình không kết nối được DB, đó chưa phải là phục hồi dịch vụ.

Ví dụ phần cấu hình không chứa secret cho mô hình proxy kết thúc TLS:

```properties
# keycloak.conf - minh họa
hostname=https://sso.example.com
http-enabled=true
proxy-headers=xforwarded

db=postgres
db-url-host=db.internal.example
db-url-database=keycloak

health-enabled=true
```

Mẫu này giả định proxy gửi đúng `X-Forwarded-*`, kết nối đến HTTP nội bộ của Keycloak và không cho client bên ngoài truy cập trực tiếp cổng backend. Credential DB phải được cấp riêng. Các tham số host/database ở trên chỉ có tác dụng theo quy tắc cấu hình DB; nếu dùng URL DB đầy đủ, phải xem tham số nào bị thay thế hoặc bỏ qua. [Tham chiếu cấu hình Keycloak](https://www.keycloak.org/server/all-config).

### 5.2. Giới hạn của một máy

Nếu VM duy nhất bị lỗi, người dùng có thể không đăng nhập mới hoặc refresh token được trong thời gian khôi phục. API xác minh JWT cục bộ có thể tiếp tục chấp nhận token còn hiệu lực theo chính sách của nó, nhưng điều đó không đồng nghĩa nền tảng danh tính vẫn sẵn sàng.

Đặt DB trên cùng VM làm đơn giản cài đặt nhưng kết hợp nhiều điểm lỗi: mất máy có thể làm mất cả tiến trình và bản dữ liệu đang hoạt động. Nếu chọn cách đó, phải đánh giá sự cố máy, độ bền đĩa và khả năng phục hồi từ bản sao ngoài máy.

Khởi động lại tự động giúp xử lý một số lỗi tiến trình; nó không sửa được hỏng đĩa, mất mạng hoặc lỗi cấu hình lặp lại.

## 6. Container: image bất biến, cấu hình ở runtime

Container giúp đóng gói nhất quán phiên bản Keycloak và các tài nguyên cần đi kèm. Không sửa thủ công container đang chạy rồi coi đó là trạng thái chuẩn; container thay thế sẽ quay về nội dung image ban đầu.

Keycloak hỗ trợ chuẩn bị image tối ưu trước và chạy bằng `start --optimized`. Một số lựa chọn được quyết định ở bước build, trong khi hostname hoặc credential được cấp cho môi trường khi chạy. [Cấu hình và tối ưu khởi động](https://www.keycloak.org/server/configuration).

### 6.1. Ví dụ image tối ưu

Ví dụ Containerfile dùng một image nguồn được ghim phiên bản hoặc digest:

```dockerfile
ARG KEYCLOAK_IMAGE
FROM ${KEYCLOAK_IMAGE} AS builder
ENV KC_DB=postgres
ENV KC_HEALTH_ENABLED=true
RUN /opt/keycloak/bin/kc.sh build

FROM ${KEYCLOAK_IMAGE}
COPY --from=builder /opt/keycloak/ /opt/keycloak/
ENV KC_DB=postgres
ENTRYPOINT ["/opt/keycloak/bin/kc.sh"]
```

Truyền `KEYCLOAK_IMAGE` bằng giá trị image Keycloak đã kiểm thử khi build. Đặt tag hoặc digest nội bộ cho image kết quả và sử dụng cùng image đó qua các môi trường được phê duyệt.

Ví dụ chỉ đưa lựa chọn DB vendor và health vào bước build. Không đưa mật khẩu, private key hoặc credential bootstrap vào `ARG`, `ENV`, lớp image hay file được copy trong quá trình build. Các lớp image và dữ liệu build có vòng đời chia sẻ khác với secret của môi trường.

Hướng dẫn container chính thức mô tả cách build image, sử dụng chế độ tối ưu và dừng container đúng cách. [Chạy Keycloak bằng container](https://www.keycloak.org/server/containers).

### 6.2. Ví dụ runtime trên một máy có proxy

Đoạn Compose sau chỉ minh họa dịch vụ Keycloak với DB bên ngoài. Proxy HTTPS đã được cấu hình riêng và có quyền truy cập cổng loopback trên máy chủ:

```yaml
services:
  keycloak:
    image: registry.example.com/iam/keycloak:<VERSION_NOI_BO>
    command: ["start", "--optimized"]
    restart: unless-stopped
    environment:
      KC_HOSTNAME: https://sso.example.com
      KC_HTTP_ENABLED: "true"
      KC_PROXY_HEADERS: xforwarded
      KC_DB: postgres
      KC_DB_URL_HOST: db.internal.example
      KC_DB_URL_DATABASE: keycloak
      KC_DB_USERNAME: ${KC_DB_USERNAME:?Can_cap_DB_username}
      KC_DB_PASSWORD: ${KC_DB_PASSWORD:?Can_cap_DB_password}
    ports:
      - "127.0.0.1:8080:8080"
      - "127.0.0.1:9000:9000"
```

Điều kiện áp dụng:

- Image đã build với health được bật và DB vendor tương ứng.
- DB đã được cấp phát; mạng, quyền và chính sách mã hóa kết nối DB được cấu hình theo môi trường.
- Hai biến credential được cấp cho Compose từ cơ chế quản lý phù hợp; không commit giá trị vào repository.
- Tài khoản quản trị ban đầu đã được xử lý bằng quy trình bootstrap riêng.
- Cổng management chỉ dùng cho giám sát nội bộ trên host, không được proxy ra Internet.

Nếu proxy cũng là container, loopback trong container proxy không phải loopback của host hoặc container Keycloak. Khi đó phải thiết kế mạng container và tên dịch vụ tương ứng, thay vì dùng nguyên giả định của ví dụ trên.

`restart` chỉ mô tả chính sách khởi động lại container. Nó không tạo một replica ở máy khác và không đảm bảo DB khả dụng.

### 6.3. Dừng và thay container

Cần để Keycloak nhận tín hiệu dừng đúng cách và có thời gian hoàn tất xử lý trước khi bị buộc kết thúc. Nếu thêm script entrypoint, script phải chuyển tiếp việc điều khiển tiến trình phù hợp, thay vì giữ tiến trình Keycloak ở phía sau mà không nhận tín hiệu.

Khi triển khai image mới, kiểm tra trạng thái sẵn sàng và việc rút instance cũ khỏi luồng request. Không dùng việc “container mới đã có PID” làm điều kiện xác nhận dịch vụ đã phục vụ đăng nhập được.

## 7. HTTPS, hostname và reverse proxy

Có ba kiểu đường truyền thường gặp:

| Kiểu | Đường người dùng → proxy | Đường proxy → Keycloak | Điều cần kiểm soát |
|---|---|---|---|
| TLS termination | HTTPS | HTTP trong vùng mạng được bảo vệ | Không cho vượt proxy, header tin cậy |
| TLS re-encryption | HTTPS | HTTPS | Chứng thư và xác minh ở cả hai chặng |
| TLS passthrough | TLS đi xuyên proxy | TLS kết thúc ở Keycloak | Chứng thư do Keycloak phục vụ, khả năng điều khiển HTTP khác |

Không mặc định bật `http-enabled=true` khi không có thiết kế bảo vệ chặng backend. Mẫu ở phần trước chọn TLS termination; nếu triển khai HTTPS trực tiếp, cần cấu hình chứng thư và private key tương ứng thay cho giả định đó.

Khi xử lý proxy header, proxy phải thiết lập hoặc ghi đè giá trị đáng tin cậy và chặn đường truy cập trực tiếp không được phép. Tùy phiên bản có thể cấu hình thêm tập địa chỉ proxy được tin. Cổng phục vụ ứng dụng thường là `8443`, hoặc `8080` khi bật HTTP; cổng management mặc định là `9000` và không nên được công bố qua proxy công khai. [Hướng dẫn reverse proxy](https://www.keycloak.org/server/reverseproxy).

Nếu công bố Keycloak dưới prefix như `/identity`, phải thống nhất prefix trong cấu hình và định tuyến. Sau triển khai, đọc discovery để kiểm tra issuer, endpoint, scheme, host và path. Không chữa URL sai bằng cách tắt kiểm tra issuer tại ứng dụng.

Hostname quản trị riêng cũng không tự tạo ra giới hạn mạng cho mọi đường quản trị. Kiểm tra cả Admin Console và Admin REST API theo quy tắc ingress thực tế.

## 8. Kubernetes: từ container thành workload được quản lý

Mô hình thường gặp:

```mermaid
flowchart TB
    C[Client / trình duyệt] --> LB[Load balancer / Ingress TLS]
    LB --> S[Service nội bộ]
    S --> P1[Pod Keycloak]
    P1 --> DB[(DB bên ngoài workload)]
    OP[Operator hoặc controller] --> P1
    MON[Giám sát và kubelet] --> MG[Management port của Pod]
    MG --- P1
    SEC[Secret / cấu hình được cấp phát] --> P1
```

Vai trò của các đối tượng:

- **Workload controller:** duy trì số Pod và cấu hình mong muốn.
- **Service:** cung cấp điểm truy cập ổn định tới các Pod phù hợp và sẵn sàng.
- **Ingress hoặc gateway:** tiếp nhận lưu lượng từ bên ngoài theo thiết kế TLS/định tuyến.
- **Secret và cấu hình:** cấp dữ liệu môi trường mà image không chứa sẵn.
- **Probe:** giúp nền tảng biết khi nào Pod có thể nhận tải hoặc cần khởi động lại.

### 8.1. Operator hoặc quản lý manifest trực tiếp

Keycloak có Operator chính thức để quản lý triển khai trên Kubernetes hoặc OpenShift. Operator cần được cài tương thích với phiên bản được sử dụng; nó không tự quản lý cơ sở dữ liệu cho người vận hành. [Triển khai cơ bản bằng Keycloak Operator](https://www.keycloak.org/operator/basic-deployment).

Chọn một chủ thể quản lý rõ ràng. Nếu Operator sở hữu workload, không chỉnh tay tài nguyên con mà mong thay đổi được giữ nguyên mãi; controller có thể khôi phục trạng thái theo khai báo nó quản lý.

Có thể quản lý workload bằng manifest hoặc công cụ đóng gói khác khi đội vận hành hiểu và chịu trách nhiệm cho cấu hình đó. Dù chọn cách nào, phải kiểm soát phiên bản image, chính sách nâng cấp và các tùy chọn tương thích. Không trộn lẫn ví dụ Custom Resource từ các phiên bản Operator khác nhau.

### 8.2. Một replica để hiểu đường triển khai

Manifest rút gọn sau dùng `Deployment` với một replica và chiến lược thay thế có thể gây gián đoạn. Nó phục vụ việc đọc các mối nối, chưa phải mẫu HA. Nếu môi trường dùng Operator, hãy thể hiện các cấu hình qua Custom Resource được hỗ trợ thay vì áp dụng thêm workload trùng chức năng.

Các giả định:

- Image nội bộ đã được build với PostgreSQL và health.
- Secret `keycloak-db` đã được cấp phát an toàn với hai key `username`, `password`.
- Tài khoản quản trị ban đầu đã được xử lý riêng.
- Ingress HTTPS đã có và gửi `X-Forwarded-*` đúng; đường HTTP tới Pod chỉ mở cho nguồn hợp lệ.
- DB tồn tại tại hostname minh họa và có cấu hình bảo vệ kết nối tương ứng.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: keycloak-example
spec:
  replicas: 1
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: keycloak-example
  template:
    metadata:
      labels:
        app: keycloak-example
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: keycloak
          image: registry.example.com/iam/keycloak:<VERSION_NOI_BO>
          args: ["start", "--optimized"]
          ports:
            - name: http
              containerPort: 8080
            - name: management
              containerPort: 9000
          env:
            - name: KC_HOSTNAME
              value: https://sso.example.com
            - name: KC_HTTP_ENABLED
              value: "true"
            - name: KC_PROXY_HEADERS
              value: xforwarded
            - name: KC_DB
              value: postgres
            - name: KC_DB_URL_HOST
              value: db.internal.example
            - name: KC_DB_URL_DATABASE
              value: keycloak
            - name: KC_DB_USERNAME
              valueFrom:
                secretKeyRef:
                  name: keycloak-db
                  key: username
            - name: KC_DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: keycloak-db
                  key: password
          startupProbe:
            httpGet:
              path: /health/started
              port: management
            periodSeconds: 10
            failureThreshold: 60
          readinessProbe:
            httpGet:
              path: /health/ready
              port: management
            periodSeconds: 10
          livenessProbe:
            httpGet:
              path: /health/live
              port: management
            periodSeconds: 10
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: keycloak-example
spec:
  selector:
    app: keycloak-example
  ports:
    - name: http
      port: 8080
      targetPort: http
```

Các giá trị thời gian chỉ minh họa và phải được đo lại. Management không được đưa vào Service phục vụ người dùng. Kubernetes HTTP probe đến Pod không cần Service công khai cho cổng này.

Ví dụ dùng HTTP cho health theo giả định runtime không cấu hình TLS tại Keycloak. Nếu management dùng HTTPS, đổi scheme và cấu hình truy cập probe tương ứng. Nếu có base path hoặc tùy biến management endpoint, đường probe cũng phải được đối chiếu lại.

Manifest chưa mô tả Ingress, NetworkPolicy, tài nguyên CPU/RAM, đường quản trị, bảo vệ DB hay việc cấp phát Secret. Những phần đó phải được bổ sung theo môi trường trước khi đánh giá triển khai production.

### 8.3. Không chọn controller chỉ vì có chữ “state”

Dữ liệu danh tính bền vững ở DB không có nghĩa cứ dùng `StatefulSet` là dữ liệu đã được bảo vệ. Ngược lại, chọn `Deployment` không làm mọi trạng thái của Keycloak trở thành không quan trọng.

Controller và cơ chế discovery cần phù hợp với phiên bản Keycloak, Operator và kiến trúc cụm được chọn. Nếu dùng Operator, ưu tiên để Operator quản lý những chi tiết nó hỗ trợ. Không tự thay loại workload mà chưa hiểu các yêu cầu định danh node, cache và nâng cấp.

## 9. Probe phải đo đúng điều kiện

Keycloak cung cấp các endpoint health khi được bật, gồm startup, readiness và liveness. Vị trí và điều kiện kiểm tra cụ thể phải được đối chiếu với phiên bản và cấu hình. [Health check của Keycloak](https://www.keycloak.org/server/health).

| Probe | Câu hỏi | Phản ứng dự kiến của nền tảng |
|---|---|---|
| Startup | Instance đã đi qua điều kiện khởi động được kiểm tra chưa? | Cho phép cửa sổ khởi động phù hợp |
| Readiness | Instance có thể nhận request theo tiêu chí sẵn sàng không? | Loại khỏi điểm nhận lưu lượng khi chưa sẵn sàng |
| Liveness | Instance còn sống theo kiểm tra đã chọn không? | Có thể khởi động lại khi thất bại đủ ngưỡng |

Kubernetes không chạy liveness/readiness trước khi startup probe thành công nếu startup probe được cấu hình. Readiness thất bại và liveness thất bại có tác động khác nhau. [Tài liệu probe Kubernetes](https://kubernetes.io/docs/concepts/workloads/pods/probes/).

Các sai lầm dễ gặp:

- Dùng “cổng TCP đã mở” làm bằng chứng duy nhất rằng việc đăng nhập đã sẵn sàng.
- Đặt liveness quá gắt khiến tiến trình bị giết trong lúc khởi tạo dài.
- Dùng cùng một tiêu chí phụ thuộc bên ngoài cho mọi probe mà không hiểu hệ quả khởi động lại hàng loạt.
- Không kiểm tra scheme hoặc path management sau khi đổi TLS/base path.
- Dùng probe thành công thay cho kiểm thử luồng đăng nhập người dùng.

Health phản ánh tiêu chí được triển khai trong endpoint. Cần thêm một phép kiểm tra hành trình hoặc kiểm tra tổng hợp phù hợp để biết DNS, ingress, discovery và tích hợp client bên ngoài vẫn hoạt động.

## 10. Secret, bootstrap và quyền vận hành

Tài khoản quản trị khởi tạo cần được xử lý như một bước trong vòng đời triển khai. Cơ chế bootstrap phụ thuộc phiên bản; dùng tài liệu của bản đang chạy, bảo vệ credential và hoàn tất quy trình chuyển sang tài khoản quản trị thường trực theo chính sách.

Không để một mật khẩu quản trị cố định trong image, Compose được chia sẻ hoặc manifest. Cũng không giả định đổi biến bootstrap ở lần restart sẽ tự đổi mật khẩu của một tài khoản đã tồn tại.

Trong Kubernetes, tham chiếu `secretKeyRef` giúp tách giá trị khỏi manifest workload, nhưng vẫn phải quản lý ai được đọc Secret hoặc tạo Pod có thể sử dụng nó. Base64 trong YAML không phải mã hóa bảo mật; cần kiểm soát truy cập và chính sách mã hóa lưu trữ phù hợp. [Thực hành quản lý Secret Kubernetes](https://kubernetes.io/docs/concepts/security/secrets-good-practices/).

Tách quyền vận hành cụm khỏi quyền quản trị realm khi có thể. Người được sửa image hoặc cấp secret cho workload có tác động rộng đến dịch vụ danh tính; cần được đưa vào mô hình quyền của hệ thống.

## 11. Tăng replica và độ sẵn sàng cao

Đổi `replicas: 1` thành `replicas: 2` không hoàn thành một thiết kế HA. Cần đánh giá:

1. **Cụm Keycloak:** discovery, trao đổi giữa node, cache và hành vi phiên phù hợp cấu hình.
2. **Cơ sở dữ liệu:** khả dụng, giới hạn kết nối, failover và độ trễ.
3. **Hạ tầng tiếp nhận:** ingress, load balancer, DNS và chứng thư.
4. **Phân bố replica:** nhiều Pod có thực sự nằm trên các miền lỗi khác nhau không.
5. **Thay đổi có kiểm soát:** readiness, drain, dừng êm và tương thích phiên bản khi nâng cấp.
6. **Kiểm chứng sự cố:** mất một Pod, một node hoặc DB bị gián đoạn ảnh hưởng thế nào.

Nếu hai Pod ở cùng một node, lỗi node có thể làm mất cả hai. Nếu nhiều Pod dùng một DB không có khả năng phục hồi phù hợp, DB vẫn là điểm ảnh hưởng chung.

Cần tính tổng pool kết nối DB theo số instance và tải thực tế. Nhân đôi replica có thể tăng áp lực DB thay vì tăng gấp đôi khả năng phục vụ. Hệ thống đăng nhập còn có các tải không giống nhau: đăng nhập tương tác, refresh token, truy vấn người dùng và thao tác quản trị.

Autoscaling cần dựa trên số liệu và hành vi khởi động. Việc tăng replica sau khi tải tăng không giúp ngay nếu instance cần thời gian dài để sẵn sàng hoặc DB đã bão hòa.

## 12. Nâng cấp, backup và khôi phục

### 12.1. Ghim phiên bản và thay đổi có thể truy vết

Mỗi bản triển khai cần xác định được:

```text
Phiên bản Keycloak
Digest hoặc tag image nội bộ
Phiên bản cấu hình triển khai
Phiên bản theme/phần mở rộng nếu có
Yêu cầu tương thích cơ sở dữ liệu
```

Không dùng tag chuyển động làm bằng chứng rằng các môi trường đang chạy cùng nội dung. Với image tùy biến, lưu được nguồn và quy trình build để tái tạo bản đã phát hành.

### 12.2. Backup khác export cấu hình

Export cấu hình realm có ích cho một số quy trình, nhưng không nên mặc định nó là bản thay thế đầy đủ của backup DB và các tài nguyên liên quan. Kế hoạch khôi phục cần xem dữ liệu, secret, chứng thư hoặc vật liệu khóa được lưu bên ngoài, image và cấu hình.

Đặt mục tiêu mất dữ liệu cho phép và thời gian phục hồi. Sau đó kiểm thử restore trong môi trường cô lập, gồm cả việc ứng dụng nhận diện đúng issuer, đúng người dùng và đúng quyền sau phục hồi.

Không chỉ kiểm tra “DB restore không báo lỗi”. Một realm phục hồi với hostname hoặc secret không phù hợp vẫn có thể làm hỏng callback, gửi email sai URL hoặc mất kết nối IdP.

### 12.3. Rollback không chỉ là chạy image cũ

Một phiên bản mới có thể thay đổi schema hoặc dữ liệu. Khả năng quay lại bản cũ phải dựa trên hướng dẫn nâng cấp và trạng thái DB tương thích, không chỉ giữ tag image trước đó.

Với rolling update, phải xác nhận các phiên bản được phép cùng hoạt động và cơ chế nâng cấp hỗ trợ. Không mặc định mọi cặp phiên bản Keycloak đều có thể chạy cạnh nhau trong cùng một cụm.

Trước thay đổi lớn, chuẩn bị điểm khôi phục, xác nhận thời gian khởi động/migration và điều kiện dừng triển khai. Với một replica và chiến lược thay thế, lịch gián đoạn phải được xem là một phần của kế hoạch.

## 13. Chẩn đoán theo lớp

| Triệu chứng | Lớp cần kiểm tra trước | Bằng chứng nên thu thập |
|---|---|---|
| Tiến trình không lên | Cấu hình, DB và quyền runtime | Log khởi động đã làm sạch secret |
| Container cứ khởi động lại | Lỗi tiến trình, giới hạn tài nguyên hoặc policy | Exit reason, thời điểm restart, log trước đó |
| Pod chạy nhưng không Ready | Probe và khả năng sẵn sàng thực tế | HTTP probe, event, DB và giai đoạn khởi tạo |
| Ingress trả `502`/`503` | Service, endpoint và cổng backend | Pod Ready, selector, targetPort và log proxy |
| Login chuyển hướng về HTTP hoặc hostname lạ | Hostname và proxy header | Discovery, Location header và cấu hình proxy |
| Mất cấu hình sau khi tạo lại môi trường | Kết nối DB hoặc dữ liệu bền vững | DB đích, secret, volume DB và lịch sử triển khai |
| Hai replica vẫn gián đoạn khi mất node | Scheduling và miền lỗi | Phân bố Pod, sức chứa và đường DB |
| Nâng cấp bị lặp khởi động | Migration, probe hoặc tương thích | Log migration, thời gian thực tế và hướng dẫn phiên bản |

Không mở rộng public access hoặc tắt kiểm tra bảo mật chỉ để làm mất một triệu chứng. Ví dụ, URL sai do header proxy cần được sửa ở hợp đồng hostname/proxy, thay vì cho ứng dụng tin mọi issuer.

## 14. Bài thực hành: mô tả và kiểm chứng mô hình của bạn

Trong môi trường thử nghiệm, lập một trang thông tin triển khai gồm:

- URL công khai và issuer của realm mẫu.
- Nơi kết thúc TLS và đường mạng đến backend.
- Chủ thể quản lý tiến trình, container hoặc workload.
- DB đích và nơi chịu trách nhiệm backup/restore.
- Nguồn secret và ai được cấp quyền đọc.
- Đường management, probe và nơi thu log.
- Phiên bản image và quy trình cập nhật.

Sau đó thực hiện những phép kiểm chứng có kiểm soát:

1. Đọc discovery qua URL công khai, đối chiếu scheme, hostname và base path.
2. Đăng nhập và đăng xuất bằng client thử nghiệm.
3. Khởi động lại instance và xác nhận dữ liệu tài khoản/cấu hình vẫn thuộc đúng DB.
4. Theo dõi trạng thái startup, readiness và liveness trong vòng khởi động.
5. Kiểm tra đường management và đường quản trị từ các vùng mạng được phép/không được phép.
6. Thử thay image bằng cùng phiên bản đã ghim, xác nhận quy trình có thể lặp lại.
7. Nếu tuyên bố HA, kiểm thử mất một instance hoặc node theo phạm vi lab đã chuẩn bị.
8. Kiểm thử restore từ bản sao vào môi trường cô lập và xác minh một vòng đăng nhập.

Không áp dụng phép thử lỗi lên production chỉ để hoàn thành bài học. Kết quả thực hành cần phân biệt điều đã đo được, điều đang giả định và rủi ro chưa được giải quyết.

## 15. Câu hỏi tự kiểm tra

1. Một container có restart policy trên một VM đã đáp ứng những loại lỗi nào và còn phụ thuộc điều gì?
2. Vì sao URL issuer nên giữ ổn định khi chuyển Keycloak từ VM lên Kubernetes?
3. Khi chạy image bằng `start --optimized`, vì sao phải phân biệt tùy chọn build với cấu hình runtime?
4. Tại sao cổng management không nên được công bố cùng ingress của người dùng?
5. Readiness thất bại và liveness thất bại khác nhau ở tác động nào?
6. Một Secret tham chiếu trong Pod đã giải quyết hết việc bảo vệ credential chưa?
7. Những thành phần nào cần được kiểm tra trước khi tăng từ một lên nhiều replica?
8. Vì sao rollback image có thể không đủ khi DB đã được nâng cấp?

Một mô hình triển khai tốt cần chỉ rõ ai giữ dữ liệu, ai khôi phục tiến trình và ai quyết định dịch vụ đã sẵn sàng. Công nghệ đóng gói chỉ trở nên hữu ích khi những trách nhiệm đó được cấu hình và kiểm chứng rõ ràng.